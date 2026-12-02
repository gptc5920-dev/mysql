# ==============================================================================
# PYTHON BACKEND (Flask web app & MySQL database logic)
# ==============================================================================
import os
from flask import Flask, redirect, render_template_string, request, url_for
from connect import connect_to_mysql

# Start the web app and set a secret key to keep user sessions safe
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "studio-tracker-secret-key")

# Choices shown in the "Asset Type" dropdown (saved code on left, friendly name on right)
ASSET_TYPES = [
    ("RAW_FOOTAGE", "Raw Footage"),
    ("RENDERED_CLIP", "Rendered / Generated Clip"),
    ("3D_DESIGN_FILE", "3D / Design File"),
]

# Workflow stages an asset can have
ASSET_STATUSES = ["Pending", "Draft", "Review", "Approved", "Exported"]


def init_studio_db():
    """Set up the database tables the first time and add sample data if empty."""
    connection = connect_to_mysql()
    if connection is None:
        print("Warning: Could not connect to MySQL during init_studio_db().")
        return

    cursor = connection.cursor(dictionary=True)
    try:
        # 1. Projects table: stores each studio project or shoot
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id INT AUTO_INCREMENT PRIMARY KEY,
                project_code VARCHAR(40) NOT NULL UNIQUE,
                name VARCHAR(140) NOT NULL,
                client_name VARCHAR(120) DEFAULT '',
                status ENUM('Active', 'In Review', 'Completed', 'Archived') NOT NULL DEFAULT 'Active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 2. Assets table: stores video clips, raw footage, and 3D/design files
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS assets (
                id INT AUTO_INCREMENT PRIMARY KEY,
                project_id INT NOT NULL,
                title VARCHAR(160) NOT NULL,
                asset_type ENUM('RAW_FOOTAGE', 'RENDERED_CLIP', '3D_DESIGN_FILE') NOT NULL,
                version_tag VARCHAR(30) NOT NULL DEFAULT 'v1',
                status ENUM('Pending', 'Draft', 'Review', 'Approved', 'Exported') NOT NULL DEFAULT 'Pending',
                file_size_gb DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
                credits_used DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
                file_path VARCHAR(255) DEFAULT '',
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            )
        """)

        # Make sure the status choices on an existing assets table match our list
        cursor.execute("""
            ALTER TABLE assets
            MODIFY COLUMN status ENUM('Pending', 'Draft', 'Review', 'Approved', 'Exported')
            NOT NULL DEFAULT 'Pending'
        """)

        # 3. Usage logs table: keeps a history of storage (GB) and render/AI credits used or freed up
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS storage_or_credit_logs (
                id INT AUTO_INCREMENT PRIMARY KEY,
                project_id INT NOT NULL,
                asset_id INT NULL,
                metric_type ENUM('STORAGE_GB', 'CREDITS') NOT NULL,
                amount DECIMAL(10, 2) NOT NULL,
                notes VARCHAR(255) DEFAULT '',
                logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (asset_id) REFERENCES assets(id) ON DELETE SET NULL
            )
        """)

        # 4. Thresholds table: stores max limits and warning percentages for storage and credits
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usage_thresholds (
                id INT AUTO_INCREMENT PRIMARY KEY,
                metric_type ENUM('STORAGE_GB', 'CREDITS') NOT NULL UNIQUE,
                label VARCHAR(120) NOT NULL,
                max_limit DECIMAL(10, 2) NOT NULL,
                warning_percent DECIMAL(5, 2) NOT NULL DEFAULT 80.00,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            )
        """)

        # Add default limits if they are not in the table yet
        default_thresholds = [
            ("STORAGE_GB", "Studio Media & Render Storage", 2000.00, 80.00),
            ("CREDITS", "Monthly AI & Cloud Render Credits", 5000.00, 75.00),
        ]
        for m_type, label, limit_val, warn_pct in default_thresholds:
            cursor.execute(
                """
                INSERT IGNORE INTO usage_thresholds (metric_type, label, max_limit, warning_percent)
                VALUES (%s, %s, %s, %s)
                """,
                (m_type, label, limit_val, warn_pct),
            )

        connection.commit()

        # Only add starter sample projects and assets if the projects table is completely empty
        cursor.execute("SELECT COUNT(*) AS cnt FROM projects")
        if cursor.fetchone()["cnt"] == 0:
            cursor.execute(
                """
                INSERT INTO projects (project_code, name, client_name, status)
                VALUES
                    ('PRJ-TINTA', 'TINTA & History Vlog', 'Historical & Documentary Studio', 'Active'),
                    ('PRJ-101', 'Neon Horizon Commercial', 'Kinetix Labs', 'Active'),
                    ('PRJ-102', 'Autumn Lookbook Reel', 'Atelier Nord', 'In Review')
                """
            )
            connection.commit()

            # Look up the IDs of the sample projects we just created
            cursor.execute("SELECT id, project_code FROM projects")
            proj_map = {row["project_code"]: row["id"] for row in cursor.fetchall()}
            p_tinta = proj_map.get("PRJ-TINTA")
            p1 = proj_map.get("PRJ-101")
            p2 = proj_map.get("PRJ-102")

            sample_assets = [
                (p_tinta, "TINTA_1Hr_Film_Jose_Rizal", "RENDERED_CLIP", "v1", "Pending", 48.50, 260.00, "/media/tinta/renders/tinta_1hr_jose_rizal_pending_v1.mp4"),
                (p_tinta, "Vlog_For_History_Episode", "RENDERED_CLIP", "v1", "Pending", 14.20, 85.00, "/media/tinta/renders/vlog_for_history_pending_v1.mp4"),
                (p1, "A001_CamA_Warehouse_4K", "RAW_FOOTAGE", "v1", "Approved", 340.50, 0.00, "/media/prj101/raw/A001.mxf"),
                (p1, "Hero_Mech_Rig_Turntable", "3D_DESIGN_FILE", "v3", "Review", 18.25, 145.00, "/media/prj101/3d/mech_v3.blend"),
                (p1, "Spot30_Final_Grade_ProRes", "RENDERED_CLIP", "v4", "Exported", 64.00, 420.00, "/media/prj101/renders/spot30_v4.mov"),
                (p2, "Lookbook_Day2_Broll", "RAW_FOOTAGE", "v2", "Draft", 215.75, 0.00, "/media/prj102/raw/day2_v2.braw"),
            ]
            for pid, title, atype, ver, status, size_gb, credits, path in sample_assets:
                if pid:
                    cursor.execute(
                        """
                        INSERT INTO assets
                            (project_id, title, asset_type, version_tag, status, file_size_gb, credits_used, file_path)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (pid, title, atype, ver, status, size_gb, credits, path),
                    )
                    aid = cursor.lastrowid
                    # Record matching storage and credit entries in the log table
                    if size_gb != 0:
                        cursor.execute(
                            """
                            INSERT INTO storage_or_credit_logs (project_id, asset_id, metric_type, amount, notes)
                            VALUES (%s, %s, 'STORAGE_GB', %s, %s)
                            """,
                            (pid, aid, size_gb, f"Pending/ingested asset: {title} ({ver})"),
                        )
                    if credits != 0:
                        cursor.execute(
                            """
                            INSERT INTO storage_or_credit_logs (project_id, asset_id, metric_type, amount, notes)
                            VALUES (%s, %s, 'CREDITS', %s, %s)
                            """,
                            (pid, aid, credits, f"Render/AI credits for {title} ({ver})"),
                        )
            connection.commit()
    except Exception as exc:
        # Undo partial database changes if something goes wrong
        connection.rollback()
        print(f"Database initialization error: {exc}")
    finally:
        # Always close the cursor and database connection when finished
        cursor.close()
        connection.close()


