import os
import uuid
from pathlib import Path

import mysql.connector
from flask import Flask, render_template, request, redirect, url_for, flash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-secret-key")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB per request

DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "crystal_encyclopedia"),
}

UPLOAD_FOLDER = Path(app.root_path) / "static" / "uploads"
UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif"}

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)

def ensure_image_column():
    """Safely add the image_path column to an existing stones table if needed."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SHOW COLUMNS FROM stones LIKE 'image_path'")
    if cursor.fetchone() is None:
        cursor.execute("ALTER TABLE stones ADD COLUMN image_path VARCHAR(255) NULL")
        conn.commit()
    cursor.close()
    conn.close()

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def save_uploaded_image(file):
    if not file or not file.filename:
        return None
    if not allowed_file(file.filename):
        raise ValueError("Please upload a JPG, JPEG, PNG, WEBP, or GIF image.")
    original_name = secure_filename(file.filename)
    extension = original_name.rsplit(".", 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{extension}"
    file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
    return filename

def remove_uploaded_image(filename):
    if filename:
        safe_name = os.path.basename(filename)
        path = os.path.join(app.config["UPLOAD_FOLDER"], safe_name)
        if os.path.isfile(path):
            os.remove(path)

@app.errorhandler(413)
def too_large(_error):
    flash("The image is too large. Please choose an image smaller than 5 MB.")
    return redirect(request.referrer or url_for("stones"))

@app.route("/")
def home():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT COUNT(*) AS total FROM stones")
    total = cursor.fetchone()["total"]
    cursor.execute("SELECT * FROM stones ORDER BY id DESC LIMIT 3")
    recent = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template("index.html", total=total, recent=recent)

@app.route("/stones")
def stones():
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    query = "SELECT * FROM stones WHERE 1=1"
    params = []
    if search:
        query += " AND (name LIKE %s OR definition LIKE %s OR category LIKE %s)"
        term = f"%{search}%"
        params.extend([term, term, term])
    if category:
        query += " AND category = %s"
        params.append(category)
    query += " ORDER BY name"
    cursor.execute(query, params)
    all_stones = cursor.fetchall()
    cursor.execute(
        "SELECT DISTINCT category FROM stones "
        "WHERE category IS NOT NULL AND category != '' ORDER BY category"
    )
    categories = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template("stones.html", stones=all_stones, search=search,
                           category=category, categories=categories)

@app.route("/stone/<int:stone_id>")
def stone_detail(stone_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM stones WHERE id = %s", (stone_id,))
    stone = cursor.fetchone()
    cursor.close()
    conn.close()
    if stone is None:
        flash("Stone not found.")
        return redirect(url_for("stones"))
    return render_template("detail.html", stone=stone)

@app.route("/add", methods=["GET", "POST"])
def add_stone():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        definition = request.form.get("definition", "").strip()
        if not name or not definition:
            flash("Stone name and definition are required.")
            return render_template("form.html", stone=request.form, page_title="Add a Stone")
        try:
            image_path = save_uploaded_image(request.files.get("image"))
        except ValueError as error:
            flash(str(error))
            return render_template("form.html", stone=request.form, page_title="Add a Stone")
        values = (
            name, request.form.get("category", "").strip(), definition,
            request.form.get("origin", "").strip(),
            request.form.get("appearance", "").strip(),
            request.form.get("uses", "").strip(),
            request.form.get("traditional_meanings", "").strip(),
            request.form.get("fun_fact", "").strip(), image_path
        )
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO stones
            (name, category, definition, origin, appearance, uses,
             traditional_meanings, fun_fact, image_path)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, values)
        conn.commit()
        new_id = cursor.lastrowid
        cursor.close()
        conn.close()
        flash("Stone successfully added!")
        return redirect(url_for("stone_detail", stone_id=new_id))
    return render_template("form.html", stone={}, page_title="Add a Stone")

@app.route("/edit/<int:stone_id>", methods=["GET", "POST"])
def edit_stone(stone_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM stones WHERE id = %s", (stone_id,))
    stone = cursor.fetchone()
    if stone is None:
        cursor.close()
        conn.close()
        flash("Stone not found.")
        return redirect(url_for("stones"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        definition = request.form.get("definition", "").strip()
        if not name or not definition:
            flash("Stone name and definition are required.")
            cursor.close()
            conn.close()
            return render_template("form.html", stone=request.form, page_title="Edit Stone")
        try:
            new_image = save_uploaded_image(request.files.get("image"))
        except ValueError as error:
            flash(str(error))
            cursor.close()
            conn.close()
            return render_template("form.html", stone=stone, page_title="Edit Stone")
        image_path = new_image or stone.get("image_path")
        values = (
            name, request.form.get("category", "").strip(), definition,
            request.form.get("origin", "").strip(),
            request.form.get("appearance", "").strip(),
            request.form.get("uses", "").strip(),
            request.form.get("traditional_meanings", "").strip(),
            request.form.get("fun_fact", "").strip(), image_path, stone_id
        )
        cursor.execute("""
            UPDATE stones SET name=%s, category=%s, definition=%s, origin=%s,
            appearance=%s, uses=%s, traditional_meanings=%s, fun_fact=%s,
            image_path=%s WHERE id=%s
        """, values)
        conn.commit()
        cursor.close()
        conn.close()
        if new_image and stone.get("image_path"):
            remove_uploaded_image(stone["image_path"])
        flash("Stone information updated!")
        return redirect(url_for("stone_detail", stone_id=stone_id))
    cursor.close()
    conn.close()
    return render_template("form.html", stone=stone, page_title="Edit Stone")

@app.route("/delete/<int:stone_id>", methods=["POST"])
def delete_stone(stone_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT image_path FROM stones WHERE id = %s", (stone_id,))
    stone = cursor.fetchone()
    cursor.execute("DELETE FROM stones WHERE id = %s", (stone_id,))
    conn.commit()
    cursor.close()
    conn.close()
    if stone:
        remove_uploaded_image(stone.get("image_path"))
    flash("Stone deleted.")
    return redirect(url_for("stones"))

# Add the new image column to your existing MySQL table if it is not there yet.
ensure_image_column()

if __name__ == "__main__":
    app.run(debug=True)
