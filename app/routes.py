import calendar
from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app import db
from app.calculators import calculate_emi, calculate_fd, calculate_sip, expense_summary
from app.models import BankAccount, Investment, Transaction, User
from app.plaid_service import PlaidConfigError, create_link_token, exchange_public_token, fetch_transactions


auth_bp = Blueprint('auth', __name__)
main_bp = Blueprint('main', __name__)


def ensure_user_table():
    try:
        if not db.inspect(db.engine).has_table('user'):
            db.create_all()
    except Exception:
        db.create_all()


@main_bp.route('/')
@main_bp.route('/index')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    return render_template('index.html')


@main_bp.route('/dashboard')
@login_required
def dashboard():
    month = int(request.args.get('month', datetime.utcnow().month))
    year = int(request.args.get('year', datetime.utcnow().year))

    month_start = datetime(year, month, 1)
    if month == 12:
        next_month = datetime(year + 1, 1, 1)
    else:
        next_month = datetime(year, month + 1, 1)

    transactions = (
        Transaction.query.filter_by(user_id=current_user.id)
        .filter(Transaction.date >= month_start, Transaction.date < next_month)
        .order_by(Transaction.date.desc())
        .all()
    )
    all_transactions = Transaction.query.filter_by(user_id=current_user.id).all()

    income = sum(item.amount for item in transactions if item.type == 'income')
    expense = sum(item.amount for item in transactions if item.type == 'expense')
    balance = income - expense

    all_income = sum(item.amount for item in all_transactions if item.type == 'income')
    all_expense = sum(item.amount for item in all_transactions if item.type == 'expense')

    category_totals = {}
    for item in transactions:
        if item.type == 'expense':
            category_totals[item.category] = category_totals.get(item.category, 0.0) + item.amount

    category_labels = list(category_totals.keys())
    category_values = [round(value, 2) for value in category_totals.values()]

    return render_template(
        'dashboard.html',
        current_user=current_user,
        month=month,
        year=year,
        month_label=calendar.month_name[month],
        income=round(income, 2),
        expense=round(expense, 2),
        balance=round(balance, 2),
        all_income=round(all_income, 2),
        all_expense=round(all_expense, 2),
        recent=transactions[:5],
        category_labels=category_labels,
        category_values=category_values,
    )


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    ensure_user_table()
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for('main.dashboard'))
        flash('Invalid email or password.', 'error')

    return render_template('login.html')


@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    ensure_user_table()
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not name or not email or len(password) < 4:
            flash('Please complete the form with at least a 4-character password.', 'error')
            return render_template('register.html')

        if User.query.filter_by(email=email).first():
            flash('An account with that email already exists.', 'error')
            return render_template('register.html')

        username = email.split('@')[0]
        user = User(name=name, username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        return redirect(url_for('main.dashboard'))

    return render_template('register.html')


@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('main.index'))


@main_bp.route('/transactions', methods=['GET'])
@login_required
def transactions():
    query = Transaction.query.filter_by(user_id=current_user.id)

    q_type = request.args.get('type')
    q_category = request.args.get('category')
    if q_type:
        query = query.filter_by(type=q_type)
    if q_category:
        query = query.filter_by(category=q_category)

    items = query.order_by(Transaction.date.desc(), Transaction.id.desc()).all()
    categories = sorted({item.category for item in Transaction.query.filter_by(user_id=current_user.id).all()})

    return render_template(
        'transactions.html',
        items=items,
        categories=categories,
        q_type=q_type,
        q_category=q_category,
    )


@main_bp.route('/transactions/add', methods=['GET', 'POST'])
@login_required
def add_transaction():
    categories = ['Food', 'Housing', 'Transport', 'Utilities', 'Health', 'Entertainment', 'Savings', 'Other']

    if request.method == 'POST':
        amount = float(request.form.get('amount', 0))
        txn_type = request.form.get('type', 'expense')
        category = request.form.get('category') or 'Other'
        title = request.form.get('title', '').strip() or f'{txn_type.title()} transaction'
        note = request.form.get('note', '').strip()
        date_value = request.form.get('date') or datetime.utcnow().date().isoformat()

        txn_date = datetime.strptime(date_value, '%Y-%m-%d')
        transaction = Transaction(
            user_id=current_user.id,
            title=title,
            amount=amount,
            type=txn_type,
            category=category,
            note=note,
            date=txn_date,
        )
        db.session.add(transaction)
        db.session.commit()
        flash('Transaction saved.', 'success')
        return redirect(url_for('main.transactions'))

    return render_template('transaction_form.html', txn=None, categories=categories)


