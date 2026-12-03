import tkinter as tk
from tkinter import ttk, messagebox
import db


def run_ui():
    root = tk.Tk()
    root.title("Fast Food Ordering System")
    root.geometry("700x500")

    title = tk.Label(
        root,
        text="FAST FOOD ORDERING SYSTEM",
        font=("Arial", 20, "bold")
    )
    title.pack(pady=15)

    menu_frame = tk.Frame(root)
    menu_frame.pack(pady=10)

    columns = ("id", "name", "price", "category")

    table = ttk.Treeview(
        menu_frame,
        columns=columns,
        show="headings",
        height=10
    )

    table.heading("id", text="ID")
    table.heading("name", text="Food Name")
    table.heading("price", text="Price")
    table.heading("category", text="Category")

    table.pack()

    total_label = tk.Label(
        root,
        text="Total: ₱0.00",
        font=("Arial", 16, "bold")
    )
    total_label.pack(pady=10)

    def load_menu():
        for row in table.get_children():
            table.delete(row)

        items = db.get_menu_items()

        for item in items:
            table.insert("", "end", values=item)

    load_menu()

    root.mainloop()