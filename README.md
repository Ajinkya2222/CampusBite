# AI-Powered Smart Canteen System

### Project Overview
An intelligent web-based canteen management system that uses machine learning to predict meal demand and rush hours, helping students avoid queues and administrators optimize inventory.

### Features

#### Student and Employee Features
- 🔐 **Accounts**: Demo student/employee registration, login and hashed passwords.
- 🏪 **Multiple Stalls**: Browse campus food stores, separate stall menus and pickup counters.
- ✨ **Item Suggestions**: Ranked from a signed-in user's order/reservation history when available, combined with campus-wide popularity.
- 🛒 **Multi-item Cart**: Add, update and remove items, with one stall per checkout.
- 🕒 **Pickup Slot**: Choose a pickup time and view the preparation ETA.
- 💳 **Payment Page**: Razorpay Checkout integration when Test Mode credentials are configured, or an explicitly labelled local simulated payment with no charge.
- 🎫 **Order Confirmation**: Unique order ID, pickup token, itemised receipt, status steps and ETA countdown.
- 📦 **Order History**: Review previous orders and continue payment for pending orders.
- 🧠 **AI Insights**: Existing rush-hour and demand prediction pages.
- 📋 **Legacy Reservations**: The original single-item reservation feature remains available.

#### Admin Features
- 📊 **Dashboard**: Existing canteen statistics plus the recent multi-item order queue.
- 🔥 **Order Progression**: Advance paid orders from confirmed → preparing → ready → collected.
- 🍔 **Meal Management**: Add, edit, delete menu items and assign each meal to a stall.
- 📈 **AI Analytics**: View demand predictions and trends.
- 🤖 **Model Training**: Train the existing demand prediction model with historical reservation data.
- 📉 **Inventory Tracking**: Stock is checked before checkout and rechecked after payment verification.

#### AI/ML Features
- **Demand Prediction**: Existing Random Forest model estimates demand from available history.
- **Rush Hour Analysis**: Traffic pattern analysis based on historical data.
- **Quiet Time Suggestions**: Recommends optimal visit times.
- **Item Recommendations**: An explainable baseline using personal history where available plus global popularity; it is not a trained deep-learning recommender.
- **ETA**: Rules-based estimate using a stall's average prep time and current paid-order count; calibrate it against real preparation measurements before production use.

### Technology Stack

#### Backend
- **Framework**: Flask (Python web framework)
- **Database**: SQLite with SQLAlchemy ORM
- **Authentication**: Flask-Login
- **ML Library**: Scikit-learn (RandomForestRegressor)
- **Data Processing**: Pandas, NumPy

#### Frontend
- **UI Framework**: Bootstrap 5
- **Icons**: Font Awesome 6
- **JavaScript**: Vanilla JS with Bootstrap components
- **Styling**: Custom CSS

#### Architecture
- **Pattern**: MVC (Model-View-Controller)
- **Database Models**: User, Meal, Reservation, Prediction, RushHour
- **Design**: Single-page application with server-side rendering

### Project Structure
```
smart-canteen-system/
│
├── app.py                  # Main Flask application
├── config.py              # Configuration settings
├── models.py              # Database models
├── ml_model.py            # AI/ML prediction module
├── requirements.txt       # Python dependencies
│
├── templates/             # HTML templates
│   ├── base.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── student_dashboard.html
│   ├── admin_dashboard.html
│   ├── menu.html
│   ├── reservations.html
│   ├── rush_prediction.html
│   ├── admin_meals.html
│   ├── add_meal.html
│   ├── edit_meal.html
│   ├── analytics.html
│   ├── 404.html
│   └── 500.html
│
├── static/                # Static files
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   └── main.js
│   └── images/
│
├── models/                # ML model files
│   └── demand_prediction_model.pkl
│
├── data/                  # Data files
│   └── historical_data.csv
│
├── docs/                  # Documentation
│   ├── uml_diagrams/
│   ├── PROJECT_REPORT.md
│   └── USER_MANUAL.md
│
└── tests/                 # Test files
```

### Installation & Setup

#### Prerequisites
- Python 3.8 or higher
- pip (Python package manager)
- Virtual environment (recommended)

#### Step 1: Extract the Project
```bash
# Extract the zip file
unzip smart-canteen-system.zip
cd smart-canteen-system
```

#### Step 2: Create Virtual Environment
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

#### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

#### Step 4: Initialize Database
```bash
# The database will be created automatically on first run
# Default admin account will be created:
# Username: admin
# Password: admin123
```

#### Step 5: Run the Application
```bash
python app.py
```

The application will start at: `http://localhost:5000`

### Usage Guide

#### For Students and Employees

