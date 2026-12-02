import os
from flask import Flask, redirect, render_template_string, request, url_for
from connect import connect_to_mysql

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "bings-inventory-secret-key")


def init_bings_db():
    """Create the 3 relational MySQL tables and seed Bing's default items if empty."""
    connection = connect_to_mysql()
    if connection is None:
        print("Warning: Could not connect to MySQL during init_bings_db().")
        return

    cursor = connection.cursor(dictionary=True)
    try:
        # Table 1: Categories (Parent)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL UNIQUE,
                description VARCHAR(255) DEFAULT ''
            )
        """)

        # Table 2: Inventory Items (Linked to categories)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS inventory_items (
                id INT AUTO_INCREMENT PRIMARY KEY,
                category_id INT NOT NULL,
                item_name VARCHAR(120) NOT NULL,
                size_variant VARCHAR(60) NOT NULL DEFAULT 'Standard',
                unit_label VARCHAR(40) NOT NULL DEFAULT 'pcs',
                available_qty DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
                reorder_level DECIMAL(10, 2) NOT NULL DEFAULT 10.00,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE
            )
        """)

        # Table 3: Stock Movements / Logs (Linked to inventory_items)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stock_movements (
                id INT AUTO_INCREMENT PRIMARY KEY,
                item_id INT NOT NULL,
                movement_type ENUM('STOCK_IN', 'STOCK_OUT', 'SET_STOCK') NOT NULL,
                qty_change DECIMAL(10, 2) NOT NULL,
                resulting_qty DECIMAL(10, 2) NOT NULL,
                remarks VARCHAR(255) DEFAULT '',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (item_id) REFERENCES inventory_items(id) ON DELETE CASCADE
            )
        """)

        # Seed default categories for Bing's if none exist
        default_categories = [
            ("Chicken", "Fresh/cooked chicken cuts and servings"),
            ("Rice", "Steamed or plain rice portions and sacks"),
            ("Softdrinks", "Bottled sodas in Litro and 8oz sizes"),
            ("Gravy", "House savory gravy batches and containers"),
        ]
        for cat_name, desc in default_categories:
            cursor.execute(
                """
                INSERT IGNORE INTO categories (name, description)
                VALUES (%s, %s)
                """,
                (cat_name, desc),
            )

        connection.commit()

        # Seed default inventory items only if inventory_items is completely empty
        cursor.execute("SELECT COUNT(*) AS cnt FROM inventory_items")
        if cursor.fetchone()["cnt"] == 0:
            cursor.execute("SELECT id, name FROM categories")
            cat_map = {row["name"]: row["id"] for row in cursor.fetchall()}

            seed_items = [
                (cat_map.get("Chicken"), "Chicken Cuts", "Regular", "pcs", 45, 15),
                (cat_map.get("Rice"), "Steamed Rice", "Serving / Cup", "servings", 80, 20),
                (cat_map.get("Softdrinks"), "Softdrinks", "Litro", "bottles", 24, 8),
                (cat_map.get("Softdrinks"), "Softdrinks", "8oz", "bottles", 60, 15),
                (cat_map.get("Gravy"), "Savory Gravy", "Litro / Batch", "liters", 12, 4),
            ]
            for cat_id, name, variant, unit, qty, reorder in seed_items:
                if cat_id:
                    cursor.execute(
                        """
                        INSERT INTO inventory_items
                            (category_id, item_name, size_variant, unit_label, available_qty, reorder_level)
                        VALUES (%s, %s, %s, %s, %s, %s)
                        """,
                        (cat_id, name, variant, unit, qty, reorder),
                    )
                    new_id = cursor.lastrowid
                    cursor.execute(
                        """
                        INSERT INTO stock_movements
                            (item_id, movement_type, qty_change, resulting_qty, remarks)
                        VALUES (%s, 'STOCK_IN', %s, %s, 'Initial opening stock')
                        """,
                        (new_id, qty, qty),
                    )
            connection.commit()
    except Exception as exc:
        connection.rollback()
        print(f"Database initialization error: {exc}")
    finally:
        cursor.close()
        connection.close()


HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Bing's Inventory System</title>
  <style>
    :root {
      --bg: #f6f7f9;
      --surface: #ffffff;
      --text: #18202c;
      --muted: #5c6778;
      --primary: #c83e2b;
      --primary-hover: #a83020;
      --accent: #1e6f5c;
      --warn: #b45309;
      --warn-bg: #fef3c7;
      --danger: #b91c1c;
      --danger-bg: #fee2e2;
      --ok-bg: #dcfce7;
      --ok-text: #166534;
      --border: #e2e8f0;
      --radius: 10px;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
    }
    header {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 16px 24px;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
    }
    .brand h1 {
      margin: 0;
      font-size: 1.35rem;
      color: var(--primary);
    }
    .brand p {
      margin: 2px 0 0;
      font-size: 0.85rem;
      color: var(--muted);
    }
    .container {
      max-width: 1240px;
      margin: 20px auto;
      padding: 0 18px 40px;
    }
    .banner {
      padding: 12px 16px;
      border-radius: var(--radius);
      margin-bottom: 18px;
      font-size: 0.92rem;
    }
    .banner.error {
      background: var(--danger-bg);
      color: var(--danger);
      border: 1px solid #fecaca;
    }
    .banner.info {
      background: #e0f2fe;
      color: #075985;
      border: 1px solid #bae6fd;
    }
    .summary-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 14px;
      margin-bottom: 22px;
    }
    .stat-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 14px 16px;
    }
    .stat-card .label {
      font-size: 0.78rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
      font-weight: 600;
    }
    .stat-card .value {
      font-size: 1.55rem;
      font-weight: 700;
      margin-top: 4px;
    }
    .stat-card .sub {
      font-size: 0.8rem;
      color: var(--muted);
      margin-top: 2px;
    }
    .grid-2 {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
      gap: 18px;
      margin-bottom: 22px;
    }
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px;
      margin-bottom: 20px;
    }
    .card h2 {
      margin: 0 0 12px;
      font-size: 1.05rem;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    .table-badge {
      font-size: 0.72rem;
      background: #f1f5f9;
      color: var(--muted);
      padding: 3px 8px;
      border-radius: 999px;
      font-weight: 600;
    }
    form .row {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
      gap: 10px;
      margin-bottom: 10px;
    }
    label {
      display: block;
      font-size: 0.78rem;
      color: var(--muted);
      margin-bottom: 3px;
      font-weight: 600;
    }
    input, select {
      width: 100%;
      padding: 8px 10px;
      border: 1px solid #cbd5e1;
      border-radius: 7px;
      font-size: 0.9rem;
      background: #fff;
    }
    button {
      cursor: pointer;
      border: none;
      border-radius: 7px;
      padding: 8px 12px;
      font-size: 0.85rem;
      font-weight: 600;
    }
    .btn-primary {
      background: var(--primary);
      color: #fff;
    }
    .btn-primary:hover { background: var(--primary-hover); }
    .btn-in {
      background: var(--ok-bg);
      color: var(--ok-text);
    }
    .btn-out {
      background: var(--warn-bg);
      color: var(--warn);
    }
    .btn-del {
      background: var(--danger-bg);
      color: var(--danger);
    }
    .table-wrap {
      overflow-x: auto;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.88rem;
    }
    th, td {
      text-align: left;
      padding: 10px 8px;
      border-bottom: 1px solid var(--border);
      vertical-align: middle;
    }
    th {
      font-size: 0.78rem;
      text-transform: uppercase;
      color: var(--muted);
      background: #f8fafc;
    }
    .pill {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.75rem;
      font-weight: 600;
    }
    .pill-ok { background: var(--ok-bg); color: var(--ok-text); }
    .pill-low { background: var(--warn-bg); color: var(--warn); }
    .pill-out { background: var(--danger-bg); color: var(--danger); }
    .inline-adjust {
      display: flex;
      gap: 6px;
      align-items: center;
      flex-wrap: wrap;
    }
    .inline-adjust input[type="number"] {
      width: 74px;
      padding: 5px 7px;
    }
    .inline-adjust input[type="text"] {
      width: 115px;
      padding: 5px 7px;
    }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <h1>Bing's Inventory System</h1>
      <p>Live MySQL Stock Tracker — Chicken, Rice, Softdrinks (Litro &amp; 8oz) &amp; Gravy</p>
    </div>
    <div style="font-size: 0.82rem; color: var(--muted);">
      Database: <strong>{{ db_name }}</strong> &bull; 3 Relational Tables
    </div>
  </header>

  <div class="container">
    {% if db_error %}
      <div class="banner error">
        <strong>MySQL Connection Error:</strong> {{ db_error }} — Check your <code>connect.py</code> environment variables (<code>MYSQL_HOST</code>, <code>MYSQL_USER</code>, <code>MYSQL_PASSWORD</code>, <code>MYSQL_DATABASE</code>) and ensure MySQL is running.
      </div>
    {% endif %}

    {% if message %}
      <div class="banner info">{{ message }}</div>
    {% endif %}

    <!-- Top Availability Summary Cards -->
    <div class="summary-grid">
      <div class="stat-card">
        <div class="label">Chicken Available</div>
        <div class="value">{{ totals.chicken | fmt_qty }}</div>
        <div class="sub">Total across chicken items</div>
      </div>
      <div class="stat-card">
        <div class="label">Rice Available</div>
        <div class="value">{{ totals.rice | fmt_qty }}</div>
        <div class="sub">Total across rice items</div>
      </div>
      <div class="stat-card">
        <div class="label">Softdrinks — Litro</div>
        <div class="value">{{ totals.litro | fmt_qty }}</div>
        <div class="sub">1L bottles available</div>
      </div>
      <div class="stat-card">
        <div class="label">Softdrinks — 8oz</div>
        <div class="value">{{ totals.eight_oz | fmt_qty }}</div>
        <div class="sub">8oz bottles available</div>
      </div>
      <div class="stat-card">
        <div class="label">Gravy Available</div>
        <div class="value">{{ totals.gravy | fmt_qty }}</div>
        <div class="sub">Total across gravy items</div>
      </div>
    </div>

    <!-- Forms to Add Item (Table 2) and Add Category (Table 1) -->
    <div class="grid-2">
      <div class="card">
        <h2>Add Inventory Item <span class="table-badge">Table 2: inventory_items</span></h2>
        <form method="post" action="{{ url_for('add_item') }}">
          <div class="row">
            <div>
              <label for="category_id">Category</label>
              <select id="category_id" name="category_id" required>
                {% for cat in categories %}
                  <option value="{{ cat.id }}">{{ cat.name }}</option>
                {% endfor %}
              </select>
            </div>
            <div>
              <label for="item_name">Item Name</label>
              <input id="item_name" name="item_name" placeholder="e.g. Softdrinks" required />
            </div>
            <div>
              <label for="size_variant">Size / Variant</label>
              <input id="size_variant" name="size_variant" placeholder="Litro / 8oz / Cup" value="Standard" />
            </div>
          </div>
          <div class="row">
            <div>
              <label for="available_qty">Opening Qty</label>
              <input id="available_qty" name="available_qty" type="number" step="0.01" min="0" value="0" required />
            </div>
            <div>
              <label for="unit_label">Unit</label>
              <input id="unit_label" name="unit_label" placeholder="pcs / bottles / liters" value="pcs" required />
            </div>
            <div>
              <label for="reorder_level">Low-Stock Alert</label>
              <input id="reorder_level" name="reorder_level" type="number" step="0.01" min="0" value="10" required />
            </div>
          </div>
          <button type="submit" class="btn-primary">+ Save Item to MySQL</button>
        </form>
      </div>

      <div class="card">
        <h2>Add Category <span class="table-badge">Table 1: categories</span></h2>
        <form method="post" action="{{ url_for('add_category') }}">
          <div class="row">
            <div>
              <label for="cat_name">Category Name</label>
              <input id="cat_name" name="cat_name" placeholder="e.g. Drinks or Sides" required />
            </div>
            <div>
              <label for="cat_desc">Description</label>
              <input id="cat_desc" name="cat_desc" placeholder="Short description" />
            </div>
          </div>
          <button type="submit" class="btn-primary">+ Add Category</button>
        </form>

        <div style="margin-top: 14px;">
          <strong style="font-size: 0.8rem; color: var(--muted);">Active Categories:</strong>
          <div style="display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px;">
            {% for cat in categories %}
              <span class="pill pill-ok">#{{ cat.id }} {{ cat.name }}</span>
            {% endfor %}
          </div>
        </div>
      </div>
    </div>

    <!-- Main Inventory Table (Table 2 joined with Table 1) -->
    <div class="card">
      <h2>Current Stock Availability <span class="table-badge">inventory_items + categories</span></h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Category</th>
              <th>Item</th>
              <th>Size / Variant</th>
              <th>Available</th>
              <th>Status</th>
              <th>Quick Stock In / Out</th>
              <th>Delete</th>
            </tr>
          </thead>
          <tbody>
            {% for item in items %}
              {% set qty = item.available_qty | float %}
              {% set reorder = item.reorder_level | float %}
              <tr>
                <td>#{{ item.id }}</td>
                <td><strong>{{ item.category_name }}</strong></td>
                <td>{{ item.item_name }}</td>
                <td>{{ item.size_variant }}</td>
                <td><strong>{{ qty | fmt_qty }}</strong> {{ item.unit_label }}</td>
                <td>
                  {% if qty <= 0 %}
                    <span class="pill pill-out">Out of Stock</span>
                  {% elif qty <= reorder %}
                    <span class="pill pill-low">Low (&le; {{ reorder | fmt_qty }})</span>
                  {% else %}
                    <span class="pill pill-ok">Available</span>
                  {% endif %}
                </td>
                <td>
                  <form class="inline-adjust" method="post" action="{{ url_for('adjust_stock', item_id=item.id) }}">
                    <input type="number" name="qty" step="0.01" min="0.01" placeholder="Qty" required />
                    <input type="text" name="remarks" placeholder="Note (optional)" />
                    <button type="submit" name="action" value="in" class="btn-in">+ In</button>
                    <button type="submit" name="action" value="out" class="btn-out">- Out</button>
                  </form>
                </td>
                <td>
                  <form method="post" action="{{ url_for('delete_item', item_id=item.id) }}" onsubmit="return confirm('Delete this item and its movement logs?');">
                    <button type="submit" class="btn-del">Delete</button>
                  </form>
                </td>
              </tr>
            {% else %}
              <tr>
                <td colspan="8" style="text-align:center; color: var(--muted);">No inventory items found. Add one above.</td>
              </tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </div>

    <!-- Stock Movement Log Table (Table 3 joined with Table 2) -->
    <div class="card">
      <h2>Recent Stock Movements <span class="table-badge">Table 3: stock_movements</span></h2>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Log ID</th>
              <th>Time</th>
              <th>Item</th>
              <th>Type</th>
              <th>Change</th>
              <th>Balance After</th>
              <th>Remarks</th>
            </tr>
          </thead>
          <tbody>
            {% for log in movements %}
              <tr>
                <td>#{{ log.id }}</td>
                <td>{{ log.created_at }}</td>
                <td>{{ log.item_name }} ({{ log.size_variant }})</td>
                <td>{{ log.movement_type }}</td>
                <td>
                  {% if log.movement_type == 'STOCK_OUT' %}
                    -{{ (log.qty_change | float) | fmt_qty }} {{ log.unit_label }}
                  {% else %}
                    +{{ (log.qty_change | float) | fmt_qty }} {{ log.unit_label }}
                  {% endif %}
                </td>
                <td><strong>{{ (log.resulting_qty | float) | fmt_qty }}</strong> {{ log.unit_label }}</td>
                <td>{{ log.remarks or '-' }}</td>
              </tr>
            {% else %}
              <tr>
                <td colspan="7" style="text-align:center; color: var(--muted);">No movements recorded yet.</td>
              </tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </div>
  </div>
</body>
</html>
"""