# ==============================================================================
# HTML PAGE (Page layout, tabs, forms, tables, and pop-up box)
# ==============================================================================
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>StudioFlow — Asset, Render &amp; Footage Tracker</title>
  <style>
    /* ==========================================================================
       CSS STYLES (Colors, spacing, layout, buttons, tables, and pop-up box)
       ========================================================================== */
    :root {
      --bg: #0d1021;
      --surface: #151a33;
      --surface-2: #1c2344;
      --surface-hover: #232b54;
      --text: #eef2ff;
      --muted: #9aa5d1;
      --blue: #3b82f6;
      --indigo: #6366f1;
      --purple: #8b5cf6;
      --grad: linear-gradient(135deg, #3b82f6 0%, #6366f1 55%, #8b5cf6 100%);
      --ok: #34d399;
      --ok-bg: rgba(52, 211, 153, 0.14);
      --warn: #fbbf24;
      --warn-bg: rgba(251, 191, 36, 0.15);
      --danger: #f87171;
      --danger-bg: rgba(248, 113, 113, 0.16);
      --border: rgba(129, 140, 248, 0.22);
      --radius: 12px;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }

    /* Top bar and tab navigation */
    .topbar {
      position: sticky;
      top: 0;
      z-index: 20;
      background: rgba(21, 26, 51, 0.92);
      backdrop-filter: blur(12px);
      border-bottom: 1px solid var(--border);
    }
    .topbar-inner {
      max-width: 1280px;
      margin: 0 auto;
      padding: 12px 20px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
    }
    .brand { display: flex; align-items: center; gap: 12px; }
    .brand-icon {
      width: 38px;
      height: 38px;
      border-radius: 10px;
      background: var(--grad);
      display: grid;
      place-items: center;
      font-weight: 800;
      color: #fff;
      font-size: 1rem;
      box-shadow: 0 6px 18px rgba(99, 102, 241, 0.35);
    }
    .brand h1 { margin: 0; font-size: 1.15rem; letter-spacing: -0.01em; }
    .brand p { margin: 0; font-size: 0.78rem; color: var(--muted); }
    nav.menu {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      background: var(--surface-2);
      padding: 4px;
      border-radius: 10px;
      border: 1px solid var(--border);
    }
    .nav-btn {
      background: transparent;
      color: var(--muted);
      border: none;
      padding: 7px 13px;
      border-radius: 8px;
      font-size: 0.85rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.16s ease;
    }
    .nav-btn:hover { color: var(--text); background: var(--surface-hover); }
    .nav-btn.active {
      background: var(--grad);
      color: #fff;
      box-shadow: 0 4px 12px rgba(99, 102, 241, 0.35);
    }
    .db-pill {
      font-size: 0.78rem;
      color: #c7d2fe;
      background: rgba(99, 102, 241, 0.16);
      border: 1px solid rgba(129, 140, 248, 0.35);
      padding: 5px 10px;
      border-radius: 999px;
      font-weight: 600;
    }

    /* Main page area and tab panels */
    .container { max-width: 1280px; margin: 22px auto; padding: 0 20px 56px; }
    .section-panel { display: none; }
    .section-panel.active { display: block; }
    .banner {
      padding: 12px 16px;
      border-radius: var(--radius);
      margin-bottom: 18px;
      font-size: 0.9rem;
    }
    .banner.error {
      background: var(--danger-bg);
      color: #fecaca;
      border: 1px solid rgba(248, 113, 113, 0.4);
    }
    .banner.info {
      background: rgba(99, 102, 241, 0.16);
      color: #e0e7ff;
      border: 1px solid rgba(139, 92, 246, 0.45);
    }

    /* Cards, grids, forms, and buttons */
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px;
      margin-bottom: 20px;
      box-shadow: 0 10px 28px rgba(5, 8, 22, 0.25);
    }
    .card-header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-start;
      gap: 8px;
      margin-bottom: 14px;
    }
    .card h2 { margin: 0; font-size: 1.06rem; color: #f8fafc; }
    .help-text { margin: 3px 0 0; font-size: 0.82rem; color: var(--muted); }
    .badge {
      font-size: 0.72rem;
      background: rgba(99, 102, 241, 0.15);
      color: #c7d2fe;
      border: 1px solid rgba(129, 140, 248, 0.32);
      padding: 3px 9px;
      border-radius: 999px;
      font-weight: 600;
    }
    .grid-2 {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(360px, 1fr));
      gap: 18px;
      margin-bottom: 20px;
    }
    form .row {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
      gap: 12px;
      margin-bottom: 12px;
    }
    label {
      display: block;
      font-size: 0.78rem;
      color: #c7d2fe;
      margin-bottom: 5px;
      font-weight: 600;
    }
    input, select {
      width: 100%;
      padding: 9px 11px;
      border: 1px solid rgba(129, 140, 248, 0.28);
      border-radius: 8px;
      font-size: 0.88rem;
      background: var(--surface-2);
      color: var(--text);
    }
    input:focus, select:focus {
      outline: none;
      border-color: var(--purple);
      box-shadow: 0 0 0 3px rgba(139, 92, 246, 0.22);
    }
    button {
      cursor: pointer;
      border: none;
      border-radius: 8px;
      padding: 8px 13px;
      font-size: 0.84rem;
      font-weight: 600;
      transition: transform 0.12s ease, opacity 0.15s ease;
    }
    button:active { transform: scale(0.98); }
    .btn-primary {
      background: var(--grad);
      color: #fff;
      box-shadow: 0 4px 14px rgba(99, 102, 241, 0.35);
    }
    .btn-primary:hover { opacity: 0.94; }
    .btn-edit {
      background: rgba(59, 130, 246, 0.18);
      color: #93c5fd;
      border: 1px solid rgba(59, 130, 246, 0.4);
    }
    .btn-edit:hover { background: rgba(59, 130, 246, 0.3); }
    .btn-save {
      background: rgba(139, 92, 246, 0.22);
      color: #ddd6fe;
      border: 1px solid rgba(139, 92, 246, 0.45);
    }
    .btn-del {
      background: var(--danger-bg);
      color: #fca5a5;
      border: 1px solid rgba(248, 113, 113, 0.35);
    }
    .btn-ghost {
      background: var(--surface-2);
      color: var(--muted);
      border: 1px solid var(--border);
    }

    /* Tables, status tags, and usage bars */
    .table-wrap { overflow-x: auto; }
    table { width: 100%; border-collapse: collapse; font-size: 0.87rem; }
    th, td {
      text-align: left;
      padding: 10px 9px;
      border-bottom: 1px solid rgba(129, 140, 248, 0.14);
      vertical-align: middle;
    }
    th {
      font-size: 0.75rem;
      text-transform: uppercase;
      letter-spacing: 0.03em;
      color: #a5b4fc;
      background: rgba(13, 16, 33, 0.65);
    }
    tr:hover td { background: rgba(99, 102, 241, 0.05); }
    .pill {
      display: inline-block;
      padding: 2px 9px;
      border-radius: 999px;
      font-size: 0.74rem;
      font-weight: 600;
    }
    .pill-ok { background: var(--ok-bg); color: var(--ok); }
    .pill-warn { background: var(--warn-bg); color: var(--warn); }
    .pill-crit { background: var(--danger-bg); color: var(--danger); }
    .pill-status {
      background: rgba(59, 130, 246, 0.18);
      color: #bfdbfe;
      border: 1px solid rgba(99, 102, 241, 0.35);
    }
    .progress-bar {
      width: 100%;
      height: 8px;
      background: var(--surface-2);
      border-radius: 999px;
      overflow: hidden;
      margin-top: 5px;
      min-width: 115px;
    }
    .progress-fill { height: 100%; border-radius: 999px; }
    .inline-form { display: flex; gap: 6px; align-items: center; flex-wrap: wrap; }
    .inline-form input[type="number"] { width: 82px; padding: 6px 8px; font-size: 0.82rem; }

    /* Edit asset pop-up box */
    .modal-backdrop {
      display: none;
      position: fixed;
      inset: 0;
      z-index: 50;
      background: rgba(7, 10, 24, 0.76);
      backdrop-filter: blur(4px);
      align-items: center;
      justify-content: center;
      padding: 16px;
    }
    .modal-backdrop.open { display: flex; }
    .modal-card {
      width: 100%;
      max-width: 540px;
      background: var(--surface);
      border: 1px solid rgba(139, 92, 246, 0.45);
      border-radius: 14px;
      padding: 22px;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.55);
    }
    .modal-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 14px;
    }
    .modal-head h3 { margin: 0; font-size: 1.1rem; color: #e0e7ff; }
    .version-row { display: flex; gap: 8px; align-items: center; }
  </style>
</head>
<body>
  <!-- Top header with app title, tab buttons, and active database name -->
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <div class="brand-icon">SF</div>
        <div>
          <h1>StudioFlow Tracker</h1>
          <p>Footage &bull; Renders &bull; 3D Assets &bull; Storage &amp; Credit Limits</p>
        </div>
      </div>

      <nav class="menu" aria-label="Primary Navigation">
        <button type="button" class="nav-btn active" data-tab="overview" onclick="switchTab('overview')">Overview &amp; Thresholds</button>
        <button type="button" class="nav-btn" data-tab="assets" onclick="switchTab('assets')">Assets &amp; Versions ({{ assets | length }})</button>
        <button type="button" class="nav-btn" data-tab="projects" onclick="switchTab('projects')">Projects ({{ projects | length }})</button>
        <button type="button" class="nav-btn" data-tab="logs" onclick="switchTab('logs')">Usage Logs ({{ logs | length }})</button>
      </nav>

      <div class="db-pill">MySQL: {{ db_name }}</div>
    </div>
  </header>

  <div class="container">
    <!-- Error or status messages sent back from the server -->
    {% if db_error %}
      <div class="banner error">
        <strong>MySQL Connection Error:</strong> {{ db_error }} — Make sure MySQL is running and <code>connect.py</code> settings are valid.
      </div>
    {% endif %}

    {% if message %}
      <div class="banner info">{{ message }}</div>
    {% endif %}

    <!-- ========================================================================
         TAB 1: OVERVIEW & THRESHOLDS (Limits, quick add asset, quick log usage)
         ======================================================================== -->
    <section id="panel-overview" class="section-panel active">
      <div class="card">
        <div class="card-header">
          <div>
            <h2>Studio Quotas &amp; Warning Thresholds</h2>
            <p class="help-text">Live usage is calculated from <code>storage_or_credit_logs</code> and checked against <code>usage_thresholds</code>.</p>
          </div>
          <span class="badge">usage_thresholds</span>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Metric</th>
                <th>Quota Name</th>
                <th>Used</th>
                <th>Studio Limit</th>
                <th>Usage Bar</th>
                <th>Alert Status</th>
                <th>Edit Limit &amp; Warn %</th>
              </tr>
            </thead>
            <tbody>
              {% for t in thresholds %}
                {% set used = t.current_used | float %}
                {% set limit_val = t.max_limit | float %}
                {% set warn_pct = t.warning_percent | float %}
                {% set pct = (used / limit_val * 100.0) if limit_val > 0 else 0.0 %}
                {% set unit = 'GB' if t.metric_type == 'STORAGE_GB' else 'credits' %}
                <tr>
                  <td><strong>{{ t.metric_type }}</strong></td>
                  <td>{{ t.label }}</td>
                  <td><strong>{{ used | fmt_num }}</strong> {{ unit }}</td>
                  <td>{{ limit_val | fmt_num }} {{ unit }}</td>
                  <td>
                    <div>{{ pct | round(1) }}%</div>
                    <div class="progress-bar">
                      <div class="progress-fill" style="width: {{ [pct, 100] | min }}%; background: {{ '#f87171' if pct >= 100 else ('#fbbf24' if pct >= warn_pct else 'linear-gradient(90deg, #3b82f6, #8b5cf6)') }};"></div>
                    </div>
                  </td>
                  <td>
                    {% if pct >= 100 %}
                      <span class="pill pill-crit">Limit Reached</span>
                    {% elif pct >= warn_pct %}
                      <span class="pill pill-warn">Warning (&ge; {{ warn_pct | fmt_num }}%)</span>
                    {% else %}
                      <span class="pill pill-ok">Healthy (&lt; {{ warn_pct | fmt_num }}%)</span>
                    {% endif %}
                  </td>
                  <td>
                    <form class="inline-form" method="post" action="{{ url_for('update_threshold', threshold_id=t.id) }}">
                      <input type="number" name="max_limit" step="0.01" min="1" value="{{ limit_val }}" title="Max limit" required />
                      <input type="number" name="warning_percent" step="0.5" min="1" max="100" value="{{ warn_pct }}" title="Warning %" required />
                      <button type="submit" class="btn-save">Save</button>
                    </form>
                  </td>
                </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>

      <div class="grid-2">
        <!-- Quick form to add an asset right from the Overview tab -->
        <div class="card">
          <div class="card-header">
            <div>
              <h2>Quick Add Asset</h2>
              <p class="help-text">Adds the asset and logs its storage/credits to <code>storage_or_credit_logs</code>.</p>
            </div>
            <span class="badge">assets</span>
          </div>
          <form method="post" action="{{ url_for('add_asset') }}">
            <div class="row">
              <div>
                <label for="ov_project">Project</label>
                <select id="ov_project" name="project_id" required>
                  {% for p in projects %}
                    <option value="{{ p.id }}">{{ p.project_code }} — {{ p.name }}</option>
                  {% endfor %}
                </select>
              </div>
              <div>
                <label for="ov_title">Asset Title</label>
                <input id="ov_title" name="title" placeholder="Scene02_Render" required />
              </div>
              <div>
                <label for="ov_type">Asset Type</label>
                <select id="ov_type" name="asset_type" required>
                  {% for val, lbl in asset_types %}
                    <option value="{{ val }}">{{ lbl }}</option>
                  {% endfor %}
                </select>
              </div>
            </div>
            <div class="row">
              <div>
                <label for="ov_ver">Version</label>
                <input id="ov_ver" name="version_tag" value="v1" required />
              </div>
              <div>
                <label for="ov_status">Status</label>
                <select id="ov_status" name="status" required>
                  {% for st in asset_statuses %}
                    <option value="{{ st }}">{{ st }}</option>
                  {% endfor %}
                </select>
              </div>
              <div>
                <label for="ov_size">Size (GB)</label>
                <input id="ov_size" name="file_size_gb" type="number" step="0.01" min="0" value="0" required />
              </div>
              <div>
                <label for="ov_cred">Credits</label>
                <input id="ov_cred" name="credits_used" type="number" step="0.01" min="0" value="0" required />
              </div>
            </div>
            <input type="hidden" name="file_path" value="" />
            <button type="submit" class="btn-primary">+ Save Asset</button>
          </form>
        </div>

        <!-- Quick form to add or subtract storage/credits -->
        <div class="card">
          <div class="card-header">
            <div>
              <h2>Log Storage or Render/AI Credits</h2>
              <p class="help-text">Updates quota usage immediately. Use negative numbers (e.g. -20) for cleanup.</p>
            </div>
            <span class="badge">storage_or_credit_logs</span>
          </div>
          <form method="post" action="{{ url_for('add_usage_log') }}">
            <div class="row">
              <div>
                <label for="ov_log_proj">Project</label>
                <select id="ov_log_proj" name="project_id" required>
                  {% for p in projects %}
                    <option value="{{ p.id }}">{{ p.project_code }} — {{ p.name }}</option>
                  {% endfor %}
                </select>
              </div>
              <div>
                <label for="ov_log_metric">Metric</label>
                <select id="ov_log_metric" name="metric_type" required>
                  <option value="STORAGE_GB">Storage (GB)</option>
                  <option value="CREDITS">Render / AI Credits</option>
                </select>
              </div>
              <div>
                <label for="ov_log_amt">Amount</label>
                <input id="ov_log_amt" name="amount" type="number" step="0.01" placeholder="e.g. 50 or -15" required />
              </div>
            </div>
            <div class="row">
              <div>
                <label for="ov_log_asset">Linked Asset (Optional)</label>
                <select id="ov_log_asset" name="asset_id">
                  <option value="">-- General Project Log --</option>
                  {% for a in assets %}
                    <option value="{{ a.id }}">#{{ a.id }} {{ a.title }} ({{ a.version_tag }})</option>
                  {% endfor %}
                </select>
              </div>
              <div>
                <label for="ov_log_notes">Note</label>
                <input id="ov_log_notes" name="notes" placeholder="Render farm batch or cache purge" />
              </div>
            </div>
            <button type="submit" class="btn-primary">+ Record Usage</button>
          </form>
        </div>
      </div>
    </section>

    <!-- ========================================================================
         TAB 2: ASSETS & VERSIONS (Full add form and list of all assets)
         ======================================================================== -->
    <section id="panel-assets" class="section-panel">
      <div class="card">
        <div class="card-header">
          <div>
            <h2>Add New Asset</h2>
            <p class="help-text">Track raw camera footage, rendered/generated clips, and 3D or design files.</p>
          </div>
          <span class="badge">assets</span>
        </div>
        <form method="post" action="{{ url_for('add_asset') }}">
          <div class="row">
            <div>
              <label for="a_proj">Project</label>
              <select id="a_proj" name="project_id" required>
                {% for p in projects %}
                  <option value="{{ p.id }}">{{ p.project_code }} — {{ p.name }}</option>
                {% endfor %}
              </select>
            </div>
            <div>
              <label for="a_title">Asset Title</label>
              <input id="a_title" name="title" placeholder="Scene04_Lighting_Pass" required />
            </div>
            <div>
              <label for="a_type">Asset Type</label>
              <select id="a_type" name="asset_type" required>
                {% for val, lbl in asset_types %}
                  <option value="{{ val }}">{{ lbl }}</option>
                {% endfor %}
              </select>
            </div>
            <div>
              <label for="a_ver">Version</label>
              <input id="a_ver" name="version_tag" value="v1" required />
            </div>
            <div>
              <label for="a_status">Status</label>
              <select id="a_status" name="status" required>
                {% for st in asset_statuses %}
                  <option value="{{ st }}">{{ st }}</option>
                {% endfor %}
              </select>
            </div>
          </div>
          <div class="row">
            <div>
              <label for="a_size">File Size (GB)</label>
              <input id="a_size" name="file_size_gb" type="number" step="0.01" min="0" value="0" required />
            </div>
            <div>
              <label for="a_cred">Render / AI Credits</label>
              <input id="a_cred" name="credits_used" type="number" step="0.01" min="0" value="0" required />
            </div>
            <div>
              <label for="a_path">Storage Path (Optional)</label>
              <input id="a_path" name="file_path" placeholder="/studio/tinta/renders/..." />
            </div>
          </div>
          <button type="submit" class="btn-primary">+ Add Asset</button>
        </form>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h2>Studio Assets Library</h2>
            <p class="help-text">Editing size or credits logs the exact difference in <code>storage_or_credit_logs</code>; deleting removes the asset and its linked logs.</p>
          </div>
          <span class="badge">assets &times; projects</span>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Project</th>
                <th>Asset Name &amp; Path</th>
                <th>Type</th>
                <th>Version</th>
                <th>Status</th>
                <th>Storage / Credits</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {% for a in assets %}
                <tr>
                  <td>#{{ a.id }}</td>
                  <td><strong>{{ a.project_code }}</strong><br><span style="color:var(--muted);font-size:0.78rem;">{{ a.project_name }}</span></td>
                  <td>
                    <strong>{{ a.title }}</strong>
                    {% if a.file_path %}<br><span style="color:var(--muted);font-size:0.76rem;">{{ a.file_path }}</span>{% endif %}
                  </td>
                  <td>{{ a.asset_type.replace('_', ' ') }}</td>
                  <td><span class="badge">{{ a.version_tag }}</span></td>
                  <td>
                    <span class="pill {{ 'pill-warn' if a.status in ['Pending', 'Review'] else ('pill-ok' if a.status in ['Approved', 'Exported'] else 'pill-status') }}">{{ a.status }}</span>
                  </td>
                  <td>
                    <div>{{ (a.file_size_gb | float) | fmt_num }} GB</div>
                    <div style="color:var(--muted);font-size:0.78rem;">{{ (a.credits_used | float) | fmt_num }} credits</div>
                  </td>
                  <td>
                    <div class="inline-form">
                      <button
                        type="button"
                        class="btn-edit"
                        data-id="{{ a.id }}"
                        data-title="{{ a.title }}"
                        data-version="{{ a.version_tag }}"
                        data-status="{{ a.status }}"
                        data-size="{{ a.file_size_gb }}"
                        data-credits="{{ a.credits_used }}"
                        onclick="openEditModal(this)"
                      >Edit</button>
                      <form method="post" action="{{ url_for('delete_asset', asset_id=a.id) }}" onsubmit="return confirm('Remove asset #{{ a.id }} and its linked usage logs?');">
                        <button type="submit" class="btn-del">Delete</button>
                      </form>
                    </div>
                  </td>
                </tr>
              {% else %}
                <tr><td colspan="8" style="text-align:center;color:var(--muted);">No assets found.</td></tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- ========================================================================
         TAB 3: PROJECTS (Create and view studio projects)
         ======================================================================== -->
    <section id="panel-projects" class="section-panel">
      <div class="card">
        <div class="card-header">
          <div>
            <h2>Create New Project</h2>
            <p class="help-text">Organize shoots, renders, and 3D files under a studio project.</p>
          </div>
          <span class="badge">projects</span>
        </div>
        <form method="post" action="{{ url_for('add_project') }}">
          <div class="row">
            <div>
              <label for="p_code">Project Code</label>
              <input id="p_code" name="project_code" placeholder="PRJ-103" required />
            </div>
            <div>
              <label for="p_name">Project Name</label>
              <input id="p_name" name="name" placeholder="Product Launch Film" required />
            </div>
            <div>
              <label for="p_client">Client / Team</label>
              <input id="p_client" name="client_name" placeholder="Brand or Studio Team" />
            </div>
            <div>
              <label for="p_status">Status</label>
              <select id="p_status" name="status">
                <option value="Active">Active</option>
                <option value="In Review">In Review</option>
                <option value="Completed">Completed</option>
                <option value="Archived">Archived</option>
              </select>
            </div>
          </div>
          <button type="submit" class="btn-primary">+ Create Project</button>
        </form>
      </div>

      <div class="card">
        <div class="card-header">
          <div>
            <h2>All Studio Projects</h2>
            <p class="help-text">Deleting a project cascades to its assets and usage logs.</p>
          </div>
          <span class="badge">projects</span>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Code</th>
                <th>Project Name</th>
                <th>Client / Team</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {% for p in projects %}
                <tr>
                  <td>#{{ p.id }}</td>
                  <td><strong>{{ p.project_code }}</strong></td>
                  <td>{{ p.name }}</td>
                  <td>{{ p.client_name or '-' }}</td>
                  <td><span class="pill pill-status">{{ p.status }}</span></td>
                  <td>
                    <form method="post" action="{{ url_for('delete_project', project_id=p.id) }}" onsubmit="return confirm('Delete project {{ p.project_code }} and all its assets/logs?');">
                      <button type="submit" class="btn-del">Delete</button>
                    </form>
                  </td>
                </tr>
              {% else %}
                <tr><td colspan="6" style="text-align:center;color:var(--muted);">No projects yet.</td></tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- ========================================================================
         TAB 4: USAGE LOGS (History of storage and credit changes)
         ======================================================================== -->
    <section id="panel-logs" class="section-panel">
      <div class="card">
        <div class="card-header">
          <div>
            <h2>Storage &amp; Credit Logs</h2>
            <p class="help-text">Audit trail of disk storage (GB) and render/AI credit changes used to calculate quota alerts.</p>
          </div>
          <span class="badge">storage_or_credit_logs</span>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Log ID</th>
                <th>Timestamp</th>
                <th>Project</th>
                <th>Asset</th>
                <th>Metric</th>
                <th>Amount</th>
                <th>Notes</th>
                <th>Remove</th>
              </tr>
            </thead>
            <tbody>
              {% for log in logs %}
                <tr>
                  <td>#{{ log.id }}</td>
                  <td>{{ log.logged_at }}</td>
                  <td><strong>{{ log.project_code }}</strong></td>
                  <td>{{ log.asset_title or '-' }}</td>
                  <td>{{ log.metric_type }}</td>
                  <td><strong>{{ (log.amount | float) | fmt_num }}</strong> {{ 'GB' if log.metric_type == 'STORAGE_GB' else 'credits' }}</td>
                  <td>{{ log.notes or '-' }}</td>
                  <td>
                    <form method="post" action="{{ url_for('delete_log', log_id=log.id) }}">
                      <button type="submit" class="btn-del">Delete</button>
                    </form>
                  </td>
                </tr>
              {% else %}
                <tr><td colspan="8" style="text-align:center;color:var(--muted);">No usage logs recorded yet.</td></tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  </div>

  <!-- Pop-up form for editing an asset's version, status, size, or credits -->
  <div id="editModal" class="modal-backdrop" onclick="if(event.target===this) closeEditModal()">
    <div class="modal-card">
      <div class="modal-head">
        <div>
          <h3 id="modalTitle">Edit Asset</h3>
          <p class="help-text">Update version tag, workflow status, file size, or render/AI credits.</p>
        </div>
        <button type="button" class="btn-ghost" onclick="closeEditModal()">&#10005;</button>
      </div>

      <form id="editAssetForm" method="post" action="">
        <div class="row">
          <div>
            <label for="edit_version">Version Tag</label>
            <div class="version-row">
              <input id="edit_version" name="version_tag" required />
              <button type="button" class="btn-save" onclick="bumpVersion()">+1 v</button>
            </div>
          </div>
          <div>
            <label for="edit_status">Workflow Status</label>
            <select id="edit_status" name="status" required>
              {% for st in asset_statuses %}
                <option value="{{ st }}">{{ st }}</option>
              {% endfor %}
            </select>
          </div>
        </div>

        <div class="row">
          <div>
            <label for="edit_size">File Size (GB)</label>
            <input id="edit_size" name="file_size_gb" type="number" step="0.01" min="0" required />
          </div>
          <div>
            <label for="edit_credits">Render / AI Credits</label>
            <input id="edit_credits" name="credits_used" type="number" step="0.01" min="0" required />
          </div>
        </div>

        <div style="display:flex; justify-content:flex-end; gap:8px; margin-top:14px;">
          <button type="button" class="btn-ghost" onclick="closeEditModal()">Cancel</button>
          <button type="submit" class="btn-primary">Save Changes</button>
        </div>
      </form>
    </div>
  </div>

  <script>
    // ==========================================================================
    // JAVASCRIPT (Switching tabs, opening/closing edit box, and bumping versions)
    // ==========================================================================

    // Show the chosen tab and hide the others
    function switchTab(tabName) {
      document.querySelectorAll(".nav-btn").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.tab === tabName);
      });
      document.querySelectorAll(".section-panel").forEach((panel) => {
        panel.classList.toggle("active", panel.id === "panel-" + tabName);
      });
      if (window.location.hash !== "#" + tabName) {
        history.replaceState(null, "", "#" + tabName);
      }
    }

    // Fill the edit pop-up box with the clicked asset's current values and open it
    function openEditModal(btn) {
      const id = btn.dataset.id;
      const title = btn.dataset.title;
      document.getElementById("modalTitle").textContent = "Edit Asset — " + title + " (#" + id + ")";
      document.getElementById("editAssetForm").action = "/assets/" + id + "/update";
      document.getElementById("edit_version").value = btn.dataset.version || "v1";
      document.getElementById("edit_status").value = btn.dataset.status || "Pending";
      document.getElementById("edit_size").value = btn.dataset.size || 0;
      document.getElementById("edit_credits").value = btn.dataset.credits || 0;
      document.getElementById("editModal").classList.add("open");
    }

    // Hide the edit pop-up box
    function closeEditModal() {
      document.getElementById("editModal").classList.remove("open");
    }

    // Increase the version number by 1 (for example, v1 becomes v2)
    function bumpVersion() {
      const input = document.getElementById("edit_version");
      const raw = (input.value || "v1").trim();
      const match = raw.match(/^([a-zA-Z]*)(\d+)(.*)$/);
      if (match) {
        const prefix = match[1] || "v";
        const nextNum = parseInt(match[2], 10) + 1;
        const suffix = match[3] || "";
        input.value = prefix + nextNum + suffix;
      } else {
        input.value = raw + "_v2";
      }
    }

    // Open the tab matching the link ending (like #assets) when the page loads
    const initialHash = window.location.hash.replace("#", "");
    if (["overview", "assets", "projects", "logs"].includes(initialHash)) {
      switchTab(initialHash);
    }
  </script>
