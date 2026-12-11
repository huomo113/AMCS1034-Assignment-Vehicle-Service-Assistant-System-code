# Module 3: Maintenance Checklist Module

import os
import csv
from datetime import datetime
from module2_service_booking import load_bookings, save_all_bookings, valid_amount


# Filepath
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BOOKINGS_FILE = os.path.join(BASE_DIR, "bookings.csv")
VEHICLE_MAINTENANCE_FILE = os.path.join(BASE_DIR, "vehicle_maintenance.csv")


# Reads records from vehicle_maintenance.csv
def load_maintenance_records(filepath = VEHICLE_MAINTENANCE_FILE):
    maintenance_records = {}

    if not os.path.exists(filepath):
        return maintenance_records

    try:
        with open(filepath, mode="r", newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file)
            required = ["BookingID", "ServiceID", "ServiceName", "Category", "BasePrice", "LabourCharge", "Completed", "Timestamp"]

            if reader.fieldnames != required:
                raise ValueError("The maintenance file has an invalid header.")

            for row in reader:
                booking_id = row.get("BookingID", "").strip().upper()
                if not booking_id or row.get("Completed", "").lower() not in ["true", "false"]:
                    raise ValueError("Invalid checklist ID or completion status.")

                record = {
                    "service_id": row.get("ServiceID", ""),
                    "service_name": row.get("ServiceName", ""),
                    "category": row.get("Category", ""),
                    "base_price": float(row.get("BasePrice", 0) or 0),
                    "labour_charge": float(row.get("LabourCharge", 0) or 0),
                    "completed": row.get("Completed", "False").lower() == "true",
                    "timestamp": row.get("Timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                }

                if not valid_amount(record["base_price"]) or not valid_amount(record["labour_charge"]):
                    raise ValueError("Invalid checklist price.")

                maintenance_records.setdefault(booking_id, []).append(record)

    except (OSError, ValueError, csv.Error, UnicodeDecodeError) as err:
        print(f"Could not load checklist data: {err}")
        raise
        maintenance_records = {}

    return maintenance_records


# Write any new maintenance records to vehicle_maintenance.csv
def save_maintenance_records(maintenance_records, filepath = VEHICLE_MAINTENANCE_FILE):

    try:
        with open(filepath + ".tmp", mode="w", newline="", encoding="utf-8") as file:
            fieldnames = ["BookingID", "ServiceID", "ServiceName", "Category", "BasePrice", "LabourCharge", "Completed", "Timestamp"]
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()

            for booking_id, records in maintenance_records.items():
                for record in records:
                    writer.writerow({
                        "BookingID": booking_id,
                        "ServiceID": record["service_id"],
                        "ServiceName": record["service_name"],
                        "Category": record["category"],
                        "BasePrice": record["base_price"],
                        "LabourCharge": record["labour_charge"],
                        "Completed": record["completed"],
                        "Timestamp": record.get("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                    })

        os.replace(filepath + ".tmp", filepath)

    except (OSError, PermissionError) as err:
        print(f"Could not save checklist data: {err}")
        raise


# Keeps bookings.txt file updated and sets the Status of each task(s)
def sync_checklist_to_booking(booking_id, bookings_filepath=BOOKINGS_FILE,
                              maintenance_filepath=VEHICLE_MAINTENANCE_FILE):

    records = load_maintenance_records(maintenance_filepath).get(booking_id, [])
    bookings = load_bookings(bookings_filepath)

    for booking in bookings:
        if booking["booking_id"] == booking_id:
            if booking["booking_status"] == "Cancelled":
                return

            booking["service_id"] = ",".join([r["service_id"] for r in records]) or "NONE"
            booking["booking_price"] = round(sum([r["base_price"] + r["labour_charge"]
                                                   for r in records]), 2)
            booking["booking_status"] = "Pending"

            if records and all([r["completed"] for r in records]):
                booking["booking_status"] = "Completed"
            save_all_bookings(bookings, bookings_filepath)
            return


# Fix older records if current service total matches the saved total, and splits total to base price and labour cost
def restore_legacy_price_breakdowns(maintenance_records, services):

    changed = False

    for records in maintenance_records.values():
        for record in records:
            if record.get("category") != "Imported total; original price split unavailable":
                continue

            service = services.get(record["service_id"])
            saved_total = round(record["base_price"] + record["labour_charge"], 2)

            if service is None or round(service.calculate_total_cost(), 2) != saved_total:
                continue

            record["base_price"] = service.get_base_price()
            record["labour_charge"] = service.get_labour_charge()
            record["service_name"] = service.get_service_name()
            record["category"] = service.get_category()
            changed = True

    return changed
