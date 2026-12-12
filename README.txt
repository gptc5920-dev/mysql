EXPENSE TRACKER SYSTEM - OCEAN THEME
Python Flask + SQLite + HTML + CSS

RUN LOCALLY
1. Extract the ZIP file and open the ExpenseTracker folder in VS Code.
2. Open Terminal > New Terminal.
3. Run: py -m venv venv
4. Run: .\venv\Scripts\activate
5. Run: py -m pip install -r requirements.txt
6. Run: py app.py
7. Open: http://127.0.0.1:5000

OPTIONAL CUSTOM LOCAL ADDRESS (WINDOWS)
This makes the app open with a memorable local name instead of the numeric loopback address.
It works only on the Windows computer where you add this setting.

1. Close Notepad if it is already open.
2. Search for Notepad in the Windows Start menu.
3. Right-click Notepad and choose Run as administrator.
4. In Notepad, choose File > Open.
5. Browse to: C:\Windows\System32\drivers\etc
6. Change the file filter from Text Documents to All Files.
7. Open the file named hosts.
8. Add this line at the bottom:
   127.0.0.1 expense-tracker.local
9. Save the file.
10. Keep Flask running with: py app.py
11. Open this address in your browser:
    http://expense-tracker.local:5000

NOTE: The :5000 is the local Flask port. A local hostname does not create a public
internet domain. Do not type https; this local development app uses http.
To stop the server, click the terminal and press CTRL + C.

DATABASE
The app automatically creates expense_tracker.db with exactly three tables:
users, categories, transactions.

For classroom/local development only. Do not expose Flask debug mode to the public internet.
Before real deployment, change the secret key, disable debug mode, and use a production server.