@app.template_filter("fmt_qty")
def format_qty(value):
    num = float(value or 0)
    if num.is_integer():
        return str(int(num))
    return f"{num:.2f}".rstrip("0").rstrip(".")


def compute_totals(items):
    totals = {
        "chicken": 0.0,
        "rice": 0.0,
        "litro": 0.0,
        "eight_oz": 0.0,
        "gravy": 0.0,
    }
    for row in items:
        cat = (row.get("category_name") or "").strip().lower()
        name = (row.get("item_name") or "").strip().lower()
        variant = (row.get("size_variant") or "").strip().lower()
        qty = float(row.get("available_qty") or 0)

        if "chicken" in cat or "chicken" in name:
            totals["chicken"] += qty
        elif "rice" in cat or "rice" in name:
            totals["rice"] += qty
        elif "gravy" in cat or "gravy" in name:
            totals["gravy"] += qty

        if "litro" in variant or "1l" in variant or "liter" in variant:
            totals["litro"] += qty
        elif "8oz" in variant or "8 oz" in variant:
            totals["eight_oz"] += qty

    return totals


@app.route("/", methods=["GET"])
def index():
    message = request.args.get("msg", "")
    db_error = None
    categories = []
    items = []
    movements = []

    connection = connect_to_mysql()
    if connection is None:
        db_error = "Unable to connect to MySQL server."
    else:
        cursor = connection.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id, name, description FROM categories ORDER BY id ASC")
            categories = cursor.fetchall()

            cursor.execute("""
                SELECT
                    i.id,
                    i.category_id,
                    c.name AS category_name,
                    i.item_name,
                    i.size_variant,
                    i.unit_label,
                    i.available_qty,
                    i.reorder_level,
                    i.updated_at
                FROM inventory_items i
                JOIN categories c ON i.category_id = c.id
                ORDER BY c.id ASC, i.id ASC
            """)
            items = cursor.fetchall()

            cursor.execute("""
                SELECT
                    m.id,
                    m.item_id,
                    i.item_name,
                    i.size_variant,
                    i.unit_label,
                    m.movement_type,
                    m.qty_change,
                    m.resulting_qty,
                    m.remarks,
                    m.created_at
                FROM stock_movements m
                JOIN inventory_items i ON m.item_id = i.id
                ORDER BY m.id DESC
                LIMIT 25
            """)
            movements = cursor.fetchall()
        except Exception as exc:
            db_error = str(exc)
        finally:
            cursor.close()
            connection.close()

    return render_template_string(
        HTML_TEMPLATE,
        db_name=os.getenv("MYSQL_DATABASE", "three_tb_db"),
        db_error=db_error,
        message=message,
        categories=categories,
        items=items,
        movements=movements,
        totals=compute_totals(items),
    )


