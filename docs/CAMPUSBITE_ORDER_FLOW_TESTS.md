# CampusBite marketplace and checkout smoke-test checklist

Run the app with `RUN_CAMPUSBITE.bat`, log in with a local demo account, and walk through these scenarios.

## Student / employee flow

1. Open the home dashboard and confirm **Picks for you** displays available recommendations when menu data exists. Rankings should use the current user's order/reservation history when available and campus-wide popularity as a fallback.
2. Open **Stalls**. Confirm Wok & Roll Canteen, The Tiffin Table, Campus Brew Lab, and Green Fork Kitchen appear.
3. Open a stall. Confirm available menu items show prices in INR, stock, category, and add-to-cart controls.
4. Confirm the stall menu also offers suggestions from other stalls where available.
5. Add two different items from the same stall. Confirm the cart count updates and both lines appear in the cart.
6. Change a quantity and click update. Confirm subtotal changes. Remove a line and confirm the subtotal recalculates.
7. With a non-empty cart, try adding an item from a different stall. The app should explain that an order is limited to one stall and take you to the cart rather than silently combining stores.
8. Continue to checkout. Confirm the pickup time defaults to at least 10 minutes from now and the order summary matches the cart.
9. Continue to payment. With Razorpay keys blank and local demo payments enabled, the payment page must say that payment is simulated and no real money is charged.
10. Click **Simulate successful payment**. Confirm the success page contains a unique order ID, pickup token, store/counter, itemised summary and a running ETA countdown.
11. Open **My orders**. Confirm the new order appears and opens its confirmation page.
12. Place another order for a meal with limited stock. After payment, confirm stock is reduced by the ordered quantity.

## Admin order lifecycle

1. Log in as admin and open the operations dashboard.
2. Confirm paid CampusBite orders appear in the live order queue.
3. Advance an order through **Start preparing → Mark ready → Mark collected**.
4. Keep the customer's order-confirmation page open. It should poll the server; status changes should be reflected after the next poll (about 15 seconds).

## Razorpay Test Mode

1. Copy `.env.example` to `.env` and set `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET` from a Razorpay **Test Mode** account.
2. Set `CAMPUSBITE_DEMO_PAYMENTS=false` and restart the server.
3. Place a fresh order. Confirm the Razorpay Checkout opens and the local simulated-payment button is absent.
4. Test both a successful sandbox payment and a cancelled/failed payment. Successful checkout should return to the confirmation page only after server-side signature verification.

## Existing database migration

Start the upgraded app against a copy of an older v2 database. Existing accounts and reservations should remain; the app adds the store and order schema and assigns meals without a store to a default stall. Always back up the database before testing migrations.

## What this smoke test does not prove

It does not validate real institutional identity, production concurrency, actual live payments, payment webhooks/refunds, or model accuracy. Local simulated payments are not a payment gateway transaction. For production, add CSRF protection, secure/rotated secrets, expiring inventory holds, webhook reconciliation, refund handling and load/security tests.
