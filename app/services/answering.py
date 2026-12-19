"""Answering. `Answerer` turns a question plus retrieved chunks into an answer with
citations. Two implementations: an offline extractive answerer (default) and an
LLM answerer that calls the Anthropic Messages API when ANTHROPIC_API_KEY is set."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.errors import AnswererError
from app.services.retrieval import ScoredChunk
from app.services.text import split_sentences, tokenize

NOT_FOUND_TEXT = "Not in the documents. None of the uploaded pages answer this question."
SNIPPET_CHARS = 320


@dataclass
class CitationData:
    index: int
    document_id: int
    document_name: str
    page: int
    snippet: str
    score: float


@dataclass
class Answer:
    text: str
    found: bool
    answerer: str
    citations: list[CitationData] = field(default_factory=list)


class Answerer(Protocol):
    name: str

    def answer(self, question: str, results: list[ScoredChunk]) -> Answer: ...


def _snippet(text: str, limit: int = SNIPPET_CHARS) -> str:
    text = text.strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0]
    return cut + " ..."


class ExtractiveAnswerer:
    """Picks the sentences from the top chunks that cover the most question terms.
    Fully offline and deterministic, so every word of the answer is a quote."""

    name = "extractive"

    def __init__(self, max_sentences: int = 2, keep_ratio: float = 0.75) -> None:
        self.max_sentences = max_sentences
        self.keep_ratio = keep_ratio  # keep sentences scoring at least this share of the best

    def answer(self, question: str, results: list[ScoredChunk]) -> Answer:
        terms = set(tokenize(question))
        if not results or not terms:
            return Answer(NOT_FOUND_TEXT, False, self.name)

        # Collect unique sentences (overlapping chunks repeat them) with their token sets.
        sentences: list[tuple[str, set[str], ScoredChunk]] = []
        seen: set[str] = set()
        for result in results:
            for sentence in split_sentences(result.chunk.text):
                key = sentence.lower()
                if key not in seen:
                    seen.add(key)
                    sentences.append((sentence, set(tokenize(sentence)), result))

        # Weight question terms by how rare they are among the candidate sentences,
        # so "parental" counts for more than "leave" in "How long is parental leave?".
        n = len(sentences)
        weight = {t: math.log(1 + n / (1 + sum(t in toks for _, toks, _ in sentences))) for t in terms}
        total_weight = sum(weight.values()) or 1.0
        best_chunk_score = max(r.score for r in results) or 1.0

        candidates: list[tuple[float, str, ScoredChunk]] = []
        for sentence, toks, result in sentences:
            matched = terms & toks
            if matched:
                coverage = sum(weight[t] for t in matched) / total_weight
                score = coverage + 0.25 * (result.score / best_chunk_score)
                candidates.append((score, sentence, result))

        if not candidates:
            return Answer(NOT_FOUND_TEXT, False, self.name)

        candidates.sort(key=lambda c: -c[0])
        top_score = candidates[0][0]
        picked = [c for c in candidates if c[0] >= self.keep_ratio * top_score][: self.max_sentences]

        citations: dict[tuple[int, int], CitationData] = {}
        parts: list[str] = []
        for _, sentence, result in picked:
            key = (result.chunk.document_id, result.chunk.page_number)
            if key not in citations:
                citations[key] = CitationData(
                    index=len(citations) + 1,
                    document_id=result.chunk.document_id,
                    document_name=result.chunk.document_name,
                    page=result.chunk.page_number,
                    snippet=_snippet(sentence),
                    score=result.score,
                )
            else:
                cit = citations[key]
                cit.snippet = _snippet(f"{cit.snippet} {sentence}")
                cit.score = max(cit.score, result.score)
            parts.append(f"{sentence} [{citations[key].index}]")

        return Answer(" ".join(parts), True, self.name, list(citations.values()))


SYSTEM_PROMPT = """You answer questions using only the numbered document excerpts provided.
Rules:
- Use only facts stated in the excerpts. Do not use outside knowledge.
- After each claim, cite the excerpt it came from with its number in square brackets, e.g. [2].
- Keep the answer short: one to four sentences.
- If the excerpts do not contain the answer, reply with exactly: not in the documents"""

_MARKER_RE = re.compile(r"\[(\d+)\]")


class LLMAnswerer:
    """Calls the Anthropic Messages API with the retrieved chunks as numbered sources.
    The client is injected, so tests pass a mock and never reach the network."""

    name = "llm"

    def __init__(self, client: Any, model: str = "claude-sonnet-5-5", max_tokens: int = 4000) -> None:
        self.client = client
        self.model = model
        self.max_tokens = max_tokens

    @staticmethod
    def build_prompt(question: str, results: list[ScoredChunk]) -> str:
        sources = "\n\n".join(
            f'<excerpt index="{i}" document="{r.chunk.document_name}" page="{r.chunk.page_number}">\n'
            f"{r.chunk.text}\n</excerpt>"
            for i, r in enumerate(results, start=1)
        )
        return f"<excerpts>\n{sources}\n</excerpts>\n\nQuestion: {question}"

    def answer(self, question: str, results: list[ScoredChunk]) -> Answer:
        if not results:
            # Nothing retrieved: no point paying for an API call.
            return Answer(NOT_FOUND_TEXT, False, self.name)

        import anthropic  # imported lazily so the offline path never needs it configured

        try:
            response = self.client.beta.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": self.build_prompt(question, results)}],
                # If the model declines on a safety classifier, the API retries on a fallback model.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.APIConnectionError as exc:
            raise AnswererError("Could not reach the Anthropic API.") from exc
        except anthropic.RateLimitError as exc:
            raise AnswererError("The Anthropic API rate limit was reached. Try again shortly.") from exc
        except anthropic.APIStatusError as exc:
            raise AnswererError(f"The Anthropic API returned an error ({exc.status_code}).") from exc

        if getattr(response, "stop_reason", None) == "refusal":
            raise AnswererError("The model declined to answer this question.")

        text = "".join(
            block.text for block in response.content if getattr(block, "type", None) == "text"
        ).strip()

        if not text or "not in the documents" in text.lower():
            return Answer(NOT_FOUND_TEXT, False, self.name)

        cited = sorted({int(n) for n in _MARKER_RE.findall(text) if 1 <= int(n) <= len(results)})
        if not cited:
            cited = list(range(1, len(results) + 1))

        citations = [
            CitationData(
                index=i,
                document_id=results[i - 1].chunk.document_id,
                document_name=results[i - 1].chunk.document_name,
                page=results[i - 1].chunk.page_number,
                snippet=_snippet(results[i - 1].chunk.text),
                score=results[i - 1].score,
            )
            for i in cited
        ]
        return Answer(text, True, self.name, citations)
