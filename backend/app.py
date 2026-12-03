import os
import re
import secrets
import sqlite3
from datetime import datetime
from functools import wraps
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, abort, g
)

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
FRONTEND_DIR = PROJECT_DIR / "frontend"
DATABASE_DIR = BASE_DIR / "database"
DATABASE = DATABASE_DIR / "labuyostay.db"
UPLOAD_FOLDER = FRONTEND_DIR / "static" / "uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
PROJECT_LOCALITY = "Barangay Labuyo, Tangub City"

app = Flask(
    __name__,
    template_folder=str(FRONTEND_DIR / "templates"),
    static_folder=str(FRONTEND_DIR / "static"),
    static_url_path="/static"
)
app.config["SECRET_KEY"] = os.environ.get("LABUYOSTAY_SECRET", "change-this-development-secret-key")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    DATABASE_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        phone TEXT NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('tenant','owner','admin')),
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS houses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        owner_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        address TEXT NOT NULL,
        city TEXT NOT NULL,
        latitude REAL,
        longitude REAL,
        price REAL NOT NULL CHECK(price > 0),
        capacity INTEGER NOT NULL CHECK(capacity > 0),
        available_slots INTEGER NOT NULL CHECK(available_slots >= 0),
        description TEXT NOT NULL,
        restrictions TEXT DEFAULT '',
        amenities TEXT DEFAULT '',
        wifi TEXT DEFAULT 'Not specified',
        utilities TEXT DEFAULT 'Not specified',
        status TEXT NOT NULL DEFAULT 'Pending'
            CHECK(status IN ('Pending','Available','Rejected','Unavailable')),
        created_at TEXT NOT NULL,
        FOREIGN KEY(owner_id) REFERENCES users(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS house_photos (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        house_id INTEGER NOT NULL,
        category TEXT NOT NULL,
        filename TEXT NOT NULL,
        FOREIGN KEY(house_id) REFERENCES houses(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS reservations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tenant_id INTEGER NOT NULL,
        house_id INTEGER NOT NULL,
        reservation_date TEXT NOT NULL,
        requested_slots INTEGER NOT NULL DEFAULT 1,
        message TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'Pending'
            CHECK(status IN ('Pending','Approved','Rejected','Cancelled')),
        created_at TEXT NOT NULL,
        FOREIGN KEY(tenant_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY(house_id) REFERENCES houses(id) ON DELETE CASCADE
    );

    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        message TEXT NOT NULL,
        is_read INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
    );
    """)
    db.commit()

    def add_user(name, email, phone, password, role):
        existing = db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
        if not existing:
            db.execute(
                "INSERT INTO users(full_name,email,phone,password_hash,role,created_at) VALUES(?,?,?,?,?,?)",
                (name, email, phone, generate_password_hash(password), role, datetime.now().isoformat(timespec="minutes"))
            )

    add_user("LabuyoStay Administrator", "admin@labuyostay.local", "09000000000", "Admin123!", "admin")
    add_user("Demo Property Owner", "owner@labuyostay.local", "09123456789", "Owner123!", "owner")
    add_user("Demo Student Tenant", "tenant@labuyostay.local", "09987654321", "Tenant123!", "tenant")

    owner = db.execute("SELECT id FROM users WHERE email='owner@labuyostay.local'").fetchone()
    count = db.execute("SELECT COUNT(*) FROM houses").fetchone()[0]
    if count == 0 and owner:
        db.execute("""
            INSERT INTO houses(owner_id,name,address,city,latitude,longitude,price,capacity,
            available_slots,description,restrictions,amenities,wifi,utilities,status,created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            owner["id"], "Sample Labuyo Boarding House", "Barangay Labuyo", PROJECT_LOCALITY,
            None, None, 2500, 4, 3,
            "Affordable sample accommodation for students. Contact the owner for a viewing.",
            "Female only", "Bed, cabinet, shared kitchen, comfort room", "Available",
            "Water included; electricity shared", "Available", datetime.now().isoformat(timespec="minutes")
        ))
    db.commit()
    db.close()

@app.before_request
def csrf_protect():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    if request.method == "POST":
        submitted = request.form.get("csrf_token", "")
        if not secrets.compare_digest(submitted, session.get("csrf_token", "")):
            abort(400, description="Invalid form token. Refresh the page and try again.")

@app.context_processor
def inject_globals():
    user = None
    unread = 0
    if session.get("user_id"):
        db = get_db()
        user = db.execute("SELECT id,full_name,email,role FROM users WHERE id=?", (session["user_id"],)).fetchone()
        if user:
            unread = db.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0", (user["id"],)).fetchone()[0]
    return {"current_user": user, "csrf_token": session.get("csrf_token"), "unread_count": unread}

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("login"))
            user = get_db().execute("SELECT role FROM users WHERE id=?", (session["user_id"],)).fetchone()
            if not user or user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator

