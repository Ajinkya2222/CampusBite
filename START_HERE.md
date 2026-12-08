# CampusBite — Start Here (Local Demo)

This is the CampusBite-styled version of the Flask smart-canteen project. **Run this folder, not the original `ai-smart-canteen-system-main` folder.** The redesigned pages use the coral/orange CampusBite theme and INR sample menu.

## Windows quick start

1. Extract the ZIP to a new folder, for example `C:\Projects\CampusBite`. Do not merge it into the original repository folder.
2. Double-click `RUN_CAMPUSBITE.bat`. On first run it creates a virtual environment, installs Python dependencies, initializes a clean demo database and starts Flask. Internet access is needed the first time to install dependencies.
3. Open `http://127.0.0.1:5000`.
4. Stop the server with `Ctrl+C` in the terminal.

If PowerShell or Windows cannot run the batch file, open a terminal in this folder and run:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python init_sample_data.py
python app.py
```

## Demo accounts

- Admin: `admin` / `admin123`
- Student: `student1` / `password123` (demo ID `23MIS0167`)
- Employee: `employee1` / `password123` (demo ID `EMP0001`)

These are local demonstration credentials only. Change/remove defaults before any shared or public deployment. Demo ID validation is not institutional identity verification.

## What is implemented in this version

- CampusBite coral/orange visual system across landing, authentication, student dashboard, stalls, stall menus, cart, checkout, payment, order confirmation, order history, AI insights, admin dashboard, meal management, analytics and error pages.
- Demo student and employee registration with unique username, institution ID, and hashed password.
- Four seeded campus stalls with separate menus. Existing and newly seeded meals are assigned to stalls automatically.
- Multi-item session cart constrained to one stall per order, quantity updates/removal, server-side price calculation and checkout validation.
- Persistent order/order-item records, unique order IDs, unique pickup tokens, pickup slot, and an ETA countdown on the confirmation page.
- Razorpay Checkout integration path with server-side payment signature verification when `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` are configured.
- Local simulated payment fallback, clearly labelled and disabled when `FLASK_ENV=production` unless explicitly re-enabled. This does not charge money.
- Item recommendations ranked from available stock, the signed-in user's prior orders/reservations when available, and campus-wide popularity; this is an explainable baseline, not a trained deep-learning recommender.
- Existing reservation flow, inventory tools, ML prediction scaffold and admin functions remain available.

## Payment setup

For a self-contained local demo, `CAMPUSBITE_DEMO_PAYMENTS=true` enables a clearly labelled simulated successful payment, with no real charge. To exercise the actual Razorpay sandbox, create a local `.env` file based on `.env.example`, put your Razorpay **Test Mode** key ID and key secret there, and restart the server. Never commit secrets or use live keys in a class/project demo. When both Razorpay keys are configured, the real Razorpay test checkout takes precedence over the simulated payment button.

## Database upgrade

The app automatically adds the `meals.store_id` column to older v2 SQLite databases and creates the new stores, orders and order-items tables. Existing menu rows are assigned to appropriate demo stalls at startup. Back up `instance/canteen.db` before major changes. Re-running `python init_sample_data.py` is safe for existing meals/accounts and adds missing demo records. **Existing prices are not automatically converted to INR.** If your prior database shows old GBP demo prices (e.g. 5.99), back it up and reset the local demo DB to load the INR sample menu, or edit each price under Admin → Meals. A reset removes accounts, reservations and local menu changes.

## Verification and remaining limitations

- Demo institutional IDs are format-checked only; they are not verified against a real university/employee roster.
- The local simulated payment is not a payment gateway. Only Razorpay configured with test credentials exercises the gateway flow.
- Stock is rechecked when payment is confirmed. For production scale, add expiring stock holds and a refund workflow for the rare case where stock becomes unavailable after an actual payment capture.
- ETA is an initial rules-based estimate using the store's average preparation minutes and active paid orders. Staff can move paid orders through confirmed → preparing → ready → collected from the admin dashboard. Validate ETA accuracy against real preparation measurements before production use.
- Self-service password reset, production-grade CSRF protection, payment webhooks/refund handling and deployment hardening remain future stages.

## Automated smoke tests

After installing dependencies, run `python -m pip install -r requirements-dev.txt` and then `python -m pytest -q tests/test_marketplace_flow.py`. The tests use a temporary SQLite database and cover store browsing, cross-store cart protection, demo checkout, payment confirmation, stock deduction and the staff order queue.

## Database reset (destructive)

To restore the clean demo data, stop Flask and back up any data you need, then delete `instance\canteen.db` and run `python init_sample_data.py` from the activated virtual environment. This removes local accounts, reservations and menu changes.
