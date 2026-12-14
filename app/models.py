from app import db
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, default="User")
    username = db.Column(db.String(64), index=True, unique=True, nullable=False)
    email = db.Column(db.String(120), index=True, unique=True, nullable=False)
    password_hash = db.Column(db.String(256))

    transactions = db.relationship(
        'Transaction', backref='author', lazy='dynamic', cascade="all, delete-orphan"
    )
    accounts = db.relationship(
        'BankAccount', backref='owner', lazy=True, cascade="all, delete-orphan"
    )
    investments = db.relationship(
        'Investment', backref='investor', lazy=True, cascade="all, delete-orphan"
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), nullable=False, default='Transaction')
    amount = db.Column(db.Float, nullable=False)
    type = db.Column(db.String(10), nullable=False)
    category = db.Column(db.String(50), nullable=False, default='Other')
    note = db.Column(db.String(200))
    date = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)


class BankAccount(db.Model):
    __tablename__ = 'bank_accounts'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    bank_name = db.Column(db.String(100), nullable=False)
    account_type = db.Column(db.String(50), nullable=False)
    account_number_mask = db.Column(db.String(10), nullable=False)
    balance = db.Column(db.Float, default=0.0, nullable=False)
    access_token = db.Column(db.String(512), nullable=True)
    item_id = db.Column(db.String(200), nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Investment(db.Model):
    __tablename__ = 'investments'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    asset_name = db.Column(db.String(120), nullable=False)
    asset_type = db.Column(db.String(50), nullable=False)
    units = db.Column(db.Float, nullable=False)
    buy_price = db.Column(db.Float, nullable=False)
    current_price = db.Column(db.Float, nullable=False)
    purchase_date = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def total_invested(self):
        return round(self.units * self.buy_price, 2)

    @property
    def current_value(self):
        return round(self.units * self.current_price, 2)

    @property
    def profit_loss(self):
        return round(self.current_value - self.total_invested, 2)

    @property
    def returns_percentage(self):
        if self.total_invested == 0:
            return 0.0
        return round((self.profit_loss / self.total_invested) * 100, 2)