</body>
</html>
"""


# ==============================================================================
# PYTHON BACKEND ROUTES (Handle page loads and form submissions)
# ==============================================================================

@app.template_filter("fmt_num")
def format_num(value):
    """Show whole numbers cleanly (like 50 instead of 50.00) and trim extra zeros."""
    num = float(value or 0)
    if num.is_integer():
        return str(int(num))
    return f"{num:.2f}".rstrip("0").rstrip(".")


@app.route("/", methods=["GET"])
def index():
    """Load all projects, assets, logs, and limits from MySQL and show the page."""
    message = request.args.get("msg", "")
    db_error = None
    projects = []
    assets = []
    logs = []
    thresholds = []

    connection = connect_to_mysql()
    if connection is None:
        db_error = "Unable to connect to MySQL server."
    else:
        cursor = connection.cursor(dictionary=True)
        try:
            # Get all projects, newest first
            cursor.execute("SELECT id, project_code, name, client_name, status FROM projects ORDER BY id DESC")
            projects = cursor.fetchall()

            # Get all assets along with their project code and project name
            cursor.execute("""
                SELECT
                    a.id,
                    a.project_id,
                    p.project_code,
                    p.name AS project_name,
                    a.title,
                    a.asset_type,
                    a.version_tag,
                    a.status,
                    a.file_size_gb,
                    a.credits_used,
                    a.file_path,
                    a.updated_at
                FROM assets a
                JOIN projects p ON a.project_id = p.id
                ORDER BY a.id DESC
            """)
            assets = cursor.fetchall()

            # Get the 50 most recent storage and credit log entries
            cursor.execute("""
                SELECT
                    l.id,
                    l.project_id,
                    p.project_code,
                    l.asset_id,
                    a.title AS asset_title,
                    l.metric_type,
                    l.amount,
                    l.notes,
                    l.logged_at
                FROM storage_or_credit_logs l
                JOIN projects p ON l.project_id = p.id
                LEFT JOIN assets a ON l.asset_id = a.id
                ORDER BY l.id DESC
                LIMIT 50
            """)
            logs = cursor.fetchall()

            # Add up total storage and total credits from the logs
            cursor.execute("SELECT metric_type, COALESCE(SUM(amount), 0) AS total_amt FROM storage_or_credit_logs GROUP BY metric_type")
            totals_map = {row["metric_type"]: float(row["total_amt"] or 0) for row in cursor.fetchall()}

            # Attach current usage to each limit so the page can show progress bars and warnings
            cursor.execute("SELECT id, metric_type, label, max_limit, warning_percent FROM usage_thresholds ORDER BY id ASC")
            thresholds = cursor.fetchall()
            for t in thresholds:
                t["current_used"] = max(0.0, totals_map.get(t["metric_type"], 0.0))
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
        projects=projects,
        assets=assets,
        logs=logs,
        thresholds=thresholds,
        asset_types=ASSET_TYPES,
        asset_statuses=ASSET_STATUSES,
    )


@app.route("/projects/add", methods=["POST"])
def add_project():
    """Save a new project from the Projects form."""
    code = (request.form.get("project_code") or "").strip()
    name = (request.form.get("name") or "").strip()
    client = (request.form.get("client_name") or "").strip()
    status = request.form.get("status") or "Active"
    if not code or not name:
        return redirect(url_for("index", msg="Project code and name are required.") + "#projects")

    connection = connect_to_mysql()
    if connection is None:
        return redirect(url_for("index", msg="Database connection failed.") + "#projects")

    cursor = connection.cursor()
    try:
        cursor.execute(
            "INSERT INTO projects (project_code, name, client_name, status) VALUES (%s, %s, %s, %s)",
            (code, name, client, status),
        )
        connection.commit()
        msg = f"Project '{code} - {name}' created."
    except Exception as exc:
        connection.rollback()
        msg = f"Error creating project: {exc}"
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("index", msg=msg) + "#projects")


@app.route("/projects/<int:project_id>/delete", methods=["POST"])
def delete_project(project_id):
    """Delete a project (and its connected assets and logs)."""
    connection = connect_to_mysql()
    if connection is None:
        return redirect(url_for("index", msg="Database connection failed.") + "#projects")

    cursor = connection.cursor()
    try:
        cursor.execute("DELETE FROM projects WHERE id = %s", (project_id,))
        connection.commit()
        msg = f"Deleted project #{project_id} and its linked assets/logs."
    except Exception as exc:
        connection.rollback()
        msg = f"Error deleting project: {exc}"
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("index", msg=msg) + "#projects")


@app.route("/assets/add", methods=["POST"])
def add_asset():
    """Save a new asset and record its storage or credit use in the logs."""
    project_id = int(request.form.get("project_id"))
    title = (request.form.get("title") or "").strip()
    asset_type = request.form.get("asset_type") or "RAW_FOOTAGE"
    version_tag = (request.form.get("version_tag") or "v1").strip()
    status = request.form.get("status") or "Pending"
    size_gb = float(request.form.get("file_size_gb") or 0)
    credits_used = float(request.form.get("credits_used") or 0)
    file_path = (request.form.get("file_path") or "").strip()

    if not title:
        return redirect(url_for("index", msg="Asset title is required.") + "#assets")

    connection = connect_to_mysql()
    if connection is None:
        return redirect(url_for("index", msg="Database connection failed.") + "#assets")

    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO assets
                (project_id, title, asset_type, version_tag, status, file_size_gb, credits_used, file_path)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (project_id, title, asset_type, version_tag, status, size_gb, credits_used, file_path),
        )
        asset_id = cursor.lastrowid

        # If storage size was entered, add a storage log entry
        if size_gb != 0:
            cursor.execute(
                """
                INSERT INTO storage_or_credit_logs (project_id, asset_id, metric_type, amount, notes)
                VALUES (%s, %s, 'STORAGE_GB', %s, %s)
                """,
                (project_id, asset_id, size_gb, f"Added asset {title} ({version_tag})"),
            )

        # If credits were entered, add a credits log entry
        if credits_used != 0:
            cursor.execute(
                """
                INSERT INTO storage_or_credit_logs (project_id, asset_id, metric_type, amount, notes)
                VALUES (%s, %s, 'CREDITS', %s, %s)
                """,
                (project_id, asset_id, credits_used, f"Render/AI credits for {title} ({version_tag})"),
            )

        connection.commit()
        msg = f"Asset '{title} ({version_tag})' added and synced to usage logs."
    except Exception as exc:
        connection.rollback()
        msg = f"Error adding asset: {exc}"
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("index", msg=msg) + "#assets")


@app.route("/assets/<int:asset_id>/update", methods=["POST"])
def update_asset(asset_id):
    """Update an asset's version, status, size, or credits, and log any change in size or credits."""
    version_tag = (request.form.get("version_tag") or "v1").strip()
    status = request.form.get("status") or "Pending"
    new_size = float(request.form.get("file_size_gb") or 0)
    new_credits = float(request.form.get("credits_used") or 0)

    connection = connect_to_mysql()
    if connection is None:
        return redirect(url_for("index", msg="Database connection failed.") + "#assets")

    cursor = connection.cursor(dictionary=True)
    try:
        # Look up the old size and credits so we only log the difference (new minus old)
        cursor.execute(
            "SELECT project_id, title, file_size_gb, credits_used FROM assets WHERE id = %s",
            (asset_id,),
        )
        existing = cursor.fetchone()
        if not existing:
            return redirect(url_for("index", msg="Asset not found.") + "#assets")

        size_diff = new_size - float(existing["file_size_gb"] or 0)
        credit_diff = new_credits - float(existing["credits_used"] or 0)

        cursor.execute(
            """
            UPDATE assets
            SET version_tag = %s, status = %s, file_size_gb = %s, credits_used = %s
            WHERE id = %s
            """,
            (version_tag, status, new_size, new_credits, asset_id),
        )

        # Log storage change if the file size changed
        if abs(size_diff) > 0.001:
            cursor.execute(
                """
                INSERT INTO storage_or_credit_logs (project_id, asset_id, metric_type, amount, notes)
                VALUES (%s, %s, 'STORAGE_GB', %s, %s)
                """,
                (existing["project_id"], asset_id, size_diff, f"Size delta on {existing['title']} ({version_tag})"),
            )

        # Log credit change if the credits used changed
        if abs(credit_diff) > 0.001:
            cursor.execute(
                """
                INSERT INTO storage_or_credit_logs (project_id, asset_id, metric_type, amount, notes)
                VALUES (%s, %s, 'CREDITS', %s, %s)
                """,
                (existing["project_id"], asset_id, credit_diff, f"Credit delta on {existing['title']} ({version_tag})"),
            )

        connection.commit()
        msg = f"Updated asset #{asset_id} -> {version_tag} [{status}] and synced usage logs."
    except Exception as exc:
        connection.rollback()
        msg = f"Error updating asset: {exc}"
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("index", msg=msg) + "#assets")


