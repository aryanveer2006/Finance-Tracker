import json
import os
from datetime import datetime, timedelta

import requests


class PlaidConfigError(RuntimeError):
    pass


def plaid_base_url():
    env = (os.getenv('PLAID_ENV') or 'sandbox').lower()
    if env == 'development':
        return 'https://development.plaid.com'
    if env == 'production':
        return 'https://production.plaid.com'
    return 'https://sandbox.plaid.com'


def plaid_headers():
    client_id = os.getenv('PLAID_CLIENT_ID')
    secret = os.getenv('PLAID_SECRET')
    if not client_id or not secret:
        raise PlaidConfigError('Missing PLAID_CLIENT_ID or PLAID_SECRET environment variables.')
    return {
        'Content-Type': 'application/json',
        'Plaid-Client-Id': client_id,
        'Plaid-Secret': secret,
    }


def create_link_token(user_id):
    payload = {
        'client_name': 'Finance Tracker',
        'user': {'client_user_id': str(user_id)},
        'products': ['transactions'],
        'country_codes': ["US"],
        'language': 'en',
    }
    response = requests.post(
        f"{plaid_base_url()}/link/token/create",
        headers=plaid_headers(),
        json=payload,
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    return data['link_token']


def exchange_public_token(public_token):
    payload = {'public_token': public_token}
    response = requests.post(
        f"{plaid_base_url()}/item/public_token/exchange",
        headers=plaid_headers(),
        json=payload,
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    return {
        'access_token': data['access_token'],
        'item_id': data.get('item_id'),
    }


def fetch_transactions(access_token, start_date=None, end_date=None):
    if start_date is None:
        start_date = (datetime.utcnow() - timedelta(days=365)).date().isoformat()
    if end_date is None:
        end_date = datetime.utcnow().date().isoformat()

    payload = {
        'access_token': access_token,
        'start_date': start_date,
        'end_date': end_date,
        'options': {'count': 500},
    }
    response = requests.post(
        f"{plaid_base_url()}/transactions/get",
        headers=plaid_headers(),
        json=payload,
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    return data.get('transactions', [])