@main_bp.route('/transactions/<int:txn_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_transaction(txn_id):
    txn = Transaction.query.filter_by(id=txn_id, user_id=current_user.id).first_or_404()
    categories = ['Food', 'Housing', 'Transport', 'Utilities', 'Health', 'Entertainment', 'Savings', 'Other']

    if request.method == 'POST':
        txn.title = request.form.get('title', txn.title).strip() or txn.title
        txn.amount = float(request.form.get('amount', txn.amount))
        txn.type = request.form.get('type', txn.type)
        txn.category = request.form.get('category', txn.category) or txn.category
        txn.note = request.form.get('note', txn.note)
        date_value = request.form.get('date')
        if date_value:
            txn.date = datetime.strptime(date_value, '%Y-%m-%d')
        db.session.commit()
        flash('Transaction updated.', 'success')
        return redirect(url_for('main.transactions'))

    return render_template('transaction_form.html', txn=txn, categories=categories)


@main_bp.route('/transactions/<int:txn_id>/delete', methods=['POST'])
@login_required
def delete_transaction(txn_id):
    txn = Transaction.query.filter_by(id=txn_id, user_id=current_user.id).first_or_404()
    db.session.delete(txn)
    db.session.commit()
    flash('Transaction deleted.', 'success')
    return redirect(url_for('main.transactions'))


@main_bp.route('/accounts', methods=['GET', 'POST'])
@login_required
def accounts():
    if request.method == 'POST':
        bank_name = request.form.get('bank_name')
        account_type = request.form.get('account_type')
        acc_num = request.form.get('account_number')
        balance = float(request.form.get('balance', 0.0))

        masked = f"XX{acc_num[-4:]}" if acc_num and len(acc_num) >= 4 else "XX00"
        new_acc = BankAccount(
            user_id=current_user.id,
            bank_name=bank_name,
            account_type=account_type,
            account_number_mask=masked,
            balance=balance,
        )
        db.session.add(new_acc)
        db.session.commit()
        flash('Bank account linked successfully.', 'success')
        return redirect(url_for('main.accounts'))

    user_accounts = BankAccount.query.filter_by(user_id=current_user.id).all()
    total_liquid_cash = sum(acc.balance for acc in user_accounts)
    return render_template('accounts.html', accounts=user_accounts, total_cash=total_liquid_cash)


@main_bp.route('/accounts/plaid/create_link_token', methods=['POST'])
@login_required
def create_plaid_link_token():
    try:
        token = create_link_token(current_user.id)
        return {'link_token': token}, 200
    except PlaidConfigError as exc:
        return {'error': str(exc)}, 500
    except Exception as exc:
        return {'error': f'Unable to create bank link token: {exc}'}, 500


@main_bp.route('/accounts/plaid/exchange_token', methods=['POST'])
@login_required
def exchange_plaid_token():
    public_token = request.form.get('public_token')
    if not public_token:
        flash('Bank connection token is missing.', 'error')
        return redirect(url_for('main.accounts'))

    try:
        data = exchange_public_token(public_token)
        access_token = data['access_token']
        bank_name = request.form.get('bank_name') or 'Connected Bank'
        account_type = request.form.get('account_type') or 'Checking'
        balance = float(request.form.get('balance', 0.0) or 0.0)

        new_acc = BankAccount(
            user_id=current_user.id,
            bank_name=bank_name,
            account_type=account_type,
            account_number_mask='CONNECTED',
            balance=balance,
            access_token=access_token,
            item_id=data.get('item_id'),
        )
        db.session.add(new_acc)
        db.session.commit()
        flash('Bank account connected securely.', 'success')
        return redirect(url_for('main.accounts'))
    except PlaidConfigError as exc:
        flash(str(exc), 'error')
        return redirect(url_for('main.accounts'))
    except Exception as exc:
        flash(f'Unable to connect bank: {exc}', 'error')
        return redirect(url_for('main.accounts'))


@main_bp.route('/accounts/sync_transactions', methods=['POST'])
@login_required
def sync_bank_transactions():
    account_id = request.form.get('account_id', type=int)
    account = BankAccount.query.filter_by(id=account_id, user_id=current_user.id).first()
    if not account:
        flash('Bank account not found.', 'error')
        return redirect(url_for('main.accounts'))

    access_token = getattr(account, 'access_token', None)
    if not access_token:
        flash('This account has no bank connection token. Reconnect the bank first.', 'error')
        return redirect(url_for('main.accounts'))

    try:
        transactions = fetch_transactions(access_token)
        for item in transactions:
            txn_date = datetime.strptime(item['date'], '%Y-%m-%d')
            amount = float(item.get('amount', 0.0) or 0.0)
            txn_type = 'income' if amount < 0 else 'expense'
            title = item.get('name') or 'Bank transaction'
            category = 'Other'

            existing = Transaction.query.filter_by(
                user_id=current_user.id,
                title=title,
                amount=abs(amount),
                date=txn_date,
            ).first()
            if existing:
                continue

            tx = Transaction(
                user_id=current_user.id,
                title=title,
                amount=abs(amount),
                type=txn_type,
                category=category,
                note=f"Imported from bank: {item.get('merchant_name') or item.get('name') or 'bank transaction'}",
                date=txn_date,
            )
            db.session.add(tx)

        db.session.commit()
        flash(f"Imported {len(transactions)} bank transactions.", 'success')
    except PlaidConfigError as exc:
        flash(str(exc), 'error')
    except Exception as exc:
        flash(f'Unable to sync transactions: {exc}', 'error')

    return redirect(url_for('main.accounts'))


@main_bp.route('/investments', methods=['GET', 'POST'])
@login_required
def investments():
    if request.method == 'POST':
        new_inv = Investment(
            user_id=current_user.id,
            asset_name=request.form.get('asset_name'),
            asset_type=request.form.get('asset_type'),
            units=float(request.form.get('units')),
            buy_price=float(request.form.get('buy_price')),
            current_price=float(request.form.get('current_price')),
        )
        db.session.add(new_inv)
        db.session.commit()
        flash('Investment holding added.', 'success')
        return redirect(url_for('main.investments'))

    portfolio = Investment.query.filter_by(user_id=current_user.id).all()
    total_invested = sum(item.total_invested for item in portfolio)
    current_portfolio_value = sum(item.current_value for item in portfolio)
    net_pnl = round(current_portfolio_value - total_invested, 2)
    net_pnl_percent = round((net_pnl / total_invested * 100), 2) if total_invested > 0 else 0.0

    return render_template(
        'investments.html',
        portfolio=portfolio,
        total_invested=total_invested,
        current_value=current_portfolio_value,
        net_pnl=net_pnl,
        net_pnl_percent=net_pnl_percent,
    )


@main_bp.route('/calculators', methods=['GET', 'POST'])
def calculators():
    tab = request.args.get('tab', 'expense')
    if request.method == 'POST':
        tab = request.form.get('tab', tab)

    form = request.form.to_dict(flat=True)
    result = None
    error = None
    actuals = {}
    expense_categories = ['Housing', 'Food', 'Transport', 'Utilities', 'Health', 'Entertainment', 'Savings', 'Other']

    if current_user.is_authenticated:
        current_month = datetime.utcnow().month
        year = datetime.utcnow().year
        month_start = datetime(year, current_month, 1)
        if current_month == 12:
            next_month = datetime(year + 1, 1, 1)
        else:
            next_month = datetime(year, current_month + 1, 1)
        current_transactions = (
            Transaction.query.filter_by(user_id=current_user.id)
            .filter(Transaction.date >= month_start, Transaction.date < next_month)
            .all()
        )
        for item in current_transactions:
            if item.type == 'expense':
                actuals[item.category] = actuals.get(item.category, 0.0) + item.amount

    if tab == 'expense' and request.method == 'POST':
        category_amounts = {name: form.get(f'cat_{name}') for name in expense_categories}
        result, error = expense_summary(form.get('income', 0), category_amounts)

    elif tab == 'emi' and request.method == 'POST':
        result, error = calculate_emi(form.get('principal'), form.get('rate'), form.get('months'))

    elif tab == 'sip' and request.method == 'POST':
        result, error = calculate_sip(form.get('monthly'), form.get('rate'), form.get('years'))

    elif tab == 'fd' and request.method == 'POST':
        result, error = calculate_fd(
            form.get('principal'),
            form.get('rate'),
            form.get('years'),
            form.get('months'),
            form.get('compounding', 'quarterly'),
        )

    return render_template(
        'calculators.html',
        tab=tab,
        form=form,
        result=result,
        error=error,
        expense_categories=expense_categories,
        actuals=actuals,
    )