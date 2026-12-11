import os
import csv
import tkinter as tk
from tkinter import ttk, messagebox
from module2_service_booking import validate_identifier, load_bookings

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VEHICLE_REGISTRY_FILE = os.path.join(BASE_DIR, "vehicle_registry.csv")


class VehicleRecord:
    # Registered Vehicle and customer owner
    def __init__(self, vehicle_id, registration_number, vehicle_model, owner_name, owner_phone = "", owner_email = "", owner_address = ""):
        self.__vehicle_id = vehicle_id.strip().upper()
        self.__registration_number = registration_number.strip().upper().replace(" ", "")
        self.__vehicle_model = vehicle_model.strip().title()
        self.__owner_name = owner_name.strip().title()
        self.__owner_phone = owner_phone.strip()
        self.__owner_email = owner_email.strip()
        self.__owner_address = owner_address.strip()

    def get_vehicle_id(self):
        return self.__vehicle_id

    def get_registration_number(self):
        return self.__registration_number

    def get_vehicle_model(self):
        return self.__vehicle_model

    def get_owner_name(self):
        return self.__owner_name

    def get_owner_phone(self):
        return self.__owner_phone

    def get_owner_email(self):
        return self.__owner_email

    def get_owner_address(self):
        return self.__owner_address

    def set_registration_number(self, reg_num):
        if reg_num.strip():
            self.__registration_number = reg_num.strip().upper().replace(" ", "")

    def set_vehicle_model(self, model):
        if model.strip():
            self.__vehicle_model = model.strip().title()

    def set_owner_name(self, name):
        if name.strip():
            self.__owner_name = name.strip().title()

    def set_owner_phone(self, phone):
        self.__owner_phone = phone.strip()

    def set_owner_email(self, email):
        self.__owner_email = email.strip()

    def set_owner_address(self, address):
        self.__owner_address = address.strip()

    def to_tuple(self):
        return (
            self.__vehicle_id,
            self.__registration_number,
            self.__vehicle_model,
            self.__owner_name,
            self.__owner_phone,
            self.__owner_email,
            self.__owner_address
        )


