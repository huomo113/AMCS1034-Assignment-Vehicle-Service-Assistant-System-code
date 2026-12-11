import os
import csv
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime

# Import Separated Modules
from module1_vehicle_registration import VehicleRecord, VehicleManager
from module2_service_booking import BaseService, VehicleService, BookingRecord, ServiceManager, load_bookings, save_booking_to_file, save_all_bookings, BOOKINGS_FILE, validate_booking, validate_identifier, valid_amount, generate_next_booking_id
from module3_maintenance_checklist import load_maintenance_records, save_maintenance_records, sync_checklist_to_booking, VEHICLE_MAINTENANCE_FILE, restore_legacy_price_breakdowns
from module4_cost_calculator import calculate_itemised_cost, export_cost_receipt_file, load_payments, get_payment_summary, record_payment
from module5_workshop_reports import generate_daily_summary_text, generate_monthly_summary_text, generate_stats_dashboard_text, export_monthly_report_file, export_report_file

# Base directory for cross-platform file access (Windows, macOS, Linux)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

LOGIN_FILE = os.path.join(BASE_DIR, "login_credentials.txt")


def validate_login_details(username, password):
    if not username or len(username) > 50 or any([character.isspace() for character in username]):
        raise ValueError("Username must contain 1 to 50 characters without spaces.")
    if not password.strip() or len(password) > 128 or any([character in password for character in "\r\n\t"]):
        raise ValueError("Password must contain 7 to 128 characters and cannot contain tabs or newlines.")

    if len(password) < 7 or not any([character.isalpha() for character in password]) or not any([character.isdigit() for character in password]):
        raise ValueError("Password must contain at least 7 characters, including both letters and numbers.")


def load_login_credentials(filepath=LOGIN_FILE):
    """Read exactly one local login record. Missing files never grant access."""
    with open(filepath, "r", newline="", encoding="utf-8") as file:
        rows = list(csv.reader(file))
    if len(rows) != 2 or rows[0] != ["username", "password"] or len(rows[1]) != 2:
        raise ValueError("The login file must have a username,password header and one login record.")
    username, password = rows[1]
    validate_login_details(username, password)
    return {"username": username, "password": password}


def authenticate_login(username, password, filepath=LOGIN_FILE):
    credentials = load_login_credentials(filepath)
    return username.strip().lower() == credentials["username"].lower() and password == credentials["password"]


def change_login_credentials(current_password, username, password, confirmation, filepath=LOGIN_FILE):
    if current_password == "":
        raise ValueError("Please enter current password before changing login credentials")
    credentials = load_login_credentials(filepath)
    if current_password != credentials["password"]:
        raise ValueError("The current password is incorrect.")
    username = username.strip()
    validate_login_details(username, password)
    if password != confirmation:
        raise ValueError("The new password and confirmation do not match.")
    with open(filepath + ".tmp", "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["username", "password"])
        writer.writerow([username, password])
    os.replace(filepath + ".tmp", filepath)
    return username


class ManageLoginWindow(tk.Toplevel):
    """Signed-in staff can update the single local login record."""
    def __init__(self, parent, on_saved):
        # Read before creating the popup so a broken file leaves no empty window.
        credentials = load_login_credentials()
        super().__init__(parent)
        self.on_saved = on_saved
        self.title("Manage Login Credentials")
        self.configure(bg="white")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.bind("<Escape>", self._cancel_event)
        form = ttk.Frame(self, padding=24)
        form.pack(fill=tk.BOTH, expand=True)
        form.columnconfigure(0, weight=1)
        ttk.Label(form, text="Manage Login Credentials", style="Heading.TLabel").grid(row=0, column=0, sticky=tk.W)
        ttk.Label(form, text="Confirm the current password to save your new login details.",
                  style="Muted.TLabel", wraplength=400).grid(row=1, column=0, sticky=tk.W, pady=(6, 18))
        self.current_password_entry = ttk.Entry(form, show="*", width=38)
        self.username_entry = ttk.Entry(form, width=38)
        self.username_entry.insert(0, credentials["username"])
        self.password_entry = ttk.Entry(form, show="*", width=38)
        self.confirmation_entry = ttk.Entry(form, show="*", width=38)
        fields = [("Current password", self.current_password_entry), ("New username", self.username_entry),
                  ("New password", self.password_entry), ("Confirm new password", self.confirmation_entry)]
        for index, field in enumerate(fields):
            label, entry = field
            row = index * 2 + 2
            ttk.Label(form, text=label).grid(row=row, column=0, sticky=tk.W, pady=(0, 5))
            entry.grid(row=row + 1, column=0, sticky=tk.EW, pady=(0, 14))
        actions = ttk.Frame(form)
        self.show_passwords_var = tk.BooleanVar(value=False)
        self.show_passwords_toggle = ttk.Checkbutton(form, text="Show passwords", variable=self.show_passwords_var,
                                                     command=self._toggle_passwords)
        self.show_passwords_toggle.grid(row=10, column=0, sticky=tk.W, pady=(0, 8))
        ttk.Label(form, text="Use at least 7 characters, including letters and numbers.",
                  style="Muted.TLabel", wraplength=400).grid(row=11, column=0, sticky=tk.W, pady=(0, 12))
        actions.grid(row=12, column=0, sticky=tk.EW, pady=(6, 0))
        ttk.Button(actions, text="Cancel", command=self.destroy).pack(side=tk.LEFT)
        self.save_button = ttk.Button(actions, text="Save login changes", command=self._save, style="Primary.TButton")
        self.save_button.pack(side=tk.RIGHT)
        self.bind("<Return>", self._save_event)
        self.current_password_entry.focus_set()

    def _toggle_passwords(self):
        mask = "" if self.show_passwords_var.get() else "*"
        for entry in [self.current_password_entry, self.password_entry, self.confirmation_entry]:
            entry.configure(show=mask)

    def _save_event(self, event):
        self._save()
        return "break"

    def _cancel_event(self, event):
        self.destroy()

    def _save(self):
        try:
            username = change_login_credentials(self.current_password_entry.get(), self.username_entry.get(),
                                                self.password_entry.get(), self.confirmation_entry.get())
        except (OSError, ValueError, csv.Error, UnicodeError) as err:
            messagebox.showerror("Login not changed", str(err), parent=self)
            return
        self.destroy()
        self.on_saved(username)
        messagebox.showinfo("Login updated", "Login credentials updated.")


def read_service_price(text, field):
    try:
        value = float(text)
    except ValueError:
        raise ValueError(field + " must be a number.")
    if not valid_amount(value):
        raise ValueError(field + " must be between RM 0 and RM 1,000,000.")
    return value


def sort_cost_rows(rows, ascending=True):
    result = list(rows)
    for index in range(len(result) - 1):
        for position in range(len(result) - index - 1):
            first = result[position][0]
            second = result[position + 1][0]
            if (ascending and first > second) or (not ascending and first < second):
                result[position], result[position + 1] = result[position + 1], result[position]
    return result


def configure_styles(root):
    """Keep one small design system for the login, forms and calendar."""
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=("Helvetica", 10))
    style.configure("TFrame", background="white")
    style.configure("TLabel", background="white", foreground="#334155")
    style.configure("TNotebook", background="#F1F5F9", borderwidth=0, tabmargins=(0, 0, 0, 8))
    style.configure("TNotebook.Tab", padding=(18, 12), background="#E2E8F0",
                    foreground="#475569", font=("Helvetica", 10, "bold"), borderwidth=0)
    style.map("TNotebook.Tab", background=[("selected", "#0F766E"), ("active", "#CCFBF1")],
              foreground=[("selected", "white"), ("active", "#115E59")],
              padding=[("selected", (18, 12))])
    style.configure("Sub.TNotebook", background="white", borderwidth=0, tabmargins=(0, 0, 0, 10))
    style.configure("Sub.TNotebook.Tab", padding=(13, 9), background="white", foreground="#64748B")
    style.map("Sub.TNotebook.Tab", background=[("selected", "#E6F5F2")],
              foreground=[("selected", "#0F766E")], padding=[("selected", (13, 9))])
    style.configure("TEntry", padding=(9, 7), bordercolor="#CBD5E1", fieldbackground="white")
    style.configure("TCombobox", padding=(9, 7), bordercolor="#CBD5E1", arrowsize=14)
    style.map("TEntry", fieldbackground=[("readonly", "#F8FAFC")])
    style.map("TCombobox", fieldbackground=[("readonly", "white")],
              foreground=[("readonly", "#0F172A")])
    style.configure("TSpinbox", padding=(6, 5), arrowsize=13)
    style.configure("TButton", padding=(13, 8), font=("Helvetica", 10, "bold"),
                    background="#E8EEF4", foreground="#334155", borderwidth=0)
    style.map("TButton", background=[("active", "#D5E0EB"), ("disabled", "#F1F5F9")],
              foreground=[("disabled", "#94A3B8")])
    for name, colour in [("Primary", "#0F766E"), ("Success", "#0F766E"), ("Danger", "#B91C1C")]:
        style.configure(name + ".TButton", background=colour, foreground="white")
        style.map(name + ".TButton", background=[("disabled", "#E2E8F0"), ("active", "#134E4A")],
                  foreground=[("disabled", "#94A3B8"), ("active", "white")])
    style.configure("Treeview", rowheight=34, font=("Helvetica", 10), background="white",
                    fieldbackground="white", foreground="#334155", borderwidth=0)
    style.configure("Treeview.Heading", font=("Helvetica", 10, "bold"), padding=(10, 11),
                    background="#EAF0F5", foreground="#475569", relief="flat")
    style.map("Treeview", background=[("selected", "#CCFBF1")], foreground=[("selected", "#134E4A")])
    style.configure("Header.TFrame", background="#102A43")
    style.configure("HeaderTitle.TLabel", background="#102A43", foreground="white",
                    font=("Helvetica", 22, "bold"))
    style.configure("HeaderDetail.TLabel", background="#102A43", foreground="#A9C5D9",
                    font=("Helvetica", 10))
    style.configure("Heading.TLabel", font=("Helvetica", 15, "bold"), foreground="#102A43")
    style.configure("Muted.TLabel", font=("Helvetica", 10), foreground="#64748B")
    style.configure("Calendar.TButton", padding=(6, 8), background="white", foreground="#334155")
    style.map("Calendar.TButton", background=[("disabled", "#F1F5F9"), ("active", "#CCFBF1")],
              foreground=[("disabled", "#B8C2CE")])
    style.configure("Selected.Calendar.TButton", background="#0F766E", foreground="white")
    style.configure("Today.Calendar.TButton", background="#E0F2FE", foreground="#075985")


    style.configure("Workspace.TFrame", background="#F1F4F8")
    style.configure("Sidebar.TFrame", background="#102A43")
    style.configure("SidebarBrand.TLabel", background="#102A43", foreground="white", font=("Helvetica", 19, "bold"))
    style.configure("SidebarMuted.TLabel", background="#102A43", foreground="#89A6BE", font=("Helvetica", 8, "bold"))
    style.configure("SidebarUser.TLabel", background="#102A43", foreground="#E2EDF5", font=("Helvetica", 11, "bold"))
    style.configure("Sidebar.TButton", background="#102A43", foreground="#C6D6E4", anchor=tk.W, padding=(10, 13), font=("Helvetica", 10, "bold"))
    style.map("Sidebar.TButton", background=[("active", "#1B3D57")], foreground=[("active", "white")])
    style.configure("SidebarActive.TButton", background="#176E69", foreground="white", anchor=tk.W, padding=(10, 13), font=("Helvetica", 10, "bold"))
    style.map("SidebarActive.TButton", background=[("active", "#16827A")], foreground=[("active", "white")])
    style.configure("Eyebrow.TLabel", background="#F1F4F8", foreground="#6B7F92", font=("Helvetica", 9, "bold"))
    style.configure("PageTitle.TLabel", background="#F1F4F8", foreground="#102A43", font=("Helvetica", 23, "bold"))
    style.configure("PageSubtitle.TLabel", background="#F1F4F8", foreground="#63758A", font=("Helvetica", 10))
    style.configure("MetricCard.TFrame", background="white", relief="flat", borderwidth=0)
    style.configure("MetricCaption.TLabel", background="white", foreground="#7B8B9D", font=("Helvetica", 8, "bold"))
    style.configure("MetricValue.TLabel", background="white", foreground="#173A53", font=("Helvetica", 20, "bold"))
    style.configure("Footer.TLabel", background="#F1F4F8", foreground="#8190A2", font=("Helvetica", 9))
    style.configure("Section.TButton", background="#E6ECF2", foreground="#617286", padding=(10, 9), font=("Helvetica", 9, "bold"))
    style.map("Section.TButton", background=[("active", "#DAE6EC")])
    style.configure("SectionActive.TButton", background="white", foreground="#0F766E", padding=(10, 9), font=("Helvetica", 9, "bold"))
    style.map("SectionActive.TButton", background=[("active", "white")])
    style.configure("Workspace.TNotebook", background="white", borderwidth=0, tabmargins=0,
                    lightcolor="white", darkcolor="white", bordercolor="white")
    style.layout("Workspace.TNotebook.Tab", [])
    style.configure("HiddenSection.TNotebook", background="white", borderwidth=0, tabmargins=0,
                    lightcolor="white", darkcolor="white", bordercolor="white")
    style.layout("HiddenSection.TNotebook.Tab", [])
    for name, background, foreground in [("Green", "#E4F5ED", "#087F5B"), ("Amber", "#FFF2D7", "#996515"),
                                          ("Red", "#FDE9EB", "#B42332"), ("Neutral", "#EDF1F5", "#64748B")]:
        style.configure(name + ".Badge.TLabel", background=background, foreground=foreground,
                        padding=(11, 7), font=("Helvetica", 10, "bold"))
    style.configure("Treeview", rowheight=36)
    style.configure("Treeview.Heading", background="#F0F4F8", foreground="#60758A", padding=(10, 12))


    style.configure("Export.TButton", background="#2563EB", foreground="white", padding=(13, 8))
    style.configure("Required.TLabel", foreground="#DC2626", background="white")
    for name in ["TButton", "Primary.TButton", "Success.TButton", "Danger.TButton", "Export.TButton",
                 "Sidebar.TButton", "SidebarActive.TButton", "Section.TButton", "SectionActive.TButton",
                 "Calendar.TButton", "Today.Calendar.TButton", "Selected.Calendar.TButton"]:
        background = style.lookup(name, "background")
        foreground = style.lookup(name, "foreground")
        style.map(name, background=[("disabled", "#E2E8F0"), ("active", background)],
                  foreground=[("disabled", "#94A3B8"), ("active", foreground)])


