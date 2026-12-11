import os
import csv
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BOOKINGS_FILE = os.path.join(BASE_DIR, "bookings.csv")
VEHICLE_SERVICES_FILE = os.path.join(BASE_DIR, "vehicle_services.csv")



class BaseService:
    # Base service items from Dictionary
    def __init__(self, service_id, service_name, base_price, category):
        self._service_id = service_id.strip().upper()
        self._service_name = service_name.strip()
        if not valid_amount(base_price):
            raise ValueError("Base price must be finite and non-negative.")
        self._base_price = round(float(base_price), 2)
        self._category = category.strip()

    def get_service_id(self):
        return self._service_id

    def get_service_name(self):
        return self._service_name

    def get_base_price(self):
        return self._base_price

    def get_category(self):
        return self._category

    def set_service_name(self, name):
        if name.strip():
            self._service_name = name.strip()

    def set_base_price(self, price):
        if not valid_amount(price):
            raise ValueError("Base price must be finite and non-negative.")
        self._base_price = round(float(price), 2)

    def set_category(self, category):
        if category.strip():
            self._category = category.strip()

    def calculate_total_cost(self):
        return self._base_price


class VehicleService(BaseService):
    # Additional specialized service class on top of Base Service
    def __init__(self, service_id, service_name, base_price, category, labour_charge = 30.0):
        super().__init__(service_id, service_name, base_price, category)
        if not valid_amount(labour_charge):
            raise ValueError("Labour charge must be finite and non-negative.")
        self.__labour_charge = round(float(labour_charge), 2)

    def get_labour_charge(self):
        return self.__labour_charge

    def set_labour_charge(self, charge):
        if not valid_amount(charge):
            raise ValueError("Labour charge must be finite and non-negative.")
        self.__labour_charge = round(float(charge), 2)

    def calculate_total_cost(self):
        return self.get_base_price() + self.__labour_charge

    def to_tuple(self):
        return (
            self.get_service_id(),
            self.get_service_name(),
            self.get_category(),
            f"{self.get_base_price():.2f}",
            f"{self.get_labour_charge():.2f}",
            f"{self.calculate_total_cost():.2f}"
        )


class BookingRecord:
    # Class for single vehicle service booking record
    def __init__(self, booking_id, customer_id, vehicle_plate,
                 service_id, service_date, booking_price, booking_status):
        self.booking_id = booking_id.strip().upper()
        self.customer_id = customer_id.strip().upper()
        self.vehicle_plate = vehicle_plate.strip().upper()
        self.service_id = service_id.strip().upper()
        self.service_date = service_date.strip()
        self.booking_price = float(booking_price)

        if not valid_amount(booking_price):
            raise ValueError("Booking amount must be finite and non-negative.")
        if not validate_identifier(self.booking_id):
            raise ValueError("Invalid saved booking ID.")
        datetime.strptime(self.service_date, "%Y-%m-%d")
        clean_status = booking_status.strip().title()
        if clean_status in ["Confirmed", "Completed"]:
            self.booking_status = "Completed"
        elif clean_status in ["Process", "Pending"]:
            self.booking_status = "Pending"
        elif clean_status == "Cancelled":
            self.booking_status = clean_status
        else:
            raise ValueError("Unknown booking status.")

    def to_dict(self):
        return {
            "booking_id": self.booking_id,
            "customer_id": self.customer_id,
            "vehicle_plate": self.vehicle_plate,
            "service_id": self.service_id,
            "service_date": self.service_date,
            "booking_price": self.booking_price,
            "booking_status": self.booking_status
        }