@app.route("/categories/add", methods=["POST"])
def add_category():
    name = (request.form.get("cat_name") or "").strip()
    desc = (request.form.get("cat_desc") or "").strip()
    if not name:
        return redirect(url_for("index", msg="Category name is required."))

    connection = connect_to_mysql()
    if connection is None:
        return redirect(url_for("index", msg="Database connection failed."))

    cursor = connection.cursor()
    try:
        cursor.execute(
            "INSERT INTO categories (name, description) VALUES (%s, %s)",
            (name, desc),
        )
        connection.commit()
        msg = f"Category '{name}' added."
    except Exception as exc:
        connection.rollback()
        msg = f"Could not add category: {exc}"
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("index", msg=msg))


@app.route("/items/add", methods=["POST"])
def add_item():
    category_id = request.form.get("category_id")
    item_name = (request.form.get("item_name") or "").strip()
    size_variant = (request.form.get("size_variant") or "Standard").strip()
    unit_label = (request.form.get("unit_label") or "pcs").strip()
    available_qty = float(request.form.get("available_qty") or 0)
    reorder_level = float(request.form.get("reorder_level") or 0)

    if not item_name or not category_id:
        return redirect(url_for("index", msg="Category and item name are required."))

    connection = connect_to_mysql()
    if connection is None:
        return redirect(url_for("index", msg="Database connection failed."))

    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO inventory_items
                (category_id, item_name, size_variant, unit_label, available_qty, reorder_level)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (int(category_id), item_name, size_variant, unit_label, available_qty, reorder_level),
        )
        new_item_id = cursor.lastrowid
        if available_qty > 0:
            cursor.execute(
                """
                INSERT INTO stock_movements
                    (item_id, movement_type, qty_change, resulting_qty, remarks)
                VALUES (%s, 'STOCK_IN', %s, %s, 'Initial stock')
                """,
                (new_item_id, available_qty, available_qty),
            )
        connection.commit()
        msg = f"Added '{item_name} ({size_variant})' with {available_qty:g} {unit_label}."
    except Exception as exc:
        connection.rollback()
        msg = f"Error adding item: {exc}"
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("index", msg=msg))


