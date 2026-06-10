import sqlite3
import os

DB_PATH = "business_time_machine.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    c = conn.cursor()

    # Users table
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Settings table
    c.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_name TEXT NOT NULL,
            default_currency TEXT NOT NULL DEFAULT 'PKR',
            setup_complete INTEGER NOT NULL DEFAULT 0
        )
    """)

    # Transactions table
    c.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL CHECK(type IN ('income', 'expense')),
            category TEXT,
            description TEXT,
            amount REAL NOT NULL,
            currency TEXT NOT NULL DEFAULT 'PKR',
            date TEXT NOT NULL,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Inventory table
    c.execute("""
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT,
            sku TEXT,
            quantity REAL NOT NULL DEFAULT 0,
            unit TEXT DEFAULT 'pcs',
            cost_price REAL DEFAULT 0,
            sell_price REAL DEFAULT 0,
            currency TEXT NOT NULL DEFAULT 'PKR',
            low_stock_alert INTEGER DEFAULT 10,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Suppliers table
    c.execute("""
        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            contact_person TEXT,
            phone TEXT,
            email TEXT,
            address TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Supplier purchases table
    c.execute("""
        CREATE TABLE IF NOT EXISTS supplier_purchases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier_id INTEGER NOT NULL,
            product TEXT NOT NULL,
            quantity REAL NOT NULL,
            purchase_amount REAL NOT NULL,
            currency TEXT NOT NULL DEFAULT 'PKR',
            purchase_date TEXT NOT NULL,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE CASCADE
        )
    """)

    # Supplier payments table
    c.execute("""
        CREATE TABLE IF NOT EXISTS supplier_payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier_id INTEGER NOT NULL,
            amount_paid REAL NOT NULL,
            currency TEXT NOT NULL DEFAULT 'PKR',
            payment_date TEXT NOT NULL,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE CASCADE
        )
    """)

    conn.commit()
    conn.close()


def is_setup_complete():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT setup_complete FROM settings LIMIT 1")
    row = c.fetchone()
    conn.close()
    return row is not None and row["setup_complete"] == 1


def get_settings():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM settings LIMIT 1")
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def save_settings(business_name, default_currency):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT id FROM settings LIMIT 1")
    existing = c.fetchone()
    if existing:
        c.execute(
            "UPDATE settings SET business_name=?, default_currency=? WHERE id=?",
            (business_name, default_currency, existing["id"]),
        )
    else:
        c.execute(
            "INSERT INTO settings (business_name, default_currency, setup_complete) VALUES (?, ?, 1)",
            (business_name, default_currency),
        )
    conn.commit()
    conn.close()


def mark_setup_complete():
    conn = get_connection()
    c = conn.cursor()
    c.execute("UPDATE settings SET setup_complete=1")
    conn.commit()
    conn.close()
