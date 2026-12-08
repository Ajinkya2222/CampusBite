from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from dotenv import load_dotenv
load_dotenv()

from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import os
import re
import secrets
from sqlalchemy import inspect, text

from config import Config
from models import db, User, Meal, Reservation, Prediction, RushHour, Store, CampusOrder, CampusOrderItem
from ml_model import predictor

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(Config)

# Initialize extensions
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Create database tables
with app.app_context():
    db.create_all()
    # Lightweight SQLite-compatible migration for existing local demo databases.
    user_columns = {column['name'] for column in inspect(db.engine).get_columns('users')}
    if 'institution_id' not in user_columns:
        with db.engine.begin() as connection:
            connection.execute(text('ALTER TABLE users ADD COLUMN institution_id VARCHAR(40)'))
    # Additive migration for existing v2 SQLite databases.
    meal_columns = {column['name'] for column in inspect(db.engine).get_columns('meals')}
    if 'store_id' not in meal_columns:
        with db.engine.begin() as connection:
            connection.execute(text('ALTER TABLE meals ADD COLUMN store_id INTEGER REFERENCES stores(id)'))
    with db.engine.begin() as connection:
        connection.execute(text('CREATE UNIQUE INDEX IF NOT EXISTS ix_users_institution_id ON users (institution_id)'))
        connection.execute(text('CREATE INDEX IF NOT EXISTS ix_meals_store_id ON meals (store_id)'))

    # Create default admin if not exists
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(
            username='admin',
            email='admin@canteen.com',
            role='admin',
            department='Administration'
        )
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()
        print("✓ Default admin created (username: admin, password: admin123)")

    # Keep default store records present on both new and existing local databases.
    DEFAULT_STORES = [
        {'name': 'Wok & Roll Canteen', 'slug': 'wok-and-roll', 'description': 'Comfort bowls, noodles and campus favourites.', 'cuisine': 'Asian · Meals', 'pickup_counter': 'Counter #1', 'average_prep_minutes': 12, 'image_url': 'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?auto=format&fit=crop&w=1000&q=85'},
        {'name': 'The Tiffin Table', 'slug': 'the-tiffin-table', 'description': 'South Indian breakfasts and everyday thalis.', 'cuisine': 'South Indian', 'pickup_counter': 'Counter #2', 'average_prep_minutes': 8, 'image_url': 'https://images.unsplash.com/photo-1589301760014-d929f3979dbc?auto=format&fit=crop&w=1000&q=85'},
        {'name': 'Campus Brew Lab', 'slug': 'campus-brew-lab', 'description': 'Coffee, coolers and a little something sweet.', 'cuisine': 'Café · Drinks', 'pickup_counter': 'Counter #3', 'average_prep_minutes': 5, 'image_url': 'https://images.unsplash.com/photo-1461023058943-07fcbe16d735?auto=format&fit=crop&w=1000&q=85'},
        {'name': 'Green Fork Kitchen', 'slug': 'green-fork-kitchen', 'description': 'Fresh, lighter bites and vegetarian plates.', 'cuisine': 'Fresh · Vegetarian', 'pickup_counter': 'Counter #4', 'average_prep_minutes': 9, 'image_url': 'https://images.unsplash.com/photo-1512621776951-a57141f2eefd?auto=format&fit=crop&w=1000&q=85'},
    ]
    for data in DEFAULT_STORES:
        if not Store.query.filter_by(slug=data['slug']).first():
            db.session.add(Store(**data))
    db.session.commit()

    # Assign legacy meals to a sensible default store without touching their price/stock.
    default_stores = {store.slug: store for store in Store.query.all()}
    for meal in Meal.query.filter_by(store_id=None).all():
        value = f"{meal.name} {meal.category}".lower()
        if any(word in value for word in ('coffee', 'latte', 'lassi', 'juice', 'drink', 'beverage', 'brownie', 'cake')):
            target = default_stores.get('campus-brew-lab')
        elif any(word in value for word in ('salad', 'avocado', 'vegetable', 'veg', 'aloo gobi', 'corn cheese')):
            target = default_stores.get('green-fork-kitchen')
        elif any(word in value for word in ('dosa', 'idli', 'breakfast', 'tiffin', 'roti', 'paneer', 'biryani', 'curry', 'rice')):
            target = default_stores.get('the-tiffin-table') if any(word in value for word in ('dosa', 'idli', 'breakfast')) else default_stores.get('wok-and-roll')
        else:
            target = default_stores.get('wok-and-roll')
        if target:
            meal.store_id = target.id
    db.session.commit()

# ==================== MARKETPLACE HELPERS ====================
def cart_state():
    """Session cart is constrained to one store per checkout, like a canteen aggregator."""
    data = session.get('campusbite_cart') or {'store_id': None, 'items': {}}
    return data


