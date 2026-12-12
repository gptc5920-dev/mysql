from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import sqlite3
from pathlib import Path

app = Flask(__name__)
app.secret_key = "change-this-secret-key-before-deployment"
DATABASE = Path(__file__).with_name("expense_tracker.db")


# Connect to the SQLite database.
def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


# Create the three tables when the application first runs.
def init_db():
    connection = get_db_connection()
    connection.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS categories (
            category_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category_name TEXT NOT NULL,
            category_type TEXT NOT NULL CHECK(category_type IN ('Income', 'Expense')),
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
            UNIQUE(user_id, category_name, category_type)
        );

        CREATE TABLE IF NOT EXISTS transactions (
            transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category_id INTEGER NOT NULL,
            amount NUMERIC NOT NULL CHECK(amount > 0),
            description TEXT NOT NULL,
            transaction_date TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES categories(category_id)
        );
    """)
    connection.commit()
    connection.close()


# Require login before opening protected pages.
def login_required(route_function):
    @wraps(route_function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return route_function(*args, **kwargs)
    return wrapper


# Add starter categories for a newly registered user.
def add_default_categories(user_id):
    defaults = [
        ("Salary", "Income"),
        ("Allowance", "Income"),
        ("Food", "Expense"),
        ("Transportation", "Expense"),
        ("Bills", "Expense"),
        ("School", "Expense"),
        ("Others", "Expense")
    ]
    connection = get_db_connection()
    connection.executemany(
        "INSERT INTO categories (user_id, category_name, category_type) VALUES (?, ?, ?)",
        [(user_id, name, kind) for name, kind in defaults]
    )
    connection.commit()
    connection.close()


@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if len(username) < 3:
            flash("Username must contain at least 3 characters.", "error")
            return render_template("register.html")
        if len(password) < 6:
            flash("Password must contain at least 6 characters.", "error")
            return render_template("register.html")

        connection = get_db_connection()
        try:
            cursor = connection.execute(
                "INSERT INTO users (username, password) VALUES (?, ?)",
                (username, generate_password_hash(password))
            )
            user_id = cursor.lastrowid
            connection.commit()
            add_default_categories(user_id)
            flash("Account created. You can now log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("That username is already taken.", "error")
        finally:
            connection.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        connection = get_db_connection()
        user = connection.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
        connection.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["user_id"]
            session["username"] = user["username"]
            return redirect(url_for("dashboard"))

        flash("Incorrect username or password.", "error")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["user_id"]
    connection = get_db_connection()

    totals = connection.execute("""
        SELECT
            COALESCE(SUM(CASE WHEN c.category_type = 'Income' THEN t.amount ELSE 0 END), 0) AS income,
            COALESCE(SUM(CASE WHEN c.category_type = 'Expense' THEN t.amount ELSE 0 END), 0) AS expenses
        FROM transactions t
        JOIN categories c ON t.category_id = c.category_id
        WHERE t.user_id = ?
    """, (user_id,)).fetchone()

    recent = connection.execute("""
        SELECT t.*, c.category_name, c.category_type
        FROM transactions t
        JOIN categories c ON t.category_id = c.category_id
        WHERE t.user_id = ?
        ORDER BY t.transaction_date DESC, t.transaction_id DESC
        LIMIT 5
    """, (user_id,)).fetchall()
    connection.close()

    income = float(totals["income"])
    expenses = float(totals["expenses"])
    return render_template(
        "dashboard.html",
        income=income,
        expenses=expenses,
        balance=income - expenses,
        recent=recent
    )


@app.route("/transactions")
@login_required
def transactions():
    connection = get_db_connection()
    rows = connection.execute("""
        SELECT t.*, c.category_name, c.category_type
        FROM transactions t
        JOIN categories c ON t.category_id = c.category_id
        WHERE t.user_id = ?
        ORDER BY t.transaction_date DESC, t.transaction_id DESC
    """, (session["user_id"],)).fetchall()
    connection.close()
    return render_template("transactions.html", transactions=rows)


@app.route("/transactions/add", methods=["GET", "POST"])
@login_required
def add_transaction():
    connection = get_db_connection()
    categories = connection.execute(
        "SELECT * FROM categories WHERE user_id = ? ORDER BY category_type, category_name",
        (session["user_id"],)
    ).fetchall()

    if request.method == "POST":
        category_id = request.form.get("category_id", type=int)
        amount = request.form.get("amount", type=float)
        description = request.form.get("description", "").strip()
        transaction_date = request.form.get("transaction_date", "")

        valid_category = connection.execute(
            "SELECT category_id FROM categories WHERE category_id = ? AND user_id = ?",
            (category_id, session["user_id"])
        ).fetchone()

        if not valid_category or amount is None or amount <= 0 or not description or not transaction_date:
            flash("Please enter valid information. Amount must be greater than zero.", "error")
        else:
            connection.execute("""
                INSERT INTO transactions (user_id, category_id, amount, description, transaction_date)
                VALUES (?, ?, ?, ?, ?)
            """, (session["user_id"], category_id, amount, description, transaction_date))
            connection.commit()
            connection.close()
            flash("Transaction added successfully.", "success")
            return redirect(url_for("transactions"))

    connection.close()
    return render_template("transaction_form.html", categories=categories, transaction=None, page_title="Add Transaction")


@app.route("/transactions/edit/<int:transaction_id>", methods=["GET", "POST"])
@login_required
def edit_transaction(transaction_id):
    connection = get_db_connection()
    transaction = connection.execute(
        "SELECT * FROM transactions WHERE transaction_id = ? AND user_id = ?",
        (transaction_id, session["user_id"])
    ).fetchone()

    if transaction is None:
        connection.close()
        flash("Transaction not found.", "error")
        return redirect(url_for("transactions"))

    categories = connection.execute(
        "SELECT * FROM categories WHERE user_id = ? ORDER BY category_type, category_name",
        (session["user_id"],)
    ).fetchall()

    if request.method == "POST":
        category_id = request.form.get("category_id", type=int)
        amount = request.form.get("amount", type=float)
        description = request.form.get("description", "").strip()
        transaction_date = request.form.get("transaction_date", "")
        valid_category = connection.execute(
            "SELECT category_id FROM categories WHERE category_id = ? AND user_id = ?",
            (category_id, session["user_id"])
        ).fetchone()

        if not valid_category or amount is None or amount <= 0 or not description or not transaction_date:
            flash("Please enter valid information. Amount must be greater than zero.", "error")
        else:
            connection.execute("""
                UPDATE transactions
                SET category_id = ?, amount = ?, description = ?, transaction_date = ?
                WHERE transaction_id = ? AND user_id = ?
            """, (category_id, amount, description, transaction_date, transaction_id, session["user_id"]))
            connection.commit()
            connection.close()
            flash("Transaction updated successfully.", "success")
            return redirect(url_for("transactions"))

    connection.close()
    return render_template("transaction_form.html", categories=categories, transaction=transaction, page_title="Edit Transaction")


@app.route("/transactions/delete/<int:transaction_id>", methods=["POST"])
@login_required
def delete_transaction(transaction_id):
    connection = get_db_connection()
    connection.execute(
        "DELETE FROM transactions WHERE transaction_id = ? AND user_id = ?",
        (transaction_id, session["user_id"])
    )
    connection.commit()
    connection.close()
    flash("Transaction deleted.", "success")
    return redirect(url_for("transactions"))


@app.route("/categories", methods=["GET", "POST"])
@login_required
def categories():
    connection = get_db_connection()

    if request.method == "POST":
        name = request.form.get("category_name", "").strip()
        kind = request.form.get("category_type", "")
        if not name or kind not in ("Income", "Expense"):
            flash("Enter a category name and choose a valid type.", "error")
        else:
            try:
                connection.execute(
                    "INSERT INTO categories (user_id, category_name, category_type) VALUES (?, ?, ?)",
                    (session["user_id"], name, kind)
                )
                connection.commit()
                flash("Category added.", "success")
            except sqlite3.IntegrityError:
                flash("That category already exists for this type.", "error")

    rows = connection.execute(
        "SELECT * FROM categories WHERE user_id = ? ORDER BY category_type, category_name",
        (session["user_id"],)
    ).fetchall()
    connection.close()
    return render_template("categories.html", categories=rows)


@app.route("/categories/delete/<int:category_id>", methods=["POST"])
@login_required
def delete_category(category_id):
    connection = get_db_connection()
    used = connection.execute(
        "SELECT COUNT(*) AS total FROM transactions WHERE category_id = ? AND user_id = ?",
        (category_id, session["user_id"])
    ).fetchone()["total"]

    if used:
        flash("Cannot delete this category because it is used by a transaction.", "error")
    else:
        connection.execute(
            "DELETE FROM categories WHERE category_id = ? AND user_id = ?",
            (category_id, session["user_id"])
        )
        connection.commit()
        flash("Category deleted.", "success")

    connection.close()
    return redirect(url_for("categories"))


init_db()

if __name__ == "__main__":
    app.run(debug=False)
