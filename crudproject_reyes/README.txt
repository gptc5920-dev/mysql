CRYSTAL ENCYCLOPEDIA - MYSQL VERSION

WHAT CHANGED
- The website still uses Python Flask.
- The database is now MySQL, managed through phpMyAdmin in XAMPP.
- The original SQLite database is included as crystals_sqlite_backup.db for safekeeping.
- database_setup.sql creates the MySQL database/table and imports the 6 existing stone records from your submitted project.

STEP 1 - START XAMPP
1. Open XAMPP Control Panel.
2. Click Start beside Apache and MySQL.
3. Wait until both show as running.

STEP 2 - IMPORT THE DATABASE
1. Open http://localhost/phpmyadmin in your browser.
2. Click the Import tab.
3. Click Choose File and select database_setup.sql from this project folder.
4. Scroll down and click Import (or Go).
5. You should see the crystal_encyclopedia database and its stones table.
6. Click stones to view your existing crystal records.

STEP 3 - INSTALL THE PYTHON DATABASE CONNECTOR
Open this project folder in VS Code. Open Terminal > New Terminal.
If your old virtual environment is still in this folder, activate it:
  venv\Scripts\activate.bat
If you do not have a working venv, create one:
  python -m venv venv
  venv\Scripts\activate.bat

Then install the packages:
  python -m pip install -r requirements.txt

STEP 4 - RUN THE WEBSITE
Make sure MySQL is still running in XAMPP.
In the VS Code terminal, run:
  python app.py
Then open:
  http://127.0.0.1:5000

DEFAULT XAMPP DATABASE LOGIN
This project assumes the common local XAMPP setup:
- Host: 127.0.0.1
- Port: 3306
- Username: root
- Password: blank

If you configured a MySQL root password, set MYSQL_PASSWORD before starting Flask.
The app also supports MYSQL_HOST, MYSQL_PORT, MYSQL_USER, and MYSQL_DATABASE environment variables.

IMPORTANT
- Import database_setup.sql only into a fresh project database. It inserts the six records from your submitted SQLite database.
- Do not delete crystals_sqlite_backup.db until you have confirmed the MySQL website works.
- Keep XAMPP MySQL running while using the website.
- If phpMyAdmin reports an error, send a screenshot of the message before trying random fixes.
