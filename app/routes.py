from calendar import month_name
from datetime import date
from collections import defaultdict

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from app import db
from app.calculators import calculate_emi, calculate_fd, calculate_sip, expense_summary
from app.models import BankAccount, Investment, Transaction, User

ACCOUNT_TYPES = ["Savings", "Current", "Salary", "Fixed Deposit", "Wallet"]
ASSET_TYPES = ["Mutual Fund", "Equity", "Bond", "ETF", "Gold", "Other"]

EXPENSE_CATEGORIES = [
    "Food",
    "Travel",
    "Rent",
    "Bills",
    "Education",
    "Shopping",
    "Health",
    "Other",
]

CATEGORIES = [
    "Salary",
    "Freelance",
    "Food",
    "Travel",
    "Rent",
    "Bills",
    "Education",
    "Shopping",
    "Health",
    "Other",
]

auth_bp = Blueprint("auth", __name__)
main_bp = Blueprint("main", __name__)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or not password:
            flash("All fields are required.", "error")
            return render_template("register.html")
        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "error")
            return render_template("register.html")
        user = User(name=name, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        flash("Account created. Welcome!", "success")
        return redirect(url_for("main.dashboard"))
    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user is None or not user.check_password(password):
            flash("Invalid email or password.", "error")
            return render_template("login.html")
        login_user(user)
        return redirect(url_for("main.dashboard"))
    return render_template("login.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out successfully.", "success")
    return redirect(url_for("auth.login"))


@main_bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return render_template("index.html")


@main_bp.route("/dashboard")
@login_required
def dashboard():
    today = date.today()
    month = int(request.args.get("month", today.month))
    year = int(request.args.get("year", today.year))

    txns = Transaction.query.filter_by(user_id=current_user.id).all()
    month_txns = [
        t for t in txns if t.date.month == month and t.date.year == year
    ]

    income = sum(t.amount for t in month_txns if t.type == "income")
    expense = sum(t.amount for t in month_txns if t.type == "expense")
    balance = income - expense

    all_income = sum(t.amount for t in txns if t.type == "income")
    all_expense = sum(t.amount for t in txns if t.type == "expense")

    category_totals = defaultdict(float)
    for t in month_txns:
        if t.type == "expense":
            category_totals[t.category] += t.amount

    recent = (
        Transaction.query.filter_by(user_id=current_user.id)
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .limit(6)
        .all()
    )

    accounts = (
        BankAccount.query.filter_by(user_id=current_user.id)
        .order_by(BankAccount.name)
        .all()
    )
    holdings = (
        Investment.query.filter_by(user_id=current_user.id)
        .order_by(Investment.asset_type, Investment.name)
        .all()
    )
    cash_total = sum(a.balance for a in accounts)
    investment_total = sum(h.current_value for h in holdings)

    return render_template(
        "dashboard.html",
        income=income,
        expense=expense,
        balance=balance,
        all_income=all_income,
        all_expense=all_expense,
        category_labels=list(category_totals.keys()),
        category_values=list(category_totals.values()),
        recent=recent,
        month=month,
        year=year,
        month_label=f"{month_name[month]} {year}",
        cash_total=cash_total,
        investment_total=investment_total,
        net_worth=cash_total + investment_total,
        accounts=accounts[:4],
        holdings=holdings[:4],
        account_count=len(accounts),
        holding_count=len(holdings),
    )


@main_bp.route("/calculators", methods=["GET", "POST"])
def calculators():
    tab = request.values.get("tab", "expense")
    if tab not in ("expense", "emi", "sip", "fd"):
        tab = "expense"

    result = None
    form = {}
    actuals = {name: 0.0 for name in EXPENSE_CATEGORIES}
    if current_user.is_authenticated:
        today = date.today()
        month_txns = Transaction.query.filter_by(user_id=current_user.id).all()
        for t in month_txns:
            if (
                t.type == "expense"
                and t.date.month == today.month
                and t.date.year == today.year
                and t.category in actuals
            ):
                actuals[t.category] += t.amount

    if request.method == "POST":
        tab = request.form.get("tab", tab)
        form = request.form.to_dict()
        if tab == "expense":
            amounts = {name: request.form.get(f"cat_{name}", "") for name in EXPENSE_CATEGORIES}
            result, error = expense_summary(request.form.get("income"), amounts)
        elif tab == "emi":
            result, error = calculate_emi(
                request.form.get("principal"),
                request.form.get("rate"),
                request.form.get("months"),
            )
        elif tab == "sip":
            result, error = calculate_sip(
                request.form.get("monthly"),
                request.form.get("rate"),
                request.form.get("years"),
            )
        else:
            result, error = calculate_fd(
                request.form.get("principal"),
                request.form.get("rate"),
                request.form.get("years"),
                request.form.get("months"),
                request.form.get("compounding", "quarterly"),
            )
        if error:
            flash(error, "error")

    return render_template(
        "calculators.html",
        tab=tab,
        result=result,
        form=form,
        expense_categories=EXPENSE_CATEGORIES,
        actuals=actuals,
    )


@main_bp.route("/transactions")
@login_required
def transactions():
    q_type = request.args.get("type", "")
    q_category = request.args.get("category", "")
    query = Transaction.query.filter_by(user_id=current_user.id)
    if q_type in ("income", "expense"):
        query = query.filter_by(type=q_type)
    if q_category:
        query = query.filter_by(category=q_category)
    items = query.order_by(Transaction.date.desc(), Transaction.id.desc()).all()
    return render_template(
        "transactions.html",
        items=items,
        q_type=q_type,
        q_category=q_category,
        categories=CATEGORIES,
    )


@main_bp.route("/transactions/new", methods=["GET", "POST"])
@login_required
def add_transaction():
    if request.method == "POST":
        txn, error = _transaction_from_form()
        if error:
            flash(error, "error")
            return render_template(
                "transaction_form.html",
                categories=CATEGORIES,
                txn=None,
            )
        txn.user_id = current_user.id
        db.session.add(txn)
        db.session.commit()
        flash("Transaction added.", "success")
        return redirect(url_for("main.transactions"))
    return render_template("transaction_form.html", categories=CATEGORIES, txn=None)


@main_bp.route("/transactions/<int:txn_id>/edit", methods=["GET", "POST"])
@login_required
def edit_transaction(txn_id):
    txn = Transaction.query.filter_by(id=txn_id, user_id=current_user.id).first_or_404()
    if request.method == "POST":
        updated, error = _transaction_from_form()
        if error:
            flash(error, "error")
            return render_template(
                "transaction_form.html",
                categories=CATEGORIES,
                txn=txn,
            )
        txn.title = updated.title
        txn.amount = updated.amount
        txn.type = updated.type
        txn.category = updated.category
        txn.date = updated.date
        txn.note = updated.note
        db.session.commit()
        flash("Transaction updated.", "success")
        return redirect(url_for("main.transactions"))
    return render_template("transaction_form.html", categories=CATEGORIES, txn=txn)


@main_bp.route("/transactions/<int:txn_id>/delete", methods=["POST"])
@login_required
def delete_transaction(txn_id):
    txn = Transaction.query.filter_by(id=txn_id, user_id=current_user.id).first_or_404()
    db.session.delete(txn)
    db.session.commit()
    flash("Transaction deleted.", "success")
    return redirect(url_for("main.transactions"))


def _transaction_from_form():
    title = request.form.get("title", "").strip()
    amount_raw = request.form.get("amount", "").strip()
    txn_type = request.form.get("type", "")
    category = request.form.get("category", "")
    date_raw = request.form.get("date", "")
    note = request.form.get("note", "").strip()

    if not title or not amount_raw or txn_type not in ("income", "expense"):
        return None, "Title, amount, and type are required."
    try:
        amount = float(amount_raw)
        if amount <= 0:
            raise ValueError
    except ValueError:
        return None, "Amount must be a positive number."
    try:
        txn_date = date.fromisoformat(date_raw) if date_raw else date.today()
    except ValueError:
        return None, "Invalid date."
    if category not in CATEGORIES:
        category = "Other"

    txn = Transaction(
        title=title,
        amount=amount,
        type=txn_type,
        category=category,
        date=txn_date,
        note=note,
    )
    return txn, None