@app.route("/assets/<int:asset_id>/delete", methods=["POST"])
def delete_asset(asset_id):
    """Delete an asset and remove its linked usage logs so quota totals stay accurate."""
    connection = connect_to_mysql()
    if connection is None:
        return redirect(url_for("index", msg="Database connection failed.") + "#assets")

    cursor = connection.cursor()
    try:
        cursor.execute("DELETE FROM storage_or_credit_logs WHERE asset_id = %s", (asset_id,))
        cursor.execute("DELETE FROM assets WHERE id = %s", (asset_id,))
        connection.commit()
        msg = f"Removed asset #{asset_id} and its linked usage logs."
    except Exception as exc:
        connection.rollback()
        msg = f"Error removing asset: {exc}"
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("index", msg=msg) + "#assets")


@app.route("/logs/add", methods=["POST"])
def add_usage_log():
    """Add a manual storage or credit entry (positive to add, negative to subtract)."""
    project_id = int(request.form.get("project_id"))
    raw_asset_id = request.form.get("asset_id")
    asset_id = int(raw_asset_id) if raw_asset_id else None
    metric_type = request.form.get("metric_type") or "STORAGE_GB"
    amount = float(request.form.get("amount") or 0)
    notes = (request.form.get("notes") or "").strip()

    if amount == 0:
        return redirect(url_for("index", msg="Log amount cannot be zero.") + "#logs")

    connection = connect_to_mysql()
    if connection is None:
        return redirect(url_for("index", msg="Database connection failed.") + "#logs")

    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            INSERT INTO storage_or_credit_logs (project_id, asset_id, metric_type, amount, notes)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (project_id, asset_id, metric_type, amount, notes),
        )
        connection.commit()
        msg = f"Logged {amount:g} for {metric_type}."
    except Exception as exc:
        connection.rollback()
        msg = f"Error recording log: {exc}"
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("index", msg=msg) + "#logs")