def cart_summary():
    data = cart_state()
    store = db.session.get(Store, data.get('store_id')) if data.get('store_id') else None
    rows, subtotal = [], 0
    cleaned = {}
    for raw_id, raw_qty in (data.get('items') or {}).items():
        try:
            meal_id, qty = int(raw_id), int(raw_qty)
        except (TypeError, ValueError):
            continue
        meal = db.session.get(Meal, meal_id)
        if not meal or meal.store_id != (store.id if store else None) or not meal.is_available or meal.stock < 1 or qty < 1:
            continue
        qty = min(qty, meal.stock, 20)
        line_total = int(round(meal.price * 100)) * qty
        cleaned[str(meal.id)] = qty
        rows.append({'meal': meal, 'quantity': qty, 'line_total': line_total})
        subtotal += line_total
    if len(cleaned) != len(data.get('items') or {}):
        data['items'] = cleaned
        session['campusbite_cart'] = data
    if not rows:
        store = None
    return store, rows, subtotal


def get_recommendations(store_id=None, exclude_ids=None, limit=4, user_id=None):
    """Rank available meals using campus popularity plus the user's own history.

    This intentionally remains an explainable, data-light baseline; it is not
    marketed as a trained recommender model. It works immediately with sample data
    and becomes more useful as orders accumulate.
    """
    exclude_ids = set(exclude_ids or [])
    meals_query = Meal.query.filter_by(is_available=True).filter(Meal.stock > 0)
    if store_id:
        meals_query = meals_query.filter(Meal.store_id == store_id)
    candidates = [meal for meal in meals_query.all() if meal.id not in exclude_ids]
    if not candidates:
        return []

    global_order_counts = {}
    global_reservation_counts = {}
    user_order_counts = {}
    user_reservation_counts = {}
    user_category_counts = {}
    try:
        rows = db.session.query(
            CampusOrderItem.meal_id, db.func.sum(CampusOrderItem.quantity)
        ).join(CampusOrder).filter(
            CampusOrder.payment_status == 'paid'
        ).group_by(CampusOrderItem.meal_id).all()
        global_order_counts = {meal_id: int(count or 0) for meal_id, count in rows}

        rows = db.session.query(
            Reservation.meal_id, db.func.count(Reservation.id)
        ).filter(Reservation.status.in_(['confirmed', 'completed'])).group_by(Reservation.meal_id).all()
        global_reservation_counts = {meal_id: int(count or 0) for meal_id, count in rows}

        if user_id:
            rows = db.session.query(
                CampusOrderItem.meal_id, db.func.sum(CampusOrderItem.quantity)
            ).join(CampusOrder).filter(
                CampusOrder.user_id == user_id, CampusOrder.payment_status == 'paid'
            ).group_by(CampusOrderItem.meal_id).all()
            user_order_counts = {meal_id: int(count or 0) for meal_id, count in rows}

            rows = db.session.query(
                Reservation.meal_id, db.func.count(Reservation.id)
            ).filter(
                Reservation.user_id == user_id,
                Reservation.status.in_(['confirmed', 'completed'])
            ).group_by(Reservation.meal_id).all()
            user_reservation_counts = {meal_id: int(count or 0) for meal_id, count in rows}

            liked_ids = set(user_order_counts) | set(user_reservation_counts)
            if liked_ids:
                for past_meal in Meal.query.filter(Meal.id.in_(liked_ids)).all():
                    count = user_order_counts.get(past_meal.id, 0) + user_reservation_counts.get(past_meal.id, 0)
                    user_category_counts[past_meal.category] = user_category_counts.get(past_meal.category, 0) + count
    except Exception:
        # Recommendation failure should never prevent browsing or checkout.
        db.session.rollback()

    def score(meal):
        campus_popularity = global_order_counts.get(meal.id, 0) + global_reservation_counts.get(meal.id, 0)
        personal_interest = user_order_counts.get(meal.id, 0) * 3 + user_reservation_counts.get(meal.id, 0) * 2
        category_affinity = user_category_counts.get(meal.category, 0) * 0.35
        return (personal_interest + category_affinity + campus_popularity, meal.stock)

    candidates.sort(key=score, reverse=True)
    return candidates[:limit]


@app.context_processor
def inject_cart_count():
    cart = session.get('campusbite_cart') or {}
    count = sum(int(qty) for qty in (cart.get('items') or {}).values() if str(qty).isdigit())
    return {'campusbite_cart_count': count}


def payment_credentials_present():
    return bool(os.environ.get('RAZORPAY_KEY_ID') or os.environ.get('RAZORPAY_KEY_SECRET'))


def payment_gateway_configured():
    key_id = os.environ.get('RAZORPAY_KEY_ID', '')
    secret = os.environ.get('RAZORPAY_KEY_SECRET', '')
    # This local demo intentionally blocks live keys to avoid accidental charges.
    return bool(key_id.startswith('rzp_test_') and secret)


def get_razorpay_client():
    import razorpay
    return razorpay.Client(auth=(os.environ['RAZORPAY_KEY_ID'], os.environ['RAZORPAY_KEY_SECRET']))


