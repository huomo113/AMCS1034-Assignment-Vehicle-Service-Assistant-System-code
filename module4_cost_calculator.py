# Module 4: Service Cost Calculator Module

import os
import csv
from datetime import datetime
from module2_service_booking import valid_amount, validate_identifier, load_bookings

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SST_RATE = 0.06


# Sums up base prices and labour cost for all tasks to get subtotal, and apply SST_RATE for final total
def calculate_itemised_cost(records):
    """
    Computes financial breakdown for a list of service records.
    Returns subtotal, tax_amount, and total_estimated_amount.
    """

    subtotal = 0.0

    for record in records:
        if not valid_amount(record["base_price"]) or not valid_amount(record["labour_charge"]):
            raise ValueError("Every service charge must be finite and non-negative.")

        subtotal += round(float(record["base_price"]), 2) + round(float(record["labour_charge"]), 2)
    subtotal = round(subtotal, 2)
    tax_amount = round(subtotal * SST_RATE, 2)
    total_estimated_amount = round(subtotal + tax_amount, 2)

    return {
        "subtotal": subtotal,
        "tax_amount": tax_amount,
        "total_estimated_amount": total_estimated_amount
    }


PAYMENTS_FILE = os.path.join(BASE_DIR, "payments.csv")
PAYMENT_FIELDS = ["payment_id", "booking_id", "amount", "method", "tendered", "change", "timestamp"]

# Converts RM string to integer to prevent ValueError
def money_to_cents(value, allow_zero=False):
    """Accept ordinary positive RM amounts with at most two decimal places."""

    text = str(value).strip()
    parts = text.split(".")

    if len(parts) > 2 or not parts[0].isdigit():
        raise ValueError("Enter a positive RM amount, such as 50 or 50.25.")
    fraction = parts[1] if len(parts) == 2 else ""

    if len(fraction) > 2 or (fraction and not fraction.isdigit()):
        raise ValueError("Amounts must have at most two decimal places.")
    cents = int(parts[0]) * 100 + int((fraction + "00")[:2])

    if (cents == 0 and not allow_zero) or cents > 100000000000:
        raise ValueError("Enter an amount greater than zero and no more than RM 1,000,000,000.")

    return cents


# Adds SST_RATE to subtotal
def total_with_tax(subtotal):
    subtotal = round(float(subtotal), 2)
    return round(subtotal + round(subtotal * SST_RATE, 2), 2)