@app.route("/logs/<int:log_id>/delete", methods=["POST"])
def delete_log(log_id):
    """Delete a single usage log entry."""
    connection = connect_to_mysql()
    if connection is None:
        return redirect(url_for("index", msg="Database connection failed.") + "#logs")

    cursor = connection.cursor()
    try:
        cursor.execute("DELETE FROM storage_or_credit_logs WHERE id = %s", (log_id,))
        connection.commit()
        msg = f"Deleted usage log #{log_id}."
    except Exception as exc:
        connection.rollback()
        msg = f"Error deleting log: {exc}"
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("index", msg=msg) + "#logs")


@app.route("/thresholds/<int:threshold_id>/update", methods=["POST"])
def update_threshold(threshold_id):
    """Update the maximum limit and warning percentage for storage or credits."""
    max_limit = float(request.form.get("max_limit") or 1)
    warning_percent = float(request.form.get("warning_percent") or 80)

    connection = connect_to_mysql()
    if connection is None:
        return redirect(url_for("index", msg="Database connection failed."))

    cursor = connection.cursor()
    try:
        cursor.execute(
            """
            UPDATE usage_thresholds
            SET max_limit = %s, warning_percent = %s
            WHERE id = %s
            """,
            (max_limit, warning_percent, threshold_id),
        )
        connection.commit()
        msg = f"Updated threshold #{threshold_id} (Limit: {max_limit:g}, Warning: {warning_percent:g}%)."
    except Exception as exc:
        connection.rollback()
        msg = f"Error updating threshold: {exc}"
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for("index", msg=msg))


# ==============================================================================
# APP STARTUP (Set up the database and run the local web server)
# ==============================================================================
if __name__ == "__main__":
    init_studio_db()
    app.run(host="127.0.0.1", port=5000, debug=True)