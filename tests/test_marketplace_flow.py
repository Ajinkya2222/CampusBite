"""Integration smoke tests for the local CampusBite order flow.

Run from the project root with: python -m pytest -q tests/test_marketplace_flow.py
The test module points the app at a temporary SQLite database before importing it.
"""
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

_TEST_DB = Path(tempfile.gettempdir()) / f"campusbite-pytest-{os.getpid()}.db"
os.environ["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{_TEST_DB.as_posix()}"
os.environ["CAMPUSBITE_DEMO_PAYMENTS"] = "true"
# Keep local .env settings and payment secrets from changing the test path.
os.environ["PYTHON_DOTENV_DISABLED"] = "true"
os.environ.pop("RAZORPAY_KEY_ID", None)
os.environ.pop("RAZORPAY_KEY_SECRET", None)

import pytest
from app import app, db
from models import User, Store, Meal, CampusOrder


@pytest.fixture()
def client_and_data():
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with app.app_context():
        db.drop_all()
        db.create_all()
        student = User(username="demouser", email="demo@example.test", role="student", institution_id="23MIS0167")
        student.set_password("password123")
        admin = User(username="admin", email="admin@example.test", role="admin")
        admin.set_password("admin123")
        store_a = Store(name="Wok & Roll Test", slug="wok-test", description="Test stall", cuisine="Asian", pickup_counter="Counter A", average_prep_minutes=8, is_open=True)
        store_b = Store(name="Brew Test", slug="brew-test", description="Test café", cuisine="Drinks", pickup_counter="Counter B", average_prep_minutes=5, is_open=True)
        db.session.add_all([student, admin, store_a, store_b])
        db.session.flush()
        meal_a = Meal(name="Test Noodles", description="A test meal", price=99.00, category="lunch", stock=10, store_id=store_a.id, is_available=True)
        meal_b = Meal(name="Test Latte", description="A test drink", price=55.00, category="beverage", stock=10, store_id=store_b.id, is_available=True)
        db.session.add_all([meal_a, meal_b])
        db.session.commit()
        payload = {"meal_a": meal_a.id, "meal_b": meal_b.id, "student_id": student.id, "store_a": store_a.id}
    student_client = app.test_client()
    response = student_client.post("/login", data={"username": "demouser", "password": "password123"})
    assert response.status_code == 302
    yield student_client, payload
    with app.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
    try:
        _TEST_DB.unlink(missing_ok=True)
    except OSError:
        pass


def test_store_pages_are_available_to_logged_in_users(client_and_data):
    client, _ = client_and_data
    assert client.get("/stores").status_code == 200
    assert client.get("/stores/wok-test").status_code == 200


def test_cross_store_cart_is_blocked(client_and_data):
    client, data = client_and_data
    client.post("/cart/add", data={"meal_id": data["meal_a"], "quantity": "1"})
    response = client.post("/cart/add", data={"meal_id": data["meal_b"], "quantity": "1"})
    assert response.status_code == 302
    cart = client.get("/cart")
    assert b"Test Noodles" in cart.data
    assert b"Test Latte" not in cart.data


def test_demo_checkout_confirmation_stock_and_admin_queue(client_and_data):
    client, data = client_and_data
    client.post("/cart/add", data={"meal_id": data["meal_a"], "quantity": "2"})
    pickup_time = (datetime.now() + timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M")
    checkout_response = client.post("/checkout", data={"pickup_time": pickup_time})
    assert checkout_response.status_code == 302
    payment_url = checkout_response.headers["Location"]
    assert payment_url.startswith("/payment/")
    order_code = payment_url.rsplit("/", 1)[-1]
    payment_page = client.get(payment_url)
    assert b"Local demo payment" in payment_page.data

    paid_response = client.post(f"/payment/demo/{order_code}")
    assert paid_response.status_code == 302
    confirmation = client.get(paid_response.headers["Location"])
    assert confirmation.status_code == 200
    assert order_code.encode() in confirmation.data
    assert b"YOUR PICKUP TOKEN" in confirmation.data
    assert b"etaCountdown" in confirmation.data

    with app.app_context():
        order = CampusOrder.query.filter_by(order_code=order_code).first()
        assert order is not None and order.payment_status == "paid"
        assert order.status == "confirmed"
        assert order.total == 19800
        from models import Meal
        assert db.session.get(Meal, data["meal_a"]).stock == 8

    admin_client = app.test_client()
    admin_client.post("/login", data={"username": "admin", "password": "admin123"})
    response = admin_client.post(f"/admin/orders/{order_code}/status", data={"status": "preparing"})
    assert response.status_code == 302
    status = client.get(f"/api/orders/{order_code}/status")
    assert status.status_code == 200
    assert status.get_json()["status"] == "preparing"