# Log payment into payments.csv
def load_payments(filepath=PAYMENTS_FILE):

    if not os.path.exists(filepath):
        return []
    payments = []
    identifiers = set()

    with open(filepath, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != PAYMENT_FIELDS:
            raise ValueError("Invalid payment file header. Check payments.csv before continuing.")

        for row in reader:
            payment_id = row["payment_id"]

            if not validate_identifier(payment_id) or payment_id in identifiers or not validate_identifier(row["booking_id"]):

                raise ValueError("Invalid or duplicate payment ID in payments.csv.")
            amount = money_to_cents(row["amount"])
            tendered = money_to_cents(row["tendered"])
            change = money_to_cents(row["change"], allow_zero=True)

            if (row["method"] not in ["Cash", "QR"] or tendered - change != amount
                    or (row["method"] == "QR" and change != 0)):
                raise ValueError("Inconsistent payment amounts in payments.csv.")
            datetime.strptime(row["timestamp"], "%Y-%m-%d %H:%M:%S")
            identifiers.add(payment_id)
            payments.append({"payment_id": payment_id, "booking_id": row["booking_id"],
                             "amount": amount / 100, "method": row["method"],
                             "tendered": tendered / 100, "change": change / 100,
                             "timestamp": row["timestamp"]})

    return payments


# Checks payment status
def get_payment_summary(booking, payments=None):
    if payments is None:

        payments = load_payments()
    total_cents = int(round(total_with_tax(booking["booking_price"]) * 100))
    paid_cents = 0

    for payment in payments:
        if payment["booking_id"] == booking["booking_id"]:
            paid_cents += int(round(payment["amount"] * 100))

    if paid_cents > total_cents:
        raise ValueError("Recorded payments exceed the service total. Check the booking and payment files.")
    status = "Paid" if total_cents == 0 else "Unpaid"

    if paid_cents > 0:
        status = "Paid" if paid_cents == total_cents else "Partially Paid"
    return {"total": total_cents / 100, "paid": paid_cents / 100,
            "balance": (total_cents - paid_cents) / 100, "status": status}


""" Checks payments AND status, amount paid to total outstanding, and payment method. 
Generates new payment ID and also saves record to payments.csv
"""
def record_payment(booking_id, amount, method, filepath=PAYMENTS_FILE, bookings_filepath=None):

    """Record staff-verified money received; never initiate a bank transfer."""

    bookings = load_bookings() if bookings_filepath is None else load_bookings(bookings_filepath)
    booking = None

    for item in bookings:
        if item["booking_id"] == booking_id:
            booking = item
            break

    if booking is None or booking["booking_status"] == "Cancelled":
        raise ValueError("Select an active booking before recording a payment.")

    if method not in ["Cash", "QR"]:
        raise ValueError("Choose Cash or QR.")

    payments = load_payments(filepath)
    summary = get_payment_summary(booking, payments)
    balance_cents = int(round(summary["balance"] * 100))

    if balance_cents <= 0:
        raise ValueError("This booking has no outstanding balance.")
    tendered_cents = money_to_cents(amount)

    if method == "QR" and tendered_cents > balance_cents:
        raise ValueError("The confirmed QR amount cannot exceed the outstanding balance.")
    applied_cents = min(tendered_cents, balance_cents)
    next_number = 1

    for payment in payments:
        suffix = payment["payment_id"][1:]
        if suffix.isdigit():
            next_number = max(next_number, int(suffix) + 1)
    payment = {"payment_id": f"P{next_number:06d}", "booking_id": booking_id,
               "amount": applied_cents / 100, "method": method,
               "tendered": tendered_cents / 100, "change": (tendered_cents - applied_cents) / 100,
               "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    payments.append(payment)

    with open(filepath + ".tmp", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=PAYMENT_FIELDS)
        writer.writeheader()

        for item in payments:
            row = item.copy()
            for key in ["amount", "tendered", "change"]:
                row[key] = f"{row[key]:.2f}"
            writer.writerow(row)
    os.replace(filepath + ".tmp", filepath)

    return payment


""" Verifies booking status, payment received and match it to booking record. Then prints receipt showing payment details
"""
def export_cost_receipt_file(booking_id, vehicle_plate, service_date, records):

    if not validate_identifier(booking_id):
        return False, "Invalid booking ID."

    if not records:
        return False, "No maintenance service items found for this booking."

    for record in records:
        if record.get("category") == "Imported total; original price split unavailable":
            return False, "The original base and labour breakdown is unavailable for this booking. Confirm its service prices before exporting a receipt."

    booking = None

    for item in load_bookings():
        if item["booking_id"] == booking_id:
            booking = item
            break

    if booking is None or booking["booking_status"] == "Cancelled":
        return False, "Select an active booking with a recorded payment."
    payments = [p for p in load_payments() if p["booking_id"] == booking_id]
    summary = get_payment_summary(booking, payments)

    if summary["paid"] <= 0:
        return False, "No payment has been received for this booking."
    calc = calculate_itemised_cost(records)

    if round(calc["total_estimated_amount"], 2) != summary["total"]:
        return False, "Booking and service totals do not match. Review the service charges first."
    system_timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    filename = os.path.join(BASE_DIR, f"service_receipt_{booking_id.upper()}.txt")
    description_width = max([36] + [len(record["service_name"]) for record in records])
    item_width = max(4, len(str(len(records))))
    header = (f"{'Item':<{item_width}} | {'Service Description':<{description_width}} | "
              f"{'Base':>14} | {'Labour':>14} | {'Total':>14}")
    rule = "-" * len(header)
    border = "=" * len(header)
    lines = [border, "VEHICLE WORKSHOP SERVICE RECEIPT".center(len(header)), border,
             f"Booking ID      : {booking_id.upper()}",
             f"Vehicle Plate   : {vehicle_plate.upper()}",
             f"Scheduled Date  : {service_date}",
             f"Service progress: {booking['booking_status']}",
             f"Issued Date/Time: {system_timestamp}", rule, header, rule]

    for index, record in enumerate(records, start=1):
        base = round(float(record["base_price"]), 2)
        labour = round(float(record["labour_charge"]), 2)
        total = round(base + labour, 2)
        base_text = f"RM {base:.2f}"
        labour_text = f"RM {labour:.2f}"
        total_text = f"RM {total:.2f}"
        lines.append(f"{index:<{item_width}} | {record['service_name']:<{description_width}} | "
                     f"{base_text:>14} | {labour_text:>14} | {total_text:>14}")

    lines.extend([rule,
                  f"Subtotal:                RM {calc['subtotal']:.2f}",
                  f"Service tax (6%):         RM {calc['tax_amount']:.2f}",
                  border,
                  f"SERVICE TOTAL:           RM {summary['total']:.2f}",
                  f"AMOUNT PAID:             RM {summary['paid']:.2f}",
                  f"BALANCE REMAINING:       RM {summary['balance']:.2f}",
                  f"Payment status:          {summary['status']}", border,
                  "PAYMENTS RECEIVED"])

    for payment in payments:
        lines.append(f"{payment['payment_id']} | {payment['timestamp']} | {payment['method']} | RM {payment['amount']:.2f}")
        if payment["method"] == "Cash":
            lines.append(f"Cash received: RM {payment['tendered']:.2f} | Change given: RM {payment['change']:.2f}")
    lines.append(border)

    try:
        with open(filename, "w", encoding="utf-8") as file:
            file.write("\n".join(lines) + "\n")
        return True, filename

    except (IOError, OSError) as err:
        return False, str(err)
