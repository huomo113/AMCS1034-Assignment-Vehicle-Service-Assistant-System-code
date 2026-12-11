VEHICLE SERVICE ASSISTANT - VERSION 7

START
Close the previous application. Extract the entire ZIP into a NEW folder.
Keep assets/ and all data files beside the six Python files. Run main_app.py
with Python 3 and tkinter, or open it in IDLE and press F5. No extra packages
are required. Use the existing credentials in login_credentials.txt.

VERSION 7 CHANGES
- Removed the Exit button from sign-in. The normal window close still works.
- Sidebar says Manage Login; the popup says Manage Login Credentials.
- Monetary displays use two decimal places. Service price entries format
  valid amounts when leaving the field; service CSV prices also use two decimals.
  The booking selector still shows names only and retains the subtotal.
- Existing customers/vehicles and services are retained in their CSV files.
  Bookings, maintenance and payments contain headers only; no booking sample
  records are included. No business records are hardcoded in Python.
  Login credentials and the QR image are retained. Earlier folders are untouched.
- Module 3 replaces cost sorting with a Pending/Completed toggle. It starts
  with Pending only. The button names the other view; the label shows the
  current view. The filter also respects the selected booking.
- Cancelled bookings are excluded from Module 3 choices and both task views,
  and remain excluded from the pending-services dashboard count. Historical
  task records can remain saved without being shown as active pending work.
- The unpaid receipt message is exactly:
  No Payment Received // No Receipt Generated

CLEAN START
Use this new folder's supplied CSV files to begin without booking history.
Existing customers/vehicles and services are ready to select. The first new
booking is BK0001. Copying older booking files back will restore old bookings.

FILES
vehicle_registry.csv - vehicles and owners
vehicle_services.csv - services, categories and prices
bookings.csv - bookings
vehicle_maintenance.csv - checklist tasks
payments.csv - payments
login_credentials.txt - account credentials in CSV format
assets/payment_qr.png - payment QR image

Keep backups of your data. The existing legacy bookings.txt migration remains
available only when bookings.csv is absent. This package has bookings.csv.

All Python comments from the previous version are preserved. Module 4 remains
unchanged. Previous improvements, including live counts, individual basket
clearing, no hover colour changes, red required markers, payment results in
the original payment window and receipt availability explanations remain.

25 focused checks passed using temporary copies, including a clean-start
workflow and cancelled-booking filtering. Source compilation, empty booking-related
CSVs, unchanged credentials/QR and preserved comments were also verified.

SEARCH SELECTION SHORTCUTS
Search & Display Vehicles and Search & Display Services now have an
Update / Delete button beside Search. Select one row to enable the button.
Click it to open the corresponding Update/Delete page with that record's
fields already filled in. No data is saved or deleted until you use the
existing Save or Delete controls. Refreshing search clears the selection.
Button text and navigation fit at 1120x760 and 1400x900 (15 checks passed).
