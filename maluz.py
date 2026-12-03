from connect import connect_to_mysql


# Create the students table if it does not exist yet.
def create_table():
	connection = connect_to_mysql()
	if connection is None:
		return

	cursor = connection.cursor()
	try:
		cursor.execute(
			
   			"""
			CREATE TABLE IF NOT EXISTS students (
				id INT AUTO_INCREMENT PRIMARY KEY,
				name VARCHAR(50) NOT NULL,
				email VARCHAR(250) NOT NULL UNIQUE,
				course VARCHAR(100) NOT NULL
			)
			"""
		)
		connection.commit()
		print("Students table is ready")
	finally:
		cursor.close()
		connection.close()


# Add a new student to the database.
def create_student(name, email, course):
	connection = connect_to_mysql()
	if connection is None:
		return

	cursor = connection.cursor()
	try:
		cursor.execute(
			"INSERT INTO Studentss (name, email, course) VALUES (%s, %s, %s)",
			(name, email, course),
		)
		connection.commit()
		print(f"Student created with ID {cursor.lastrowid}")
	finally:
		cursor.close()
		connection.close()


# Retrieve and display all students in a formatted table.
def read_students():
	connection = connect_to_mysql()
	if connection is None:
		return []

	cursor = connection.cursor(dictionary=True)
	try:
		cursor.execute("SELECT id, name, email, course FROM students ORDER BY id")
		students = cursor.fetchall()

		if not students:
			print("No students found")
			return students

		headers = ("ID", "Name", "Email", "Course")
		rows = [
			(str(student["id"]), student["name"], student["email"], student["course"])
			for student in students
		]
		widths = [
			max(len(header), *(len(row[index]) for row in rows))
			for index, header in enumerate(headers)
		]

		def format_row(row):
			return " | ".join(value.ljust(widths[index]) for index, value in enumerate(row))

		print(format_row(headers))
		print("-+-".join("-" * width for width in widths))
		for row in rows:
			print(format_row(row))
		return students
	finally:
		cursor.close()
		connection.close()


# Update the information for an existing student.
def update_student(student_id, name, email, course):
	connection = connect_to_mysql()
	if connection is None:
		return

	cursor = connection.cursor()
	try:
		cursor.execute(
			"""
			UPDATE students
			SET name = %s, email = %s, course = %s
			WHERE id = %s
			""",
			(name, email, course, student_id),
		)
		connection.commit()
		print(f"Students updated: {cursor.rowcount}")
	finally:
		cursor.close()
		connection.close()


# Delete a student using the student's ID.
def delete_student(name):
	connection = connect_to_mysql()
	if connection is None:
		return

	cursor = connection.cursor()
	try:
		cursor.execute("DELETE FROM students WHERE name = %s", (name,))
		connection.commit()
		print(f"Students deleted: {cursor.rowcount}")
	finally:
		cursor.close()
		connection.close()


# Ask the user for the values needed to create or update a student.
def get_student_details():
	name = input("Enter student name: ").strip()
	email = input("Enter student email: ").strip()
	course = input("Enter student course: ").strip()
	return name, email, course


# Display the menu and run the selected CRUD operation.
def run_menu():
	create_table()

	while True:
		print("\nStudent CRUD Menu")
		print("1. Add student")
		print("2. View students")
		print("3. Update student")
		print("4. Delete student")
		print("5. Exit")

		choice = input("Choose an option: ").strip()

		if choice == "1":
			create_student(*get_student_details())
		elif choice == "2":
			read_students()
		elif choice == "3":
			try:
				student_id = input("Enter the student ID to update: ")
			except ValueError:
				print("Student ID must be a number")
				continue

			create_student_details = get_student_details()
			update_student(student_id, *create_student_details)
		elif choice == "4":
			try:
				name = input("Enter the student name to delete: ")
			except ValueError:
				print("Student name")
				continue

			delete_student(name)
		elif choice == "5":
			print("Goodbye")
			break
		else:
			print("Invalid option")


if __name__ == "__main__":
	run_menu()
