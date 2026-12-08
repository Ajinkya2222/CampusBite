import os
from datetime import timedelta

class Config:
    # Basic Flask config
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'campusbite-local-demo-change-before-deployment'
    # Demo checkout is enabled for local development only. Disable explicitly for deployment.
    DEMO_PAYMENTS_ENABLED = os.environ.get('CAMPUSBITE_DEMO_PAYMENTS', 'false' if os.environ.get('FLASK_ENV') == 'production' else 'true').lower() == 'true'

    # Database
    SQLALCHEMY_DATABASE_URI = os.environ.get('SQLALCHEMY_DATABASE_URI') or 'sqlite:///canteen.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Session configuration
    PERMANENT_SESSION_LIFETIME = timedelta(hours=24)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'

    # Upload folder
    UPLOAD_FOLDER = 'static/images'
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size

    # Canteen operating hours
    CANTEEN_OPEN_TIME = "08:00"
    CANTEEN_CLOSE_TIME = "20:00"

    # Reservation settings
    MAX_RESERVATIONS_PER_USER = 3
    RESERVATION_ADVANCE_HOURS = 24

    # ML Model settings
    MODEL_PATH = 'models/demand_prediction_model.pkl'
    TRAINING_DATA_PATH = 'data/historical_data.csv'
    MIN_TRAINING_SAMPLES = 100
