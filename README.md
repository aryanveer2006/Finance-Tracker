# Finance Tracker

3rd-year college mini project: a personal finance web app to record income and expenses, view monthly balance, and see spending by category.

## Features

- User registration and login
- Add, edit, delete, and filter transactions
- Dashboard with monthly income, expense, and balance
- Doughnut chart for category-wise spending
- Expense, EMI, SIP, and FD calculators
- SQLite database (no extra server setup)

## Tech stack

- Python, Flask
- Flask-Login, Flask-SQLAlchemy
- SQLite
- HTML/CSS + Chart.js

## How to run

```powershell
cd C:\Users\aryan\finance-tracker
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:5000, register an account, then add a few income and expense entries.

## Project structure

- `run.py` — starts the Flask app
- `app/` — models and routes
- `templates/` — pages
- `static/style.css` — styling
- `finance.db` — created automatically on first run