class VehicleManager:
    # Manage vehicle registerations and CSV file 
    def __init__(self):
        self.FILE_NAME = VEHICLE_REGISTRY_FILE
        self.vehicles_dict = {}
        self.load_from_file()

    def generate_next_vehicle_id(self):
        max_num = 0
        for v in self.vehicles_dict.values():
            vid = v.get_vehicle_id()
            if vid.startswith("V") and vid[1:].isdigit():
                max_num = max(max_num, int(vid[1:]))
        reserved_ids = set([b["customer_id"] for b in load_bookings()])
        next_number = max_num + 1
        while f"V{next_number:04d}" in reserved_ids:
            next_number += 1
        return f"V{next_number:04d}"

    def register_vehicle(self, vehicle):
        vid = vehicle.get_vehicle_id()
        reg_num = vehicle.get_registration_number()

        if not validate_identifier(vid) or not reg_num or not vehicle.get_vehicle_model() or not vehicle.get_owner_name():
            return False, "Vehicle ID, plate, model and owner are required."
        if not reg_num.replace(" ", "").isalnum():
            return False, "The plate may contain only letters, numbers and spaces."
        if vid in self.vehicles_dict:
            return False, f"Vehicle ID '{vid}' is already registered."

        for v in self.vehicles_dict.values():
            if v.get_registration_number() == reg_num:
                return False, f"Registration number '{reg_num}' is already registered to another vehicle."

        self.vehicles_dict[vid] = vehicle
        try:
            self.save_to_file()
        except OSError:
            self.load_from_file()
            raise
        return True, f"Vehicle '{reg_num}' (ID: {vid}) registered successfully."

    def search_vehicles(self, query = ""):
        clean = query.strip().lower()
        results = []
        for v in self.vehicles_dict.values():
            if not clean or (clean in v.get_vehicle_id().lower() or
                            clean in v.get_registration_number().lower() or
                            clean in v.get_vehicle_model().lower() or
                            clean in v.get_owner_name().lower() or
                            clean in v.get_owner_phone().lower()):
                results.append(v.to_tuple())
        return results

    def update_vehicle(self, vid, reg_num, model, owner_name, owner_phone, owner_email, owner_address):
        vid_upper = vid.strip().upper()
        if vid_upper not in self.vehicles_dict:
            return False, f"Vehicle ID '{vid_upper}' not found."

        if not reg_num.strip() or not model.strip() or not owner_name.strip():
            return False, "Plate, model and owner cannot be empty."
        if not reg_num.replace(" ", "").isalnum():
            return False, "The plate may contain only letters, numbers and spaces."
        v = self.vehicles_dict[vid_upper]
        clean_reg = reg_num.strip().upper().replace(" ", "")

        for other_id, other_v in self.vehicles_dict.items():
            if other_id != vid_upper and other_v.get_registration_number() == clean_reg:
                return False, f"Registration number '{clean_reg}' is already in use by another vehicle."

        v.set_registration_number(clean_reg)
        v.set_vehicle_model(model)
        v.set_owner_name(owner_name)
        v.set_owner_phone(owner_phone)
        v.set_owner_email(owner_email)
        v.set_owner_address(owner_address)

        try:
            self.save_to_file()
        except OSError:
            self.load_from_file()
            raise
        return True, f"Vehicle '{vid_upper}' updated successfully."

    def delete_vehicle(self, vid):
        vid_upper = vid.strip().upper()
        if vid_upper in self.vehicles_dict:
            del self.vehicles_dict[vid_upper]
            try:
                self.save_to_file()
            except OSError:
                self.load_from_file()
                raise
            return True, f"Vehicle record '{vid_upper}' deleted successfully."
        return False, f"Vehicle ID '{vid_upper}' not found."

    def load_from_file(self):
        self.vehicles_dict.clear()
        if not os.path.exists(self.FILE_NAME):
            return
        try:
            with open(self.FILE_NAME, mode="r", newline="", encoding="utf-8") as file:
                reader = csv.reader(file)
                next(reader, None)
                for row in reader:
                    if not row:
                        continue
                    if len(row) < 4 or not row[0].strip() or not row[1].strip():
                        raise ValueError("Invalid vehicle registry row.")
                    if row[0].strip().upper() in self.vehicles_dict:
                        raise ValueError("Duplicate vehicle ID in registry.")
                    if len(row) >= 4:
                        vid, reg_num, model, owner = row[0], row[1], row[2], row[3]
                        phone = row[4] if len(row) >= 5 else ""
                        email = row[5] if len(row) >= 6 else ""
                        address = row[6] if len(row) >= 7 else ""
                        self.vehicles_dict[vid.upper()] = VehicleRecord(vid, reg_num, model, owner, phone, email, address)
        except (IOError, OSError, ValueError, UnicodeDecodeError) as err:
            print(f"Error loading vehicle registry file '{self.FILE_NAME}': {err}")
            raise

    def save_to_file(self):
        try:
            with open(self.FILE_NAME + ".tmp", mode="w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["VehicleID", "RegistrationNumber", "VehicleModel", "OwnerName", "OwnerPhone", "OwnerEmail", "OwnerAddress"])
                for v in self.vehicles_dict.values():
                    writer.writerow([
                        v.get_vehicle_id(),
                        v.get_registration_number(),
                        v.get_vehicle_model(),
                        v.get_owner_name(),
                        v.get_owner_phone(),
                        v.get_owner_email(),
                        v.get_owner_address()
                    ])
            os.replace(self.FILE_NAME + ".tmp", self.FILE_NAME)
        except (IOError, OSError, PermissionError) as err:
            print(f"Error saving vehicle registry file '{self.FILE_NAME}': {err}")
            raise

