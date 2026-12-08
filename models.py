from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import secrets

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='student')  # student, employee, admin
    institution_id = db.Column(db.String(40), unique=True, nullable=True, index=True)
    department = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    reservations = db.relationship('Reservation', backref='user', lazy='dynamic', cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def is_admin(self):
        return self.role == 'admin'

    def __repr__(self):
        return f'<User {self.username}>'



class Store(db.Model):
    __tablename__ = 'stores'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    slug = db.Column(db.String(120), unique=True, nullable=False, index=True)
    description = db.Column(db.Text)
    cuisine = db.Column(db.String(60), default='Campus favourites')
    image_url = db.Column(db.String(255))
    pickup_counter = db.Column(db.String(60), default='Counter 1')
    average_prep_minutes = db.Column(db.Integer, default=10)
    is_open = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    meals = db.relationship('Meal', back_populates='store', lazy='select')
    orders = db.relationship('CampusOrder', back_populates='store', lazy='dynamic')

    def __repr__(self):
        return f'<Store {self.name}>'


class Meal(db.Model):
    __tablename__ = 'meals'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    price = db.Column(db.Float, nullable=False)
    category = db.Column(db.String(50), nullable=False)  # breakfast, lunch, dinner, snack
    stock = db.Column(db.Integer, default=0)
    image_url = db.Column(db.String(255))
    store_id = db.Column(db.Integer, db.ForeignKey('stores.id'), nullable=True, index=True)
    is_available = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    reservations = db.relationship('Reservation', backref='meal', lazy='dynamic')
    predictions = db.relationship('Prediction', backref='meal', lazy='dynamic')
    store = db.relationship('Store', back_populates='meals')

    def update_stock(self, quantity):
        self.stock += quantity
        if self.stock <= 0:
            self.stock = 0
            self.is_available = False
        else:
            self.is_available = True
        db.session.commit()

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'price': self.price,
            'category': self.category,
            'stock': self.stock,
            'is_available': self.is_available,
            'image_url': self.image_url or '/static/images/default-meal.jpg',
            'store_id': self.store_id
        }

    def __repr__(self):
        return f'<Meal {self.name}>'


class Reservation(db.Model):
    __tablename__ = 'reservations'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    meal_id = db.Column(db.Integer, db.ForeignKey('meals.id'), nullable=False, index=True)
    pickup_time = db.Column(db.DateTime, nullable=False, index=True)
    status = db.Column(db.String(20), default='pending')  # pending, confirmed, completed, cancelled
    token = db.Column(db.String(10), unique=True, nullable=False)
    quantity = db.Column(db.Integer, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def generate_token(self):
        self.token = secrets.token_hex(4).upper()

    def cancel(self):
        if self.status == 'pending':
            self.status = 'cancelled'
            # Return stock
            meal = Meal.query.get(self.meal_id)
            if meal:
                meal.update_stock(self.quantity)
            db.session.commit()
            return True
        return False

    def complete(self):
        self.status = 'completed'
        db.session.commit()

    def to_dict(self):
        return {
            'id': self.id,
            'meal_name': self.meal.name,
            'pickup_time': self.pickup_time.strftime('%Y-%m-%d %H:%M'),
            'status': self.status,
            'token': self.token,
            'quantity': self.quantity
        }

    def __repr__(self):
        return f'<Reservation {self.token}>'


class Prediction(db.Model):
    __tablename__ = 'predictions'

    id = db.Column(db.Integer, primary_key=True)
    meal_id = db.Column(db.Integer, db.ForeignKey('meals.id'), nullable=False)
    date = db.Column(db.Date, nullable=False, index=True)
    time_slot = db.Column(db.String(20), nullable=False)  # breakfast, lunch, dinner
    predicted_demand = db.Column(db.Integer, nullable=False)
    actual_demand = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<Prediction Meal:{self.meal_id} Date:{self.date}>'


class RushHour(db.Model):
    __tablename__ = 'rush_hours'

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    hour = db.Column(db.Integer, nullable=False)  # 0-23
    traffic_count = db.Column(db.Integer, default=0)
    rush_level = db.Column(db.String(20))  # low, medium, high
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f'<RushHour {self.date} {self.hour}:00>'


class CampusOrder(db.Model):
    """Multi-item order for the CampusBite marketplace checkout."""
    __tablename__ = 'campus_orders'

    id = db.Column(db.Integer, primary_key=True)
    order_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    pickup_token = db.Column(db.String(12), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    store_id = db.Column(db.Integer, db.ForeignKey('stores.id'), nullable=False, index=True)
    status = db.Column(db.String(24), nullable=False, default='pending_payment', index=True)
    payment_status = db.Column(db.String(24), nullable=False, default='pending', index=True)
    payment_method = db.Column(db.String(30), default='razorpay')
    payment_provider_order_id = db.Column(db.String(100), unique=True, nullable=True)
    payment_id = db.Column(db.String(100), unique=True, nullable=True)
    payment_signature = db.Column(db.String(255), nullable=True)
    subtotal = db.Column(db.Integer, nullable=False)  # INR paise, avoids floating point money math
    total = db.Column(db.Integer, nullable=False)     # INR paise
    pickup_time = db.Column(db.DateTime, nullable=False, index=True)
    estimated_ready_at = db.Column(db.DateTime, nullable=False)
    paid_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    user = db.relationship('User', backref=db.backref('campus_orders', lazy='dynamic'))
    store = db.relationship('Store', back_populates='orders')
    items = db.relationship('CampusOrderItem', back_populates='order', cascade='all, delete-orphan', lazy='joined')

    @property
    def total_rupees(self):
        return self.total / 100.0

    @property
    def subtotal_rupees(self):
        return self.subtotal / 100.0

    @property
    def eta_minutes(self):
        seconds = (self.estimated_ready_at - datetime.utcnow()).total_seconds()
        return max(0, int((seconds + 59) // 60))

    def __repr__(self):
        return f'<CampusOrder {self.order_code}>'


class CampusOrderItem(db.Model):
    __tablename__ = 'campus_order_items'

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('campus_orders.id'), nullable=False, index=True)
    meal_id = db.Column(db.Integer, db.ForeignKey('meals.id'), nullable=True)
    meal_name = db.Column(db.String(120), nullable=False)  # snapshot preserves past receipts
    unit_price = db.Column(db.Integer, nullable=False)  # INR paise
    quantity = db.Column(db.Integer, nullable=False)
    line_total = db.Column(db.Integer, nullable=False)  # INR paise

    order = db.relationship('CampusOrder', back_populates='items')
    meal = db.relationship('Meal')

    @property
    def unit_price_rupees(self):
        return self.unit_price / 100.0

    @property
    def line_total_rupees(self):
        return self.line_total / 100.0