def notify(user_id, title, message):
    get_db().execute(
        "INSERT INTO notifications(user_id,title,message,created_at) VALUES(?,?,?,?)",
        (user_id, title, message, datetime.now().isoformat(timespec="minutes"))
    )

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def parse_optional_float(value):
    value = (value or "").strip()
    if not value:
        return None
    number = float(value)
    if not -90 <= number <= 90:
        raise ValueError("Latitude must be between -90 and 90.")
    return number

@app.route("/")
def index():
    db = get_db()
    keyword = request.args.get("q", "").strip()
    city = request.args.get("city", "").strip()
    max_price = request.args.get("max_price", "").strip()
    capacity = request.args.get("capacity", "").strip()
    sql = """SELECT h.*, u.full_name AS owner_name,
             (SELECT filename FROM house_photos p WHERE p.house_id=h.id LIMIT 1) AS cover
             FROM houses h JOIN users u ON u.id=h.owner_id
             WHERE h.status='Available' AND LOWER(TRIM(h.city))=LOWER(?)"""
    params = [PROJECT_LOCALITY]
    if keyword:
        sql += " AND (h.name LIKE ? OR h.address LIKE ? OR h.city LIKE ? OR h.description LIKE ?)"
        params += [f"%{keyword}%"] * 4
    if city:
        sql += " AND h.city LIKE ?"
        params.append(f"%{city}%")
    if max_price:
        try:
            sql += " AND h.price <= ?"
            params.append(float(max_price))
        except ValueError:
            flash("Please enter a valid maximum price.", "warning")
    if capacity:
        try:
            sql += " AND h.capacity >= ?"
            params.append(int(capacity))
        except ValueError:
            flash("Please enter a valid capacity.", "warning")
    sql += " ORDER BY h.created_at DESC"
    houses = db.execute(sql, params).fetchall()
    return render_template("index.html", houses=houses)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        role = request.form.get("role", "tenant")
        if not name or not email or not phone or len(password) < 8 or role not in ("tenant", "owner"):
            flash("Complete all fields. Password must contain at least 8 characters.", "danger")
            return render_template("register.html")
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            flash("Please enter a valid email address.", "danger")
            return render_template("register.html")
        db = get_db()
        try:
            db.execute(
                "INSERT INTO users(full_name,email,phone,password_hash,role,created_at) VALUES(?,?,?,?,?,?)",
                (name, email, phone, generate_password_hash(password), role, datetime.now().isoformat(timespec="minutes"))
            )
            db.commit()
            flash("Account created. You can now log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("That email address is already registered.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["csrf_token"] = secrets.token_hex(32)
            flash(f"Welcome, {user['full_name']}!", "success")
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "danger")
    return render_template("login.html")

@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("You have logged out.", "success")
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
    if user["role"] == "owner":
        houses = db.execute("SELECT * FROM houses WHERE owner_id=? ORDER BY id DESC", (user["id"],)).fetchall()
        reservations = db.execute("""
            SELECT r.*,h.name AS house_name,u.full_name AS tenant_name,u.phone AS tenant_phone
            FROM reservations r JOIN houses h ON h.id=r.house_id
            JOIN users u ON u.id=r.tenant_id WHERE h.owner_id=?
            ORDER BY r.id DESC
        """, (user["id"],)).fetchall()
        return render_template("owner_dashboard.html", houses=houses, reservations=reservations)
    if user["role"] == "admin":
        stats = {
            "users": db.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "houses": db.execute("SELECT COUNT(*) FROM houses").fetchone()[0],
            "pending": db.execute("SELECT COUNT(*) FROM houses WHERE status='Pending'").fetchone()[0],
            "reservations": db.execute("SELECT COUNT(*) FROM reservations").fetchone()[0],
        }
        pending_houses = db.execute("""
            SELECT h.*,u.full_name AS owner_name FROM houses h
            JOIN users u ON u.id=h.owner_id WHERE h.status='Pending' ORDER BY h.id DESC
        """).fetchall()
        return render_template("admin_dashboard.html", stats=stats, pending_houses=pending_houses)
    reservations = db.execute("""
        SELECT r.*,h.name AS house_name,h.address,h.city
        FROM reservations r JOIN houses h ON h.id=r.house_id
        WHERE r.tenant_id=? ORDER BY r.id DESC
    """, (user["id"],)).fetchall()
    return render_template("tenant_dashboard.html", reservations=reservations)