class NavigationButton(ttk.Button):
    def __init__(self, parent, text, target, on_select, style):
        self.target = target
        self.on_select = on_select
        super().__init__(parent, text=text, style=style, command=self._select)

    def _select(self):
        self.on_select(self.target)


class CalendarDayButton(ttk.Button):
    def __init__(self, parent, date_value, on_select, style_name):
        self.date_value = date_value
        self.on_select = on_select
        super().__init__(parent, text=str(int(date_value[-2:])), width=4,
                         command=self._select, style=style_name)

    def _select(self):
        self.on_select(self.date_value)


class DatePicker(tk.Toplevel):
    
    MONTHS = ("January", "February", "March", "April", "May", "June",
              "July", "August", "September", "October", "November", "December")

    def __init__(self, parent, selected_date, on_select, available_dates=None):
        super().__init__(parent)
        self.title("Choose a date")
        self.configure(bg="white")
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.on_select = on_select
        self.available_dates = None
        if available_dates is not None:
            self.available_dates = set(available_dates)
        self.selected_date = selected_date
        try:
            selected = datetime.strptime(selected_date, "%Y-%m-%d")
        except ValueError:
            selected = datetime.now()
        self.year = selected.year
        self.month = selected.month
        self.day_buttons = {}
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", self._close_event)
        self.columnconfigure(0, weight=1)

        title = "Service date"
        hint = "Choose the day for this service booking."
        if self.available_dates is not None:
            title = "Report date"
            hint = "Grey dates have no booking records."
        ttk.Label(self, text=title, style="Heading.TLabel").grid(row=0, column=0, sticky="w", padx=20, pady=(18, 3))
        ttk.Label(self, text=hint, style="Muted.TLabel").grid(row=1, column=0, sticky="w", padx=20, pady=(0, 14))
        navigation = ttk.Frame(self)
        navigation.grid(row=2, column=0, sticky="ew", padx=20)
        self.previous_button = ttk.Button(navigation, text="<", width=3, command=self._previous_month)
        self.previous_button.pack(side=tk.LEFT)
        self.month_choice = ttk.Combobox(navigation, values=self.MONTHS, state="readonly", width=11)
        self.month_choice.pack(side=tk.LEFT, padx=7)
        self.month_choice.bind("<<ComboboxSelected>>", self._month_event)
        self.year_choice = ttk.Spinbox(navigation, from_=1, to=9999, width=6, command=self._jump_to_month)
        self.year_choice.pack(side=tk.LEFT, padx=(0, 7))
        self.year_choice.bind("<Return>", self._month_event)
        self.year_choice.bind("<FocusOut>", self._month_event)
        self.next_button = ttk.Button(navigation, text=">", width=3, command=self._next_month)
        self.next_button.pack(side=tk.RIGHT)
        self.days_frame = ttk.Frame(self)
        self.days_frame.grid(row=3, column=0, sticky="ew", padx=20, pady=14)
        self.month_hint = ttk.Label(self, text="", style="Muted.TLabel")
        self.month_hint.grid(row=4, column=0, sticky="w", padx=20, pady=(0, 8))
        self.today_button = ttk.Button(self, text="Today", command=self._select_today)
        self.today_button.grid(row=5, column=0, sticky="w", padx=20, pady=(0, 18))
        ttk.Button(self, text="Close", command=self.destroy).grid(row=5, column=0, sticky="e", padx=20, pady=(0, 18))
        self._draw_month()
        self.update_idletasks()
        x = parent.winfo_rootx() + 20
        y = parent.winfo_rooty() + 60
        x = max(0, min(x, self.winfo_screenwidth() - self.winfo_reqwidth() - 20))
        y = max(0, min(y, self.winfo_screenheight() - self.winfo_reqheight() - 60))
        self.geometry("+" + str(x) + "+" + str(y))
        self.grab_set()
        self.focus_set()

    def _close_event(self, event):
        self.destroy()

    def _is_available(self, date_value):
        return self.available_dates is None or date_value in self.available_dates

    def _choose_date(self, date_value):
        # Validate again so unable to select unavailable dates
        try:
            date = datetime.strptime(date_value, "%Y-%m-%d")
        except ValueError:
            return
        if date.strftime("%Y-%m-%d") != date_value or not self._is_available(date_value):
            return
        self.on_select(date_value)
        self.destroy()

    def _select_today(self):
        self._choose_date(datetime.now().strftime("%Y-%m-%d"))

    def _month_event(self, event):
        self._jump_to_month()

    def _jump_to_month(self):
        try:
            year = int(self.year_choice.get())
            if not 1 <= year <= 9999:
                raise ValueError("Invalid year")
            month = self.MONTHS.index(self.month_choice.get()) + 1
        except ValueError:
            self.year_choice.set(str(self.year))
            return
        self.year = year
        self.month = month
        self._draw_month()

    def _previous_month(self):
        if self.month == 1:
            if self.year == 1:
                return
            self.year -= 1
            self.month = 12
        else:
            self.month -= 1
        self._draw_month()

    def _next_month(self):
        if self.month == 12:
            if self.year == 9999:
                return
            self.year += 1
            self.month = 1
        else:
            self.month += 1
        self._draw_month()

    def _draw_month(self):
        self.month_choice.set(self.MONTHS[self.month - 1])
        self.year_choice.set(str(self.year))
        for widget in self.days_frame.winfo_children():
            widget.destroy()
        self.day_buttons = {}
        for column, label in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")):
            ttk.Label(self.days_frame, text=label, style="Muted.TLabel", anchor="center").grid(
                row=0, column=column, sticky="ew", pady=(0, 8))
            self.days_frame.columnconfigure(column, weight=1)
        days_in_month = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        if self.year % 400 == 0 or (self.year % 4 == 0 and self.year % 100 != 0):
            days_in_month[1] = 29
        first_weekday = datetime(self.year, self.month, 1).weekday()
        today = datetime.now().strftime("%Y-%m-%d")
        available_count = 0
        for day in range(1, days_in_month[self.month - 1] + 1):
            date_value = f"{self.year:04d}-{self.month:02d}-{day:02d}"
            style_name = "Calendar.TButton"
            if date_value == today:
                style_name = "Today.Calendar.TButton"
            if date_value == self.selected_date:
                style_name = "Selected.Calendar.TButton"
            button = CalendarDayButton(self.days_frame, date_value, self._choose_date, style_name)
            if not self._is_available(date_value):
                button.state(["disabled"])
            else:
                available_count += 1
            cell = first_weekday + day - 1
            button.grid(row=cell // 7 + 1, column=cell % 7, sticky="ew", padx=2, pady=2)
            self.day_buttons[date_value] = button
        # Keep a six-week area so changing months does not resize the popup.
        for row in range(1, 7):
            self.days_frame.rowconfigure(row, minsize=38)
        self.previous_button.state(["!disabled"])
        self.next_button.state(["!disabled"])
        if self.year == 1 and self.month == 1:
            self.previous_button.state(["disabled"])
        if self.year == 9999 and self.month == 12:
            self.next_button.state(["disabled"])
        self.today_button.state(["!disabled"] if self._is_available(today) else ["disabled"])
        if self.available_dates is not None:
            text = f"{available_count} date(s) with reports this month"
            if not available_count:
                text = "No reports available in this month."
            self.month_hint.configure(text=text)
        else:
            self.month_hint.configure(text="Selected: " + (self.selected_date or "Choose a day"))


class PaymentWindow(tk.Toplevel):
    # Staff records cash received or a separately verified QR transfer
    def __init__(self, parent, booking_id, on_recorded):
        super().__init__(parent)
        self.booking_id = booking_id
        self.on_recorded = on_recorded
        self.title("Pay booking " + booking_id)
        self.configure(bg="white")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        booking = None
        for item in load_bookings():
            if item["booking_id"] == booking_id:
                booking = item
                break
        self.balance = get_payment_summary(booking)["balance"]
        body = ttk.Frame(self, padding=24)
        self.body = body
        body.pack(fill=tk.BOTH, expand=True)
        ttk.Label(body, text="Payment for " + booking_id, style="Heading.TLabel").pack(anchor=tk.W)
        ttk.Label(body, text=f"Outstanding balance: RM {self.balance:.2f}", style="Muted.TLabel").pack(anchor=tk.W, pady=(7, 20))
        ttk.Label(body, text="Pay with Cash", font=("Helvetica", 11, "bold")).pack(anchor=tk.W)
        ttk.Label(body, text="Cash received (RM)").pack(anchor=tk.W, pady=(12, 6))
        self.cash_entry = ttk.Entry(body, width=32)
        self.cash_entry.insert(0, f"{self.balance:.2f}")
        self.cash_entry.pack(fill=tk.X)
        self.cash_entry.bind("<Return>", self._cash_event)
        ttk.Label(body, text="Partial payments are accepted. Extra cash is returned as change.",
                  wraplength=390, style="Muted.TLabel").pack(anchor=tk.W, pady=(8, 12))
        self.cash_error_label = ttk.Label(body, text="", foreground="#B42332", wraplength=390)
        self.cash_error_label.pack(anchor=tk.W, pady=(0, 8))
        self.cash_button = ttk.Button(body, text="Record cash payment", command=self._cash, style="Primary.TButton")
        self.cash_button.pack(fill=tk.X)
        ttk.Separator(body).pack(fill=tk.X, pady=20)
        self.qr_button = ttk.Button(body, text="Pay with QR code", command=self._open_qr)
        self.qr_button.pack(fill=tk.X)
        ttk.Button(body, text="Close", command=self.destroy).pack(anchor=tk.CENTER, pady=(18, 0))
        self.cash_entry.focus_set()

    def _cash_event(self, event):
        self._cash()

    def _cash(self):
        self._submit("Cash", self.cash_entry.get(), self)

    def _open_qr(self):
        if hasattr(self, "qr_window") and self.qr_window.winfo_exists():
            self.qr_window.lift()
            return
        image_path = os.path.join(BASE_DIR, "assets", "payment_qr.png")
        try:
            image = tk.PhotoImage(file=image_path)
        except tk.TclError:
            self.cash_error_label.configure(text="QR image unavailable. Check assets/payment_qr.png.")
            return
        self.qr_window = tk.Toplevel(self)
        self.qr_window.title("Pay with QR code")
        self.qr_window.configure(bg="white")
        self.qr_window.resizable(False, False)
        self.qr_window.transient(self)
        self.qr_window.grab_set()
        self.qr_window.protocol("WM_DELETE_WINDOW", self._close_qr)
        body = ttk.Frame(self.qr_window, padding=18)
        body.pack()
        ttk.Label(body, text="Pay with QR code", style="Heading.TLabel").pack(anchor=tk.W)
        factor = 1
        maximum_height = max(200, min(420, self.winfo_screenheight() - 320))
        while image.height() / factor > maximum_height:
            factor += 1
        self.qr_image = image.subsample(factor, factor)
        ttk.Label(body, image=self.qr_image).pack(pady=12)
        ttk.Label(body, text="Confirmed amount received (RM)").pack(anchor=tk.W)
        self.qr_amount_entry = ttk.Entry(body, width=34)
        self.qr_amount_entry.insert(0, f"{self.balance:.2f}")
        self.qr_amount_entry.pack(fill=tk.X, pady=(6, 10))
        self.qr_verified_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(body, text="I have verified this transfer was received", variable=self.qr_verified_var).pack(anchor=tk.W, pady=(0, 8))
        self.qr_error_label = ttk.Label(body, text="", foreground="#B42332", wraplength=350)
        self.qr_error_label.pack(anchor=tk.W, pady=(0, 8))
        ttk.Button(body, text="Confirm QR payment received", command=self._confirm_qr,
                   style="Primary.TButton").pack(fill=tk.X)
        ttk.Button(body, text="Close", command=self._close_qr).pack(anchor=tk.CENTER, pady=(12, 0))

    def _close_qr(self):
        self.qr_window.destroy()
        self.grab_set()

    def _confirm_qr(self):
        self._submit("QR", self.qr_amount_entry.get(), self.qr_window)

    def _submit(self, method, amount, parent):
        error_label = self.qr_error_label if method == "QR" else self.cash_error_label
        if method == "QR" and not self.qr_verified_var.get():
            error_label.configure(text="Verify that the transfer was received.")
            return
        try:
            payment = record_payment(self.booking_id, amount, method)
        except (ValueError, OSError) as err:
            error_label.configure(text=str(err))
            return
        if hasattr(self, "qr_window") and self.qr_window.winfo_exists():
            self.qr_window.destroy()
        self.grab_set()
        self._show_result(payment)
        self.on_recorded()

    def _show_result(self, payment):
        width = self.winfo_width()
        height = self.winfo_height()
        for widget in self.body.winfo_children():
            widget.destroy()
        booking = None
        for item in load_bookings():
            if item["booking_id"] == self.booking_id:
                booking = item
                break
        summary = get_payment_summary(booking)
        ttk.Label(self.body, text="Payment recorded", style="Heading.TLabel").pack(pady=(6, 20))
        ttk.Label(self.body, text=f"Amount paid: RM {payment['amount']:.2f}", font=("Helvetica", 13, "bold")).pack(pady=6)
        if payment["method"] == "Cash":
            ttk.Label(self.body, text=f"Change: RM {payment['change']:.2f}").pack(pady=6)
        ttk.Label(self.body, text=f"Outstanding: RM {summary['balance']:.2f}").pack(pady=6)
        ttk.Label(self.body, text=summary["status"], style="Green.Badge.TLabel" if summary["status"] == "Paid" else "Amber.Badge.TLabel").pack(pady=(10, 20))
        self.result_close_button = ttk.Button(self.body, text="Close", command=self.destroy)
        self.result_close_button.pack(anchor=tk.CENTER, pady=(10, 0))
        if width > 1:
            self.geometry(str(width) + "x" + str(height))


class LoginWindow:
    # Login Page before Main UI
    def __init__(self, root):
        self.root = root
        self.root.title("Vehicle Service - Sign in | Version 7")
        self.root.geometry("620x590")
        self.root.minsize(580, 560)
        self.root.configure(bg="#F1F4F8")
        self.root.resizable(True, True)
        self._configure_style()
        self.root.bind("<Return>", self._handle_login_event)
        outside = ttk.Frame(self.root, style="Workspace.TFrame", padding=24)
        outside.pack(fill=tk.BOTH, expand=True)
        brand = ttk.Frame(outside, style="Sidebar.TFrame", padding=(24, 20))
        brand.pack(fill=tk.X)
        ttk.Label(brand, text="Vehicle Service", style="SidebarBrand.TLabel").pack(anchor=tk.W)
        ttk.Label(brand, text="YOUR WORKSHOP, IN ONE PLACE", style="SidebarMuted.TLabel").pack(anchor=tk.W, pady=(7, 0))
        form = ttk.Frame(outside, padding=(24, 22))
        form.pack(fill=tk.BOTH, expand=True, pady=(14, 0))
        form.columnconfigure(0, weight=1)
        ttk.Label(form, text="Welcome back", style="Heading.TLabel").grid(row=0, column=0, sticky=tk.W)
        ttk.Label(form, text="Sign in to your workshop workspace.", style="Muted.TLabel").grid(row=1, column=0, sticky=tk.W, pady=(6, 20))
        ttk.Label(form, text="Username").grid(row=2, column=0, sticky=tk.W, pady=(0, 6))
        self.entry_user = ttk.Entry(form, width=34)
        self.entry_user.grid(row=3, column=0, sticky=tk.EW, pady=(0, 16))
        ttk.Label(form, text="Password").grid(row=4, column=0, sticky=tk.W, pady=(0, 6))
        self.entry_pass = ttk.Entry(form, show="*", width=34)
        self.entry_pass.grid(row=5, column=0, sticky=tk.EW, pady=(0, 20))
        actions = ttk.Frame(form)
        self.show_password_var = tk.BooleanVar(value=False)
        self.show_password_toggle = ttk.Checkbutton(form, text="Show password", variable=self.show_password_var,
                                                    command=self._toggle_password)
        self.show_password_toggle.grid(row=6, column=0, sticky=tk.W, pady=(0, 16))
        actions.grid(row=7, column=0, sticky=tk.EW)
        ttk.Button(actions, text="Sign in", command=self._handle_login, style="Primary.TButton").pack(side=tk.RIGHT)
        self.entry_user.focus_set()

    def _toggle_password(self):
        self.entry_pass.configure(show="" if self.show_password_var.get() else "*")

    def _configure_style(self):
        configure_styles(self.root)

    def _handle_login_event(self, event):
        self._handle_login()

    def _handle_login(self):
        username = self.entry_user.get().strip()
        password = self.entry_pass.get()
        try:
            valid = authenticate_login(username, password)
            credentials = load_login_credentials() if valid else None
        except (OSError, ValueError, csv.Error, UnicodeError):
            messagebox.showerror("Login unavailable", "The login file is missing, unreadable or invalid. Check login_credentials.txt beside main_app.py.")
            return
        if valid:
            self.root.unbind("<Return>")
            for widget in self.root.winfo_children():
                widget.destroy()
            self.root.app = VehicleServiceApp(self.root, credentials["username"])
        else:
            self.entry_pass.delete(0, tk.END)
            self.entry_pass.focus_set()
            messagebox.showerror("Login Failed", "Invalid username or password. Please try again.")


class VehicleServiceApp:
    #Integrated Tkinter GUI Interface
    def __init__(self, root, username=None):
        self.root = root
        configure_styles(self.root)
        self.logged_in_username = load_login_credentials()["username"] if username is None else username
        self.root.title("Vehicle Service Assistant System")
        self.root.geometry("1400x900")
        self.root.minsize(1120, 760)
        self.root.resizable(True, True)
        self.root.configure(bg="#F1F4F8")

        # Managers
        self.vehicle_manager = VehicleManager()
        self.service_manager = ServiceManager()

        self.maintenance_file = VEHICLE_MAINTENANCE_FILE
        self.maintenance_records = {}
        self._load_maintenance_records()
        self._import_legacy_checklists()

        self.selected_booking_services = []

        self._build_workspace()

        self._build_module1_tab()
        self._build_module2_tab()
        self._build_module3_tab()
        self._build_module4_tab()
        self._build_module5_tab()
        self._polish_widgets(self.root)
        self.entry_v_search.bind("<Return>", self._search_vehicles_event)
        self.entry_b_search.bind("<Return>", self._search_bookings_event)
        self.notebook.bind("<<NotebookTabChanged>>", self._tab_changed)
        self._gui_daily_summary()
        self._update_workspace_summary()
        self.mod1_subnotebook.bind("<<NotebookTabChanged>>", self._section_changed)
        self.mod2_subnotebook.bind("<<NotebookTabChanged>>", self._section_changed)
        self._refresh_navigation()

    def _build_workspace(self):
        self.sidebar_compact = False
        self.sidebar = ttk.Frame(self.root, style="Sidebar.TFrame", width=208, padding=(14, 22))
        self.sidebar.pack(side=tk.LEFT, fill=tk.Y)
        self.sidebar.pack_propagate(False)
        self.brand_label = ttk.Label(self.sidebar, text="VEHICLE\nSERVICE", style="SidebarBrand.TLabel")
        self.brand_label.pack(anchor=tk.W, padx=10)
        self.sidebar_caption = ttk.Label(self.sidebar, text="WORKSHOP WORKSPACE", style="SidebarMuted.TLabel")
        self.sidebar_caption.pack(anchor=tk.W, padx=10, pady=(8, 32))
        self.module_buttons = []
        names = ["01  Vehicles", "02  Bookings & services", "03  Maintenance", "04  Costs & payments", "05  Reports"]
        for index, name in enumerate(names):
            button = NavigationButton(self.sidebar, name, index, self._select_module, "Sidebar.TButton")
            button.pack(fill=tk.X, pady=4)
            self.module_buttons.append(button)
        account = ttk.Frame(self.sidebar, style="Sidebar.TFrame")
        account.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Label(account, text="SIGNED IN", style="SidebarMuted.TLabel").pack(anchor=tk.W, padx=10)
        self.sidebar_username = ttk.Label(account, text=self.logged_in_username, style="SidebarUser.TLabel", wraplength=170)
        self.sidebar_username.pack(anchor=tk.W, padx=10, pady=(7, 14))
        self.manage_login_button = ttk.Button(account, text="Manage Login", command=self._open_manage_login, style="Sidebar.TButton")
        self.manage_login_button.pack(fill=tk.X)
        self.logout_button = ttk.Button(account, text="Logout", command=self._logout, style="Sidebar.TButton")
        self.logout_button.pack(fill=tk.X, pady=(4, 0))

        self.workspace = ttk.Frame(self.root, style="Workspace.TFrame")
        self.workspace.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        header = ttk.Frame(self.workspace, style="Workspace.TFrame", padding=(24, 22, 24, 14))
        header.pack(fill=tk.X)
        self.page_eyebrow = ttk.Label(header, text="WORKSPACE / VEHICLES", style="Eyebrow.TLabel")
        self.page_eyebrow.pack(anchor=tk.W)
        self.page_heading = ttk.Label(header, text="Register a vehicle", style="PageTitle.TLabel")
        self.page_heading.pack(anchor=tk.W, pady=(6, 4))
        self.page_subtitle = ttk.Label(header, text="", style="PageSubtitle.TLabel")
        self.page_subtitle.pack(anchor=tk.W)
        self.metrics = ttk.Frame(self.workspace, style="Workspace.TFrame", padding=(24, 0, 24, 16))
        self.metrics.pack(fill=tk.X)
        self.metric_values = []
        for column, caption in enumerate(["REGISTERED VEHICLES", "PENDING SERVICES", "OUTSTANDING PAYMENTS"]):
            self.metrics.columnconfigure(column, weight=1, uniform="metrics")
            card = tk.Frame(self.metrics, bg="white", padx=16, pady=12)
            card.grid(row=0, column=column, sticky=tk.EW, padx=(0 if column == 0 else 10, 0))
            tk.Label(card, text=caption, bg="white", fg="#7B8B9D", font=("Helvetica", 8, "bold")).pack(anchor=tk.W)
            value = tk.Label(card, text="0", bg="white", fg="#173A53", font=("Helvetica", 20, "bold"))
            value.pack(anchor=tk.W, pady=(6, 0))
            self.metric_values.append(value)
        self.section_navigation = ttk.Frame(self.workspace, style="Workspace.TFrame", padding=(24, 0, 24, 12))
        self.section_navigation.pack(fill=tk.X)
        self.section_buttons = []
        self.navigation_module = None
        self.notebook = ttk.Notebook(self.workspace, style="Workspace.TNotebook")
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=24, pady=(0, 12))
        self.root.bind("<Configure>", self._resize_workspace)

    def _resize_workspace(self, event):
        if event.widget != self.root:
            return
        compact = self.root.winfo_width() < 1280
        if compact == self.sidebar_compact:
            return
        self.sidebar_compact = compact
        self.sidebar.configure(width=112 if compact else 208, padding=(8 if compact else 14, 22))
        self.brand_label.configure(text="VS" if compact else "VEHICLE\nSERVICE")
        self.sidebar_caption.configure(text="MENU" if compact else "WORKSHOP WORKSPACE")
        self.sidebar_username.configure(wraplength=80 if compact else 170)
        self.manage_login_button.configure(text="Manage Login")
        names = (["Vehicles", "Bookings", "Tasks", "Payments", "Reports"] if compact else
                 ["01  Vehicles", "02  Bookings & services", "03  Maintenance", "04  Costs & payments", "05  Reports"])
        for button, name in zip(self.module_buttons, names):
            button.configure(text=name)

    def _select_module(self, index):
        self.notebook.select(index)
        self._refresh_navigation()

    def _select_section(self, index):
        module = self.notebook.index(self.notebook.select())
        if module == 0:
            self.mod1_subnotebook.select(index)
        elif module == 1:
            self.mod2_subnotebook.select(index)
        self._refresh_navigation()

    def _section_changed(self, event):
        self._refresh_navigation()

    def _refresh_navigation(self):
        if not hasattr(self, "module_buttons") or not self.notebook.tabs():
            return
        module = self.notebook.index(self.notebook.select())
        for index, button in enumerate(self.module_buttons):
            button.configure(style="SidebarActive.TButton" if module == index else "Sidebar.TButton")
        subnotebook = None
        if module == 0:
            subnotebook = self.mod1_subnotebook
        elif module == 1:
            subnotebook = self.mod2_subnotebook
        if self.navigation_module != module:
            for button in self.section_buttons:
                button.destroy()
            self.section_buttons = []
            if subnotebook:
                for index, tab in enumerate(subnotebook.tabs()):
                    name = subnotebook.tab(tab, "text")
                    button = NavigationButton(self.section_navigation, name, index, self._select_section, "Section.TButton")
                    button.pack(side=tk.LEFT, padx=(0, 5))
                    self.section_buttons.append(button)
            self.navigation_module = module
        names = ["VEHICLES", "BOOKINGS & SERVICES", "MAINTENANCE", "COSTS & PAYMENTS", "REPORTS"]
        headings = ["Vehicles", "Bookings & services", "Keep every service on track", "Service charges & payments", "Workshop reports"]
        descriptions = ["Customer and vehicle details, organised in one place.",
                        "Create bookings, manage jobs and maintain your service catalogue.",
                        "Update individual tasks and follow the progress of each booking.",
                        "Review service charges, record payments and issue paid receipts.",
                        "Review work activity, money received and remaining balances."]
        if subnotebook:
            selected = subnotebook.index(subnotebook.select())
            for index, button in enumerate(self.section_buttons):
                button.configure(style="SectionActive.TButton" if selected == index else "Section.TButton")
            headings[module] = subnotebook.tab(subnotebook.select(), "text")
        self.page_eyebrow.configure(text="WORKSPACE  /  " + names[module])
        self.page_heading.configure(text=headings[module])
        self.page_subtitle.configure(text=descriptions[module])
        self._colour_tables()

    def _colour_tables(self):
        for name in ["tree_vehicles", "tree", "tree_bookings", "checklist_tree", "cost_tree"]:
            if not hasattr(self, name):
                continue
            tree = getattr(self, name)
            tree.tag_configure("stripe", background="#F6F8FB")
            tree.tag_configure("plain", background="white")
            tree.tag_configure("pending", foreground="#996515")
            tree.tag_configure("completed", foreground="#087F5B")
            tree.tag_configure("cancelled", foreground="#B42332")
            for index, row in enumerate(tree.get_children()):
                values = tree.item(row)["values"]
                tags = ["stripe" if index % 2 else "plain"]
                for value in values:
                    if str(value) in ["Pending", "Completed", "Cancelled"]:
                        tags.append(str(value).lower())
                tree.item(row, tags=tags)

   # Vehicle Registeration
    def _logout(self):
        self.root.unbind("<Configure>")
        self.root.unbind("<Return>")
        for widget in self.root.winfo_children():
            widget.destroy()
        self.root.app = None
        self.root.login_window = LoginWindow(self.root)

    def _open_manage_login(self):
        if hasattr(self, "manage_login_window") and self.manage_login_window.winfo_exists():
            self.manage_login_window.lift()
            return
        try:
            self.manage_login_window = ManageLoginWindow(self.root, self._login_saved)
        except (OSError, ValueError, csv.Error, UnicodeError):
            messagebox.showerror("Login unavailable", "The login file is missing, unreadable or invalid. Check login_credentials.txt.")

    def _login_saved(self, username):
        self.logged_in_username = username
        self.sidebar_username.configure(text=username)

    def _import_legacy_checklists(self):
        changed = False
        for booking in load_bookings():
            bid = booking["booking_id"]
            if bid in self.maintenance_records:
                continue
            code = booking["service_id"]
            service = self.service_manager.services_dict.get(code)
            name = "Imported service bundle: " + code
            if service:
                name = service.get_service_name()
            self.maintenance_records[bid] = [{
                "service_id": code, "service_name": name,
                "category": "Imported total; original price split unavailable",
                "base_price": booking["booking_price"], "labour_charge": 0.0,
                "completed": booking["booking_status"] == "Completed",
                "timestamp": "Imported (original task time unavailable)"}]
            changed = True
        repaired = restore_legacy_price_breakdowns(self.maintenance_records, self.service_manager.services_dict)
        if changed or repaired:
            self._save_maintenance_records()

    def _sort_ascending(self):
        self._trigger_sort("ASC")

    def _sort_descending(self):
        self._trigger_sort("DESC")

    def _checklist_selected(self, event):
        self._refresh_checklist()

    def _cost_selected(self, event):
        self._refresh_cost_calculator()

    def _complete_task(self):
        self._set_task_status(True)

    def _reopen_task(self):
        self._set_task_status(False)

    def _search_vehicles_event(self, event):
        self._refresh_vehicle_table()

    def _search_bookings_event(self, event):
        self._refresh_bookings_table()

    def _update_workspace_summary(self):
        if not hasattr(self, "metric_values"):
            return
        bookings = load_bookings()
        payments = load_payments()
        pending = 0
        for booking in bookings:
            if booking["booking_status"] == "Cancelled":
                continue
            records = self.maintenance_records.get(booking["booking_id"], [])
            pending += len([record for record in records if not record["completed"]]) if records else (1 if booking["booking_status"] == "Pending" else 0)
        balance_cents = sum([int(round(get_payment_summary(b, payments)["balance"] * 100))
                             for b in bookings if b["booking_status"] != "Cancelled"])
        for label, value in zip(self.metric_values, [str(len(self.vehicle_manager.vehicles_dict)), str(pending), f"RM {balance_cents / 100:,.2f}"]):
            label.configure(text=value)

    def _tab_changed(self, event):
        self._refresh_service_choices()
        self._refresh_checklist_booking_choices()
        self._refresh_checklist()
        self._refresh_cost_booking_choices()
        self._refresh_report_date_choices()
        self._update_workspace_summary()
        self._refresh_navigation()

    def _polish_widgets(self, parent):
        # Traverse nested frames so all modules use the same visual rules
        for widget in parent.winfo_children():
            self._polish_widgets(widget)
            if isinstance(widget, tk.Button):
                widget.configure(relief="flat", borderwidth=0, cursor="hand2", pady=7,
                                 highlightthickness=0, activebackground=widget.cget("bg"), activeforeground=widget.cget("fg"))
            elif isinstance(widget, ttk.Button):
                widget.configure(cursor="hand2")
            elif isinstance(widget, tk.LabelFrame):
                widget.configure(bg="white", fg="#102A43", relief="flat", borderwidth=0,
                                 font=("Helvetica", 11, "bold"), highlightthickness=1,
                                 highlightbackground="#E2E8F0", highlightcolor="#E2E8F0")
            elif isinstance(widget, tk.Frame):
                if widget.cget("bg") not in ["#1E3A8A"]:
                    widget.configure(bg="white")
            elif isinstance(widget, tk.Label):
                if widget.cget("bg") != "#1E3A8A":
                    foreground = str(widget.cget("fg"))
                    if not foreground.startswith("#"):
                        foreground = "#334155"
                    widget.configure(bg="white", fg=foreground)
            elif isinstance(widget, tk.Listbox):
                widget.configure(bg="#F8FAFC", fg="#334155", selectbackground="#CCFBF1",
                                 selectforeground="#134E4A", relief="flat", borderwidth=0,
                                 highlightthickness=1, highlightbackground="#E2E8F0")
            elif isinstance(widget, tk.Text):
                widget.configure(bg="#F8FAFC", fg="#334155", insertbackground="#334155")
            elif isinstance(widget, ttk.Treeview):
                # Pack scrollbars alongside each table, preserving action panels below.
                widget.configure(selectmode="browse")
                table_frame = ttk.Frame(parent)
                table_frame.pack(before=widget, fill=tk.BOTH, expand=True, padx=10, pady=6)
                widget.pack_forget()
                vertical = ttk.Scrollbar(table_frame, orient="vertical", command=widget.yview)
                horizontal = ttk.Scrollbar(table_frame, orient="horizontal", command=widget.xview)
                widget.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
                vertical.pack(side=tk.RIGHT, fill=tk.Y)
                horizontal.pack(side=tk.BOTTOM, fill=tk.X)
                table_frame.configure(height=220)
                table_frame.pack_propagate(False)
                widget.pack(in_=table_frame, fill=tk.BOTH, expand=True)
                # The table is a sibling of its packing frame; raise it above that frame.
                widget.lift()

    def _build_module1_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="1. Vehicles")

        self.mod1_subnotebook = ttk.Notebook(tab, style="HiddenSection.TNotebook")
        self.mod1_subnotebook.pack(fill=tk.BOTH, expand=True)

        self._build_subtab_register_vehicle()
        self._build_subtab_search_vehicle()
        self._build_subtab_update_vehicle()

    def _build_subtab_register_vehicle(self):
        subtab = ttk.Frame(self.mod1_subnotebook, padding=(18, 12))
        self.mod1_subnotebook.add(subtab, text="Register New Vehicle")
        top = ttk.Frame(subtab)
        top.pack(fill=tk.X)
        top.columnconfigure(0, weight=1, uniform="registration")
        top.columnconfigure(1, minsize=28)
        top.columnconfigure(2, weight=1, uniform="registration")
        self.entry_v_auto_id = ttk.Entry(top, width=26)
        self.entry_v_auto_id.insert(0, self.vehicle_manager.generate_next_vehicle_id())
        self.entry_v_auto_id.configure(state="readonly")
        self.entry_v_plate = ttk.Entry(top, width=26)
        self.entry_v_model = ttk.Entry(top, width=26)
        self.entry_v_owner = ttk.Entry(top, width=26)
        self.entry_v_contact = ttk.Entry(top, width=26)
        self.entry_v_email = ttk.Entry(top, width=26)
        fields = [("Vehicle ID  /  generated automatically", self.entry_v_auto_id, 0, 0),
                  ("Registration number *", self.entry_v_plate, 0, 2),
                  ("Vehicle model *", self.entry_v_model, 2, 0),
                  ("Owner name *", self.entry_v_owner, 2, 2),
                  ("Phone number", self.entry_v_contact, 4, 0),
                  ("Email address", self.entry_v_email, 4, 2)]
        for label, entry, row, column in fields:
            field_label = ttk.Frame(top)
            field_label.grid(row=row, column=column, sticky=tk.W, pady=(0, 6))
            ttk.Label(field_label, text=label.replace(" *", "")).pack(side=tk.LEFT)
            if label.endswith("*"):
                ttk.Label(field_label, text=" *", style="Required.TLabel").pack(side=tk.LEFT)
            entry.grid(row=row + 1, column=column, sticky=tk.EW, pady=(0, 18))
        ttk.Label(top, text="Owner address").grid(row=6, column=0, sticky=tk.W, pady=(0, 6))
        self.entry_v_address = ttk.Entry(top)
        self.entry_v_address.grid(row=7, column=0, columnspan=3, sticky=tk.EW, pady=(0, 20))
        ttk.Button(top, text="Register vehicle", style="Primary.TButton",
                   command=self._handle_register_vehicle).grid(row=8, column=2, sticky=tk.E)

    def _handle_register_vehicle(self):
        vid = self.entry_v_auto_id.get().strip().upper()
        plate = self.entry_v_plate.get().strip().upper()
        model = self.entry_v_model.get().strip()
        owner = self.entry_v_owner.get().strip()
        phone = self.entry_v_contact.get().strip()
        email = self.entry_v_email.get().strip()
        address = self.entry_v_address.get().strip()

        if not plate or not model or not owner:
            messagebox.showwarning("Input Error", "Enter the plate, model and owner name.")
            return

        vehicle = VehicleRecord(vid, plate, model, owner, phone, email, address)
        success, msg = self.vehicle_manager.register_vehicle(vehicle)
        if success:
            messagebox.showinfo("Success", msg)
            self.entry_v_plate.delete(0, tk.END)
            self.entry_v_model.delete(0, tk.END)
            self.entry_v_owner.delete(0, tk.END)
            self.entry_v_contact.delete(0, tk.END)
            self.entry_v_email.delete(0, tk.END)
            self.entry_v_address.delete(0, tk.END)

            self.entry_v_auto_id.configure(state="normal")
            self.entry_v_auto_id.delete(0, tk.END)
            self.entry_v_auto_id.insert(0, self.vehicle_manager.generate_next_vehicle_id())
            self.entry_v_auto_id.configure(state="readonly")

            self._refresh_vehicle_table()
            self._refresh_booking_vehicle_choices()
        else:
            messagebox.showerror("Registration Error", msg)

    def _build_subtab_search_vehicle(self):
        subtab = ttk.Frame(self.mod1_subnotebook)
        self.mod1_subnotebook.add(subtab, text="Search & Display Vehicles")

        filter_frame = tk.Frame(subtab, padx=10, pady=10)
        filter_frame.pack(fill=tk.X)

        tk.Label(filter_frame, text="Search Vehicle ID / Plate / Owner:", font=("Helvetica", 10)).pack(side=tk.LEFT, padx=5)
        self.entry_v_search = ttk.Entry(filter_frame, width=25)
        self.entry_v_search.pack(side=tk.LEFT, padx=5)

        btn_v_search = ttk.Button(filter_frame, text='Search Registry', command=self._refresh_vehicle_table, style='Success.TButton')
        btn_v_search.pack(side=tk.LEFT, padx=(5, 8))
        self.vehicle_edit_button = ttk.Button(filter_frame, text="Update / Delete", command=self._edit_selected_vehicle, state="disabled")
        self.vehicle_edit_button.pack(side=tk.LEFT, padx=(0, 5))

        columns = ("Vehicle ID", "Plate No", "Vehicle Model", "Owner Name", "Phone", "Email", "Address")
        self.tree_vehicles = ttk.Treeview(subtab, columns=columns, show="headings", height=14)
        widths = {"Vehicle ID": 90, "Plate No": 110, "Vehicle Model": 150, "Owner Name": 160, "Phone": 120, "Email": 160, "Address": 180}
        for col in columns:
            self.tree_vehicles.heading(col, text=col)
            self.tree_vehicles.column(col, width=widths[col], anchor=tk.CENTER)
        self.tree_vehicles.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.tree_vehicles.bind("<<TreeviewSelect>>", self._vehicle_selection_changed)

        self._refresh_vehicle_table()

    def _refresh_vehicle_table(self):
        self._update_workspace_summary()
        if not hasattr(self, 'tree_vehicles'):
            return
        for row in self.tree_vehicles.get_children():
            self.tree_vehicles.delete(row)
        self.vehicle_edit_button.state(["disabled"])
        query = self.entry_v_search.get().strip() if hasattr(self, 'entry_v_search') else ""
        results = self.vehicle_manager.search_vehicles(query)
        for r in results:
            self.tree_vehicles.insert("", tk.END, values=r)
        self._colour_tables()

    def _vehicle_selection_changed(self, event=None):
        self.vehicle_edit_button.state(["!disabled"] if self.tree_vehicles.selection() else ["disabled"])

    def _service_selection_changed(self, event=None):
        self.service_edit_button.state(["!disabled"] if self.tree.selection() else ["disabled"])

    def _edit_selected_vehicle(self):
        selected = self.tree_vehicles.selection()
        if not selected:
            return
        vehicle_id = self.tree_vehicles.item(selected[0], "values")[0]
        self.entry_vu_id.delete(0, tk.END)
        self.entry_vu_id.insert(0, vehicle_id)
        self._handle_v_load()
        self._select_module(0)
        self._select_section(2)

    def _edit_selected_service(self):
        selected = self.tree.selection()
        if not selected:
            return
        service_id = self.tree.item(selected[0], "values")[0]
        self.entry_u_id.delete(0, tk.END)
        self.entry_u_id.insert(0, service_id)
        self._handle_load()
        self._select_module(1)
        self._select_section(4)

    def _build_subtab_update_vehicle(self):
        subtab = ttk.Frame(self.mod1_subnotebook)
        self.mod1_subnotebook.add(subtab, text="Update & Delete Records")

        frame = tk.LabelFrame(subtab, text="Manage Registered Vehicle Record", font=("Helvetica", 10, "bold"), padx=20, pady=15)
        frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=15)

        tk.Label(frame, text="Target Vehicle ID (e.g. V0001):", font=("Helvetica", 10, "bold")).grid(row=0, column=0, sticky=tk.W, pady=6)
        self.entry_vu_id = ttk.Entry(frame, width=28)
        self.entry_vu_id.grid(row=0, column=1, pady=6)

        btn_v_load = ttk.Button(frame, text='Load Vehicle', command=self._handle_v_load, style='TButton')
        btn_v_load.grid(row=0, column=2, padx=10, pady=6)

        tk.Label(frame, text="Registration No (Plate):", font=("Helvetica", 9)).grid(row=1, column=0, sticky=tk.W, pady=6)
        self.entry_vu_plate = ttk.Entry(frame, width=28)
        self.entry_vu_plate.grid(row=1, column=1, pady=6)

        tk.Label(frame, text="Vehicle Model:", font=("Helvetica", 9)).grid(row=2, column=0, sticky=tk.W, pady=6)
        self.entry_vu_model = ttk.Entry(frame, width=28)
        self.entry_vu_model.grid(row=2, column=1, pady=6)

        tk.Label(frame, text="Owner Name:", font=("Helvetica", 9)).grid(row=3, column=0, sticky=tk.W, pady=6)
        self.entry_vu_owner = ttk.Entry(frame, width=28)
        self.entry_vu_owner.grid(row=3, column=1, pady=6)

        tk.Label(frame, text="Owner Phone:", font=("Helvetica", 9)).grid(row=4, column=0, sticky=tk.W, pady=6)
        self.entry_vu_phone = ttk.Entry(frame, width=28)
        self.entry_vu_phone.grid(row=4, column=1, pady=6)

        tk.Label(frame, text="Owner Email:", font=("Helvetica", 9)).grid(row=5, column=0, sticky=tk.W, pady=6)
        self.entry_vu_email = ttk.Entry(frame, width=28)
        self.entry_vu_email.grid(row=5, column=1, pady=6)

        tk.Label(frame, text="Owner Address:", font=("Helvetica", 9)).grid(row=6, column=0, sticky=tk.W, pady=6)
        self.entry_vu_address = ttk.Entry(frame, width=28)
        self.entry_vu_address.grid(row=6, column=1, pady=6)

        btn_v_frame = tk.Frame(frame)
        btn_v_frame.grid(row=7, column=1, columnspan=2, sticky=tk.W, pady=12)

        btn_v_update = ttk.Button(btn_v_frame, text='Save', command=self._handle_v_update, style='TButton')
        btn_v_update.pack(side=tk.LEFT, padx=(0, 20))

        btn_v_delete = ttk.Button(btn_v_frame, text='Delete', command=self._handle_v_delete, style='Danger.TButton')
        btn_v_delete.pack(side=tk.LEFT, padx=(20, 0))

    def _handle_v_load(self):
        vid = self.entry_vu_id.get().strip().upper()
        if vid in self.vehicle_manager.vehicles_dict:
            v = self.vehicle_manager.vehicles_dict[vid]
            self.entry_vu_plate.delete(0, tk.END)
            self.entry_vu_plate.insert(0, v.get_registration_number())
            self.entry_vu_model.delete(0, tk.END)
            self.entry_vu_model.insert(0, v.get_vehicle_model())
            self.entry_vu_owner.delete(0, tk.END)
            self.entry_vu_owner.insert(0, v.get_owner_name())
            self.entry_vu_phone.delete(0, tk.END)
            self.entry_vu_phone.insert(0, v.get_owner_phone())
            self.entry_vu_email.delete(0, tk.END)
            self.entry_vu_email.insert(0, v.get_owner_email())
            self.entry_vu_address.delete(0, tk.END)
            self.entry_vu_address.insert(0, v.get_owner_address())
        else:
            messagebox.showerror("Not Found", f"Vehicle ID '{vid}' does not exist.")

    def _handle_v_update(self):
        vid = self.entry_vu_id.get().strip().upper()
        plate = self.entry_vu_plate.get().strip().upper()
        model = self.entry_vu_model.get().strip()
        owner = self.entry_vu_owner.get().strip()
        phone = self.entry_vu_phone.get().strip()
        email = self.entry_vu_email.get().strip()
        address = self.entry_vu_address.get().strip()

        if not vid or not plate or not model or not owner:
            messagebox.showwarning("Input Error", "Vehicle ID, Plate, Model, and Owner Name cannot be empty.")
            return

        for booking in load_bookings():
            if booking["customer_id"] == vid and booking["vehicle_plate"] != plate:
                messagebox.showwarning("Linked vehicle", "The plate cannot change while bookings reference this vehicle.")
                return
        success, msg = self.vehicle_manager.update_vehicle(vid, plate, model, owner, phone, email, address)
        if success:
            messagebox.showinfo("Success", msg)
            self._refresh_vehicle_table()
            self._refresh_booking_vehicle_choices()
        else:
            messagebox.showerror("Update Error", msg)

    def _handle_v_delete(self):
        vid = self.entry_vu_id.get().strip().upper()
        if not vid:
            messagebox.showwarning("Warning", "Please enter a Vehicle ID to delete.")
            return

        for booking in load_bookings():
            if booking["customer_id"] == vid:
                messagebox.showwarning("Vehicle in use", "Remove linked bookings before deleting this vehicle.")
                return
        if messagebox.askyesno("Confirm Delete", f"Delete vehicle '{vid}'?"):
            success, msg = self.vehicle_manager.delete_vehicle(vid)
            if success:
                messagebox.showinfo("Deleted", msg)
                self._refresh_vehicle_table()
                self._refresh_booking_vehicle_choices()
                self.entry_vu_id.delete(0, tk.END)
                self.entry_vu_plate.delete(0, tk.END)
                self.entry_vu_model.delete(0, tk.END)
                self.entry_vu_owner.delete(0, tk.END)
                self.entry_vu_phone.delete(0, tk.END)
                self.entry_vu_email.delete(0, tk.END)
                self.entry_vu_address.delete(0, tk.END)
            else:
                messagebox.showerror("Error", msg)

    # Service Booking 
    def _build_module2_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="2. Bookings & Services")

        self.mod2_subnotebook = ttk.Notebook(tab, style="HiddenSection.TNotebook")
        self.mod2_subnotebook.pack(fill=tk.BOTH, expand=True)

        self._build_subtab_create_booking()
        self._build_subtab_manage_booking()
        self._build_subtab_add_service()
        self._build_subtab_search_booking()
        self._build_subtab_update_booking()

    def _build_subtab_add_service(self):
        subtab = ttk.Frame(self.mod2_subnotebook)
        self.mod2_subnotebook.add(subtab, text="Add Service")

        f1 = tk.LabelFrame(subtab, text="Service catalogue", padx=18, pady=10)
        f1.pack(fill=tk.X, padx=15, pady=(8, 10))
        for column in range(3):
            f1.columnconfigure(column, weight=1, uniform="service_fields")
        self.entry_id = ttk.Entry(f1, width=20)
        self.entry_name = ttk.Entry(f1, width=20)
        categories = sorted(self.service_manager.categories_set)
        self.combo_cat1 = ttk.Combobox(f1, values=categories, width=20)
        self.combo_cat1.set(categories[0] if categories else "")
        self.entry_price = ttk.Entry(f1, width=20)
        self.entry_labour = ttk.Entry(f1, width=20)
        self.entry_labour.insert(0, "0.00")
        self.entry_price.bind("<FocusOut>", self._format_price_entry)
        self.entry_labour.bind("<FocusOut>", self._format_price_entry)
        fields = [("Service ID (e.g. SVC-107)", self.entry_id, 0, 0),
                  ("Service name", self.entry_name, 0, 1),
                  ("Category", self.combo_cat1, 0, 2),
                  ("Base price (RM)", self.entry_price, 2, 0),
                  ("Labour charge (RM)", self.entry_labour, 2, 1)]
        for label, entry, row, column in fields:
            ttk.Label(f1, text=label).grid(row=row, column=column, sticky=tk.W, padx=6, pady=(4, 4))
            entry.grid(row=row + 1, column=column, sticky=tk.EW, padx=6, pady=(0, 6))
        ttk.Button(f1, text="Add catalogue service", command=self._handle_add_service,
                   style="Primary.TButton").grid(row=3, column=2, sticky=tk.E, padx=6, pady=(0, 6))

    def _build_subtab_create_booking(self):
        subtab = ttk.Frame(self.mod2_subnotebook)
        self.mod2_subnotebook.add(subtab, text="Create Booking")

        # Select a registered vehicle and services for a new booking
        f2 = tk.LabelFrame(subtab, text="Create New Vehicle Service Booking", font=("Helvetica", 10, "bold"), padx=15, pady=8)
        f2.pack(fill=tk.BOTH, expand=True, padx=15, pady=6)
        f2.columnconfigure(1, weight=1, uniform="booking_fields")
        f2.columnconfigure(3, weight=1, uniform="booking_fields")

        # Row 0: Booking ID & Select Registered Vehicle ID
        tk.Label(f2, text="Booking ID (automatic):", font=("Helvetica", 9)).grid(row=0, column=0, sticky=tk.W, pady=4)
        self.entry_b_id = ttk.Entry(f2, width=22)
        self.entry_b_id.grid(row=0, column=1, sticky=tk.EW, pady=4, padx=5)
        self._refresh_booking_id()

        tk.Label(f2, text="Vehicle plate:", font=("Helvetica", 9)).grid(row=0, column=2, sticky=tk.W, pady=4, padx=(15, 5))
        self.combo_b_plate = ttk.Combobox(f2, state="readonly", width=22)
        self.combo_b_plate.grid(row=0, column=3, sticky=tk.EW, pady=4, padx=5)
        self.combo_b_plate.bind("<<ComboboxSelected>>", self._on_vehicle_plate_selected)

        tk.Label(f2, text="Vehicle ID (automatic):", font=("Helvetica", 9)).grid(row=1, column=0, sticky=tk.W, pady=4)
        self.entry_b_vehicle_id = ttk.Entry(f2, width=22)
        self.entry_b_vehicle_id.grid(row=1, column=1, sticky=tk.EW, pady=4, padx=5)
        self.entry_b_vehicle_id.configure(state="readonly")

        tk.Label(f2, text="Service date:", font=("Helvetica", 9)).grid(row=1, column=2, sticky=tk.W, pady=4, padx=(15, 5))
        self.entry_b_date = ttk.Entry(f2, width=22)
        self.entry_b_date.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.entry_b_date.grid(row=1, column=3, sticky=tk.EW, pady=4, padx=5)
        self.entry_b_date.configure(state="readonly")
        self.booking_calendar_button = ttk.Button(f2, text="Pick date", command=self._open_booking_calendar)
        self.booking_calendar_button.grid(row=1, column=4, padx=(4, 0), pady=4)

        # Row 2: MULTI-SERVICE SELECTION UI
        service_select_frame = tk.LabelFrame(f2, text="Select Multiple Services for this Booking", font=("Helvetica", 9, "italic"), padx=10, pady=5)
        service_select_frame.grid(row=2, column=0, columnspan=5, sticky=tk.EW, pady=6)

        tk.Label(service_select_frame, text="Service:", font=("Helvetica", 9)).pack(side=tk.LEFT, padx=5)
        self.combo_b_service = ttk.Combobox(service_select_frame, state="readonly", width=36)
        self.combo_b_service.pack(side=tk.LEFT, padx=5)

        btn_add_service_item = ttk.Button(service_select_frame, text='Add service', command=self._add_service_to_booking_basket, style='Primary.TButton')
        btn_add_service_item.pack(side=tk.LEFT, padx=8)

        self.btn_clear_basket = ttk.Button(service_select_frame, text="Clear all selections", command=self._clear_booking_selection)
        self.btn_clear_basket.pack(side=tk.LEFT, padx=5)

        # Listbox for displaying selected services
        basket_frame = tk.Frame(f2)
        basket_frame.grid(row=3, column=0, columnspan=5, sticky=tk.EW, pady=4)

        self.lbl_basket_summary = tk.Label(basket_frame, text="Selected Services (0 items) | Subtotal before tax: RM 0.00", font=("Helvetica", 9, "bold"), fg="#1E3A8A")
        self.lbl_basket_summary.pack(anchor=tk.W, pady=(0, 2))

        self.listbox_services_basket = tk.Listbox(basket_frame, height=4, font=("Helvetica", 9), selectmode=tk.SINGLE, exportselection=False)
        self.listbox_services_basket.bind("<<ListboxSelect>>", self._basket_selection_changed)
        self.listbox_services_basket.bind("<Escape>", self._clear_basket_highlight)
        self.listbox_services_basket.pack(fill=tk.X, expand=True)

        btn_create_b = ttk.Button(f2, text='Create Service Booking', command=self._handle_create_booking, style='Success.TButton')
        btn_create_b.grid(row=4, column=3, sticky=tk.E, pady=10)

        self._refresh_booking_vehicle_choices()
        self._refresh_booking_service_choices()

    def _open_booking_calendar(self):
        self._open_date_picker(self.entry_b_date.get(), self._booking_date_selected)

    def _open_date_picker(self, selected_date, callback, available_dates=None):
        if hasattr(self, "date_picker") and self.date_picker.winfo_exists():
            self.date_picker.destroy()
        self.date_picker = DatePicker(self.root, selected_date, callback, available_dates)

    def _booking_date_selected(self, date_value):
        self.entry_b_date.configure(state="normal")
        self.entry_b_date.delete(0, tk.END)
        self.entry_b_date.insert(0, date_value)
        self.entry_b_date.configure(state="readonly")

    def _on_vehicle_plate_selected(self, event=None):
        plate = self.combo_b_plate.get()
        vehicle_id = self.booking_plate_lookup.get(plate, "")
        self.entry_b_vehicle_id.configure(state="normal")
        self.entry_b_vehicle_id.delete(0, tk.END)
        self.entry_b_vehicle_id.insert(0, vehicle_id)
        self.entry_b_vehicle_id.configure(state="readonly")

    def _add_service_to_booking_basket(self):
        selected_str = self.combo_b_service.get().strip()
        if not selected_str:
            messagebox.showwarning("Select Service", "Select a service.")
            return

        s_info = self.b_service_lookup.get(selected_str)
        if s_info:
            s_code, s_name, s_cat, s_base, s_labour = s_info
            for selected in self.selected_booking_services:
                if selected[0] == s_code:
                    messagebox.showwarning("Already selected", "Service already selected.")
                    return
            self.selected_booking_services.append(s_info)

            display_str = f"{s_code} - {s_name}"
            self.listbox_services_basket.insert(tk.END, display_str)
            self._update_basket_summary_label()

    def _basket_selection_changed(self, event=None):
        selected = self.listbox_services_basket.curselection()
        self.btn_clear_basket.configure(text="Clear selected service" if selected else "Clear all selections")

    def _clear_basket_highlight(self, event=None):
        self.listbox_services_basket.selection_clear(0, tk.END)
        self._basket_selection_changed()

    def _clear_booking_selection(self):
        selected = self.listbox_services_basket.curselection()
        if not selected:
            self._clear_booking_services_basket()
            return
        index = selected[0]
        del self.selected_booking_services[index]
        self.listbox_services_basket.delete(index)
        self.listbox_services_basket.selection_clear(0, tk.END)
        self._update_basket_summary_label()
        self._basket_selection_changed()

    def _clear_booking_services_basket(self):
        self.selected_booking_services.clear()
        self.listbox_services_basket.delete(0, tk.END)
        self._update_basket_summary_label()
        self._basket_selection_changed()

    def _update_basket_summary_label(self):
        count = len(self.selected_booking_services)
        subtotal = sum([service[3] + service[4] for service in self.selected_booking_services])
        self.lbl_basket_summary.config(text=f"Selected Services ({count} items) | Subtotal before tax: RM {subtotal:.2f}")

    def _refresh_booking_vehicle_choices(self):
        if not hasattr(self, "combo_b_plate"):
            return
        self.booking_plate_lookup = {}
        for vehicle_id, vehicle in self.vehicle_manager.vehicles_dict.items():
            plate = vehicle.get_registration_number()
            if plate in self.booking_plate_lookup:
                raise ValueError("Duplicate vehicle plates in the registry. Correct the vehicle file before booking.")
            self.booking_plate_lookup[plate] = vehicle_id
        plates = sorted(self.booking_plate_lookup)
        current = self.combo_b_plate.get()
        self.combo_b_plate["values"] = plates
        if current in plates:
            self.combo_b_plate.set(current)
        elif plates:
            self.combo_b_plate.set(plates[0])
        else:
            self.combo_b_plate.set("")
        self._on_vehicle_plate_selected()

    def _refresh_booking_service_choices(self):
        if not hasattr(self, "combo_b_service"):
            return
        self.b_service_lookup = {}
        choices = []
        for s in self.service_manager.services_dict.values():
            code = s.get_service_id()
            label = f"{code} - {s.get_service_name()}"
            choices.append(label)
            self.b_service_lookup[label] = (code, s.get_service_name(), s.get_category(), s.get_base_price(), s.get_labour_charge())
        self.combo_b_service["values"] = choices
        if choices:
            self.combo_b_service.set(choices[0])
        else:
            self.combo_b_service.set("")

    def _format_price_entry(self, event):
        entry = event.widget
        try:
            value = read_service_price(entry.get(), "Price")
        except ValueError:
            return
        entry.delete(0, tk.END)
        entry.insert(0, f"{value:.2f}")

    def _handle_add_service(self):
        sid = self.entry_id.get().strip()
        name = self.entry_name.get().strip()
        cat = self.combo_cat1.get().strip()

        if not sid or not name:
            messagebox.showwarning("Input Error", "Service ID and Name cannot be empty.")
            return

        try:
            price = read_service_price(self.entry_price.get(), "Base price")
            labour = read_service_price(self.entry_labour.get(), "Labour charge")
        except ValueError as err:
            messagebox.showerror("Invalid price", str(err))
            return

        service = VehicleService(sid, name, price, cat, labour)
        success, msg = self.service_manager.add_service(service)
        if success:
            messagebox.showinfo("Success", msg)
            self.entry_id.delete(0, tk.END)
            self.entry_name.delete(0, tk.END)
            self.entry_price.delete(0, tk.END)
            self._refresh_table()
            self._refresh_booking_service_choices()
            self._refresh_service_choices()
        else:
            messagebox.showerror("Error", msg)

    def _refresh_booking_id(self):
        reserved_ids = list(self.maintenance_records.keys()) + [p["booking_id"] for p in load_payments()]
        next_id = generate_next_booking_id(reserved_ids=reserved_ids)
        self.entry_b_id.configure(state="normal")
        self.entry_b_id.delete(0, tk.END)
        self.entry_b_id.insert(0, next_id)
        self.entry_b_id.configure(state="readonly")

    def _handle_create_booking(self):
        # Recheck saved records immediately before creation
        self._refresh_booking_id()
        bid = self.entry_b_id.get()
        plate = self.combo_b_plate.get().strip().upper()
        v_id = self.booking_plate_lookup.get(plate, "")
        s_date = self.entry_b_date.get().strip()
        if v_id in self.vehicle_manager.vehicles_dict:
            registered_plate = self.vehicle_manager.vehicles_dict[v_id].get_registration_number()
            if registered_plate != plate:
                messagebox.showwarning("Vehicle changed", "Please select the vehicle plate again.")
                self._refresh_booking_vehicle_choices()
                return
        status = "Pending"  # New work always starts pending

        if not v_id or not plate:
            messagebox.showwarning("Input Error", "Please select a registered vehicle plate.")
            return

        if not s_date:
            messagebox.showwarning("Input Error", "Please enter a Service Date (YYYY-MM-DD).")
            return

        if not self.selected_booking_services:
            messagebox.showwarning("No services selected", "Add at least one service.")
            return

        for selected in self.selected_booking_services:
            service = self.service_manager.services_dict.get(selected[0])
            if service is None or selected[3] != service.get_base_price() or selected[4] != service.get_labour_charge():
                messagebox.showwarning("Service catalogue changed", "Clear the selected services and add them again using the current catalogue.")
                return
        service_ids_str = ",".join([s[0] for s in self.selected_booking_services])
        total_booking_price = sum([s[3] + s[4] for s in self.selected_booking_services])
        current_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        booking = {
            "booking_id": bid,
            "customer_id": v_id,
            "vehicle_plate": plate,
            "service_id": service_ids_str,
            "service_date": s_date,
            "booking_price": total_booking_price,
            "booking_status": status
        }

        valid, reason = validate_booking(booking, load_bookings(), self.vehicle_manager.vehicles_dict)
        if not valid:
            messagebox.showwarning("Invalid booking", reason)
            return
        save_booking_to_file(booking)

        for s_info in self.selected_booking_services:
            task_record = {
                "service_id": s_info[0],
                "service_name": s_info[1],
                "category": s_info[2],
                "base_price": s_info[3],
                "labour_charge": s_info[4],
                "completed": False,
                "timestamp": current_time_str
            }
            self.maintenance_records.setdefault(bid, []).append(task_record)

        try:
            self._save_maintenance_records()
        except OSError:
            self.maintenance_records.pop(bid, None)
            save_all_bookings([b for b in load_bookings() if b["booking_id"] != bid])
            raise

        # Successful Service Creation Text Box
        alert_msg = (
            f"Service Booking '{bid}' created successfully!\n\n"
            f"Vehicle ID: {v_id} ({plate})\n"
            f"Services: {len(self.selected_booking_services)} item(s)\n"
            f"Subtotal before tax: RM {total_booking_price:.2f}\n"
            f"Status: {status}"
        )
        messagebox.showinfo("Booking Created Successfully", alert_msg)

        # Clear form input for next booking
        self._refresh_booking_id()
        self._clear_booking_services_basket()
        self._refresh_table()
        self._refresh_bookings_table()
        self._refresh_checklist_booking_choices()
        self._refresh_checklist()
        self._refresh_cost_booking_choices()
        self._refresh_report_date_choices()

    def _build_subtab_manage_booking(self):
        subtab = ttk.Frame(self.mod2_subnotebook)
        self.mod2_subnotebook.add(subtab, text="Manage Bookings")

        filter_frame = tk.Frame(subtab, padx=10, pady=8)
        filter_frame.pack(fill=tk.X)

        tk.Label(filter_frame, text="Search Booking / Vehicle ID / Plate:", font=("Helvetica", 9)).pack(side=tk.LEFT, padx=5)
        self.entry_b_search = ttk.Entry(filter_frame, width=20)
        self.entry_b_search.pack(side=tk.LEFT, padx=5)

        btn_search_b = ttk.Button(filter_frame, text='Search Bookings', command=self._refresh_bookings_table, style='Success.TButton')
        btn_search_b.pack(side=tk.LEFT, padx=5)

        self.booking_sort_order = None
        sorting = ttk.Frame(subtab, padding=(15, 0, 15, 8))
        sorting.pack(fill=tk.X)
        ttk.Button(sorting, text="Sort Cost (Low to High)", command=self._bookings_low, style="Primary.TButton").pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(sorting, text="Sort Cost (High to Low)", command=self._bookings_high, style="Primary.TButton").pack(side=tk.LEFT)

        columns = ("Booking ID", "Vehicle ID", "Vehicle Plate", "Date", "Subtotal (RM)", "Service Progress")
        self.tree_bookings = ttk.Treeview(subtab, columns=columns, show="headings", height=12)
        widths = {"Booking ID": 130, "Vehicle ID": 130, "Vehicle Plate": 150, "Date": 150, "Subtotal (RM)": 140, "Service Progress": 130}
        for col in columns:
            self.tree_bookings.heading(col, text=col)
            self.tree_bookings.column(col, width=widths[col], anchor=tk.CENTER)
        self.tree_bookings.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

        actions = ttk.Frame(subtab, padding=(10, 8))
        actions.pack(fill=tk.X)
        ttk.Button(actions, text="Delete Booking", command=self._handle_delete_booking,
                   style="Danger.TButton").pack(side=tk.RIGHT)

        self._refresh_bookings_table()

    def _bookings_low(self):
        self.booking_sort_order = "ASC"
        self._refresh_bookings_table()

    def _bookings_high(self):
        self.booking_sort_order = "DESC"
        self._refresh_bookings_table()

    def _toggle_task_status(self):
        self.checklist_status_filter = "Completed" if self.checklist_status_filter == "Pending" else "Pending"
        self.task_status_button.configure(text="Show Completed only" if self.checklist_status_filter == "Pending" else "Show Pending only")
        self._refresh_checklist()

    def _refresh_bookings_table(self):
        self._update_workspace_summary()
        if not hasattr(self, 'tree_bookings'):
            return
        for item in self.tree_bookings.get_children():
            self.tree_bookings.delete(item)

        query = self.entry_b_search.get().strip().lower() if hasattr(self, 'entry_b_search') else ""
        bookings = load_bookings(BOOKINGS_FILE)
        if self.booking_sort_order:
            bookings = [row[1] for row in sort_cost_rows([(b["booking_price"], b) for b in bookings], self.booking_sort_order == "ASC")]

        for b in bookings:
            rec_str = f"{b['booking_id']} {b['customer_id']} {b['vehicle_plate']} {b['service_date']} {b['booking_status']}".lower()
            if not query or query in rec_str:
                self.tree_bookings.insert("", tk.END, values=(
                    b['booking_id'], b['customer_id'], b['vehicle_plate'],
                    b['service_date'], f"{b['booking_price']:.2f}", b['booking_status']
                ))
        self._colour_tables()

    def _booking_has_payments(self, booking_id):
        return any([p["booking_id"] == booking_id for p in load_payments()])

    def _handle_delete_booking(self):
        selected = self.tree_bookings.selection()
        if not selected:
            messagebox.showwarning("Select Booking", "Select a booking.")
            return

        item = self.tree_bookings.item(selected[0])
        target_b_id = item['values'][0]

        if self._booking_has_payments(target_b_id):
            messagebox.showwarning("Payment history", "A booking with recorded payments must be kept for its payment history.")
            return
        if messagebox.askyesno("Confirm Delete", f"Delete booking '{target_b_id}'?"):
            bookings = load_bookings(BOOKINGS_FILE)
            bookings = [b for b in bookings if b['booking_id'] != target_b_id]
            save_all_bookings(bookings, BOOKINGS_FILE)

            if target_b_id in self.maintenance_records:
                self.maintenance_records.pop(target_b_id, None)
                self._save_maintenance_records()

            messagebox.showinfo("Deleted", f"Booking '{target_b_id}' deleted successfully.")
            self._refresh_bookings_table()
            self._refresh_checklist_booking_choices()
            self._refresh_checklist()
            self._refresh_cost_booking_choices()
            self._refresh_report_date_choices()

    def _build_subtab_search_booking(self):
        subtab = ttk.Frame(self.mod2_subnotebook)
        self.mod2_subnotebook.add(subtab, text="Search & Display Services")

        filter_frame = tk.Frame(subtab, padx=10, pady=10)
        filter_frame.pack(fill=tk.X)

        tk.Label(filter_frame, text="Search ID/Name:", font=("Helvetica", 10)).pack(side=tk.LEFT, padx=5)
        self.entry_search = ttk.Entry(filter_frame, width=16)
        self.entry_search.pack(side=tk.LEFT, padx=5)

        tk.Label(filter_frame, text="Category:", font=("Helvetica", 10)).pack(side=tk.LEFT, padx=5)
        self.combo_filter_cat = ttk.Combobox(filter_frame, values=["All"], state="readonly", width=14)
        self.combo_filter_cat.set("All")
        self.combo_filter_cat.pack(side=tk.LEFT, padx=5)

        btn_search = ttk.Button(filter_frame, text='Search / Filter', command=self._refresh_table, style='Success.TButton')
        btn_search.pack(side=tk.LEFT, padx=(5, 8))
        self.service_edit_button = ttk.Button(filter_frame, text="Update / Delete", command=self._edit_selected_service, state="disabled")
        self.service_edit_button.pack(side=tk.LEFT, padx=(0, 5))

        self.service_sort_order = None
        sort_frame = ttk.Frame(subtab, padding=(15, 0, 15, 8))
        sort_frame.pack(fill=tk.X)
        self.sort_ascending_button = ttk.Button(sort_frame, text="Sort Cost (Low to High)",
                                                command=self._sort_ascending, style="Primary.TButton")
        self.sort_ascending_button.pack(side=tk.LEFT, padx=(0, 8))
        self.sort_descending_button = ttk.Button(sort_frame, text="Sort Cost (High to Low)",
                                                 command=self._sort_descending, style="Primary.TButton")
        self.sort_descending_button.pack(side=tk.LEFT, padx=(0, 12))
        self.service_sort_label = ttk.Label(sort_frame, text="", style="Muted.TLabel")
        self.service_sort_label.pack(side=tk.LEFT)

        columns = ("ID", "Service Name", "Category", "Base Price", "Labour", "Total Cost")
        self.tree = ttk.Treeview(subtab, columns=columns, show="headings", height=14)
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=150, anchor=tk.CENTER)
        self.tree.column("Service Name", width=260, anchor=tk.W)
        self.tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.tree.bind("<<TreeviewSelect>>", self._service_selection_changed)

        self._refresh_table()

    def _refresh_table(self):
        if not hasattr(self, "tree"):
            return
        for row in self.tree.get_children():
            self.tree.delete(row)
        self.service_edit_button.state(["disabled"])
        categories = ["All"] + sorted(self.service_manager.categories_set)
        self.combo_filter_cat["values"] = categories
        self.combo_cat1["values"] = sorted(self.service_manager.categories_set)
        if self.combo_filter_cat.get() not in categories:
            self.combo_filter_cat.set("All")
        query = self.entry_search.get()
        category = self.combo_filter_cat.get()
        if self.service_sort_order in ["ASC", "DESC"]:
            records = self.service_manager.sort_services_by_cost(
                ascending=self.service_sort_order == "ASC", query=query, category=category)
        else:
            records = self.service_manager.search_services(query, category)
        for record in records:
            self.tree.insert("", tk.END, values=record)
        order_text = ""
        if self.service_sort_order == "ASC":
            order_text = " / Total cost: low to high"
        elif self.service_sort_order == "DESC":
            order_text = " / Total cost: high to low"
        self.service_sort_label.configure(text=f"{len(records)} service(s)" + order_text)
        self._colour_tables()

    def _build_subtab_update_booking(self):
        subtab = ttk.Frame(self.mod2_subnotebook)
        self.mod2_subnotebook.add(subtab, text="Update & Delete Services")

        frame = tk.LabelFrame(subtab, text="Manage Existing Service Record", font=("Helvetica", 10, "bold"), padx=20, pady=20)
        frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        tk.Label(frame, text="Target Service ID:", font=("Helvetica", 10, "bold")).grid(row=0, column=0, sticky=tk.W, pady=8)
        self.entry_u_id = ttk.Entry(frame, width=30)
        self.entry_u_id.grid(row=0, column=1, pady=8)

        btn_load = ttk.Button(frame, text='Load Details', command=self._handle_load, style='TButton')
        btn_load.grid(row=0, column=2, padx=10, pady=8)

        tk.Label(frame, text="New Service Name:", font=("Helvetica", 10)).grid(row=1, column=0, sticky=tk.W, pady=8)
        self.entry_u_name = ttk.Entry(frame, width=30)
        self.entry_u_name.grid(row=1, column=1, pady=8)

        tk.Label(frame, text="New Category:", font=("Helvetica", 10)).grid(row=2, column=0, sticky=tk.W, pady=8)
        self.entry_u_cat = ttk.Entry(frame, width=30)
        self.entry_u_cat.grid(row=2, column=1, pady=8)

        tk.Label(frame, text="New Base Price (RM):", font=("Helvetica", 10)).grid(row=3, column=0, sticky=tk.W, pady=8)
        self.entry_u_price = ttk.Entry(frame, width=30)
        self.entry_u_price.grid(row=3, column=1, pady=8)

        tk.Label(frame, text="New Labour Charge (RM):", font=("Helvetica", 10)).grid(row=4, column=0, sticky=tk.W, pady=8)
        self.entry_u_labour = ttk.Entry(frame, width=30)
        self.entry_u_labour.grid(row=4, column=1, pady=8)

        btn_s_frame = tk.Frame(frame)
        btn_s_frame.grid(row=5, column=1, columnspan=2, sticky=tk.W, pady=15)

        btn_update = ttk.Button(btn_s_frame, text='Save', command=self._handle_update, style='TButton')
        btn_update.pack(side=tk.LEFT, padx=(0, 20))

        btn_delete = ttk.Button(btn_s_frame, text='Delete', command=self._handle_delete, style='Danger.TButton')
        btn_delete.pack(side=tk.LEFT, padx=(20, 0))

    def _handle_load(self):
        sid = self.entry_u_id.get().strip().upper()
        if sid in self.service_manager.services_dict:
            service = self.service_manager.services_dict[sid]
            self.entry_u_name.delete(0, tk.END)
            self.entry_u_name.insert(0, service.get_service_name())
            self.entry_u_cat.delete(0, tk.END)
            self.entry_u_cat.insert(0, service.get_category())
            self.entry_u_price.delete(0, tk.END)
            self.entry_u_price.insert(0, f"{service.get_base_price():.2f}")
            self.entry_u_labour.delete(0, tk.END)
            self.entry_u_labour.insert(0, f"{service.get_labour_charge():.2f}")
        else:
            messagebox.showerror("Not Found", f"Service ID '{sid}' does not exist.")

    def _handle_update(self):
        sid = self.entry_u_id.get().strip()
        name = self.entry_u_name.get().strip()
        cat = self.entry_u_cat.get().strip()
        try:
            price = read_service_price(self.entry_u_price.get(), "Base price")
            labour = read_service_price(self.entry_u_labour.get(), "Labour charge")
        except ValueError as err:
            messagebox.showerror("Invalid price", str(err))
            return

        success, msg = self.service_manager.update_service(sid, name, price, cat, labour)
        if success:
            messagebox.showinfo("Success", msg)
            self._refresh_table()
            self._refresh_booking_service_choices()
            self._refresh_service_choices()
        else:
            messagebox.showerror("Update Error", msg)

    def _handle_delete(self):
        sid = self.entry_u_id.get().strip()
        if not sid:
            messagebox.showwarning("Warning", "Please enter a Service ID to delete.")
            return

        if messagebox.askyesno("Confirm Delete", f"Delete service '{sid}'?"):
            success, msg = self.service_manager.delete_service(sid)
            if success:
                messagebox.showinfo("Success", msg)
                self._refresh_table()
                self._refresh_booking_service_choices()
                self._refresh_service_choices()
                self.entry_u_id.delete(0, tk.END)
                self.entry_u_name.delete(0, tk.END)
                self.entry_u_cat.delete(0, tk.END)
                self.entry_u_price.delete(0, tk.END)
                self.entry_u_labour.delete(0, tk.END)
            else:
                messagebox.showerror("Error", msg)


    def _trigger_sort(self, mode):
        self.service_sort_order = mode
        self._refresh_table()

    #Maintenance Checklist
    def _load_maintenance_records(self):
        self.maintenance_records = load_maintenance_records(self.maintenance_file)

    def _save_maintenance_records(self):
        save_maintenance_records(self.maintenance_records, self.maintenance_file)
        self._update_workspace_summary()

    def _build_module3_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="3. Maintenance")

        top = tk.LabelFrame(tab, text="Maintenance Task Details", font=("Helvetica", 10, "bold"), padx=15, pady=12)
        top.pack(fill=tk.X, padx=15, pady=10)

        tk.Label(top, text="Booking ID:", font=("Helvetica", 9)).grid(row=0, column=0, sticky=tk.W, padx=5, pady=7)
        self.combo_booking_check = ttk.Combobox(top, state="readonly", width=22)
        self.combo_booking_check.grid(row=0, column=1, padx=5, pady=7)
        self.combo_booking_check.bind("<<ComboboxSelected>>", self._checklist_selected)

        tk.Label(top, text="Add service:", font=("Helvetica", 9)).grid(row=0, column=2, sticky=tk.W, padx=5, pady=7)
        self.combo_check_service = ttk.Combobox(top, state="readonly", width=36)
        self.combo_check_service.grid(row=0, column=3, padx=5, pady=7)

        btn_add = ttk.Button(top, text='Add Task To Checklist', command=self._add_checklist_task, style='Primary.TButton')
        btn_add.grid(row=1, column=3, sticky=tk.E, padx=5, pady=7)

        btn_view_all = ttk.Button(top, text='View All Bookings Tasks', command=self._show_all_checklist_tasks, style='Success.TButton')
        btn_view_all.grid(row=1, column=1, sticky=tk.W, padx=5, pady=7)

        self.checklist_status_filter = "Pending"
        sorting = ttk.Frame(tab, padding=(15, 0, 15, 8))
        sorting.pack(fill=tk.X)
        self.task_status_button = ttk.Button(sorting, text="Show Completed only", command=self._toggle_task_status, style="Primary.TButton")
        self.task_status_button.pack(side=tk.LEFT)
        self.task_status_label = ttk.Label(sorting, text="")
        self.task_status_label.pack(side=tk.LEFT, padx=12)

        columns = ("Booking ID", "Service ID", "Maintenance Task", "Category", "Status", "Total Cost (RM)", "Date & Time")
        self.checklist_tree = ttk.Treeview(tab, columns=columns, show="headings", height=12)
        widths = {"Booking ID": 100, "Service ID": 100, "Maintenance Task": 260, "Category": 150, "Status": 110, "Total Cost (RM)": 120, "Date & Time": 140}
        for col in columns:
            self.checklist_tree.heading(col, text=col)
            self.checklist_tree.column(col, width=widths[col], anchor=tk.CENTER)
        self.checklist_tree.column("Maintenance Task", anchor=tk.W)
        self.checklist_tree.pack(fill=tk.BOTH, expand=True, padx=15, pady=(0, 10))

        actions = tk.Frame(tab, pady=8)
        actions.pack(fill=tk.X, padx=15)

        ttk.Button(actions, text='Mark As Completed', command=self._complete_task, style='Success.TButton').pack(side=tk.LEFT, padx=5)
        ttk.Button(actions, text='Mark As Pending', command=self._reopen_task, style='TButton').pack(side=tk.LEFT, padx=5)
        ttk.Button(actions, text='Remove Task', command=self._remove_checklist_task, style='Danger.TButton').pack(side=tk.LEFT, padx=5)

        self.lbl_progress = tk.Label(actions, text="Overall Maintenance Progress: 0 of 0 tasks completed (0%)", font=("Helvetica", 10, "bold"), fg="#1E3A8A")
        self.lbl_progress.pack(side=tk.RIGHT, padx=8)

        self._refresh_service_choices()
        self._refresh_checklist_booking_choices()
        self._refresh_checklist()

    def _refresh_checklist_booking_choices(self):
        if not hasattr(self, "combo_booking_check"):
            return
        b_list = load_bookings(BOOKINGS_FILE)
        b_ids = set([b["booking_id"] for b in b_list if b["booking_status"] != "Cancelled"])
        sorted_b_ids = sorted(list(b_ids))
        self.combo_booking_check["values"] = sorted_b_ids
        current = self.combo_booking_check.get().strip().upper()
        if current and current in sorted_b_ids:
            self.combo_booking_check.set(current)
        elif sorted_b_ids:
            self.combo_booking_check.set(sorted_b_ids[0])
        else:
            self.combo_booking_check.set("")

    def _show_all_checklist_tasks(self):
        self.combo_booking_check.set("")
        self._refresh_checklist()

    def _refresh_service_choices(self):
        if not hasattr(self, "combo_check_service"):
            return
        self.check_service_lookup = {}
        choices = []
        for service in self.service_manager.services_dict.values():
            label = f"{service.get_service_id()} - {service.get_service_name()}"
            choices.append(label)
            self.check_service_lookup[label] = service.get_service_id()
        self.combo_check_service["values"] = choices
        current = self.combo_check_service.get()
        if current not in choices:
            self.combo_check_service.set(choices[0] if choices else "")

    def _add_checklist_task(self):
        booking_id = self.combo_booking_check.get().strip().upper()
        if not booking_id:
            messagebox.showwarning("Select Existing Booking", "Select a booking.")
            return

        b_list = load_bookings(BOOKINGS_FILE)
        existing_ids = set([b["booking_id"] for b in b_list])
        existing_ids.update(self.maintenance_records.keys())

        if booking_id not in existing_ids:
            messagebox.showwarning("Invalid Booking ID", "Booking not found.")
            return

        if not self._can_edit_tasks(booking_id):
            return
        if self._booking_has_payments(booking_id):
            messagebox.showwarning("Charges locked", "Service charges cannot change after payment.")
            return
        selected = self.combo_check_service.get()
        service_id = self.check_service_lookup.get(selected)
        if not service_id or service_id not in self.service_manager.services_dict:
            messagebox.showwarning("Select Service", "Please select a registered service.")
            return

        for record in self.maintenance_records.get(booking_id, []):
            if record["service_id"] == service_id:
                messagebox.showwarning("Already added", "This service is already on the checklist.")
                return
        service = self.service_manager.services_dict[service_id]
        current_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        record = {
            "service_id": service.get_service_id(),
            "service_name": service.get_service_name(),
            "category": service.get_category(),
            "base_price": service.get_base_price(),
            "labour_charge": service.get_labour_charge(),
            "completed": False,
            "timestamp": current_time_str
        }
        self.maintenance_records.setdefault(booking_id, []).append(record)
        self._save_maintenance_records()

        self._sync_checklist_to_booking(booking_id)
        self._refresh_checklist()
        self._refresh_cost_booking_choices()

    def _refresh_checklist(self):
        target = self.combo_booking_check.get().strip().upper()
        for item in self.checklist_tree.get_children():
            self.checklist_tree.delete(item)
        rows = []
        active_ids = set([b["booking_id"] for b in load_bookings() if b["booking_status"] != "Cancelled"])
        self.task_status_label.configure(text="Showing " + self.checklist_status_filter + " only")
        for booking_id, records in self.maintenance_records.items():
            if booking_id not in active_ids:
                continue
            if not target or booking_id == target:
                for index, record in enumerate(records):
                    if record["completed"] != (self.checklist_status_filter == "Completed"):
                        continue
                    rows.append((record["base_price"] + record["labour_charge"], (booking_id, index, record)))
        completed = 0
        for cost, data in rows:
            booking_id, index, record = data
            status = "Completed" if record["completed"] else "Pending"
            completed += 1 if record["completed"] else 0
            self.checklist_tree.insert("", tk.END, iid=f"{booking_id}::{index}", values=(
                booking_id, record["service_id"], record["service_name"], record["category"], status,
                f"{cost:.2f}", record.get("timestamp", "")))
        total = len(rows)
        percent = completed / total * 100 if total else 0
        target_label = ("Booking " + target if target else "All bookings") + " (" + self.checklist_status_filter + ")"
        self.lbl_progress.configure(text=f"{target_label}: {completed}/{total} completed ({percent:.0f}%)")
        self._colour_tables()
        self._update_workspace_summary()

    def _can_edit_tasks(self, booking_id):
        for booking in load_bookings():
            if booking["booking_id"] == booking_id:
                if booking["booking_status"] != "Cancelled":
                    return True
                messagebox.showwarning("Cancelled booking", "Cancelled booking history is read-only.")
                return False
        messagebox.showwarning("Missing booking", "This checklist has no matching booking.")
        return False

    def _set_task_status(self, completed):
        selected = self.checklist_tree.selection()
        if not selected:
            messagebox.showwarning("Select Task", "Select a task.")
            return

        iid_key = selected[0]
        if "::" in iid_key:
            b_id, rec_idx_str = iid_key.split("::")
            if not self._can_edit_tasks(b_id):
                return
            rec_idx = int(rec_idx_str)
            records = self.maintenance_records.get(b_id, [])
            if 0 <= rec_idx < len(records):
                records[rec_idx]["completed"] = completed
                records[rec_idx]["timestamp"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self._save_maintenance_records()

                self._sync_checklist_to_booking(b_id)
                self._refresh_checklist()

    def _remove_checklist_task(self):
        selected = self.checklist_tree.selection()
        if not selected:
            messagebox.showwarning("Select Task", "Select a task.")
            return

        iid_key = selected[0]
        if "::" in iid_key:
            b_id, rec_idx_str = iid_key.split("::")
            if not self._can_edit_tasks(b_id):
                return
            if self._booking_has_payments(b_id):
                messagebox.showwarning("Charges locked", "Service charges cannot change after payment.")
                return
            rec_idx = int(rec_idx_str)
            records = self.maintenance_records.get(b_id, [])
            if 0 <= rec_idx < len(records):
                if len(records) == 1:
                    messagebox.showwarning("Task required", "A booking must keep at least one service task.")
                    return
                if not messagebox.askyesno("Remove task", "Remove this task and its charge from the booking?"):
                    return
                del records[rec_idx]
                if not records:
                    self.maintenance_records.pop(b_id, None)
                self._save_maintenance_records()

                self._sync_checklist_to_booking(b_id)
                self._refresh_checklist()

    def _sync_checklist_to_booking(self, booking_id):
        sync_checklist_to_booking(booking_id, BOOKINGS_FILE, self.maintenance_file)
        self._refresh_bookings_table()
        self._refresh_cost_booking_choices()
        self._refresh_report_date_choices()

    #Service Cost Calculator
    def _build_module4_tab(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="4. Costs & Receipts")
        top = ttk.Frame(tab, padding=(18, 14))
        top.pack(fill=tk.X)
        ttk.Label(top, text="Booking / Job ID:").pack(side=tk.LEFT, padx=(0, 8))
        self.combo_cost_booking = ttk.Combobox(top, width=22, state="readonly")
        self.combo_cost_booking.pack(side=tk.LEFT)
        self.combo_cost_booking.bind("<<ComboboxSelected>>", self._cost_selected)
        ttk.Button(top, text="Refresh", command=self._refresh_cost_calculator).pack(side=tk.LEFT, padx=10)
        status_row = ttk.Frame(tab, padding=(18, 0, 18, 12))
        status_row.pack(fill=tk.X)
        self.cost_status_label = ttk.Label(status_row, text="", style="Neutral.Badge.TLabel")
        self.cost_status_label.pack(side=tk.LEFT, padx=(0, 10))
        self.payment_status_badge = ttk.Label(status_row, text="", style="Neutral.Badge.TLabel")
        self.payment_status_badge.pack(side=tk.LEFT)
        columns = ("Service ID", "Maintenance Service", "Base Price", "Labour Charge", "Total", "Date & Time")
        self.cost_tree = ttk.Treeview(tab, columns=columns, show="headings", height=12)
        for column, width in zip(columns, [100, 260, 110, 110, 110, 160]):
            self.cost_tree.heading(column, text=column)
            self.cost_tree.column(column, width=width, anchor=tk.CENTER)
        self.cost_tree.column("Maintenance Service", anchor=tk.W)
        self.cost_tree.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)
        footer = ttk.Frame(tab, padding=(18, 12))
        footer.pack(fill=tk.X)
        totals = ttk.Frame(footer)
        totals.pack(side=tk.LEFT)
        self.cost_total_label = ttk.Label(totals, text="", font=("Helvetica", 11, "bold"))
        self.cost_total_label.pack(anchor=tk.W)
        self.cost_payment_label = ttk.Label(totals, text="", style="Muted.TLabel")
        self.cost_payment_label.pack(anchor=tk.W, pady=(6, 0))
        actions = ttk.Frame(footer)
        actions.pack(side=tk.RIGHT)
        self.pay_button = ttk.Button(actions, text="Pay", command=self._open_payment_window, style="Primary.TButton")
        self.pay_button.pack(side=tk.LEFT, padx=(0, 8))
        self.receipt_button = ttk.Button(actions, text="Export Cost Receipt", command=self._export_cost_receipt, style="Export.TButton")
        self.receipt_button.bind("<Button-1>", self._receipt_disabled_click)
        self.receipt_button.pack(side=tk.LEFT)
        self.receipt_help_label = ttk.Label(tab, text="", style="Muted.TLabel")
        self.receipt_help_label.pack(anchor=tk.E, padx=18, pady=(0, 8))
        self._refresh_cost_booking_choices()

    def _receipt_disabled_click(self, event):
        if self.receipt_button.instate(["disabled"]):
            messagebox.showwarning("Receipt unavailable", self.receipt_unavailable_reason)
            return "break"

    def _refresh_cost_booking_choices(self):
        if not hasattr(self, "combo_cost_booking"):
            return
        booking_ids = sorted([b["booking_id"] for b in load_bookings()
                              if b["booking_status"] != "Cancelled"])
        current = self.combo_cost_booking.get()
        self.combo_cost_booking["values"] = booking_ids
        if current in booking_ids:
            self.combo_cost_booking.set(current)
        elif booking_ids:
            self.combo_cost_booking.set(booking_ids[0])
        else:
            self.combo_cost_booking.set("")
        self._refresh_cost_calculator()

    def _refresh_cost_calculator(self):
        booking_id = self.combo_cost_booking.get().strip().upper()
        for item in self.cost_tree.get_children():
            self.cost_tree.delete(item)
        total_cost = 0.0
        records = self.maintenance_records.get(booking_id, [])
        for record in records:
            base_price = float(record["base_price"])
            labour_charge = float(record["labour_charge"])
            item_total = base_price + labour_charge
            total_cost += item_total
            ts = record.get("timestamp", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            base_text = f"RM {base_price:.2f}"
            labour_text = f"RM {labour_charge:.2f}"
            if record.get("category") == "Imported total; original price split unavailable":
                base_text = "Unavailable"
                labour_text = "Unavailable"
            self.cost_tree.insert("", tk.END, values=(record["service_id"], record["service_name"], base_text, labour_text, f"RM {item_total:.2f}", ts))
        calc = calculate_itemised_cost(records)
        booking = self._selected_cost_booking()
        self.pay_button.state(["disabled"])
        self.receipt_button.state(["disabled"])
        self.receipt_unavailable_reason = "Select a booking."
        self.cost_status_label.configure(text="No service selected", style="Neutral.Badge.TLabel")
        self.payment_status_badge.configure(text="No payment selected", style="Neutral.Badge.TLabel")
        self.cost_payment_label.configure(text="")
        total = calc["total_estimated_amount"]
        if booking:
            summary = get_payment_summary(booking)
            total = summary["total"]
            progress_style = "Green" if booking["booking_status"] == "Completed" else "Amber"
            payment_style = {"Paid": "Green", "Partially Paid": "Amber", "Unpaid": "Red"}[summary["status"]]
            self.cost_status_label.configure(text="Service: " + booking["booking_status"], style=progress_style + ".Badge.TLabel")
            self.payment_status_badge.configure(text="Payment: " + summary["status"], style=payment_style + ".Badge.TLabel")
            self.cost_payment_label.configure(text=f"Paid: RM {summary['paid']:.2f}    |    Outstanding: RM {summary['balance']:.2f}")
            if summary["balance"] > 0:
                self.pay_button.state(["!disabled"])
            self.receipt_unavailable_reason = "No Payment Received // No Receipt Generated"
            if summary["paid"] > 0:
                if not records:
                    self.receipt_unavailable_reason = "This booking has no service items."
                elif any([r.get("category") == "Imported total; original price split unavailable" for r in records]):
                    self.receipt_unavailable_reason = "Confirm the base and labour prices first."
                elif round(calc["total_estimated_amount"], 2) != summary["total"]:
                    self.receipt_unavailable_reason = "Booking and service totals do not match."
                else:
                    self.receipt_button.state(["!disabled"])
                    self.receipt_unavailable_reason = ""
        self.receipt_help_label.configure(text=self.receipt_unavailable_reason)
        self.cost_total_label.configure(text=f"Subtotal: RM {calc['subtotal']:.2f}    |    Tax (6%): RM {calc['tax_amount']:.2f}    |    Total: RM {total:.2f}")
        self._colour_tables()

    def _selected_cost_booking(self):
        booking_id = self.combo_cost_booking.get()
        for booking in load_bookings():
            if booking["booking_id"] == booking_id and booking["booking_status"] != "Cancelled":
                return booking
        return None

    def _open_payment_window(self):
        booking = self._selected_cost_booking()
        if not booking:
            return
        if get_payment_summary(booking)["balance"] <= 0:
            return
        if hasattr(self, "payment_window") and self.payment_window.winfo_exists():
            self.payment_window.lift()
            return
        self.payment_window = PaymentWindow(self.root, booking["booking_id"], self._payment_recorded)

    def _payment_recorded(self):
        self._refresh_cost_calculator()
        self._refresh_report_date_choices()
        self._update_workspace_summary()

    def _export_cost_receipt(self):
        booking_id = self.combo_cost_booking.get().strip().upper()
        for booking in load_bookings():
            if booking["booking_id"] == booking_id:
                if booking["booking_status"] == "Cancelled":
                    messagebox.showwarning("Cancelled booking", "A cancelled booking cannot have a receipt.")
                    return
                success, result = export_cost_receipt_file(
                    booking_id, booking["vehicle_plate"], booking["service_date"],
                    self.maintenance_records.get(booking_id, []))
                if success:
                    messagebox.showinfo("Receipt saved", result)
                else:
                    messagebox.showerror("Receipt unavailable", result)
                return
        messagebox.showwarning("Select booking", "Please select an existing booking.")

    # Workshop Summary and Reporting
    def _build_module5_tab(self):
        tab = ttk.Frame(self.notebook, padding=(22, 16))
        self.notebook.add(tab, text="5. Reports")
        self.report_type = "daily"
        self.report_text = ""
        self.report_dates = set()
        date_row = ttk.Frame(tab)
        date_row.pack(fill=tk.X)
        ttk.Label(date_row, text="Target date").pack(side=tk.LEFT, padx=(0, 10))
        self.combo_report_date = ttk.Combobox(date_row, state="readonly", width=16)
        self.combo_report_date.pack(side=tk.LEFT)
        self.combo_report_date.bind("<<ComboboxSelected>>", self._report_date_event)
        self.report_calendar_button = ttk.Button(date_row, text="Open calendar", command=self._open_report_calendar)
        self.report_calendar_button.pack(side=tk.LEFT, padx=8)
        actions = ttk.Frame(tab)
        actions.pack(fill=tk.X, pady=(14, 14))
        self.report_daily_button = ttk.Button(actions, text="Daily summary", command=self._gui_daily_summary)
        self.report_monthly_button = ttk.Button(actions, text="Monthly summary", command=self._gui_monthly_summary)
        self.report_stats_button = ttk.Button(actions, text="Monthly statistics", command=self._gui_stats_dashboard)
        for button in [self.report_daily_button, self.report_monthly_button, self.report_stats_button]:
            button.pack(side=tk.LEFT, padx=(0, 8))
        self.report_export_button = ttk.Button(actions, text="Export daily summary", command=self._gui_export_report,
                                               style="Primary.TButton")
        self.report_export_button.pack(side=tk.RIGHT)
        self.report_preview_heading = ttk.Label(tab, text="", style="Muted.TLabel")
        self.report_preview_heading.pack(anchor=tk.W, pady=(0, 8))
        report_frame = ttk.Frame(tab)
        report_frame.pack(fill=tk.BOTH, expand=True)
        self.txt_mod5_report = tk.Text(report_frame, height=16, font=("Courier", 11), padx=20, pady=18,
                                       bg="#F8FAFC", fg="#1E293B", relief="flat", borderwidth=0,
                                       highlightthickness=1, highlightbackground="#E2E8F0", wrap="word")
        report_scroll = ttk.Scrollbar(report_frame, orient="vertical", command=self.txt_mod5_report.yview)
        report_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.txt_mod5_report.configure(yscrollcommand=report_scroll.set)
        self.txt_mod5_report.pack(fill=tk.BOTH, expand=True)
        self._refresh_report_date_choices()

    def _refresh_report_date_choices(self):
        if not hasattr(self, "combo_report_date"):
            return
        dates = sorted(set([b["service_date"] for b in load_bookings()]))
        self.report_dates = set(dates)
        self.combo_report_date["values"] = dates
        current = self.combo_report_date.get()
        if current not in self.report_dates:
            self.combo_report_date.set(dates[-1] if dates else "")
        state = "!disabled" if dates else "disabled"
        for button in [self.report_calendar_button, self.report_daily_button, self.report_monthly_button,
                       self.report_stats_button, self.report_export_button]:
            button.state([state])
        self._render_report()

    def _gui_daily_summary(self):
        self.report_type = "daily"
        self._render_report()

    def _gui_monthly_summary(self):
        self.report_type = "monthly"
        self._render_report()

    def _gui_stats_dashboard(self):
        self.report_type = "statistics"
        self._render_report()

    def _open_report_calendar(self):
        if not self.report_dates:
            return
        self._open_date_picker(self.combo_report_date.get(), self._report_date_selected, self.report_dates)

    def _report_date_event(self, event):
        self._render_report()

    def _report_date_selected(self, date_value):
        # Recheck the file: bookings may have been removed while the calendar was open
        self.report_dates = set([b["service_date"] for b in load_bookings()])
        if date_value not in self.report_dates:
            self._refresh_report_date_choices()
            return
        self.combo_report_date.set(date_value)
        self._render_report()

    def _render_report(self):
        if not hasattr(self, "txt_mod5_report"):
            return
        date_value = self.combo_report_date.get()
        bookings = load_bookings()
        available = set([b["service_date"] for b in bookings])
        labels = {"daily": "Daily summary", "monthly": "Monthly summary", "statistics": "Monthly statistics"}
        report_label = labels[self.report_type]
        if date_value not in available:
            self.report_text = "No report available. Create a service booking to see workshop reports."
            self.report_preview_heading.configure(text="No booking records available")
            self.report_export_button.state(["disabled"])
        else:
            if self.report_type == "daily":
                self.report_text = generate_daily_summary_text(bookings, date_value)
            elif self.report_type == "monthly":
                self.report_text = generate_monthly_summary_text(bookings, date_value[:7])
            else:
                self.report_text = generate_stats_dashboard_text(bookings, date_value[:7], self.maintenance_records)
            period = date_value if self.report_type == "daily" else date_value[:7]
            self.report_preview_heading.configure(text=report_label + "  /  " + period + "  /  Preview")
            self.report_export_button.state(["!disabled"])
        self.report_export_button.configure(text="Export " + report_label.lower())
        for report_type, button in [("daily", self.report_daily_button), ("monthly", self.report_monthly_button),
                                    ("statistics", self.report_stats_button)]:
            button.configure(style="Primary.TButton" if report_type == self.report_type else "TButton")
        self.txt_mod5_report.configure(state="normal")
        self.txt_mod5_report.delete("1.0", tk.END)
        self.txt_mod5_report.insert(tk.END, self.report_text)
        self.txt_mod5_report.configure(state="disabled")

    def _gui_export_report(self):
        # Refresh first so the exported text is precisely the current preview
        self._refresh_report_date_choices()
        if not self.report_dates:
            messagebox.showwarning("No report", "There are no booking records to export.")
            return
        date_value = self.combo_report_date.get()
        period = date_value if self.report_type == "daily" else date_value[:7]
        filename = self.report_type + "_report_" + period.replace("-", "_") + ".txt"
        filepath = filedialog.asksaveasfilename(parent=self.root, title="Save workshop report",
                                               initialdir=BASE_DIR, initialfile=filename,
                                               defaultextension=".txt", filetypes=[("Text report", "*.txt")])
        if not filepath:
            return
        success, result = export_report_file(self.report_text, filepath)
        if success:
            messagebox.showinfo("Report saved", result)
        else:
            messagebox.showerror("Export failed", result)


# Main Driver Execution

def show_callback_error(error_type, error, traceback):
    messagebox.showerror("Action failed", str(error))


def main():
    root = tk.Tk()
    root.report_callback_exception = show_callback_error
    login_screen = LoginWindow(root)
    root.mainloop()


if __name__ == "__main__":
    main()
