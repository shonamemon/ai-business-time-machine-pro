import streamlit as st
import pandas as pd
import datetime
from database import get_connection
from settings import CURRENCIES, get_default_currency, get_currency_symbol
from auth import require_login


# ── Supplier DB helpers ───────────────────────────────────────────────────────

def add_supplier(name, contact_person, phone, email, address, notes):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "INSERT INTO suppliers (name, contact_person, phone, email, address, notes) VALUES (?, ?, ?, ?, ?, ?)",
        (name, contact_person, phone, email, address, notes),
    )
    conn.commit()
    conn.close()


def get_all_suppliers(search=""):
    conn = get_connection()
    c = conn.cursor()
    query = "SELECT * FROM suppliers WHERE 1=1"
    params = []
    if search:
        query += " AND (name LIKE ? OR contact_person LIKE ? OR phone LIKE ? OR email LIKE ?)"
        s = f"%{search}%"
        params += [s, s, s, s]
    query += " ORDER BY name ASC"
    c.execute(query, params)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_supplier_by_id(sid):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM suppliers WHERE id=?", (sid,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def update_supplier(sid, name, contact_person, phone, email, address, notes):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "UPDATE suppliers SET name=?, contact_person=?, phone=?, email=?, address=?, notes=? WHERE id=?",
        (name, contact_person, phone, email, address, notes, sid),
    )
    conn.commit()
    conn.close()


def delete_supplier(sid):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM suppliers WHERE id=?", (sid,))
    conn.commit()
    conn.close()


# ── Purchase DB helpers ───────────────────────────────────────────────────────

def add_purchase(supplier_id, product, quantity, purchase_amount, currency, purchase_date, notes):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        """INSERT INTO supplier_purchases
           (supplier_id, product, quantity, purchase_amount, currency, purchase_date, notes)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (supplier_id, product, quantity, purchase_amount, currency, str(purchase_date), notes),
    )
    conn.commit()
    conn.close()


def get_purchases(supplier_id=None, search=""):
    conn = get_connection()
    c = conn.cursor()
    query = """
        SELECT sp.*, s.name as supplier_name
        FROM supplier_purchases sp
        JOIN suppliers s ON sp.supplier_id = s.id
        WHERE 1=1
    """
    params = []
    if supplier_id:
        query += " AND sp.supplier_id=?"
        params.append(supplier_id)
    if search:
        query += " AND (sp.product LIKE ? OR s.name LIKE ?)"
        s = f"%{search}%"
        params += [s, s]
    query += " ORDER BY sp.purchase_date DESC, sp.id DESC"
    c.execute(query, params)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_purchase_by_id(pid):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM supplier_purchases WHERE id=?", (pid,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def update_purchase(pid, supplier_id, product, quantity, purchase_amount, currency, purchase_date, notes):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        """UPDATE supplier_purchases SET supplier_id=?, product=?, quantity=?, purchase_amount=?,
           currency=?, purchase_date=?, notes=? WHERE id=?""",
        (supplier_id, product, quantity, purchase_amount, currency, str(purchase_date), notes, pid),
    )
    conn.commit()
    conn.close()


def delete_purchase(pid):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM supplier_purchases WHERE id=?", (pid,))
    conn.commit()
    conn.close()


# ── Payment DB helpers ────────────────────────────────────────────────────────

def add_payment(supplier_id, amount_paid, currency, payment_date, notes):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        """INSERT INTO supplier_payments (supplier_id, amount_paid, currency, payment_date, notes)
           VALUES (?, ?, ?, ?, ?)""",
        (supplier_id, amount_paid, currency, str(payment_date), notes),
    )
    conn.commit()
    conn.close()


def get_payments(supplier_id=None):
    conn = get_connection()
    c = conn.cursor()
    query = """
        SELECT sp.*, s.name as supplier_name
        FROM supplier_payments sp
        JOIN suppliers s ON sp.supplier_id = s.id
        WHERE 1=1
    """
    params = []
    if supplier_id:
        query += " AND sp.supplier_id=?"
        params.append(supplier_id)
    query += " ORDER BY sp.payment_date DESC, sp.id DESC"
    c.execute(query, params)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_payment_by_id(pid):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM supplier_payments WHERE id=?", (pid,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def update_payment(pid, supplier_id, amount_paid, currency, payment_date, notes):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        """UPDATE supplier_payments SET supplier_id=?, amount_paid=?, currency=?, payment_date=?, notes=?
           WHERE id=?""",
        (supplier_id, amount_paid, currency, str(payment_date), notes, pid),
    )
    conn.commit()
    conn.close()


def delete_payment(pid):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM supplier_payments WHERE id=?", (pid,))
    conn.commit()
    conn.close()


def get_supplier_balance_summary():
    """Returns total purchases and total payments per supplier."""
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT s.id, s.name,
               COALESCE(SUM(sp.purchase_amount), 0) as total_purchased,
               COALESCE(pay.total_paid, 0) as total_paid
        FROM suppliers s
        LEFT JOIN supplier_purchases sp ON s.id = sp.supplier_id
        LEFT JOIN (
            SELECT supplier_id, SUM(amount_paid) as total_paid
            FROM supplier_payments
            GROUP BY supplier_id
        ) pay ON s.id = pay.supplier_id
        GROUP BY s.id, s.name
        ORDER BY s.name
    """)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── UI ────────────────────────────────────────────────────────────────────────

