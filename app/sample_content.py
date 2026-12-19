"""Text for the two sample PDFs: a handbook for a fictional company, Kestrel Harbor Robotics."""

from __future__ import annotations

HANDBOOK = [
    [
        "# Kestrel Harbor Robotics - Employee Handbook",
        "Welcome to Kestrel Harbor Robotics. This handbook explains how we work, what you can "
        "expect from us and what we expect from you. It applies to all full-time and part-time "
        "employees. Contractors follow the terms of their own agreements.",
        "# Working hours",
        "Our core hours are 10:00 to 15:00 local time, Monday to Friday. Outside core hours you "
        "may plan your day as you like, as long as you work 40 hours per week on average. "
        "Part-time employees agree their core hours with their manager.",
        "Overtime must be approved by your manager in advance. Approved overtime is paid at 1.5 "
        "times your normal hourly rate, or taken as time off in lieu within three months.",
        "# Probation",
        "New employees have a probation period of three months. During probation the notice "
        "period is one week. After probation the notice period is one month for both sides.",
    ],
    [
        "# Leave and time off",
        "Full-time employees receive 25 days of paid vacation per calendar year, plus public "
        "holidays. Part-time employees receive vacation in proportion to their hours. Up to 5 "
        "unused vacation days can be carried over to the next year and must be used by 31 March.",
        "Vacation requests of more than five consecutive days should be submitted at least four "
        "weeks in advance through the HR portal.",
        "Sick leave is paid for up to 10 days per year without a doctor's note. For absences "
        "longer than three consecutive days, please send a doctor's note to HR.",
        "Parental leave is 16 weeks at full pay for every new parent, including adoptive parents. "
        "It can be taken in up to two blocks within the first year after the birth or adoption.",
        "Every employee also receives 2 volunteering days per year to support a registered charity.",
    ],
    [
        "# Remote work and equipment",
        "Employees may work remotely up to three days per week. Teams agree one shared office day "
        "each week so that people meet in person. Fully remote arrangements need approval from "
        "the head of department.",
        "Every new employee receives a laptop, which is refreshed every three years. You also "
        "receive a one-time home office stipend of 600 dollars for a desk, chair or monitor.",
        "Lost or stolen equipment must be reported to IT within 24 hours by emailing the IT "
        "helpdesk. Company laptops must use full-disk encryption and a screen lock.",
        "# Learning budget",
        "Each employee has a learning budget of 1,200 dollars per year for courses, books and "
        "conferences. Unused learning budget does not carry over.",
    ],
]

EXPENSES = [
    [
        "# Kestrel Harbor Robotics - Expense and Travel Policy",
        "This policy explains which business expenses the company pays for and how to claim them. "
        "It applies to all employees who spend money on behalf of the company.",
        "# Claiming expenses",
        "Submit expense claims with a receipt in the finance app within 30 days of the purchase. "
        "Approved claims are reimbursed with the next monthly payroll.",
        "Any single expense above 1,500 dollars needs written approval from your manager before "
        "you make the purchase. Expenses without a receipt are not reimbursed.",
        "# Meals and client entertainment",
        "When travelling, meals are covered up to 60 dollars per day. Alcohol is not reimbursed, "
        "except during approved client entertainment, which needs approval from a director.",
    ],
    [
        "# Business travel",
        "Book business travel through the company travel portal at least 14 days in advance "
        "whenever possible. Economy class is standard for flights under six hours. Business "
        "class may be booked for flights of six hours or longer.",
        "Hotels are covered up to 180 dollars per night, or up to 250 dollars per night in "
        "high-cost cities listed in the travel portal.",
        "Travel by private car is reimbursed at 0.60 dollars per kilometre. Train travel is "
        "preferred for trips under four hours.",
        "Travel insurance is provided by the company. Keep your booking reference with you and "
        "call the 24-hour travel assistance line if plans change.",
    ],
]

SAMPLES: dict[str, list[list[str]]] = {
    "kestrel-employee-handbook.pdf": HANDBOOK,
    "kestrel-expense-travel-policy.pdf": EXPENSES,
}
