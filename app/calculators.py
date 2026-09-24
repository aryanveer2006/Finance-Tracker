def _money(value):
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return None
    if amount < 0:
        return None
    return amount


def expense_summary(income, category_amounts):
    income_val = _money(income)
    if income_val is None:
        return None, "Enter a valid monthly income."

    rows = []
    total = 0.0
    for name, raw in category_amounts.items():
        if raw in (None, ""):
            amount = 0.0
        else:
            amount = _money(raw)
            if amount is None:
                return None, f"Invalid amount for {name}."
        if amount:
            rows.append({"name": name, "amount": amount})
            total += amount

    leftover = income_val - total
    savings_rate = (leftover / income_val * 100) if income_val else 0.0
    return {
        "income": income_val,
        "total_expense": total,
        "leftover": leftover,
        "savings_rate": savings_rate,
        "overspent": leftover < 0,
        "rows": rows,
        "needs": income_val * 0.50,
        "wants": income_val * 0.30,
        "savings_goal": income_val * 0.20,
    }, None


def calculate_emi(principal, annual_rate, months):
    principal = _money(principal)
    rate = _money(annual_rate)
    try:
        n = int(months)
    except (TypeError, ValueError):
        n = 0
    if principal is None or principal == 0 or rate is None or n <= 0:
        return None, "Enter a valid loan amount, interest rate, and tenure."

    monthly_rate = rate / 12 / 100
    if monthly_rate == 0:
        emi = principal / n
    else:
        factor = (1 + monthly_rate) ** n
        emi = principal * monthly_rate * factor / (factor - 1)

    total = emi * n
    return {
        "principal": principal,
        "annual_rate": rate,
        "months": n,
        "emi": emi,
        "total_payment": total,
        "total_interest": total - principal,
    }, None


def calculate_sip(monthly, annual_rate, years):
    monthly = _money(monthly)
    rate = _money(annual_rate)
    years_val = _money(years)
    if monthly is None or monthly == 0 or rate is None or years_val is None or years_val == 0:
        return None, "Enter a valid monthly amount, return rate, and years."

    n = int(round(years_val * 12))
    if n <= 0:
        return None, "Tenure must be at least 1 month."
    r = rate / 12 / 100
    invested = monthly * n
    if r == 0:
        future = invested
    else:
        future = monthly * (((1 + r) ** n - 1) / r) * (1 + r)

    return {
        "monthly": monthly,
        "annual_rate": rate,
        "years": years_val,
        "months": n,
        "invested": invested,
        "future_value": future,
        "gain": future - invested,
    }, None


def calculate_fd(principal, annual_rate, years, months, compounding):
    principal = _money(principal)
    rate = _money(annual_rate)
    years_val = _money(years) or 0.0
    months_val = _money(months) or 0.0
    freq_map = {
        "yearly": 1,
        "half-yearly": 2,
        "quarterly": 4,
        "monthly": 12,
    }
    freq = freq_map.get(compounding, 4)
    tenure_years = years_val + (months_val / 12)
    if principal is None or principal == 0 or rate is None or tenure_years <= 0:
        return None, "Enter a valid deposit amount, rate, and tenure."

    maturity = principal * (1 + rate / 100 / freq) ** (freq * tenure_years)
    return {
        "principal": principal,
        "annual_rate": rate,
        "years": years_val,
        "months": months_val,
        "compounding": compounding,
        "maturity": maturity,
        "interest": maturity - principal,
        "tenure_years": tenure_years,
    }, None
