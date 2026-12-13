import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import hashlib
from datetime import datetime

DB_NAME = "school_requests.db"

def db():
    return sqlite3.connect(DB_NAME)

def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()

def initialize_database():
    with db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('student', 'teacher')),
                full_name TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_user_id INTEGER NOT NULL,
                student_name TEXT NOT NULL,
                student_id TEXT NOT NULL,
                grade_section TEXT NOT NULL,
                request_type TEXT NOT NULL,
                details TEXT NOT NULL,
                date_submitted TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                teacher_remarks TEXT DEFAULT '',
                FOREIGN KEY(student_user_id) REFERENCES users(id)
            )
        """)
        # Demo teacher account. Change the password after first login.
        teacher = conn.execute("SELECT id FROM users WHERE username = ?", ("teacher",)).fetchone()
        if not teacher:
            conn.execute(
                "INSERT INTO users (username, password_hash, role, full_name) VALUES (?, ?, ?, ?)",
                ("teacher", hash_password("teacher123"), "teacher", "School Teacher")
            )

class SchoolRequestSystem:
    def __init__(self, root):
        self.root = root
        self.root.title("School Request System")
        self.root.geometry("1100x700")
        self.root.minsize(940, 600)
        self.user = None
        self.setup_style()
        self.show_login()

    def setup_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("AppTitle.TLabel", font=("Arial", 21, "bold"))
        style.configure("Section.TLabel", font=("Arial", 12, "bold"))
        style.configure("Treeview", rowheight=28, font=("Arial", 10))
        style.configure("Treeview.Heading", font=("Arial", 10, "bold"))
        style.configure("Primary.TButton", font=("Arial", 10, "bold"))

    def clear_window(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def show_login(self):
        self.user = None
        self.clear_window()
        outer = ttk.Frame(self.root, padding=35)
        outer.pack(expand=True)
        ttk.Label(outer, text="SCHOOL REQUEST SYSTEM", style="AppTitle.TLabel").pack(pady=(0, 5))
        ttk.Label(outer, text="Choose your account type and sign in").pack(pady=(0, 20))

        card = ttk.LabelFrame(outer, text="Login", padding=22)
        card.pack()
        self.login_role = tk.StringVar(value="student")
        role_row = ttk.Frame(card)
        role_row.pack(fill="x", pady=(0, 12))
        ttk.Radiobutton(role_row, text="Student", variable=self.login_role,
                        value="student").pack(side="left", padx=(0, 20))
        ttk.Radiobutton(role_row, text="Teacher", variable=self.login_role,
                        value="teacher").pack(side="left")

        self.login_username = tk.StringVar()
        self.login_password = tk.StringVar()
        ttk.Label(card, text="Username").pack(anchor="w")
        ttk.Entry(card, textvariable=self.login_username, width=34).pack(pady=(3, 10))
        ttk.Label(card, text="Password").pack(anchor="w")
        ttk.Entry(card, textvariable=self.login_password, show="*", width=34).pack(pady=(3, 14))
        ttk.Button(card, text="Log In", command=self.login, style="Primary.TButton").pack(fill="x")
        ttk.Button(card, text="Create Student Account", command=self.show_register).pack(fill="x", pady=(8, 0))
        ttk.Label(outer, text="Teacher demo login: teacher  |  Password: teacher123",
                  foreground="#555").pack(pady=(15, 0))
        ttk.Label(outer, text="Students: create your own account using the registration button.",
                  foreground="#555").pack(pady=(4, 0))

    def login(self):
        username = self.login_username.get().strip()
        password = self.login_password.get()
        role = self.login_role.get()
        if not username or not password:
            messagebox.showwarning("Missing Information", "Enter your username and password.")
            return
        with db() as conn:
            row = conn.execute("""
                SELECT id, username, password_hash, role, full_name
                FROM users WHERE username = ? AND role = ?
            """, (username, role)).fetchone()
        if not row or row[2] != hash_password(password):
            messagebox.showerror("Login Failed", "Incorrect username, password, or account type.")
            return
        self.user = {"id": row[0], "username": row[1], "role": row[3], "full_name": row[4]}
        if role == "student":
            self.show_student_dashboard()
        else:
            self.show_teacher_dashboard()

    def show_register(self):
        self.clear_window()
        frame = ttk.Frame(self.root, padding=35)
        frame.pack(expand=True)
        ttk.Label(frame, text="STUDENT REGISTRATION", style="AppTitle.TLabel").pack(pady=(0, 18))
        form = ttk.LabelFrame(frame, text="Create Student Account", padding=20)
        form.pack()
        self.reg_name = tk.StringVar()
        self.reg_username = tk.StringVar()
        self.reg_password = tk.StringVar()
        self.reg_confirm = tk.StringVar()
        for label, var, show in [
            ("Full Name", self.reg_name, ""),
            ("Create Username", self.reg_username, ""),
            ("Create Password", self.reg_password, "*"),
            ("Confirm Password", self.reg_confirm, "*")
        ]:
            ttk.Label(form, text=label).pack(anchor="w")
            ttk.Entry(form, textvariable=var, width=36, show=show).pack(pady=(3, 10))
        ttk.Button(form, text="Register", command=self.register_student).pack(fill="x")
        ttk.Button(form, text="Back to Login", command=self.show_login).pack(fill="x", pady=(8, 0))

    def register_student(self):
        name = self.reg_name.get().strip()
        username = self.reg_username.get().strip()
        password = self.reg_password.get()
        confirm = self.reg_confirm.get()
        if not all([name, username, password, confirm]):
            messagebox.showwarning("Missing Information", "Complete all registration fields.")
            return
        if len(password) < 6:
            messagebox.showwarning("Password Too Short", "Use at least 6 characters for your password.")
            return
        if password != confirm:
            messagebox.showerror("Password Mismatch", "The passwords do not match.")
            return
        try:
            with db() as conn:
                conn.execute("""
                    INSERT INTO users (username, password_hash, role, full_name)
                    VALUES (?, ?, 'student', ?)
                """, (username, hash_password(password), name))
            messagebox.showinfo("Registration Complete", "Student account created. You can now log in.")
            self.show_login()
        except sqlite3.IntegrityError:
            messagebox.showerror("Username Taken", "That username is already in use. Choose another.")

    def header(self, title, subtitle):
        top = ttk.Frame(self.root, padding=(18, 14))
        top.pack(fill="x")
        left = ttk.Frame(top)
        left.pack(side="left", fill="x", expand=True)
        ttk.Label(left, text=title, style="AppTitle.TLabel").pack(anchor="w")
        ttk.Label(left, text=subtitle).pack(anchor="w", pady=(3, 0))
        ttk.Button(top, text="Log Out", command=self.show_login).pack(side="right", anchor="n")

    def show_student_dashboard(self):
        self.clear_window()
        self.header("STUDENT DASHBOARD", f"Welcome, {self.user['full_name']} — submit a request and track its status.")
        body = ttk.Frame(self.root, padding=16)
        body.pack(fill="both", expand=True)

        form = ttk.LabelFrame(body, text="Submit New Request", padding=12)
        form.pack(side="left", fill="y", padx=(0, 14))
        self.stud_id = tk.StringVar()
        self.stud_section = tk.StringVar()
        self.stud_type = tk.StringVar(value="Certificate of Enrollment")
        ttk.Label(form, text="Student ID").pack(anchor="w", pady=(4, 2))
        ttk.Entry(form, textvariable=self.stud_id, width=31).pack(fill="x", pady=(0, 8))
        ttk.Label(form, text="Grade / Year & Section").pack(anchor="w", pady=(4, 2))
        ttk.Entry(form, textvariable=self.stud_section, width=31).pack(fill="x", pady=(0, 8))
        ttk.Label(form, text="Request Type").pack(anchor="w", pady=(4, 2))
        ttk.Combobox(form, textvariable=self.stud_type, state="readonly", width=28,
                     values=["Certificate of Enrollment", "Good Moral Certificate",
                             "Transcript of Records", "School ID Replacement",
                             "Leave / Absence Request", "Other"]).pack(fill="x", pady=(0, 8))
        ttk.Label(form, text="Reason / Request Details").pack(anchor="w", pady=(4, 2))
        self.stud_details = tk.Text(form, width=31, height=8, wrap="word")
        self.stud_details.pack(fill="x")
        ttk.Button(form, text="Submit Request", command=self.submit_student_request,
                   style="Primary.TButton").pack(fill="x", pady=(12, 0))

        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True)
        ttk.Label(right, text="MY REQUESTS", style="Section.TLabel").pack(anchor="w", pady=(0, 8))
        cols = ("id", "type", "date", "status", "remarks")
        self.student_tree = ttk.Treeview(right, columns=cols, show="headings")
        for col, label, width in [
            ("id", "No.", 45), ("type", "Request Type", 190),
            ("date", "Date Submitted", 135), ("status", "Status", 105),
            ("remarks", "Teacher Remarks", 220)
        ]:
            self.student_tree.heading(col, text=label)
            self.student_tree.column(col, width=width, anchor="w")
        self.student_tree.pack(fill="both", expand=True)
        ttk.Button(right, text="Refresh My Requests", command=self.load_student_requests).pack(anchor="e", pady=8)
        self.load_student_requests()

    def submit_student_request(self):
        student_id = self.stud_id.get().strip()
        section = self.stud_section.get().strip()
        request_type = self.stud_type.get()
        details = self.stud_details.get("1.0", "end").strip()
        if not all([student_id, section, details]):
            messagebox.showwarning("Missing Information", "Complete Student ID, Grade/Section, and request details.")
            return
        with db() as conn:
            conn.execute("""
                INSERT INTO requests
                (student_user_id, student_name, student_id, grade_section,
                 request_type, details, date_submitted)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (self.user["id"], self.user["full_name"], student_id, section,
                  request_type, details, datetime.now().strftime("%Y-%m-%d %H:%M")))
        self.stud_id.set("")
        self.stud_section.set("")
        self.stud_details.delete("1.0", "end")
        messagebox.showinfo("Request Submitted", "Your request has been sent to the teacher.")
        self.load_student_requests()

    def load_student_requests(self):
        for item in self.student_tree.get_children():
            self.student_tree.delete(item)
        with db() as conn:
            rows = conn.execute("""
                SELECT id, request_type, date_submitted, status, teacher_remarks
                FROM requests WHERE student_user_id = ? ORDER BY id DESC
            """, (self.user["id"],)).fetchall()
        for row in rows:
            self.student_tree.insert("", "end", values=row)

    def show_teacher_dashboard(self):
        self.clear_window()
        self.header("TEACHER DASHBOARD", f"Welcome, {self.user['full_name']} — manage all student requests.")
        body = ttk.Frame(self.root, padding=16)
        body.pack(fill="both", expand=True)
        toolbar = ttk.Frame(body)
        toolbar.pack(fill="x", pady=(0, 8))
        ttk.Label(toolbar, text="ALL STUDENT REQUESTS", style="Section.TLabel").pack(side="left")
        self.teacher_search = tk.StringVar()
        ttk.Label(toolbar, text="Search:").pack(side="left", padx=(20, 5))
        search = ttk.Entry(toolbar, textvariable=self.teacher_search, width=25)
        search.pack(side="left")
        search.bind("<KeyRelease>", lambda _e: self.load_teacher_requests())
        ttk.Button(toolbar, text="Refresh", command=self.load_teacher_requests).pack(side="right")

        cols = ("id", "student", "student_id", "section", "type", "date", "status")
        self.teacher_tree = ttk.Treeview(body, columns=cols, show="headings", height=13)
        config = [
            ("id", "No.", 45), ("student", "Student Name", 150),
            ("student_id", "Student ID", 95), ("section", "Grade/Section", 115),
            ("type", "Request Type", 180), ("date", "Date Submitted", 130),
            ("status", "Status", 100)
        ]
        for col, label, width in config:
            self.teacher_tree.heading(col, text=label)
            self.teacher_tree.column(col, width=width, anchor="w")
        self.teacher_tree.pack(fill="both", expand=True)
        self.teacher_tree.bind("<<TreeviewSelect>>", self.select_teacher_request)

        update = ttk.LabelFrame(body, text="Review Selected Request", padding=12)
        update.pack(fill="x", pady=(12, 0))
        self.selected_request = None
        self.teacher_details = tk.StringVar(value="Select a request above to see its details.")
        ttk.Label(update, textvariable=self.teacher_details, wraplength=950).grid(
            row=0, column=0, columnspan=4, sticky="w", pady=(0, 10))
        ttk.Label(update, text="Status").grid(row=1, column=0, sticky="w")
        self.teacher_status = tk.StringVar(value="Pending")
        ttk.Combobox(update, textvariable=self.teacher_status, state="readonly", width=18,
                     values=["Pending", "Processing", "Approved", "Rejected", "Completed"]).grid(
                         row=2, column=0, padx=(0, 12), sticky="w")
        ttk.Label(update, text="Teacher Remarks").grid(row=1, column=1, sticky="w")
        self.teacher_remarks = tk.StringVar()
        ttk.Entry(update, textvariable=self.teacher_remarks).grid(
            row=2, column=1, sticky="ew", padx=(0, 12))
        ttk.Button(update, text="Save Changes", command=self.update_teacher_request,
                   style="Primary.TButton").grid(row=2, column=2)
        ttk.Button(update, text="Delete Request", command=self.delete_teacher_request).grid(
            row=2, column=3, padx=(8, 0))
        update.columnconfigure(1, weight=1)
        self.load_teacher_requests()

    def load_teacher_requests(self):
        for item in self.teacher_tree.get_children():
            self.teacher_tree.delete(item)
        term = self.teacher_search.get().strip()
        with db() as conn:
            rows = conn.execute("""
                SELECT id, student_name, student_id, grade_section,
                       request_type, date_submitted, status
                FROM requests
                WHERE student_name LIKE ? OR student_id LIKE ? OR request_type LIKE ?
                ORDER BY id DESC
            """, (f"%{term}%", f"%{term}%", f"%{term}%")).fetchall()
        for row in rows:
            self.teacher_tree.insert("", "end", values=row)

    def select_teacher_request(self, _event=None):
        selected = self.teacher_tree.selection()
        if not selected:
            return
        request_id = int(self.teacher_tree.item(selected[0], "values")[0])
        with db() as conn:
            row = conn.execute("""
                SELECT student_name, student_id, grade_section, request_type,
                       details, date_submitted, status, teacher_remarks
                FROM requests WHERE id = ?
            """, (request_id,)).fetchone()
        if row:
            self.selected_request = request_id
            self.teacher_details.set(
                f"Student: {row[0]} | Student ID: {row[1]} | Grade/Section: {row[2]} | "
                f"Type: {row[3]} | Date: {row[5]} | Details: {row[4]}"
            )
            self.teacher_status.set(row[6])
            self.teacher_remarks.set(row[7] or "")

    def update_teacher_request(self):
        if self.selected_request is None:
            messagebox.showwarning("No Request Selected", "Select a request from the list first.")
            return
        with db() as conn:
            conn.execute("""
                UPDATE requests SET status = ?, teacher_remarks = ? WHERE id = ?
            """, (self.teacher_status.get(), self.teacher_remarks.get().strip(),
                  self.selected_request))
        messagebox.showinfo("Saved", "The request has been updated.")
        self.load_teacher_requests()

    def delete_teacher_request(self):
        if self.selected_request is None:
            messagebox.showwarning("No Request Selected", "Select a request to delete.")
            return
        if not messagebox.askyesno("Confirm Delete", "Permanently delete this request?"):
            return
        with db() as conn:
            conn.execute("DELETE FROM requests WHERE id = ?", (self.selected_request,))
        self.selected_request = None
        self.teacher_details.set("Select a request above to see its details.")
        self.teacher_status.set("Pending")
        self.teacher_remarks.set("")
        self.load_teacher_requests()


if __name__ == "__main__":
    initialize_database()
    root = tk.Tk()
    SchoolRequestSystem(root)
    root.mainloop()