def complete_order_payment(order, payment_id=None, signature=None):
    """Idempotently confirms a payment and atomically consumes stock."""
    if order.payment_status == 'paid':
        return True, 'This order is already paid.'
    # Refresh stock immediately before committing so stale carts cannot oversell demo stock.
    for item in order.items:
        meal = db.session.get(Meal, item.meal_id) if item.meal_id else None
        if not meal or not meal.is_available or meal.stock < item.quantity:
            order.payment_status = 'failed'
            order.status = 'payment_failed'
            db.session.commit()
            return False, f'{item.meal_name} no longer has enough stock. Please contact the canteen if your gateway shows a charge.'
    now = datetime.utcnow()
    active_count = CampusOrder.query.filter_by(store_id=order.store_id, payment_status='paid').filter(
        CampusOrder.status.in_(['confirmed', 'preparing', 'ready'])
    ).count()
    eta_minutes = max(5, int(order.store.average_prep_minutes or 10) + active_count * 3)
    local_offset = datetime.now().astimezone().utcoffset() or timedelta(0)
    pickup_time_utc = order.pickup_time - local_offset
    order.estimated_ready_at = max(now + timedelta(minutes=eta_minutes), pickup_time_utc)
    for item in order.items:
        meal = db.session.get(Meal, item.meal_id)
        meal.stock -= item.quantity
        meal.is_available = meal.stock > 0
    order.payment_status = 'paid'
    order.status = 'confirmed'
    order.payment_method = 'razorpay' if payment_id else 'demo'
    order.payment_id = payment_id or f'DEMO-{secrets.token_hex(6).upper()}'
    order.payment_signature = signature
    order.paid_at = now
    db.session.commit()
    return True, 'Payment confirmed.'

# ==================== ROUTES ====================

@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.is_admin():
            return redirect(url_for('admin_dashboard'))
        else:
            return redirect(url_for('student_dashboard'))
    return render_template('index.html')

# ==================== AUTHENTICATION ====================

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = (request.form.get('username') or '').strip()
        email = (request.form.get('email') or '').strip().lower()
        password = request.form.get('password') or ''
        department = (request.form.get('department') or '').strip()
        account_type = request.form.get('account_type', 'student')
        institution_id = (request.form.get('institution_id') or '').strip().upper()

        if account_type not in ('student', 'employee'):
            flash('Choose a valid account type.', 'danger')
            return redirect(url_for('register'))
        if len(username) < 3:
            flash('Username must contain at least 3 characters.', 'danger')
            return redirect(url_for('register'))
        if len(password) < 8:
            flash('Password must contain at least 8 characters.', 'danger')
            return redirect(url_for('register'))
        if not institution_id or not re.fullmatch(r'[A-Z0-9-]{4,40}', institution_id):
            flash('Enter a valid demo student registration number or employee number.', 'danger')
            return redirect(url_for('register'))
        if account_type == 'student' and not re.fullmatch(r'\d{2}[A-Z]{3}\d{4}', institution_id):
            flash('For demo students, use the format 23MIS0167 (2 digits, 3 letters, 4 digits).', 'danger')
            return redirect(url_for('register'))
        if User.query.filter_by(username=username).first():
            flash('That username is already taken. Choose another.', 'danger')
            return redirect(url_for('register'))
        if User.query.filter_by(email=email).first():
            flash('That email is already registered.', 'danger')
            return redirect(url_for('register'))
        if User.query.filter_by(institution_id=institution_id).first():
            flash('That institutional ID is already linked to an account.', 'danger')
            return redirect(url_for('register'))

        user = User(username=username, email=email, role=account_type,
                    department=department, institution_id=institution_id)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('Demo account created. You can now log in with your username and password.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            login_user(user)
            flash(f'Welcome back, {user.username}!', 'success')

            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)

            if user.is_admin():
                return redirect(url_for('admin_dashboard'))
            else:
                return redirect(url_for('student_dashboard'))
        else:
            flash('Invalid username or password', 'danger')

    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out', 'info')
    return redirect(url_for('index'))

# ==================== CAMPUS MARKETPLACE / CART / CHECKOUT ====================
@app.route('/stores')
@login_required
def browse_stores():
    if current_user.is_admin():
        return redirect(url_for('admin_dashboard'))
    stores = Store.query.order_by(Store.name).all()
    store_cards = []
    for store in stores:
        available_meals = Meal.query.filter_by(store_id=store.id, is_available=True).filter(Meal.stock > 0).all()
        store_cards.append({'store': store, 'meal_count': len(available_meals), 'sample_meals': available_meals[:3]})
    return render_template('stores.html', store_cards=store_cards)


@app.route('/stores/<slug>')
@login_required
def browse_store(slug):
    if current_user.is_admin():
        return redirect(url_for('admin_dashboard'))
    store = Store.query.filter_by(slug=slug).first_or_404()
    category = request.args.get('category', 'all')
    query = Meal.query.filter_by(store_id=store.id, is_available=True).filter(Meal.stock > 0)
    if category != 'all':
        query = query.filter_by(category=category)
    meals = query.order_by(Meal.name).all()
    suggestions = get_recommendations(exclude_ids=[m.id for m in meals], limit=3, user_id=current_user.id)
    return render_template('store_menu.html', store=store, meals=meals, category=category, suggestions=suggestions)