def render_suppliers_page():
    require_login()
    st.title("🤝 Suppliers")
    default_currency = get_default_currency()

    tab1, tab2, tab3, tab4 = st.tabs([
        "📋 Suppliers List",
        "🛒 Purchases",
        "💳 Payments",
        "📊 Balance Summary",
    ])

    suppliers = get_all_suppliers()
    supplier_options = {s["name"]: s["id"] for s in suppliers}

    # ── SUPPLIERS LIST TAB ────────────────────────────────────────────────────
    with tab1:
        col_search, col_add = st.columns([3, 1])
        with col_search:
            search = st.text_input("🔍 Search Suppliers")

        st.divider()

        # Add Supplier form
        with st.expander("➕ Add New Supplier", expanded=False):
            with st.form("add_supplier_form"):
                col1, col2 = st.columns(2)
                with col1:
                    s_name = st.text_input("Supplier Name *")
                    s_contact = st.text_input("Contact Person")
                    s_phone = st.text_input("Phone")
                with col2:
                    s_email = st.text_input("Email")
                    s_address = st.text_area("Address", height=80)
                s_notes = st.text_area("Notes", height=100)
                submitted = st.form_submit_button("Add Supplier", use_container_width=True)
                if submitted:
                    if not s_name.strip():
                        st.error("Supplier name is required.")
                    else:
                        add_supplier(s_name.strip(), s_contact, s_phone, s_email, s_address, s_notes)
                        st.success(f"Supplier '{s_name.strip()}' added!")
                        st.rerun()

        # Display suppliers
        filtered = get_all_suppliers(search)
        if not filtered:
            st.info("No suppliers found.")
        else:
            df = pd.DataFrame(filtered)
            display_df = df[["id", "name", "contact_person", "phone", "email", "address"]].copy()
            display_df.columns = ["ID", "Name", "Contact Person", "Phone", "Email", "Address"]
            st.dataframe(display_df, use_container_width=True, hide_index=True)

            st.subheader("Edit / Delete Supplier")
            sel_id = st.selectbox("Select Supplier ID", [s["id"] for s in filtered], key="edit_supplier_sel")
            if sel_id:
                sup = get_supplier_by_id(sel_id)
                if sup:
                    with st.form("edit_supplier_form"):
                        col1, col2 = st.columns(2)
                        with col1:
                            e_name = st.text_input("Supplier Name *", value=sup["name"])
                            e_contact = st.text_input("Contact Person", value=sup["contact_person"] or "")
                            e_phone = st.text_input("Phone", value=sup["phone"] or "")
                        with col2:
                            e_email = st.text_input("Email", value=sup["email"] or "")
                            e_address = st.text_area("Address", value=sup["address"] or "", height=80)
                        e_notes = st.text_area("Notes", value=sup["notes"] or "", height=100)

                        col_save, col_del = st.columns(2)
                        with col_save:
                            save = st.form_submit_button("💾 Save Changes", use_container_width=True)
                        with col_del:
                            delete = st.form_submit_button("🗑️ Delete Supplier", use_container_width=True, type="primary")

                        if save:
                            if not e_name.strip():
                                st.error("Supplier name is required.")
                            else:
                                update_supplier(sel_id, e_name.strip(), e_contact, e_phone, e_email, e_address, e_notes)
                                st.success("Supplier updated!")
                                st.rerun()
                        if delete:
                            delete_supplier(sel_id)
                            st.success("Supplier and all related records deleted!")
                            st.rerun()

    # ── PURCHASES TAB ─────────────────────────────────────────────────────────
    with tab2:
        st.subheader("Supplier Purchases")

        with st.expander("➕ Add Purchase", expanded=False):
            if not suppliers:
                st.warning("Add a supplier first.")
            else:
                with st.form("add_purchase_form"):
                    col1, col2 = st.columns(2)
                    with col1:
                        p_supplier = st.selectbox("Supplier", list(supplier_options.keys()), key="add_p_sup")
                        p_product = st.text_input("Product *")
                        p_qty = st.number_input("Quantity", min_value=0.0, step=1.0, format="%.2f")
                    with col2:
                        p_amount = st.number_input("Purchase Amount", min_value=0.0, step=0.01, format="%.2f")
                        p_currency = st.selectbox(
                            "Currency", CURRENCIES,
                            index=CURRENCIES.index(default_currency) if default_currency in CURRENCIES else 0,
                            key="add_p_cur",
                        )
                        p_date = st.date_input("Purchase Date", value=datetime.date.today(), key="add_p_date")
                    p_notes = st.text_area("Notes", height=100)
                    submitted = st.form_submit_button("Add Purchase", use_container_width=True)
                    if submitted:
                        if not p_product.strip():
                            st.error("Product name is required.")
                        elif p_amount <= 0:
                            st.error("Purchase amount must be greater than 0.")
                        else:
                            add_purchase(
                                supplier_options[p_supplier], p_product.strip(), p_qty,
                                p_amount, p_currency, p_date, p_notes,
                            )
                            st.success("Purchase added!")
                            st.rerun()

        # Filter by supplier
        filter_supplier = st.selectbox(
            "Filter by Supplier", ["All"] + list(supplier_options.keys()), key="filter_purchases"
        )
        search_p = st.text_input("🔍 Search Purchases", key="search_purchases")
        filter_sid = supplier_options.get(filter_supplier) if filter_supplier != "All" else None
        purchases = get_purchases(filter_sid, search_p)

        if not purchases:
            st.info("No purchases found.")
        else:
            df = pd.DataFrame(purchases)
            sym = df["currency"].apply(get_currency_symbol)
            df["Amount"] = sym + df["purchase_amount"].map("{:,.2f}".format)
            display_df = df[["id", "supplier_name", "product", "quantity", "Amount", "currency", "purchase_date"]].copy()
            display_df.columns = ["ID", "Supplier", "Product", "Qty", "Amount", "Currency", "Date"]
            st.dataframe(display_df, use_container_width=True, hide_index=True)

            st.subheader("Edit / Delete Purchase")
            sel_pid = st.selectbox("Select Purchase ID", [p["id"] for p in purchases], key="edit_purchase_sel")
            if sel_pid:
                pur = get_purchase_by_id(sel_pid)
                if pur:
                    with st.form("edit_purchase_form"):
                        col1, col2 = st.columns(2)
                        with col1:
                            ep_supplier_names = list(supplier_options.keys())
                            ep_sup_name = next((s["name"] for s in suppliers if s["id"] == pur["supplier_id"]), ep_supplier_names[0])
                            ep_supplier = st.selectbox(
                                "Supplier", ep_supplier_names,
                                index=ep_supplier_names.index(ep_sup_name) if ep_sup_name in ep_supplier_names else 0,
                                key="edit_p_sup",
                            )
                            ep_product = st.text_input("Product *", value=pur["product"])
                            ep_qty = st.number_input("Quantity", min_value=0.0, step=1.0, format="%.2f", value=float(pur["quantity"]))
                        with col2:
                            ep_amount = st.number_input("Purchase Amount", min_value=0.0, step=0.01, format="%.2f", value=float(pur["purchase_amount"]))
                            ep_currency = st.selectbox(
                                "Currency", CURRENCIES,
                                index=CURRENCIES.index(pur["currency"]) if pur["currency"] in CURRENCIES else 0,
                                key="edit_p_cur",
                            )
                            ep_date = st.date_input(
                                "Purchase Date",
                                value=datetime.date.fromisoformat(pur["purchase_date"]),
                                key="edit_p_date",
                            )
                        ep_notes = st.text_area("Notes", value=pur["notes"] or "", height=100)

                        col_save, col_del = st.columns(2)
                        with col_save:
                            save_p = st.form_submit_button("💾 Save", use_container_width=True)
                        with col_del:
                            del_p = st.form_submit_button("🗑️ Delete", use_container_width=True, type="primary")

                        if save_p:
                            if not ep_product.strip():
                                st.error("Product name is required.")
                            else:
                                update_purchase(
                                    sel_pid, supplier_options[ep_supplier], ep_product.strip(),
                                    ep_qty, ep_amount, ep_currency, ep_date, ep_notes,
                                )
                                st.success("Purchase updated!")
                                st.rerun()
                        if del_p:
                            delete_purchase(sel_pid)
                            st.success("Purchase deleted!")
                            st.rerun()

    # ── PAYMENTS TAB ──────────────────────────────────────────────────────────
    with tab3:
        st.subheader("Supplier Payments")

        with st.expander("➕ Add Payment", expanded=False):
            if not suppliers:
                st.warning("Add a supplier first.")
            else:
                with st.form("add_payment_form"):
                    col1, col2 = st.columns(2)
                    with col1:
                        pay_supplier = st.selectbox("Supplier", list(supplier_options.keys()), key="add_pay_sup")
                        pay_amount = st.number_input("Amount Paid", min_value=0.0, step=0.01, format="%.2f")
                    with col2:
                        pay_currency = st.selectbox(
                            "Currency", CURRENCIES,
                            index=CURRENCIES.index(default_currency) if default_currency in CURRENCIES else 0,
                            key="add_pay_cur",
                        )
                        pay_date = st.date_input("Payment Date", value=datetime.date.today(), key="add_pay_date")
                    pay_notes = st.text_area("Notes", height=100)
                    submitted = st.form_submit_button("Add Payment", use_container_width=True)
                    if submitted:
                        if pay_amount <= 0:
                            st.error("Payment amount must be greater than 0.")
                        else:
                            add_payment(
                                supplier_options[pay_supplier], pay_amount, pay_currency, pay_date, pay_notes
                            )
                            st.success("Payment recorded!")
                            st.rerun()

        # Filter by supplier
        filter_pay_supplier = st.selectbox(
            "Filter by Supplier", ["All"] + list(supplier_options.keys()), key="filter_payments"
        )
        filter_pay_sid = supplier_options.get(filter_pay_supplier) if filter_pay_supplier != "All" else None
        payments = get_payments(filter_pay_sid)

        if not payments:
            st.info("No payments found.")
        else:
            df = pd.DataFrame(payments)
            sym = df["currency"].apply(get_currency_symbol)
            df["Amount Paid"] = sym + df["amount_paid"].map("{:,.2f}".format)
            display_df = df[["id", "supplier_name", "Amount Paid", "currency", "payment_date", "notes"]].copy()
            display_df.columns = ["ID", "Supplier", "Amount Paid", "Currency", "Date", "Notes"]
            st.dataframe(display_df, use_container_width=True, hide_index=True)

            st.subheader("Edit / Delete Payment")
            sel_pay_id = st.selectbox("Select Payment ID", [p["id"] for p in payments], key="edit_payment_sel")
            if sel_pay_id:
                pay = get_payment_by_id(sel_pay_id)
                if pay:
                    with st.form("edit_payment_form"):
                        col1, col2 = st.columns(2)
                        with col1:
                            ep_sup_names = list(supplier_options.keys())
                            ep_pay_sup_name = next((s["name"] for s in suppliers if s["id"] == pay["supplier_id"]), ep_sup_names[0])
                            ep_pay_sup = st.selectbox(
                                "Supplier", ep_sup_names,
                                index=ep_sup_names.index(ep_pay_sup_name) if ep_pay_sup_name in ep_sup_names else 0,
                                key="edit_pay_sup",
                            )
                            ep_pay_amount = st.number_input("Amount Paid", min_value=0.0, step=0.01, format="%.2f", value=float(pay["amount_paid"]))
                        with col2:
                            ep_pay_currency = st.selectbox(
                                "Currency", CURRENCIES,
                                index=CURRENCIES.index(pay["currency"]) if pay["currency"] in CURRENCIES else 0,
                                key="edit_pay_cur",
                            )
                            ep_pay_date = st.date_input(
                                "Payment Date",
                                value=datetime.date.fromisoformat(pay["payment_date"]),
                                key="edit_pay_date",
                            )
                        ep_pay_notes = st.text_area("Notes", value=pay["notes"] or "", height=100)

                        col_save, col_del = st.columns(2)
                        with col_save:
                            save_pay = st.form_submit_button("💾 Save", use_container_width=True)
                        with col_del:
                            del_pay = st.form_submit_button("🗑️ Delete", use_container_width=True, type="primary")

                        if save_pay:
                            if ep_pay_amount <= 0:
                                st.error("Amount must be greater than 0.")
                            else:
                                update_payment(
                                    sel_pay_id, supplier_options[ep_pay_sup], ep_pay_amount,
                                    ep_pay_currency, ep_pay_date, ep_pay_notes,
                                )
                                st.success("Payment updated!")
                                st.rerun()
                        if del_pay:
                            delete_payment(sel_pay_id)
                            st.success("Payment deleted!")
                            st.rerun()

    # ── BALANCE SUMMARY TAB ───────────────────────────────────────────────────
    with tab4:
        st.subheader("📊 Supplier Balance Summary")
        summary = get_supplier_balance_summary()
        if not summary:
            st.info("No data available.")
        else:
            sym = get_currency_symbol(default_currency)
            df = pd.DataFrame(summary)
            df["Balance (Owed)"] = df["total_purchased"] - df["total_paid"]
            df["Total Purchased"] = df["total_purchased"].map(lambda x: f"{sym}{x:,.2f}")
            df["Total Paid"] = df["total_paid"].map(lambda x: f"{sym}{x:,.2f}")
            df["Balance"] = df["Balance (Owed)"].map(lambda x: f"{sym}{x:,.2f}")
            df["Status"] = df["Balance (Owed)"].apply(lambda x: "🔴 Outstanding" if x > 0 else "🟢 Settled")
            display_df = df[["name", "Total Purchased", "Total Paid", "Balance", "Status"]].copy()
            display_df.columns = ["Supplier", "Total Purchased", "Total Paid", "Balance Owed", "Status"]
            st.dataframe(display_df, use_container_width=True, hide_index=True)

            total_owed = sum(r["total_purchased"] - r["total_paid"] for r in summary)
            total_purchased = sum(r["total_purchased"] for r in summary)
            total_paid = sum(r["total_paid"] for r in summary)

            c1, c2, c3 = st.columns(3)
            c1.metric("Total Purchased", f"{sym}{total_purchased:,.2f}")
            c2.metric("Total Paid", f"{sym}{total_paid:,.2f}")
            c3.metric("Total Outstanding", f"{sym}{total_owed:,.2f}")
