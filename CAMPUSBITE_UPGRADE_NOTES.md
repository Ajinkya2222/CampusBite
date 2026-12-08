# CampusBite marketplace and checkout upgrade

This release builds on the v2 coral/orange theme and adds the full local demo ordering path.

## New features
- Four distinct campus stalls with individual menus and live stock values.
- Personalized-baseline item recommendations using user order/reservation history when available and campus-wide popularity.
- Multi-item session cart, quantity updates, remove/clear actions, and one-stall-per-order validation.
- Persistent CampusOrder and CampusOrderItem database records with INR paise totals, order IDs, pickup tokens, requested pickup slots and estimated ready timestamps.
- Checkout page and Razorpay Checkout integration in Test Mode when both Razorpay API keys are set.
- Clearly labelled local simulated-payment option when no Razorpay keys are configured and the local-demo setting is enabled. No real money is charged in simulated mode.
- Payment signature verification on the server, stock checks, order confirmation, ETA countdown, order history, and admin queue status progression.
- Additive SQLite migration for older v2 databases and default assignment of existing meals to stalls.

## Local setup
See `START_HERE.md` for the Windows launcher. Copy `.env.example` to `.env` for local configuration. Leave Razorpay keys blank for simulated local payment, or use Razorpay Test Mode credentials to exercise the real gateway sandbox. Do not commit `.env`.

## Current boundaries
- Recommendations are a popularity-based baseline, not a trained recommender model.
- ETA currently uses each stall's configured average preparation minutes plus a simple active-queue allowance. Validate it with real canteen timing data before relying on it operationally.
- Demo institutional numbers are format checked, not verified against a university roster.
- Production payment handling should add expiring stock reservations, verified webhooks and automated refunds for captured payments in exceptional inventory conflicts.
- Password reset and production hardening remain to be implemented.


## Existing database note
The SQLite schema upgrade preserves existing meal records, prices and stock. It cannot infer a currency conversion for legacy meal prices. If the v2 sample data in your local DB still has small GBP-denominated amounts, back up that file and perform a clean local demo reset or edit prices in the admin meal manager.