@app.route('/cart')
@login_required
def view_cart():
    if current_user.is_admin():
        return redirect(url_for('admin_dashboard'))
    store, rows, subtotal = cart_summary()
    return render_template('cart.html', store=store, rows=rows, subtotal=subtotal)


@app.route('/cart/add', methods=['POST'])
@login_required
def cart_add():
    if current_user.is_admin():
        flash('Admin accounts cannot place customer orders.', 'warning')
        return redirect(url_for('admin_dashboard'))
    meal_id = request.form.get('meal_id', type=int)
    quantity = request.form.get('quantity', default=1, type=int)
    meal = db.session.get(Meal, meal_id) if meal_id else None
    if not meal or not meal.is_available or meal.stock < 1 or not meal.store_id:
        flash('This item is currently unavailable.', 'danger')
        return redirect(request.referrer or url_for('browse_stores'))
    if quantity is None or quantity < 1 or quantity > 20 or quantity > meal.stock:
        flash('Please choose a valid quantity within available stock.', 'danger')
        return redirect(request.referrer or url_for('browse_store', slug=meal.store.slug))
    data = cart_state()
    if data.get('store_id') and int(data['store_id']) != meal.store_id and data.get('items'):
        current_store = db.session.get(Store, int(data['store_id']))
        flash(f'Your cart contains items from {current_store.name if current_store else "another store"}. Check out or clear your cart before ordering from a different store.', 'warning')
        return redirect(url_for('view_cart'))
    data.setdefault('items', {})
    new_quantity = int(data['items'].get(str(meal.id), 0)) + quantity
    if new_quantity > meal.stock:
        flash(f'Only {meal.stock} portions of {meal.name} are available.', 'warning')
        return redirect(request.referrer or url_for('browse_store', slug=meal.store.slug))
    data['store_id'] = meal.store_id
    data['items'][str(meal.id)] = new_quantity
    session['campusbite_cart'] = data
    session.modified = True
    flash(f'{meal.name} added to your cart.', 'success')
    return redirect(request.referrer or url_for('view_cart'))


@app.route('/cart/update', methods=['POST'])
@login_required
def cart_update():
    meal_id = request.form.get('meal_id', type=int)
    quantity = request.form.get('quantity', type=int)
    data = cart_state()
    meal = db.session.get(Meal, meal_id) if meal_id else None
    if not meal or str(meal_id) not in (data.get('items') or {}):
        flash('Cart item not found.', 'danger')
    elif quantity is None or quantity < 1:
        data['items'].pop(str(meal_id), None)
        flash('Item removed from your cart.', 'info')
    elif quantity > meal.stock or quantity > 20:
        flash(f'Only {meal.stock} portions are available.', 'warning')
    else:
        data['items'][str(meal_id)] = quantity
        flash('Cart updated.', 'success')
    if not data.get('items'):
        data = {'store_id': None, 'items': {}}
    session['campusbite_cart'] = data
    session.modified = True
    return redirect(url_for('view_cart'))


@app.route('/cart/remove/<int:meal_id>', methods=['POST'])
@login_required
def cart_remove(meal_id):
    data = cart_state()
    (data.get('items') or {}).pop(str(meal_id), None)
    if not data.get('items'):
        data = {'store_id': None, 'items': {}}
    session['campusbite_cart'] = data
    session.modified = True
    flash('Item removed from cart.', 'info')
    return redirect(url_for('view_cart'))


@app.route('/cart/clear', methods=['POST'])
@login_required
def cart_clear():
    session['campusbite_cart'] = {'store_id': None, 'items': {}}
    flash('Cart cleared.', 'info')
    return redirect(url_for('view_cart'))


@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    if current_user.is_admin():
        return redirect(url_for('admin_dashboard'))
    store, rows, subtotal = cart_summary()
    if not rows or not store:
        flash('Add an item to your cart before checkout.', 'info')
        return redirect(url_for('browse_stores'))
    if request.method == 'POST':
        if not store.is_open:
            flash('This store is currently closed.', 'danger')
            return redirect(url_for('view_cart'))
        for row in rows:
            if row['quantity'] > row['meal'].stock or not row['meal'].is_available:
                flash(f'{row["meal"].name} is no longer available in that quantity. Please update your cart.', 'danger')
                return redirect(url_for('view_cart'))
        try:
            pickup_time = datetime.strptime(request.form.get('pickup_time', ''), '%Y-%m-%dT%H:%M')
        except (TypeError, ValueError):
            flash('Choose a valid pickup time.', 'danger')
            return redirect(url_for('checkout'))
        local_now = datetime.now()
        if pickup_time < local_now + timedelta(minutes=10) or pickup_time > local_now + timedelta(hours=24):
            flash('Choose a pickup slot at least 10 minutes from now and within the next 24 hours.', 'danger')
            return redirect(url_for('checkout'))
        now = datetime.utcnow()  # UTC clock is used for the ETA countdown timestamp.
        active_count = CampusOrder.query.filter_by(store_id=store.id, payment_status='paid').filter(
            CampusOrder.status.in_(['confirmed', 'preparing', 'ready'])
        ).count()
        eta_minutes = max(5, int(store.average_prep_minutes or 10) + active_count * 3)
        # Pickup form values are local wall time; convert to UTC for the countdown.
        local_offset = datetime.now().astimezone().utcoffset() or timedelta(0)
        pickup_time_utc = pickup_time - local_offset
        estimated_ready_at = max(now + timedelta(minutes=eta_minutes), pickup_time_utc)
        order = CampusOrder(
            order_code=f"CB-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}",
            pickup_token=secrets.token_hex(3).upper(), user_id=current_user.id, store_id=store.id,
            status='pending_payment', payment_status='pending', payment_method='razorpay',
            subtotal=subtotal, total=subtotal, pickup_time=pickup_time,
            estimated_ready_at=estimated_ready_at
        )
        db.session.add(order)
        db.session.flush()
        for row in rows:
            meal = row['meal']
            price_paise = int(round(meal.price * 100))
            db.session.add(CampusOrderItem(order_id=order.id, meal_id=meal.id, meal_name=meal.name,
                                           unit_price=price_paise, quantity=row['quantity'],
                                           line_total=price_paise * row['quantity']))
        db.session.commit()
        session['campusbite_cart'] = {'store_id': None, 'items': {}}
        return redirect(url_for('payment_page', order_code=order.order_code))
    min_pickup = (datetime.now() + timedelta(minutes=10)).strftime('%Y-%m-%dT%H:%M')
    default_pickup = min_pickup
    return render_template('checkout.html', store=store, rows=rows, subtotal=subtotal,
                           min_pickup=min_pickup, default_pickup=default_pickup)


