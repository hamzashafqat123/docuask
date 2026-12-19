FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt "psycopg[binary]==3.2.*"

COPY app ./app

RUN useradd --create-home appuser && mkdir -p /app/data /app/sample_docs && chown -R appuser /app
USER appuser

EXPOSE 8101
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8101"]