@app.route("/house/<int:house_id>")
def house_detail(house_id):
    db = get_db()
    house = db.execute("""
        SELECT h.*,u.full_name AS owner_name,u.phone AS owner_phone
        FROM houses h JOIN users u ON u.id=h.owner_id WHERE h.id=?
    """, (house_id,)).fetchone()
    if not house:
        abort(404)
    if house["status"] != "Available":
        if not session.get("user_id"):
            abort(404)
        viewer = db.execute("SELECT role,id FROM users WHERE id=?", (session["user_id"],)).fetchone()
        if not viewer or (viewer["role"] != "admin" and house["owner_id"] != viewer["id"]):
            abort(404)
    photos = db.execute("SELECT * FROM house_photos WHERE house_id=? ORDER BY id DESC", (house_id,)).fetchall()
    return render_template("house_detail.html", house=house, photos=photos)

@app.route("/house/new", methods=["GET", "POST"])
@role_required("owner")
def new_house():
    if request.method == "POST":
        try:
            name = request.form.get("name", "").strip()
            address = request.form.get("address", "").strip()
            city = request.form.get("city", "").strip()
            price = float(request.form.get("price", ""))
            capacity = int(request.form.get("capacity", ""))
            slots = int(request.form.get("available_slots", ""))
            lat = parse_optional_float(request.form.get("latitude"))
            lng_raw = (request.form.get("longitude") or "").strip()
            lng = float(lng_raw) if lng_raw else None
            if lng is not None and not -180 <= lng <= 180:
                raise ValueError("Longitude must be between -180 and 180.")
            if not name or not address or price <= 0 or capacity <= 0 or slots < 0 or slots > capacity:
                raise ValueError("Check the required fields, price, capacity, and available slots.")
            city = PROJECT_LOCALITY
            cur = get_db().execute("""
                INSERT INTO houses(owner_id,name,address,city,latitude,longitude,price,capacity,
                available_slots,description,restrictions,amenities,wifi,utilities,status,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, (
                session["user_id"], name, address, city, lat, lng, price, capacity, slots,
                request.form.get("description", "").strip(),
                request.form.get("restrictions", "").strip(),
                request.form.get("amenities", "").strip(),
                request.form.get("wifi", "Not specified"),
                request.form.get("utilities", "Not specified"),
                "Pending", datetime.now().isoformat(timespec="minutes")
            ))
            house_id = cur.lastrowid
            get_db().commit()
            flash("Listing submitted. It will appear publicly after administrator approval.", "success")
            return redirect(url_for("upload_photos", house_id=house_id))
        except (ValueError, sqlite3.IntegrityError) as exc:
            flash(str(exc) or "Please check your entries.", "danger")
    return render_template("house_form.html", house=None)

@app.route("/house/<int:house_id>/edit", methods=["GET", "POST"])
@role_required("owner")
def edit_house(house_id):
    db = get_db()
    house = db.execute("SELECT * FROM houses WHERE id=? AND owner_id=?", (house_id, session["user_id"])).fetchone()
    if not house:
        abort(404)
    if request.method == "POST":
        try:
            price = float(request.form.get("price", ""))
            capacity = int(request.form.get("capacity", ""))
            slots = int(request.form.get("available_slots", ""))
            lat = parse_optional_float(request.form.get("latitude"))
            lng_raw = (request.form.get("longitude") or "").strip()
            lng = float(lng_raw) if lng_raw else None
            if price <= 0 or capacity <= 0 or slots < 0 or slots > capacity:
                raise ValueError("Check price, capacity, and available slots.")
            if lng is not None and not -180 <= lng <= 180:
                raise ValueError("Longitude must be between -180 and 180.")
            db.execute("""
                UPDATE houses SET name=?,address=?,city=?,latitude=?,longitude=?,price=?,capacity=?,
                available_slots=?,description=?,restrictions=?,amenities=?,wifi=?,utilities=?,status='Pending'
                WHERE id=? AND owner_id=?
            """, (
                request.form.get("name", "").strip(), request.form.get("address", "").strip(),
                PROJECT_LOCALITY, lat, lng, price, capacity, slots,
                request.form.get("description", "").strip(), request.form.get("restrictions", "").strip(),
                request.form.get("amenities", "").strip(), request.form.get("wifi", "Not specified"),
                request.form.get("utilities", "Not specified"), house_id, session["user_id"]
            ))
            db.commit()
            flash("Listing updated and sent for administrator review.", "success")
            return redirect(url_for("dashboard"))
        except ValueError as exc:
            flash(str(exc), "danger")
    return render_template("house_form.html", house=house)

@app.route("/house/<int:house_id>/photos", methods=["GET", "POST"])
@role_required("owner")
def upload_photos(house_id):
    db = get_db()
    house = db.execute("SELECT * FROM houses WHERE id=? AND owner_id=?", (house_id, session["user_id"])).fetchone()
    if not house:
        abort(404)
    if request.method == "POST":
        category = request.form.get("category", "Other")
        valid_categories = ["Room", "Comfort Room", "Shower Area", "Kitchen", "Front Yard", "Backyard", "Other Facilities"]
        if category not in valid_categories:
            flash("Choose a valid photo category.", "danger")
            return redirect(url_for("upload_photos", house_id=house_id))
        uploaded = request.files.getlist("photos")
        saved = 0
        for photo in uploaded:
            if photo and photo.filename and allowed_file(photo.filename):
                safe = secure_filename(photo.filename)
                filename = f"{secrets.token_hex(8)}_{safe}"
                photo.save(UPLOAD_FOLDER / filename)
                db.execute("INSERT INTO house_photos(house_id,category,filename) VALUES(?,?,?)",
                           (house_id, category, filename))
                saved += 1
        db.commit()
        flash(f"{saved} photo(s) uploaded." if saved else "No valid photos selected.", "success" if saved else "warning")
        return redirect(url_for("upload_photos", house_id=house_id))
    photos = db.execute("SELECT * FROM house_photos WHERE house_id=? ORDER BY id DESC", (house_id,)).fetchall()
    return render_template("photos.html", house=house, photos=photos)

@app.route("/photo/<int:photo_id>/delete", methods=["POST"])
@role_required("owner")
def delete_photo(photo_id):
    db = get_db()
    photo = db.execute("""
        SELECT p.*,h.owner_id FROM house_photos p JOIN houses h ON h.id=p.house_id
        WHERE p.id=? AND h.owner_id=?
    """, (photo_id, session["user_id"])).fetchone()
    if not photo:
        abort(404)
    path = UPLOAD_FOLDER / photo["filename"]
    if path.exists():
        path.unlink()
    db.execute("DELETE FROM house_photos WHERE id=?", (photo_id,))
    db.commit()
    flash("Photo deleted.", "success")
    return redirect(url_for("upload_photos", house_id=photo["house_id"]))

@app.route("/house/<int:house_id>/delete", methods=["POST"])
@role_required("owner")
def delete_house(house_id):
    db = get_db()
    house = db.execute("SELECT id FROM houses WHERE id=? AND owner_id=?", (house_id, session["user_id"])).fetchone()
    if not house:
        abort(404)
    photo_rows = db.execute("SELECT filename FROM house_photos WHERE house_id=?", (house_id,)).fetchall()
    for row in photo_rows:
        p = UPLOAD_FOLDER / row["filename"]
        if p.exists():
            p.unlink()
    db.execute("DELETE FROM houses WHERE id=?", (house_id,))
    db.commit()
    flash("Boarding house listing deleted.", "success")
    return redirect(url_for("dashboard"))

@app.route("/reserve/<int:house_id>", methods=["POST"])
@role_required("tenant")
def reserve(house_id):
    db = get_db()
    house = db.execute("SELECT * FROM houses WHERE id=? AND status='Available'", (house_id,)).fetchone()
    if not house:
        flash("This listing is not available for reservation.", "danger")
        return redirect(url_for("index"))
    try:
        slots = int(request.form.get("requested_slots", "1"))
        date = request.form.get("reservation_date", "").strip()
        if slots < 1 or not date:
            raise ValueError
        if slots > house["available_slots"]:
            flash("The requested number of slots is greater than current availability.", "danger")
            return redirect(url_for("house_detail", house_id=house_id))
    except ValueError:
        flash("Enter a valid reservation date and number of slots.", "danger")
        return redirect(url_for("house_detail", house_id=house_id))
    db.execute("""
        INSERT INTO reservations(tenant_id,house_id,reservation_date,requested_slots,message,status,created_at)
        VALUES(?,?,?,?,?,'Pending',?)
    """, (session["user_id"], house_id, date, slots, request.form.get("message", "").strip(),
          datetime.now().isoformat(timespec="minutes")))
    notify(house["owner_id"], "New reservation request", f"A tenant requested {slots} slot(s) at {house['name']}.")
    db.commit()
    flash("Reservation request submitted. Wait for the owner to respond.", "success")
    return redirect(url_for("dashboard"))

@app.route("/reservation/<int:reservation_id>/status", methods=["POST"])
@role_required("owner")
def reservation_status(reservation_id):
    db = get_db()
    reservation = db.execute("""
        SELECT r.*,h.owner_id,h.name AS house_name,h.available_slots
        FROM reservations r JOIN houses h ON h.id=r.house_id
        WHERE r.id=? AND h.owner_id=?
    """, (reservation_id, session["user_id"])).fetchone()
    if not reservation:
        abort(404)
    status = request.form.get("status")
    if status not in ("Approved", "Rejected"):
        flash("Invalid reservation action.", "danger")
        return redirect(url_for("dashboard"))
    if status == "Approved" and reservation["status"] != "Approved":
        if reservation["requested_slots"] > reservation["available_slots"]:
            flash("Not enough available slots to approve this request.", "danger")
            return redirect(url_for("dashboard"))
        db.execute("UPDATE houses SET available_slots=available_slots-? WHERE id=?",
                   (reservation["requested_slots"], reservation["house_id"]))
    if status == "Rejected" and reservation["status"] == "Approved":
        db.execute("UPDATE houses SET available_slots=available_slots+? WHERE id=?",
                   (reservation["requested_slots"], reservation["house_id"]))
    db.execute("UPDATE reservations SET status=? WHERE id=?", (status, reservation_id))
    notify(reservation["tenant_id"], f"Reservation {status.lower()}",
           f"Your reservation for {reservation['house_name']} is {status.lower()}.")
    db.commit()
    flash(f"Reservation {status.lower()}.", "success")
    return redirect(url_for("dashboard"))

@app.route("/reservation/<int:reservation_id>/cancel", methods=["POST"])
@role_required("tenant")
def cancel_reservation(reservation_id):
    db = get_db()
    reservation = db.execute("SELECT * FROM reservations WHERE id=? AND tenant_id=?",
                              (reservation_id, session["user_id"])).fetchone()
    if not reservation or reservation["status"] not in ("Pending", "Approved"):
        abort(404)
    if reservation["status"] == "Approved":
        db.execute("UPDATE houses SET available_slots=available_slots+? WHERE id=?",
                   (reservation["requested_slots"], reservation["house_id"]))
    db.execute("UPDATE reservations SET status='Cancelled' WHERE id=?", (reservation_id,))
    house = db.execute("SELECT owner_id,name FROM houses WHERE id=?", (reservation["house_id"],)).fetchone()
    notify(house["owner_id"], "Reservation cancelled", f"A tenant cancelled a reservation for {house['name']}.")
    db.commit()
    flash("Reservation cancelled.", "success")
    return redirect(url_for("dashboard"))

@app.route("/map")
def map_view():
    rows = get_db().execute("""
        SELECT id,name,address,city,latitude,longitude,price,available_slots
        FROM houses WHERE status='Available' AND LOWER(TRIM(city))=LOWER(?)
          AND latitude IS NOT NULL AND longitude IS NOT NULL
    """, (PROJECT_LOCALITY,)).fetchall()
    houses = [dict(row) for row in rows]
    return render_template("map.html", houses=houses)

@app.route("/notifications")
@login_required
def notifications():
    db = get_db()
    items = db.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC",
                       (session["user_id"],)).fetchall()
    db.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (session["user_id"],))
    db.commit()
    return render_template("notifications.html", items=items)

@app.route("/admin/house/<int:house_id>/review", methods=["POST"])
@role_required("admin")
def review_house(house_id):
    status = request.form.get("status")
    if status not in ("Available", "Rejected"):
        abort(400)
    db = get_db()
    house = db.execute("SELECT * FROM houses WHERE id=?", (house_id,)).fetchone()
    if not house:
        abort(404)
    db.execute("UPDATE houses SET status=? WHERE id=?", (status, house_id))
    notify(house["owner_id"], f"Listing {status.lower()}",
           f"Your listing '{house['name']}' was {status.lower()} by the administrator.")
    db.commit()
    flash(f"Listing {status.lower()}.", "success")
    return redirect(url_for("dashboard"))

@app.errorhandler(403)
def forbidden(error):
    return render_template("error.html", code=403, message="You do not have permission to view this page."), 403

@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404, message="The page or record could not be found."), 404

@app.errorhandler(400)
def bad_request(error):
    return render_template("error.html", code=400, message=getattr(error, "description", "Invalid request.")), 400

# Initialize the database when the module loads. This is important for
# production servers such as Gunicorn, which import this file as "app:app".
init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print("LabuyoStay database ready.")
    print(f"Open http://127.0.0.1:{port} in your browser.")
    app.run(host="0.0.0.0", port=port, debug=False)