@app.route('/payment/<order_code>')
@login_required
def payment_page(order_code):
    order = CampusOrder.query.filter_by(order_code=order_code, user_id=current_user.id).first_or_404()
    if order.payment_status == 'paid':
        return redirect(url_for('order_confirmation', order_code=order.order_code))
    if order.payment_status == 'failed' or order.status == 'payment_failed':
        flash('This order cannot be paid again because one or more items became unavailable. Please place a new order.', 'danger')
        return redirect(url_for('my_orders'))
    key_id = os.environ.get('RAZORPAY_KEY_ID', '')
    key_secret = os.environ.get('RAZORPAY_KEY_SECRET', '')
    gateway_error = None
    gateway_order_id = None
    credentials_partial = bool(key_id) != bool(key_secret)
    live_key_blocked = bool(key_id and key_secret and not key_id.startswith('rzp_test_'))
    gateway_enabled = bool(key_id and key_secret and not live_key_blocked)
    if credentials_partial:
        gateway_error = 'Razorpay configuration is incomplete. Set both RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET.'
        gateway_enabled = False
    elif live_key_blocked:
        gateway_error = 'This local CampusBite build accepts Razorpay Test Mode keys only (key ID starts with rzp_test_). Live keys are blocked to prevent accidental charges.'
        gateway_enabled = False
    elif gateway_enabled and not order.payment_provider_order_id:
        try:
            client = get_razorpay_client()
            gateway_order = client.order.create({'amount': order.total, 'currency': 'INR',
                                                  'receipt': order.order_code,
                                                  'notes': {'campusbite_order': order.order_code}})
            order.payment_provider_order_id = gateway_order['id']
            db.session.commit()
        except Exception as exc:
            app.logger.exception('Could not create Razorpay order')
            gateway_error = 'Could not connect to Razorpay. Check test-mode API keys and network connectivity, then refresh to retry.'
    gateway_order_id = order.payment_provider_order_id
    demo_enabled = app.config.get('DEMO_PAYMENTS_ENABLED', True) and not payment_credentials_present() and not credentials_partial
    return render_template('payment.html', order=order, key_id=key_id if gateway_enabled else '',
                           gateway_enabled=gateway_enabled and bool(gateway_order_id), gateway_order_id=gateway_order_id,
                           gateway_error=gateway_error, demo_enabled=demo_enabled)


@app.route('/payment/demo/<order_code>', methods=['POST'])
@login_required
def demo_payment(order_code):
    if not app.config.get('DEMO_PAYMENTS_ENABLED', True) or payment_credentials_present():
        flash('Simulated payments are disabled when Razorpay is configured. Use the payment gateway checkout.', 'danger')
        return redirect(url_for('payment_page', order_code=order_code))
    order = CampusOrder.query.filter_by(order_code=order_code, user_id=current_user.id).first_or_404()
    if order.payment_status == 'paid':
        return redirect(url_for('order_confirmation', order_code=order.order_code))
    if order.payment_status == 'failed':
        flash('This order cannot be paid again because stock is no longer available. Please place a new order.', 'danger')
        return redirect(url_for('my_orders'))
    success, message = complete_order_payment(order)
    if success:
        flash('Demo payment completed. No real money was charged.', 'success')
        return redirect(url_for('order_confirmation', order_code=order.order_code))
    flash(message, 'danger')
    return redirect(url_for('payment_page', order_code=order.order_code))


