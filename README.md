# 🏢 AI Business Time Machine Pro

A complete business management system built with Python, Streamlit, SQLite, Pandas, and Plotly. Manage transactions, inventory, suppliers, and get AI-powered insights — all from a modern SaaS-style dashboard.

---

## 🚀 Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the application

```bash
streamlit run app.py
```

### 3. First-time setup

On first launch you'll be prompted to:
- Enter your **Business Name**
- Create an **Admin Username and Password**
- Choose your **Default Currency**

---

## 📁 Project Structure

```
ai_business_time_machine/
│
├── app.py                  # Main entry point — routing + global CSS
├── database.py             # SQLite schema, connection, helpers
├── auth.py                 # Login, logout, password/username change (bcrypt)
├── settings.py             # First-time setup wizard, business settings
│
├── dashboard.py            # KPI cards + summary charts
├── analytics.py            # Deep-dive Plotly charts (5 tabs)
├── ai_memory.py            # Rule-based AI Q&A engine
├── report_generator.py     # Excel, CSV, and HTML/PDF report exports
│
├── transactions.py         # Transactions CRUD
├── inventory.py            # Inventory CRUD + low-stock alerts
├── suppliers.py            # Suppliers + purchases + payments CRUD
│
├── requirements.txt        # Python dependencies
└── README.md               # This file
```

---

## ✨ Features

### 📊 Dashboard
- 6 KPI cards: Total Sales, Total Expenses, Net Profit, Inventory Value, Total Suppliers, Outstanding Balance
- Sales vs Expenses trend chart (last 12 months)
- Top income categories bar chart
- Recent transactions table
- Low-stock alert banner

### 📈 Analytics (5 Tabs)
| Tab | Charts |
|-----|--------|
| Sales Trend | Monthly line + area chart, category donut |
| Expense Trend | Monthly line + area chart, category donut |
| Profit Trend | Monthly bar chart (green/red), P&L table |
| Inventory | Value bar chart, quantity bar chart, scatter |
| Suppliers | Purchased vs paid grouped bar, outstanding pie |

### 🤖 AI Business Memory
No API key required. Rule-based intelligence answers:
- What is my profit / margin?
- What are my sales / expenses this month?
- What is my inventory value?
- Which expense category is highest?
- What is my outstanding supplier balance?
- How is my business doing? (full summary)
- ...and more

### 📄 Reports
| Format | Contents |
|--------|----------|
| **Excel (.xlsx)** | 7 sheets: Summary, Transactions, Inventory, Supplier Summary, Purchases, Payments, Monthly P&L |
| **CSV** | 5 separate CSVs: Transactions, Inventory, Suppliers, Purchases, Payments |
| **HTML (→ PDF)** | Full styled report, open in browser → Ctrl+P → Save as PDF |

### 🔐 Authentication
- bcrypt password hashing
- Login / Logout
- Change password
- Change username
- Session state management

### 💱 Multi-Currency Support
PKR · USD · EUR · GBP · AED · SAR · INR

---

## 🗃️ Database Tables

| Table | Purpose |
|-------|---------|
| `users` | Admin accounts with hashed passwords |
| `settings` | Business name, default currency, setup flag |
| `transactions` | Income and expense entries |
| `inventory` | Products with stock levels and pricing |
| `suppliers` | Supplier contact information |
| `supplier_purchases` | Purchase records linked to suppliers |
| `supplier_payments` | Payment records linked to suppliers |

---

## 🖥️ Requirements

```
streamlit==1.35.0
pandas==2.2.2
plotly==5.22.0
bcrypt==4.1.3
openpyxl>=3.1.0    # included with pandas extras
```

> **Python 3.9+** required.

---

## 🔧 Configuration

All settings are stored in `business_time_machine.db` (SQLite, auto-created on first run).
No `.env` file or API keys needed.

---

## 📌 Notes

- The database file (`business_time_machine.db`) is created automatically in the working directory.
- All currency figures are stored as-entered; no automatic conversion between currencies.
- The AI Memory engine is entirely rule-based — no internet connection or API key required.
- For PDF reports: generate the HTML file, open it in your browser, and use **Print → Save as PDF**.

---

## 🛠️ Built With

- [Streamlit](https://streamlit.io) — UI framework
- [SQLite](https://sqlite.org) — Embedded database
- [Pandas](https://pandas.pydata.org) — Data manipulation
- [Plotly](https://plotly.com/python) — Interactive charts
- [bcrypt](https://pypi.org/project/bcrypt) — Password hashing
- [openpyxl](https://openpyxl.readthedocs.io) — Excel export

---

*AI Business Time Machine Pro — Part 1 + Part 2*
