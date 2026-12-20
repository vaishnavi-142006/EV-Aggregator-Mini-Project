# EV Aggregator Platform Policies & User Guide

## Booking & Privacy Policy
- To book a slot, open Find Chargers, choose a compatible charger, select a vehicle and request a time slot. Check My Bookings for acceptance or rejection. Hosts can review pending requests under Booking Requests.
- Private residential host addresses and exact GPS coordinates are masked on the public map until the host accepts a booking.
- Double bookings are prevented by server-side slot locking and database transactions.
- Users can cancel `pending` or `accepted` bookings before charging starts, automatically releasing the reserved slot.

## Charging Sessions & Payments
- Current academic version uses a clearly labelled Charging Simulation Engine (`is_simulated=true`) designed for future OCPP hardware integration.
- Payments support UPI, Debit/Credit Card, Net Banking, and Wallet in simulated demo mode (or Razorpay Test Mode when configured).
- Downloadable PDF invoices and receipts are generated for every completed payment.

## Two-Way Ratings & Reviews
- Only completed and paid bookings can be reviewed (EV Users rate hosts/stations; Hosts rate EV Users).