@app.route('/payment/verify/<order_code>', methods=['POST'])
@login_required
def verify_razorpay_payment(order_code):
    order = CampusOrder.query.filter_by(order_code=order_code, user_id=current_user.id).first_or_404()
    if not payment_gateway_configured():
        return jsonify({'success': False, 'message': 'Razorpay Test Mode is not configured.'}), 400
    payload = request.get_json(silent=True) or request.form
    razorpay_order_id = payload.get('razorpay_order_id', '')
    payment_id = payload.get('razorpay_payment_id', '')
    signature = payload.get('razorpay_signature', '')
    if not (razorpay_order_id and payment_id and signature) or razorpay_order_id != order.payment_provider_order_id:
        return jsonify({'success': False, 'message': 'Payment verification data is incomplete or does not match this order.'}), 400
    try:
        client = get_razorpay_client()
        client.utility.verify_payment_signature({'razorpay_order_id': razorpay_order_id,
                                                  'razorpay_payment_id': payment_id,
                                                  'razorpay_signature': signature})
    except Exception:
        app.logger.warning('Razorpay signature verification failed for order %s', order_code)
        return jsonify({'success': False, 'message': 'Payment signature could not be verified. Do not retry a charged payment; contact support.'}), 400
    success, message = complete_order_payment(order, payment_id=payment_id, signature=signature)
    if success:
        return jsonify({'success': True, 'redirect_url': url_for('order_confirmation', order_code=order.order_code)})
    return jsonify({'success': False, 'message': message}), 409


@app.route('/payment/failed/<order_code>', methods=['POST'])
@login_required
def payment_failed(order_code):
    order = CampusOrder.query.filter_by(order_code=order_code, user_id=current_user.id).first_or_404()
    flash('Payment did not complete. You can retry checkout from this page.', 'warning')
    return redirect(url_for('payment_page', order_code=order.order_code))


@app.route('/orders/<order_code>')
@login_required
def order_confirmation(order_code):
    order = CampusOrder.query.filter_by(order_code=order_code, user_id=current_user.id).first_or_404()
    if order.payment_status != 'paid':
        return redirect(url_for('payment_page', order_code=order.order_code))
    return render_template('order_confirmation.html', order=order)


@app.route('/api/orders/<order_code>/status')
@login_required
def api_order_status(order_code):
    order = CampusOrder.query.filter_by(order_code=order_code, user_id=current_user.id).first_or_404()
    return jsonify({
        'order_code': order.order_code,
        'status': order.status,
        'payment_status': order.payment_status,
        'estimated_ready_at': order.estimated_ready_at.isoformat() + 'Z',
        'updated_at': datetime.utcnow().isoformat() + 'Z'
    })


@app.route('/student/orders')
@login_required
def my_orders():
    if current_user.is_admin():
        return redirect(url_for('admin_dashboard'))
    orders = CampusOrder.query.filter_by(user_id=current_user.id).order_by(CampusOrder.created_at.desc()).all()
    return render_template('orders.html', orders=orders)


# ==================== STUDENT ROUTES ====================