1. Register and log in. For this local demo, identity numbers are format-checked only and are not verified against a university roster.
2. Open **Stalls** and choose a food counter.
3. Add one or more items from that stall to the cart. A single checkout cannot mix items from different stalls; clear/finish the current cart to order from another counter.
4. Update quantities in the cart and continue to checkout.
5. Choose a pickup slot, then continue to the payment page.
6. If Razorpay Test Mode keys are configured in `.env`, use the Razorpay sandbox checkout. Otherwise, the local demo can simulate a successful payment if `CAMPUSBITE_DEMO_PAYMENTS=true`; this does not charge money.
7. After server-side payment verification (or local simulation), the confirmation page shows the order ID, pickup token and ETA countdown. Order status updates are polled from the backend.
8. Use **My orders** to open order history.

The older single-meal reservation route also remains available for compatibility with the original project.

#### For Administrators

1. **Login as Admin**
   - Username: `admin`
   - Password: `admin123`
   - Access admin dashboard

2. **Manage Meals**
   - Click "Meals" in navigation
   - Add new meals with details
   - Edit existing meals
   - Update stock levels
   - Delete meals (if no active reservations)

3. **View Analytics**
   - Click "Analytics"
   - See demand predictions
   - View rush hour analysis
   - Monitor popular meals

4. **Train AI Model**
   - Go to Analytics page
   - Click "Train Model Now"
   - Wait for training completion
   - Improved predictions will be available

### UML Diagrams

The project includes comprehensive UML diagrams:

1. **Use Case Diagram**: Shows interactions between users and system
2. **Sequence Diagram**: Illustrates meal reservation flow
3. **Activity Diagram**: Depicts end-to-end workflows
4. **Class Diagram**: Defines system architecture and relationships

All diagrams are available in `docs/uml_diagrams/`

### Machine Learning Model

#### Algorithm
- **Type**: RandomForestRegressor
- **Input Features**:
  - Meal ID
  - Day of week (0-6)
  - Hour of day (0-23)
  - Weekend flag (0/1)
  - Price
  - Category (breakfast/lunch/dinner)

#### Training Process
1. Collects historical reservation data (last 60 days)
2. Aggregates by meal, day, and hour
3. Trains RandomForest model
4. Evaluates with MAE and R² metrics
5. Saves model for predictions

#### Prediction Accuracy
- Model improves with more data
- Minimum 50 reservations needed for training
- Typically achieves 80-90% accuracy with sufficient data

### Testing

#### Manual Testing Checklist
- [ ] User registration and login
- [ ] Meal browsing and filtering
- [ ] Reservation creation
- [ ] Reservation cancellation
- [ ] Admin meal management
- [ ] Stock updates
- [ ] Rush hour predictions
- [ ] Model training
- [ ] Error handling

#### Test Accounts
- **Admin**: username=`admin`, password=`admin123`
- **Student**: Create via registration page

### Security Features and Demo Boundaries
- Password hashing with Werkzeug
- Session management with Flask-Login
- SQL injection protection via SQLAlchemy
- Server-side validation of order contents, prices, quantities and stock
- Razorpay signature verification when gateway credentials are configured
- Demo student/employee IDs are format-checked only and are not verified by an institution
- Simulated local payments never contact a payment network and do not charge money
- Before public deployment, add production-grade CSRF protection, password recovery, hardened secrets, payment webhooks, expiring stock holds/refund handling and security tests

### Local payment setup

The default local run enables the labelled simulated-payment flow, so the whole order experience can be demoed without credentials. To exercise a real payment sandbox, copy `.env.example` to `.env`, set Razorpay **Test Mode** `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`, and restart the app. If both gateway keys are present, the Razorpay checkout is used instead of simulated payment. This local version blocks non-test key IDs to avoid accidental live charges. Never commit `.env` or use live keys for a local demo.

### Future Enhancements
- Email notifications for reservations
- Mobile app (iOS/Android)
- Nutrition information
- Review and rating system
- Multi-language support
- Advanced analytics dashboard
- API for third-party integrations

### Troubleshooting

#### Database Issues
```bash
# Delete database and restart
rm instance/canteen.db
python app.py
```

#### Port Already in Use
```bash
# Change port in app.py
app.run(debug=True, port=5001)
```

#### Module Not Found
```bash
# Reinstall dependencies
pip install -r requirements.txt --upgrade
```

## Author

**Eshwar Adduri**  
AI Engineer  
Personal Learning & Portfolio Project  

This project was built as part of continuous learning and skill development in AI, machine learning, and full-stack development.

## License

This project is released under the MIT License for learning and demonstration purposes.

### Acknowledgments
- Flask documentation
- Scikit-learn documentation
- Bootstrap framework
- Font Awesome icons

---

## Quick Start Commands

```bash
# Setup
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt

# Run
python app.py

# Access
# Open browser: http://localhost:5000
# Admin login: admin / admin123
```

---

**For detailed documentation, see:**
- `docs/PROJECT_REPORT.md` - Complete project report
- `docs/USER_MANUAL.md` - Detailed user guide
- `docs/uml_diagrams/` - All UML diagrams


### Automated Marketplace Tests

Install test dependencies with `python -m pip install -r requirements-dev.txt`, then run `python -m pytest -q tests/test_marketplace_flow.py`. Tests run against a temporary SQLite database.
