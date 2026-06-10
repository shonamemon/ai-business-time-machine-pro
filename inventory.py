import streamlit as st
import pandas as pd
from database import get_connection
from settings import CURRENCIES, get_default_currency, get_currency_symbol
from auth import require_login

UNITS = ["pcs", "kg", "g", "ltr", "ml", "box", "pack", "dozen", "meter", "yard"]


# ── DB helpers ────────────────────────────────────────────────────────────────

def add_inventory_item(name, category, sku, quantity, unit, cost_price, sell_price, currency, low_stock_alert, notes):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        """INSERT INTO inventory
           (name, category, sku, quantity, unit, cost_price, sell_price, currency, low_stock_alert, notes)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (name, category, sku, quantity, unit, cost_price, sell_price, currency, low_stock_alert, notes),
    )
    conn.commit()
    conn.close()


def get_all_inventory(search=""):
    conn = get_connection()
    c = conn.cursor()
    query = "SELECT * FROM inventory WHERE 1=1"
    params = []
    if search:
        query += " AND (name LIKE ? OR category LIKE ? OR sku LIKE ?)"
        s = f"%{search}%"
        params += [s, s, s]
    query += " ORDER BY name ASC"
    c.execute(query, params)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_inventory_item(item_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM inventory WHERE id=?", (item_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def update_inventory_item(item_id, name, category, sku, quantity, unit, cost_price, sell_price, currency, low_stock_alert, notes):
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        """UPDATE inventory SET name=?, category=?, sku=?, quantity=?, unit=?,
           cost_price=?, sell_price=?, currency=?, low_stock_alert=?, notes=?
           WHERE id=?""",
        (name, category, sku, quantity, unit, cost_price, sell_price, currency, low_stock_alert, notes, item_id),
    )
    conn.commit()
    conn.close()


def delete_inventory_item(item_id):
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM inventory WHERE id=?", (item_id,))
    conn.commit()
    conn.close()


def get_low_stock_items():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM inventory WHERE quantity <= low_stock_alert ORDER BY quantity ASC")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ── UI ────────────────────────────────────────────────────────────────────────

def render_inventory_page():
    require_login()
    st.title("📦 Inventory")
    default_currency = get_default_currency()

    # Low stock alert banner
    low_stock = get_low_stock_items()
    if low_stock:
        st.warning(f"⚠️ {len(low_stock)} item(s) are at or below their low-stock threshold.")

    tab1, tab2 = st.tabs(["📋 View & Manage", "➕ Add Item"])

    # ── ADD TAB ───────────────────────────────────────────────────────────────
    with tab2:
        st.subheader("Add New Inventory Item")
        with st.form("add_inventory_form"):
            col1, col2 = st.columns(2)
            with col1:
                name = st.text_input("Product Name *")
                category = st.text_input("Category")
                sku = st.text_input("SKU / Code")
            with col2:
                quantity = st.number_input("Quantity", min_value=0.0, step=1.0, format="%.2f")
                unit = st.selectbox("Unit", UNITS)
                low_stock_alert = st.number_input("Low Stock Alert At", min_value=0, step=1, value=10)

            col3, col4, col5 = st.columns(3)
            with col3:
                cost_price = st.number_input("Cost Price", min_value=0.0, step=0.01, format="%.2f")
            with col4:
                sell_price = st.number_input("Sell Price", min_value=0.0, step=0.01, format="%.2f")
            with col5:
                currency = st.selectbox(
                    "Currency", CURRENCIES,
                    index=CURRENCIES.index(default_currency) if default_currency in CURRENCIES else 0,
                )

            notes = st.text_area("Notes", height=80)
            submitted = st.form_submit_button("Add Item", use_container_width=True)

            if submitted:
                if not name.strip():
                    st.error("Product name is required.")
                else:
                    add_inventory_item(
                        name.strip(), category.strip(), sku.strip(), quantity, unit,
                        cost_price, sell_price, currency, int(low_stock_alert), notes,
                    )
                    st.success(f"'{name.strip()}' added to inventory!")
                    st.rerun()

    # ── VIEW TAB ──────────────────────────────────────────────────────────────
    with tab1:
        search = st.text_input("🔍 Search", placeholder="Name, category, SKU…")
        rows = get_all_inventory(search)

        if not rows:
            st.info("No inventory items found.")
            return

        df = pd.DataFrame(rows)
        sym = df["currency"].apply(get_currency_symbol)
        df["Cost"] = sym + df["cost_price"].map("{:,.2f}".format)
        df["Sell Price"] = sym + df["sell_price"].map("{:,.2f}".format)
        df["Stock"] = df["quantity"].map("{:,.2f}".format) + " " + df["unit"]
        df["Status"] = df.apply(
            lambda r: "🔴 Low" if r["quantity"] <= r["low_stock_alert"] else "🟢 OK", axis=1
        )

        display_df = df[["id", "name", "category", "sku", "Stock", "Cost", "Sell Price", "currency", "Status"]].copy()
        display_df.columns = ["ID", "Name", "Category", "SKU", "Stock", "Cost Price", "Sell Price", "Currency", "Status"]
        st.dataframe(display_df, use_container_width=True, hide_index=True)

        # Summary metrics
        total_items = len(rows)
        total_cost_value = sum(r["quantity"] * r["cost_price"] for r in rows)
        total_sell_value = sum(r["quantity"] * r["sell_price"] for r in rows)
        sym_default = get_currency_symbol(default_currency)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Items", total_items)
        c2.metric("Low Stock", len(low_stock))
        c3.metric("Total Cost Value", f"{sym_default}{total_cost_value:,.2f}")
        c4.metric("Total Sell Value", f"{sym_default}{total_sell_value:,.2f}")

        st.divider()
        st.subheader("Edit / Delete Item")

        ids = [r["id"] for r in rows]
        selected_id = st.selectbox("Select Item ID", ids)

        if selected_id:
            item = get_inventory_item(selected_id)
            if item:
                with st.form("edit_inventory_form"):
                    col1, col2 = st.columns(2)
                    with col1:
                        e_name = st.text_input("Product Name *", value=item["name"])
                        e_category = st.text_input("Category", value=item["category"] or "")
                        e_sku = st.text_input("SKU / Code", value=item["sku"] or "")
                    with col2:
                        e_quantity = st.number_input(
                            "Quantity", min_value=0.0, step=1.0, format="%.2f", value=float(item["quantity"])
                        )
                        e_unit = st.selectbox(
                            "Unit", UNITS,
                            index=UNITS.index(item["unit"]) if item["unit"] in UNITS else 0,
                        )
                        e_low_stock = st.number_input(
                            "Low Stock Alert At", min_value=0, step=1, value=int(item["low_stock_alert"])
                        )

                    col3, col4, col5 = st.columns(3)
                    with col3:
                        e_cost = st.number_input(
                            "Cost Price", min_value=0.0, step=0.01, format="%.2f", value=float(item["cost_price"])
                        )
                    with col4:
                        e_sell = st.number_input(
                            "Sell Price", min_value=0.0, step=0.01, format="%.2f", value=float(item["sell_price"])
                        )
                    with col5:
                        e_currency = st.selectbox(
                            "Currency", CURRENCIES,
                            index=CURRENCIES.index(item["currency"]) if item["currency"] in CURRENCIES else 0,
                        )

                    e_notes = st.text_area("Notes", value=item["notes"] or "", height=80)

                    col_save, col_del = st.columns(2)
                    with col_save:
                        save = st.form_submit_button("💾 Save Changes", use_container_width=True)
                    with col_del:
                        delete = st.form_submit_button("🗑️ Delete", use_container_width=True, type="primary")

                    if save:
                        if not e_name.strip():
                            st.error("Product name is required.")
                        else:
                            update_inventory_item(
                                selected_id, e_name.strip(), e_category.strip(), e_sku.strip(),
                                e_quantity, e_unit, e_cost, e_sell, e_currency, int(e_low_stock), e_notes,
                            )
                            st.success("Item updated!")
                            st.rerun()

                    if delete:
                        delete_inventory_item(selected_id)
                        st.success("Item deleted!")
                        st.rerun()