@app.route('/student/dashboard')
@login_required
def student_dashboard():
    min_booking_time = (datetime.now() + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")
    if current_user.is_admin():
        return redirect(url_for('admin_dashboard'))

    # Get available meals
    meals = Meal.query.filter_by(is_available=True).all()

    # Get user's active reservations
    reservations = Reservation.query.filter_by(
        user_id=current_user.id
    ).filter(
        Reservation.status.in_(['pending', 'confirmed'])
    ).order_by(Reservation.pickup_time).all()

    # Get rush hour predictions for today
    rush_hours = predictor.predict_rush_hours()
    quiet_times = predictor.get_quiet_time_suggestions()

    stores = Store.query.filter_by(is_open=True).all()
    orders = CampusOrder.query.filter_by(user_id=current_user.id).order_by(CampusOrder.created_at.desc()).limit(4).all()
    suggestions = get_recommendations(limit=4, user_id=current_user.id)
    return render_template(
        'student_dashboard.html', meals=meals, reservations=reservations,
        rush_hours=rush_hours, quiet_times=quiet_times, min_booking_time=min_booking_time,
        stores=stores, suggestions=suggestions, orders=orders
    )

@app.route('/student/menu')
@login_required
def view_menu():
    category = request.args.get('category', 'all')

    if category == 'all':
        meals = Meal.query.filter_by(is_available=True).all()
    else:
        meals = Meal.query.filter_by(category=category, is_available=True).all()

    min_booking_time = (datetime.now() + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M")
    return render_template('menu.html', meals=meals, category=category, min_booking_time=min_booking_time)

@app.route('/student/reserve', methods=['POST'])
@login_required
def reserve_meal():
    meal_id = request.form.get('meal_id', type=int)
    pickup_time_str = request.form.get('pickup_time')
    quantity = request.form.get('quantity', 1, type=int)

    meal = Meal.query.get(meal_id)
    if not meal:
        flash('Meal not found', 'danger')
        return redirect(url_for('student_dashboard'))

    # Validate quantity and pickup time before touching inventory.
    if quantity is None or quantity < 1:
        flash('Choose a quantity of at least one.', 'danger')
        return redirect(url_for('view_menu'))

    # Check stock
    if meal.stock < quantity:
        flash('Insufficient stock available', 'danger')
        return redirect(url_for('student_dashboard'))

    # Parse pickup time
    try:
        pickup_time = datetime.strptime(pickup_time_str, '%Y-%m-%dT%H:%M')
    except (TypeError, ValueError):
        flash('Invalid pickup time', 'danger')
        return redirect(url_for('view_menu'))

    if pickup_time < datetime.now() + timedelta(minutes=10):
        flash('Choose a pickup time at least 10 minutes from now.', 'danger')
        return redirect(url_for('view_menu'))

    # Create reservation
    reservation = Reservation(
        user_id=current_user.id,
        meal_id=meal_id,
        pickup_time=pickup_time,
        quantity=quantity,
        status='confirmed'
    )
    reservation.generate_token()

    # Update stock
    meal.update_stock(-quantity)

    db.session.add(reservation)
    db.session.commit()

    flash(f'Reservation confirmed! Your pickup token is: {reservation.token}', 'success')
    return redirect(url_for('student_dashboard'))

@app.route('/student/reservations')
@login_required
def my_reservations():
    reservations = Reservation.query.filter_by(
        user_id=current_user.id
    ).order_by(Reservation.created_at.desc()).all()

    return render_template('reservations.html', reservations=reservations)

@app.route('/student/cancel/<int:reservation_id>', methods=['POST'])
@login_required
def cancel_reservation(reservation_id):
    reservation = Reservation.query.get(reservation_id)

    if not reservation or reservation.user_id != current_user.id:
        flash('Reservation not found', 'danger')
        return redirect(url_for('my_reservations'))

    if reservation.cancel():
        flash('Reservation cancelled successfully', 'success')
    else:
        flash('Cannot cancel this reservation', 'danger')

    return redirect(url_for('my_reservations'))

@app.route('/student/rush-prediction')
@login_required
def rush_prediction():
    rush_hours = predictor.predict_rush_hours()
    quiet_times = predictor.get_quiet_time_suggestions()

    return render_template('rush_prediction.html', rush_hours=rush_hours, quiet_times=quiet_times)

# ==================== ADMIN ROUTES ====================

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if not current_user.is_admin():
        flash('Access denied', 'danger')
        return redirect(url_for('student_dashboard'))

    # Statistics
    total_meals = Meal.query.count()
    total_users = User.query.filter(User.role.in_(['student', 'employee'])).count()
    today_reservations = Reservation.query.filter(
        db.func.date(Reservation.created_at) == datetime.utcnow().date()
    ).count() + CampusOrder.query.filter(db.func.date(CampusOrder.created_at) == datetime.utcnow().date()).count()
    pending_reservations = Reservation.query.filter_by(status='pending').count()
    recent_campus_orders = CampusOrder.query.order_by(CampusOrder.created_at.desc()).limit(12).all()

    # Recent reservations
    recent_reservations = Reservation.query.order_by(
        Reservation.created_at.desc()
    ).limit(10).all()

    # Popular meals
    popular_meals = db.session.query(
        Meal.name,
        db.func.count(Reservation.id).label('count')
    ).join(Reservation).group_by(Meal.id).order_by(db.desc('count')).limit(5).all()

    stats = {
        'total_meals': total_meals,
        'total_users': total_users,
        'today_reservations': today_reservations,
        'pending_reservations': pending_reservations
    }

    return render_template(
        'admin_dashboard.html',
        stats=stats,
        recent_reservations=recent_reservations,
        popular_meals=popular_meals,
        recent_campus_orders=recent_campus_orders
    )

@app.route('/admin/orders/<order_code>/status', methods=['POST'])
@login_required
def update_campus_order_status(order_code):
    if not current_user.is_admin():
        flash('Access denied.', 'danger')
        return redirect(url_for('student_dashboard'))
    order = CampusOrder.query.filter_by(order_code=order_code).first_or_404()
    new_status = (request.form.get('status') or '').strip().lower()
    allowed = {
        'confirmed': {'preparing'},
        'preparing': {'ready'},
        'ready': {'completed'},
    }
    if order.payment_status != 'paid' or new_status not in allowed.get(order.status, set()):
        flash('That order status transition is not allowed.', 'danger')
        return redirect(url_for('admin_dashboard'))
    order.status = new_status
    if new_status == 'preparing':
        order.estimated_ready_at = datetime.utcnow() + timedelta(minutes=max(3, int((order.store.average_prep_minutes or 10) / 2)))
    elif new_status == 'ready':
        order.estimated_ready_at = datetime.utcnow()
    db.session.commit()
    flash(f'{order.order_code} updated to {new_status.replace("_", " ")}.', 'success')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/meals')
@login_required
def manage_meals():
    if not current_user.is_admin():
        flash('Access denied', 'danger')
        return redirect(url_for('student_dashboard'))

    meals = Meal.query.all()
    return render_template('admin_meals.html', meals=meals)

@app.route('/admin/meals/add', methods=['GET', 'POST'])
@login_required
def add_meal():
    if not current_user.is_admin():
        flash('Access denied', 'danger')
        return redirect(url_for('student_dashboard'))

    stores = Store.query.order_by(Store.name).all()
    if request.method == 'POST':
        name = (request.form.get('name') or '').strip()
        description = (request.form.get('description') or '').strip()
        try:
            price = float(request.form.get('price', ''))
            stock = int(request.form.get('stock', ''))
            store_id = int(request.form.get('store_id', ''))
        except (TypeError, ValueError):
            flash('Enter a valid price, stock amount and store.', 'danger')
            return render_template('add_meal.html', stores=stores), 400
        category = request.form.get('category')
        if not name or price < 0 or stock < 0 or category not in ('breakfast', 'lunch', 'dinner', 'snack', 'beverage'):
            flash('Complete all required meal fields with valid values.', 'danger')
            return render_template('add_meal.html', stores=stores), 400
        store = db.session.get(Store, store_id)
        if not store:
            flash('Choose a valid store.', 'danger')
            return render_template('add_meal.html', stores=stores), 400
        meal = Meal(
            name=name, description=description, price=price, category=category,
            stock=stock, store_id=store.id, is_available=stock > 0
        )

        db.session.add(meal)
        db.session.commit()

        flash('Meal added successfully', 'success')
        return redirect(url_for('manage_meals'))

    return render_template('add_meal.html', stores=stores)

@app.route('/admin/meals/edit/<int:meal_id>', methods=['GET', 'POST'])
@login_required
def edit_meal(meal_id):
    if not current_user.is_admin():
        flash('Access denied', 'danger')
        return redirect(url_for('student_dashboard'))

    meal = Meal.query.get_or_404(meal_id)
    stores = Store.query.order_by(Store.name).all()

    if request.method == 'POST':
        try:
            price = float(request.form.get('price', ''))
            stock = int(request.form.get('stock', ''))
            store_id = int(request.form.get('store_id', ''))
        except (TypeError, ValueError):
            flash('Enter a valid price, stock amount and store.', 'danger')
            return render_template('edit_meal.html', meal=meal, stores=stores), 400
        category = request.form.get('category')
        store = db.session.get(Store, store_id)
        name = (request.form.get('name') or '').strip()
        if not store or not name or price < 0 or stock < 0 or category not in ('breakfast', 'lunch', 'dinner', 'snack', 'beverage'):
            flash('Complete all required meal fields with valid values.', 'danger')
            return render_template('edit_meal.html', meal=meal, stores=stores), 400
        meal.name = name
        meal.description = (request.form.get('description') or '').strip()
        meal.price = price
        meal.category = category
        meal.stock = stock
        meal.store_id = store.id
        meal.is_available = ('is_available' in request.form) and stock > 0

        db.session.commit()
        flash('Meal updated successfully', 'success')
        return redirect(url_for('manage_meals'))

    return render_template('edit_meal.html', meal=meal, stores=stores)

@app.route('/admin/meals/delete/<int:meal_id>', methods=['POST'])
@login_required
def delete_meal(meal_id):
    if not current_user.is_admin():
        flash('Access denied', 'danger')
        return redirect(url_for('student_dashboard'))

    meal = Meal.query.get_or_404(meal_id)

    # Check if meal has active reservations
    active_reservations = Reservation.query.filter_by(
        meal_id=meal_id,
        status='pending'
    ).count()

    if active_reservations > 0:
        flash('Cannot delete meal with active reservations', 'danger')
        return redirect(url_for('manage_meals'))

    db.session.delete(meal)
    db.session.commit()

    flash('Meal deleted successfully', 'success')
    return redirect(url_for('manage_meals'))

@app.route('/admin/analytics')
@login_required
def analytics():
    if not current_user.is_admin():
        flash('Access denied', 'danger')
        return redirect(url_for('student_dashboard'))

    # Get predictions for popular meals
    meals = Meal.query.limit(10).all()
    predictions = []

    for meal in meals:
        pred = predictor.predict_demand(meal.id, datetime.now().weekday(), 12)
        predictions.append({
            'meal': meal.name,
            'predicted_demand': pred
        })

    rush_hours = predictor.predict_rush_hours()

    return render_template('analytics.html', predictions=predictions, rush_hours=rush_hours)

@app.route('/admin/train-model', methods=['POST'])
@login_required
def train_model():
    if not current_user.is_admin():
        return jsonify({'success': False, 'message': 'Access denied'}), 403

    success = predictor.train()

    if success:
        return jsonify({'success': True, 'message': 'Model trained successfully'})
    else:
        return jsonify({'success': False, 'message': 'Insufficient data to train model'})

# ==================== API ROUTES ====================

@app.route('/api/meals')
def api_meals():
    meals = Meal.query.filter_by(is_available=True).all()
    return jsonify([meal.to_dict() for meal in meals])

@app.route('/api/rush-hours')
def api_rush_hours():
    rush_hours = predictor.predict_rush_hours()
    return jsonify(rush_hours)

# ==================== ERROR HANDLERS ====================

@app.errorhandler(404)
def not_found(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('500.html'), 500

# ==================== RUN ====================

if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    app.run(debug=False, host='0.0.0.0', port=port)