@app.route("/items/<int:item_id>/adjust", methods=["POST"])
def adjust_stock(item_id):
    action = request.form.get("action")
    remarks = (request.form.get("remarks") or "").strip()
    try:
        delta = float(request.form.get("qty") or 0)
    except ValueError:
        return redirect(url_for("index", msg="Invalid quantity."))

    if delta <= 0:
        return redirect(url_for("index", msg="Quantity must be greater than zero."))

    connection = connect_to_mysql()
    if connection is None:
        return redirect(url_for("index", msg="Database connection failed."))

    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id, item_name, size_variant, available_qty FROM inventory_items WHERE id = %s",
            (item_id,),
        )
        item = cursor.fetchone()
        if not item:
            return redirect(url_for("index", msg="Item not found."))

        current_qty = float(item["available_qty"])
        if action == "in":
            new_qty = current_qty + delta
            m_type = "STOCK_IN"
        elif action == "out":
            if delta > current_qty:
                return redirect(
                    url_for(
                        "index",
                        msg=f"Cannot deduct {delta:g}; only {current_qty:g} available for {item['item_name']}.",
                    )
                )
            new_qty = current_qty - delta
            m_type = "STOCK_OUT"
        else:
            return redirect(url_for("index", msg="Invalid stock action."))

        cursor.execute(
            "UPDATE inventory_items SET available_qty = %s WHERE id = %s",
            (new_qty, item_id),
        )
        cursor.execute(
            """
            INSERT INTO stock_movements
                (item_id, movement_type, qty_change, resulting_qty, remarks)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (item_id, m_type, delta, new_qty, remarks),
        )
        connection.commit()
        msg = f"Updated {item['item_name']} ({item['size_variant']}) -> {new_qty:g} available."
    except Exception as exc:
        connection.rollback()
        msg = f"Error updating stock: {exc}"
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("index", msg=msg))


@app.route("/items/<int:item_id>/delete", methods=["POST"])
def delete_item(item_id):
    connection = connect_to_mysql()
    if connection is None:
        return redirect(url_for("index", msg="Database connection failed."))

    cursor = connection.cursor()
    try:
        cursor.execute("DELETE FROM inventory_items WHERE id = %s", (item_id,))
        connection.commit()
        msg = f"Deleted item #{item_id}."
    except Exception as exc:
        connection.rollback()
        msg = f"Error deleting item: {exc}"
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("index", msg=msg))


if __name__ == "__main__":
    init_bings_db()
    app.run(host="127.0.0.1", port=5000, debug=True)