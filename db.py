import mysql.connector


def connect_db():
    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="root",
            password="",
            database="fastfood_db",
            port=3306
        )

        return connection

    except mysql.connector.Error as error:
        print("Database connection failed:", error)
        return None


def get_menu_items():
    connection = connect_db()

    if connection is None:
        return []

    cursor = connection.cursor()

    cursor.execute(
        "SELECT id, item_name, price, category FROM menu_items"
    )

    items = cursor.fetchall()

    cursor.close()
    connection.close()

    return items
