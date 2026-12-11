import os
from datetime import datetime
from module2_service_booking import ServiceManager
from module4_cost_calculator import load_payments, get_payment_summary
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def summary_text(bookings, period, daily=False):
    selected = [b for b in bookings if (b["service_date"] == period if daily else b["service_date"].startswith(period))]
    counts = {"Completed": 0, "Pending": 0, "Cancelled": 0}
    payment_counts = {"Paid": 0, "Partially Paid": 0, "Unpaid": 0}
    total = 0.0
    received = 0.0
    outstanding = 0.0
    payments = load_payments()
    for booking in selected:
        counts[booking["booking_status"]] += 1
        if booking["booking_status"] == "Cancelled":
            continue
        summary = get_payment_summary(booking, payments)
        payment_counts[summary["status"]] += 1
        total += summary["total"]
        received += summary["paid"]
        outstanding += summary["balance"]
    title = "DAILY WORKSHOP SUMMARY" if daily else "MONTHLY WORKSHOP SUMMARY"
    lines = ["=" * 66, title + " (" + period + ")", "=" * 66,
             f"Total bookings                  : {len(selected)}",
             f"Completed                       : {counts['Completed']}",
             f"Pending                         : {counts['Pending']}",
             f"Cancelled                       : {counts['Cancelled']}",
             f"Paid bookings                   : {payment_counts['Paid']}",
             f"Partially paid bookings         : {payment_counts['Partially Paid']}",
             f"Unpaid bookings                 : {payment_counts['Unpaid']}",
             f"Total service charges (incl tax) : RM {total:.2f}",
             f"Completed work value (paid)      : RM {received:.2f}",
             f"Outstanding payments            : RM {outstanding:.2f}", "=" * 66]
    return "\n".join(lines)


def generate_daily_summary_text(bookings, date_str):
    datetime.strptime(date_str, "%Y-%m-%d")
    return summary_text(bookings, date_str, True)


def generate_monthly_summary_text(bookings, period):
    datetime.strptime(period, "%Y-%m")
    return summary_text(bookings, period)


def generate_stats_dashboard_text(bookings, period, maintenance_records=None):
    datetime.strptime(period, "%Y-%m")
    selected = [b for b in bookings if b["service_date"].startswith(period)]
    if not selected:
        return "No records found for period " + period + ".\n"
    if maintenance_records is None:
        maintenance_records = {}
    lines = [generate_monthly_summary_text(bookings, period), "", "SERVICE ACTIVITY"]
    payments = load_payments()
    catalogue = ServiceManager().services_dict
    frequencies = {}
    names = {}
    paid_values = {}
    days = {}
    paid_booking_count = 0
    received = 0.0
    unallocated = 0.0
    for booking in selected:
        if booking["booking_status"] == "Cancelled":
            continue
        summary = get_payment_summary(booking, payments)
        day = booking["service_date"]
        days[day] = days.get(day, 0) + 1
        for code in set(booking["service_id"].split(",")):
            if code != "NONE":
                frequencies[code] = frequencies.get(code, 0) + 1
                names[code] = catalogue[code].get_service_name() if code in catalogue else "Historical service"
        if summary["paid"] <= 0:
            continue
        received += summary["paid"]
        paid_booking_count += 1
        records = maintenance_records.get(booking["booking_id"], [])
        subtotal = round(sum([r["base_price"] + r["labour_charge"] for r in records]), 2)
        if not records or subtotal <= 0 or subtotal != round(booking["booking_price"], 2):
            unallocated += summary["paid"]
            continue
        # Allocate recorded payments proportionally to item charges. Keep rounding cents.
        remaining = int(round(summary["paid"] * 100))
        for index, record in enumerate(records):
            code = record["service_id"]
            names[code] = record["service_name"]
            cents = remaining
            if index < len(records) - 1:
                share = (record["base_price"] + record["labour_charge"]) / subtotal
                cents = min(remaining, int(round(summary["paid"] * 100 * share)))
            remaining -= cents
            paid_values[code] = paid_values.get(code, 0) + cents
    average = received / paid_booking_count if paid_booking_count else 0.0
    lines.append(f"Average received per paying booking: RM {average:.2f}")
    for code in sorted(frequencies):
        lines.append(f"{code} | {names[code]} | {frequencies[code]} booking(s) | Paid: RM {paid_values.get(code, 0) / 100:.2f}")
    if frequencies:
        popular = ""
        for code in sorted(frequencies):
            if not popular or frequencies[code] > frequencies[popular]:
                popular = code
        lines.append("Most popular service: " + popular + " - " + names[popular])
    if paid_values:
        highest = ""
        lowest = ""
        for code in sorted(paid_values):
            if not highest or paid_values[code] > paid_values[highest]:
                highest = code
            if not lowest or paid_values[code] < paid_values[lowest]:
                lowest = code
        lines.append(f"Highest paid service value: {highest} - RM {paid_values[highest] / 100:.2f}")
        lines.append(f"Lowest paid service value : {lowest} - RM {paid_values[lowest] / 100:.2f}")
    if days:
        busiest = ""
        for day in sorted(days):
            if not busiest or days[day] > days[busiest]:
                busiest = day
        lines.append("Busiest booking day: " + busiest)
    if unallocated:
        lines.append(f"Received without item allocation: RM {unallocated:.2f}")
    return "\n".join(lines)


def export_monthly_report_file(bookings, period):
    try:
        report = generate_monthly_summary_text(bookings, period)
    except ValueError:
        return False, "Enter a valid period as YYYY-MM."
    filename = os.path.join(BASE_DIR, "monthly_report_" + period.replace("-", "_") + ".txt")
    try:
        with open(filename, "w", encoding="utf-8") as file:
            file.write(report + "\n")
        return True, filename
    except OSError as err:
        return False, str(err)


def export_report_file(report_text, filepath):
    """Save the displayed daily, monthly or statistics report to a chosen path."""
    if not report_text.strip():
        return False, "There is no report to export."
    try:
        with open(filepath, "w", encoding="utf-8") as file:
            file.write(report_text.rstrip() + "\n")
        return True, filepath
    except OSError as err:
        return False, str(err)