class ServiceManager:
    # Service Managements, search and sort feature
    def __init__(self):
        self.FILE_NAME = VEHICLE_SERVICES_FILE
        self.services_dict = {}
        self.categories_set = set()
        self.load_from_file()

    def add_service(self, service):
        sid = service.get_service_id()
        if not validate_identifier(sid) or not service.get_service_name() or not service.get_category():
            return False, "A valid ID, service name and category are required."
        if sid in self.services_dict:
            return False, f"Service ID '{sid}' already exists."
        self.services_dict[sid] = service
        self.categories_set.add(service.get_category())
        try:
            self.save_to_file()
        except OSError:
            self.load_from_file()
            raise
        return True, f"Service '{sid}' added successfully."

    def search_services(self, query = "", category = "All"):
        results = []
        clean_query = query.strip().lower()
        for service in self.services_dict.values():
            match_query = (
                clean_query in service.get_service_id().lower() or
                clean_query in service.get_service_name().lower()
            )
            match_cat = (category == "All" or service.get_category() == category)
            if match_query and match_cat:
                results.append(service.to_tuple())
        return results

    def update_service(self, sid, new_name, new_price, new_cat, new_labour):
        sid_upper = sid.strip().upper()
        if sid_upper not in self.services_dict:
            return False, f"Service ID '{sid_upper}' not found."
        if not new_name.strip() or not new_cat.strip():
            return False, "Name and category cannot be empty."
        if not valid_amount(new_price) or not valid_amount(new_labour):
            return False, "Prices must be finite and non-negative."
        service = self.services_dict[sid_upper]
        if new_name.strip():
            service.set_service_name(new_name.strip())
        service.set_base_price(new_price)
        if new_cat.strip():
            service.set_category(new_cat.strip())
        service.set_labour_charge(new_labour)
        self.categories_set = set([s.get_category() for s in self.services_dict.values()])
        try:
            self.save_to_file()
        except OSError:
            self.load_from_file()
            raise
        return True, f"Service '{sid_upper}' updated successfully."

    def delete_service(self, sid):
        sid_upper = sid.strip().upper()
        if sid_upper in self.services_dict:
            del self.services_dict[sid_upper]
            self.categories_set = set([s.get_category() for s in self.services_dict.values()])
            try:
                self.save_to_file()
            except OSError:
                self.load_from_file()
                raise
            return True, f"Service '{sid_upper}' deleted successfully."
        return False, f"Service ID '{sid_upper}' not found."

    def sort_services_by_cost(self, ascending=True, query="", category="All"):
        matching_ids = [record[0] for record in self.search_services(query, category)]
        service_list = [service for service in self.services_dict.values()
                        if service.get_service_id() in matching_ids]
        n = len(service_list)
        for i in range(n - 1):
            for j in range(n - i - 1):
                cost_a = service_list[j].calculate_total_cost()
                cost_b = service_list[j + 1].calculate_total_cost()
                swap_needed = (cost_a > cost_b) if ascending else (cost_a < cost_b)
                if swap_needed:
                    service_list[j], service_list[j + 1] = service_list[j + 1], service_list[j]
        return [s.to_tuple() for s in service_list]


    def load_from_file(self):
        self.services_dict.clear()
        self.categories_set.clear()
        if not os.path.exists(self.FILE_NAME):
            return
        try:
            with open(self.FILE_NAME, mode="r", newline="", encoding="utf-8") as file:
                reader = csv.reader(file)
                next(reader, None)
                for row in reader:
                    if not row:
                        continue
                    if len(row) != 5:
                        raise ValueError("Invalid service catalogue row.")
                    if row[0].strip().upper() in self.services_dict:
                        raise ValueError("Duplicate service ID in catalogue.")
                    if len(row) >= 5:
                        sid, name, base_p, cat, labour = row[0], row[1], float(row[2]), row[3], float(row[4])
                        service = VehicleService(sid, name, base_p, cat, labour)
                        self.services_dict[service.get_service_id()] = service
                        self.categories_set.add(cat)
        except (IOError, OSError, ValueError, IndexError, UnicodeDecodeError) as err:
            print(f"Failed to load service data file '{self.FILE_NAME}': {err}")
            raise

    def save_to_file(self):
        try:
            with open(self.FILE_NAME + ".tmp", mode="w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["ServiceID", "ServiceName", "BasePrice", "Category", "LabourCharge"])
                for service in self.services_dict.values():
                    writer.writerow([
                        service.get_service_id(),
                        service.get_service_name(),
                        f"{service.get_base_price():.2f}",
                        service.get_category(),
                        f"{service.get_labour_charge():.2f}"
                    ])
            os.replace(self.FILE_NAME + ".tmp", self.FILE_NAME)
        except (IOError, OSError, PermissionError) as err:
            print(f"Could not save data to file '{self.FILE_NAME}': {err}")
            raise










def validate_identifier(value):
    if not value or len(value) > 30:
        return False
    for character in value:
        if character not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-":
            return False
    return True


def valid_amount(value):
    try:
        amount = float(value)
        # This also rejects NaN (which never equals itself) and infinity.
        return amount == amount and 0 <= amount <= 1000000
    except (ValueError, TypeError):
        return False


def validate_booking(booking, bookings, vehicles):
    if not validate_identifier(booking["booking_id"]):
        return False, "Use letters, digits and hyphens for the booking ID."
    for existing in bookings:
        if existing["booking_id"] == booking["booking_id"]:
            return False, "This Booking ID already exists."
    if booking["customer_id"] not in vehicles:
        return False, "Select a registered vehicle."
    vehicle = vehicles[booking["customer_id"]]
    if vehicle.get_registration_number() != booking["vehicle_plate"]:
        return False, "The plate does not match the registered vehicle."
    try:
        date = datetime.strptime(booking["service_date"], "%Y-%m-%d")
        if date.strftime("%Y-%m-%d") != booking["service_date"]:
            return False, "Enter the date as YYYY-MM-DD."
    except ValueError:
        return False, "Enter a real calendar date as YYYY-MM-DD."
    if not valid_amount(booking["booking_price"]):
        return False, "The booking subtotal must be finite and non-negative."
    if not booking["service_id"] or booking["service_id"] == "NONE":
        return False, "Choose at least one service."
    return True, ""


def generate_next_booking_id(bookings=None, reserved_ids=None):
    """Use the next numeric BK ID, starting at BK0001 for an empty system."""
    if bookings is None:
        bookings = load_bookings()
    if reserved_ids is None:
        reserved_ids = []
    identifiers = [booking["booking_id"] for booking in bookings] + list(reserved_ids)
    maximum = 0
    for identifier in identifiers:
        identifier = identifier.strip().upper()
        if identifier.startswith("BK") and identifier[2:].isdigit():
            maximum = max(maximum, int(identifier[2:]))
    return f"BK{maximum + 1:04d}"


BOOKING_FIELDS = ["booking_id", "customer_id", "vehicle_plate", "service_id", "service_date", "booking_price", "booking_status"]


def load_bookings(filepath=BOOKINGS_FILE):
    if not os.path.exists(filepath):
        legacy = os.path.splitext(filepath)[0] + ".txt"
        if not os.path.exists(legacy):
            return []
        records = []
        with open(legacy, "r", encoding="utf-8") as file:
            for line in file:
                if not line.strip() or line.startswith("#"):
                    continue
                parts = line.strip().split("|")
                if len(parts) != 7:
                    raise ValueError("Invalid booking record.")
                records.append(BookingRecord(*parts).to_dict())
        if len(set([r["booking_id"] for r in records])) != len(records):
            raise ValueError("Duplicate booking ID.")
        save_all_bookings(records, filepath)
        return records
    records = []
    with open(filepath, "r", newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != BOOKING_FIELDS:
            raise ValueError("Invalid bookings.csv header.")
        ids = set()
        for row in reader:
            if None in row or any([row.get(key) is None for key in BOOKING_FIELDS]):
                raise ValueError("Invalid booking record.")
            record = BookingRecord(*[row[key] for key in BOOKING_FIELDS]).to_dict()
            if record["booking_id"] in ids:
                raise ValueError("Duplicate booking ID.")
            ids.add(record["booking_id"])
            records.append(record)
    return records


def save_all_bookings(bookings_list, filepath=BOOKINGS_FILE):
    ids = set()
    for record in bookings_list:
        if record["booking_id"] in ids:
            raise ValueError("Duplicate booking ID.")
        ids.add(record["booking_id"])
    with open(filepath + ".tmp", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=BOOKING_FIELDS)
        writer.writeheader()
        for booking in bookings_list:
            row = booking.copy()
            row["booking_price"] = f"{float(row['booking_price']):.2f}"
            writer.writerow(row)
    os.replace(filepath + ".tmp", filepath)


def save_booking_to_file(booking, filepath=BOOKINGS_FILE):
    records = load_bookings(filepath)
    if booking["booking_id"] in [b["booking_id"] for b in records]:
        raise ValueError("This booking ID already exists.")
    records.append(booking)
    save_all_bookings(records, filepath)
