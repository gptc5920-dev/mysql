LABUYOSTAY - ORGANIZED PROJECT STRUCTURE

FOLDER GUIDE
- backend/: Python Flask application, dependencies, and SQLite database folder.
- frontend/: HTML templates, CSS, and uploaded accommodation photos.

SETUP (Windows / VS Code)
1. Extract the ZIP file.
2. In VS Code choose File > Open Folder and select the LabuyoStay_Complete folder.
3. Open Terminal > New Terminal. The terminal should be at the project root (the folder containing backend and frontend).
4. Install dependencies:
   py -m pip install -r backend/requirements.txt
   If the py command is unavailable, use your Python executable path:
   & "C:\Users\YOUR_USERNAME\AppData\Local\Programs\Python\Python314\python.exe" -m pip install -r backend/requirements.txt
5. Start the application from the project root:
   py backend/app.py
   Or use the full Python executable path:
   & "C:\Users\YOUR_USERNAME\AppData\Local\Programs\Python\Python314\python.exe" backend/app.py
6. Open http://127.0.0.1:5000 in your browser. Keep the terminal open while using the site.
7. To stop the server, press Ctrl+C in the terminal.

DATABASE
The SQLite database is created automatically at backend/database/labuyostay.db on first run. The SQL table definitions and initialization code are in backend/app.py. You do not need to create the .db file manually.

DEMO ACCOUNTS
Use the demo credentials configured in backend/app.py / the application's startup setup. Change demo passwords and the Flask secret key before any real deployment.

NOTE
This is a development prototype. Test all workflows and apply a security review before real-world use.


PUBLISH ONLINE (RENDER)
1. Push this entire LabuyoStay_Complete folder to a GitHub repository. Keep render.yaml at the repository root.
2. Create a Render account and choose New > Blueprint, then connect the GitHub repository.
3. Render reads render.yaml. Confirm the service settings and deploy.
4. When deployment succeeds, open the generated https://<service-name>.onrender.com address.
5. For a custom domain, buy/register a domain separately, then in Render open the web service > Settings > Custom Domains > Add Custom Domain. Follow the exact DNS records Render displays at your domain provider, then click Verify.

IMPORTANT HOSTING NOTES
- The included SQLite database and uploaded photos are stored on the service filesystem. On Render's free web service, local files are ephemeral and may be lost when the service restarts or redeploys. Use this deployment for prototype/demo testing only unless you add persistent storage or migrate to a managed database and persistent file storage.
- Render free web services spin down after 15 minutes without traffic and may take time to wake up.
- Set a strong LABUYOSTAY_SECRET environment variable in production. Never publish passwords or private keys. Change the demo account passwords before sharing the site.
- A custom domain is purchased separately; the sample domain name may already be registered by someone else.


GEOGRAPHIC SCOPE
LabuyoStay is intended only for properties within Barangay Labuyo, Tangub City, Misamis Occidental, Philippines. Public listings and map markers are filtered to this locality. Property coordinates must be verified against the official barangay boundary before approval. The application does not currently contain an authoritative boundary polygon, so coordinate-level geofencing must be added when official boundary data is obtained.
