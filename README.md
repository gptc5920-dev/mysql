# School Request System — Student & Teacher Login

A Python desktop application for PyCharm using Tkinter and SQLite.

## Two separate account roles

### Student
- Create a student account from the login screen.
- Log in using the Student account type.
- Submit school document/service requests.
- View only their own requests.
- Track request status and teacher remarks.

### Teacher
- Log in using the Teacher account type.
- View and search all student requests.
- Review student details and request descriptions.
- Change status to Pending, Processing, Approved, Rejected, or Completed.
- Add teacher remarks or delete a request.

## Teacher demo account
- Account type: Teacher
- Username: `teacher`
- Password: `teacher123`

Students create their own accounts using **Create Student Account** on the login screen.

## Run in PyCharm
1. Extract `school_request_system.zip`.
2. Open the extracted `school_request_system` folder in PyCharm.
3. Open `main.py`.
4. Right-click and select **Run 'main'**.

No third-party packages are required. The `school_requests.db` database is created automatically.

## Important project note
This is a classroom/demo application. Passwords are hashed, but SHA-256 alone is not a production password-storage scheme. Before real deployment, use a password-hashing method such as Argon2 or bcrypt, add stronger account controls, backups, and access policies. The demo teacher password should be changed before any real use.
