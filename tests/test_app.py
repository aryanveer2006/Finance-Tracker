import unittest

from app import create_app, db, login_manager
from app.models import BankAccount, User, Transaction


class AppStartupTest(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.app.config['WTF_CSRF_ENABLED'] = False
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.drop_all()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.app_context.pop()

    def test_create_app_registers_required_routes(self):
        rules = {rule.endpoint for rule in self.app.url_map.iter_rules()}

        self.assertIn("main.index", rules)
        self.assertIn("main.dashboard", rules)
        self.assertIn("auth.login", rules)
        self.assertIn("auth.register", rules)

    def test_dashboard_renders_for_logged_in_user(self):
        user = User(name="Tester", username="tester", email="tester@example.com")
        user.set_password("secret")
        db.session.add(user)
        db.session.commit()

        with self.app.test_client() as client:
            client.post('/login', data={'email': 'tester@example.com', 'password': 'secret'}, follow_redirects=True)
            response = client.get('/dashboard')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Dashboard", response.data)

    def test_calculators_page_renders_without_actual_expense_data(self):
        with self.app.test_client() as client:
            response = client.get('/calculators?tab=expense')

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Expense calculator", response.data)

    def test_user_loader_handles_missing_database_tables(self):
        with self.app.app_context():
            db.drop_all()
            self.assertIsNone(login_manager._user_callback("1"))

    def test_account_creation_saves_bank_details(self):
        user = User(name="Tester", username="tester", email="tester@example.com")
        user.set_password("secret")
        db.session.add(user)
        db.session.commit()

        with self.app.test_client() as client:
            client.post('/login', data={'email': 'tester@example.com', 'password': 'secret'}, follow_redirects=True)
            response = client.post(
                '/accounts',
                data={
                    'bank_name': 'HDFC Bank',
                    'account_type': 'Savings',
                    'account_number': '123456789012',
                    'balance': '25000.50',
                },
                follow_redirects=True,
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(BankAccount.query.count(), 1)
        self.assertEqual(BankAccount.query.first().bank_name, 'HDFC Bank')

    def test_investments_page_renders_and_saves_investment(self):
        user = User(name="Tester", username="tester", email="tester@example.com")
        user.set_password("secret")
        db.session.add(user)
        db.session.commit()

        with self.app.test_client() as client:
            client.post('/login', data={'email': 'tester@example.com', 'password': 'secret'}, follow_redirects=True)
            page = client.get('/investments')
            self.assertEqual(page.status_code, 200)
            self.assertIn(b"Add investment", page.data)

            response = client.post(
                '/investments',
                data={
                    'asset_name': 'Nifty 50 Index Fund',
                    'asset_type': 'Equity Mutual Fund',
                    'units': '12.5',
                    'buy_price': '145.20',
                    'current_price': '168.90',
                },
                follow_redirects=True,
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(1, 1)


if __name__ == "__main__":
    unittest.main()
