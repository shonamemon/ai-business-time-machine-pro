import streamlit as st
import pandas as pd
from database import get_connection
from settings import CURRENCIES, get_default_currency, get_currency_symbol
from auth import require_login
import datetime

TRANSACTION_TYPES = ["income", "expense"]
DEFAULT_CATEGORIES = {
    "income": ["Sales", "Service", "Investment", "Refund", "Other"],
    "expense": ["Rent", "Salaries", "Utilities", "Supplies", "Marketing", "Transport", "Maintenance", "Other"],
}


# ── DB helpers ────────────────────────────────────────────────────────────────

def add_transaction(type_, category, description, amount, currency, date, notes):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        """INSERT INTO transactions
           (type, category, description, amount, currency, date, notes)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (type_, category, description, amount, currency, str(date), notes),
    )
    conn.commit()
    conn.close()


def get_all_transactions(search="", type_filter="All", currency_filter="All"):
    conn = get_connection()
    c = conn.cursor()
    query = "SELECT * FROM transactions WHERE 1=1"
    params = []
    if search:
        query += " AND (description LIKE ? OR category LIKE ? OR notes LIKE ?)"
        s = f"%{search}%"
        params += [s, s, s]
    if type_filter != "All":
        query += " AND type=?"
        params.append(type_filter)
    if currency_filter != "All":
        query += " AND currency=?"
        params.append(currency_filter)
    query += " ORDER BY date DESC, id DESC"
    c.execute(query, params)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_transaction_by_id(tid):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM transactions WHERE id=?", (tid,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def update_transaction(tid, type_, category, description, amount, currency, date, notes):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        """UPDATE transactions SET type=?, category=?, description=?, amount=?, currency=?, date=?, notes=?
           WHERE id=?""",
        (type_, category, description, amount, currency, str(date), notes, tid),
    )
    conn.commit()
    conn.close()


def delete_transaction(tid):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM transactions WHERE id=?", (tid,))
    conn.commit()
    conn.close()


# ── UI ────────────────────────────────────────────────────────────────────────

def render_transactions_page():
    require_login()
    st.title("💰 Transactions")
    default_currency = get_default_currency()

    tab1, tab2 = st.tabs(["📋 View & Manage", "➕ Add Transaction"])

    # ── ADD TAB ───────────────────────────────────────────────────────────────
    with tab2:
        st.subheader("Add New Transaction")
        with st.form("add_transaction_form"):
            col1, col2 = st.columns(2)
            with col1:
                t_type = st.selectbox("Type", TRANSACTION_TYPES)
            with col2:
                t_date = st.date_input("Date", value=datetime.date.today())

            categories = DEFAULT_CATEGORIES.get(t_type, ["Other"])
            col3, col4 = st.columns(2)
            with col3:
                category = st.selectbox("Category", categories)
            with col4:
                currency = st.selectbox(
                    "Currency", CURRENCIES,
                    index=CURRENCIES.index(default_currency) if default_currency in CURRENCIES else 0,
                )

            description = st.text_input("Description")
            amount = st.number_input("Amount", min_value=0.0, step=0.01, format="%.2f")
            notes = st.text_area("Notes", height=80)
            submitted = st.form_submit_button("Add Transaction", use_container_width=True)
            if submitted:
                if amount <= 0:
                    st.error("Amount must be greater than 0.")
                elif not description.strip():
                    st.error("Description is required.")
                else:
                    add_transaction(t_type, category, description.strip(), amount, currency, t_date, notes)
                    st.success("Transaction added successfully!")
                    st.rerun()

    # ── VIEW TAB ──────────────────────────────────────────────────────────────
    with tab1:
        col1, col2, col3 = st.columns([3, 1, 1])
        with col1:
            search = st.text_input("🔍 Search", placeholder="Description, category, notes…")
        with col2:
            type_filter = st.selectbox("Type", ["All"] + TRANSACTION_TYPES)
        with col3:
            currency_filter = st.selectbox("Currency", ["All"] + CURRENCIES)

        rows = get_all_transactions(search, type_filter, currency_filter)

        if not rows:
            st.info("No transactions found.")
            return

        df = pd.DataFrame(rows)
        df["symbol"] = df["currency"].apply(get_currency_symbol)
        df["Amount"] = df.apply(lambda r: f"{r['symbol']}{r['amount']:,.2f}", axis=1)
        df["Type"] = df["type"].str.capitalize()
        display_df = df[["id", "date", "Type", "category", "description", "Amount", "currency", "notes"]].copy()
        display_df.columns = ["ID", "Date", "Type", "Category", "Description", "Amount", "Currency", "Notes"]

        st.dataframe(display_df, use_container_width=True, hide_index=True)

        # Summary
        income_total = sum(r["amount"] for r in rows if r["type"] == "income")
        expense_total = sum(r["amount"] for r in rows if r["type"] == "expense")
        sym = get_currency_symbol(default_currency)
        c1, c2, c3 = st.columns(3)
        c1.metric("Total Income", f"{sym}{income_total:,.2f}")
        c2.metric("Total Expense", f"{sym}{expense_total:,.2f}")
        c3.metric("Net", f"{sym}{income_total - expense_total:,.2f}")

        st.divider()
        st.subheader("Edit / Delete Transaction")

        ids = [r["id"] for r in rows]
        selected_id = st.selectbox("Select Transaction ID", ids)

        if selected_id:
            tx = get_transaction_by_id(selected_id)
            if tx:
                with st.form("edit_transaction_form"):
                    col1, col2 = st.columns(2)
                    with col1:
                        e_type = st.selectbox(
                            "Type", TRANSACTION_TYPES,
                            index=TRANSACTION_TYPES.index(tx["type"]),
                        )
                    with col2:
                        e_date = st.date_input(
                            "Date",
                            value=datetime.date.fromisoformat(tx["date"]),
                        )

                    categories = DEFAULT_CATEGORIES.get(e_type, ["Other"])
                    cat_index = categories.index(tx["category"]) if tx["category"] in categories else 0
                    col3, col4 = st.columns(2)
                    with col3:
                        e_category = st.selectbox("Category", categories, index=cat_index)
                    with col4:
                        e_currency = st.selectbox(
                            "Currency", CURRENCIES,
                            index=CURRENCIES.index(tx["currency"]) if tx["currency"] in CURRENCIES else 0,
                        )

                    e_description = st.text_input("Description", value=tx["description"] or "")
                    e_amount = st.number_input(
                        "Amount", min_value=0.0, step=0.01, format="%.2f", value=float(tx["amount"])
                    )
                    e_notes = st.text_area("Notes", value=tx["notes"] or "", height=80)

                    col_save, col_del = st.columns(2)
                    with col_save:
                        save = st.form_submit_button("💾 Save Changes", use_container_width=True)
                    with col_del:
                        delete = st.form_submit_button("🗑️ Delete", use_container_width=True, type="primary")

                    if save:
                        if e_amount <= 0:
                            st.error("Amount must be greater than 0.")
                        elif not e_description.strip():
                            st.error("Description is required.")
                        else:
                            update_transaction(
                                selected_id, e_type, e_category, e_description.strip(),
                                e_amount, e_currency, e_date, e_notes,
                            )
                            st.success("Transaction updated!")
                            st.rerun()

                    if delete:
                        delete_transaction(selected_id)
                        st.success("Transaction deleted!")
                        st.rerun()
