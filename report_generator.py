import streamlit as st
import pandas as pd
import io
import csv
import datetime
from database import get_connection, get_settings
from settings import get_default_currency, get_currency_symbol
from auth import require_login


# ── Data loaders ──────────────────────────────────────────────────────────────

def _qall(sql, params=()):
    conn = get_connection()
    c = conn.cursor()
    c.execute(sql, params)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def _load_transactions():
    return _qall("SELECT * FROM transactions ORDER BY date DESC")


def _load_inventory():
    return _qall("SELECT * FROM inventory ORDER BY name ASC")


def _load_suppliers():
    return _qall("SELECT * FROM suppliers ORDER BY name ASC")


def _load_supplier_purchases():
    return _qall("""
        SELECT sp.*, s.name as supplier_name
        FROM supplier_purchases sp
        JOIN suppliers s ON sp.supplier_id = s.id
        ORDER BY sp.purchase_date DESC
    """)


def _load_supplier_payments():
    return _qall("""
        SELECT sp.*, s.name as supplier_name
        FROM supplier_payments sp
        JOIN suppliers s ON sp.supplier_id = s.id
        ORDER BY sp.payment_date DESC
    """)


def _load_supplier_summary():
    return _qall("""
        SELECT s.name,
               COALESCE(SUM(sp.purchase_amount), 0) as total_purchased,
               COALESCE(pay.total_paid, 0) as total_paid
        FROM suppliers s
        LEFT JOIN supplier_purchases sp ON s.id = sp.supplier_id
        LEFT JOIN (
            SELECT supplier_id, SUM(amount_paid) as total_paid
            FROM supplier_payments GROUP BY supplier_id
        ) pay ON s.id = pay.supplier_id
        GROUP BY s.id, s.name ORDER BY total_purchased DESC
    """)


def _get_financial_summary():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='income'")
    total_sales = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='expense'")
    total_expenses = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(quantity*cost_price),0) FROM inventory")
    inventory_value = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(purchase_amount),0) FROM supplier_purchases")
    total_purchased = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(amount_paid),0) FROM supplier_payments")
    total_paid = c.fetchone()[0]
    conn.close()
    return {
        "total_sales": total_sales,
        "total_expenses": total_expenses,
        "total_profit": total_sales - total_expenses,
        "inventory_value": inventory_value,
        "outstanding_balance": max(0.0, total_purchased - total_paid),
    }


# ── CSV export ────────────────────────────────────────────────────────────────

def generate_csv(section: str) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)

    if section == "transactions":
        rows = _load_transactions()
        if rows:
            writer.writerow(rows[0].keys())
            for r in rows:
                writer.writerow(r.values())

    elif section == "inventory":
        rows = _load_inventory()
        if rows:
            writer.writerow(rows[0].keys())
            for r in rows:
                writer.writerow(r.values())

    elif section == "suppliers":
        rows = _load_suppliers()
        if rows:
            writer.writerow(rows[0].keys())
            for r in rows:
                writer.writerow(r.values())

    elif section == "supplier_purchases":
        rows = _load_supplier_purchases()
        if rows:
            writer.writerow(rows[0].keys())
            for r in rows:
                writer.writerow(r.values())

    elif section == "supplier_payments":
        rows = _load_supplier_payments()
        if rows:
            writer.writerow(rows[0].keys())
            for r in rows:
                writer.writerow(r.values())

    return buf.getvalue().encode("utf-8")


# ── Excel export ──────────────────────────────────────────────────────────────

def generate_excel() -> bytes:
    buf = io.BytesIO()
    sym = get_currency_symbol(get_default_currency())
    summary = _get_financial_summary()
    settings = get_settings()
    biz_name = settings["business_name"] if settings else "Business"
    generated_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    with pd.ExcelWriter(buf, engine="openpyxl") as writer:

        # ── Summary sheet ─────────────────────────────────────────────────────
        summary_data = {
            "Metric": [
                "Business Name", "Report Generated",
                "Total Sales", "Total Expenses", "Net Profit",
                "Inventory Value", "Outstanding Supplier Balance",
            ],
            "Value": [
                biz_name, generated_at,
                f"{sym}{summary['total_sales']:,.2f}",
                f"{sym}{summary['total_expenses']:,.2f}",
                f"{sym}{summary['total_profit']:,.2f}",
                f"{sym}{summary['inventory_value']:,.2f}",
                f"{sym}{summary['outstanding_balance']:,.2f}",
            ],
        }
        pd.DataFrame(summary_data).to_excel(writer, sheet_name="Summary", index=False)

        # ── Transactions sheet ────────────────────────────────────────────────
        tx = _load_transactions()
        if tx:
            df_tx = pd.DataFrame(tx)
            df_tx = df_tx.drop(columns=["created_at"], errors="ignore")
            df_tx.to_excel(writer, sheet_name="Transactions", index=False)
        else:
            pd.DataFrame({"info": ["No transactions"]}).to_excel(
                writer, sheet_name="Transactions", index=False
            )

        # ── Inventory sheet ───────────────────────────────────────────────────
        inv = _load_inventory()
        if inv:
            df_inv = pd.DataFrame(inv)
            df_inv["cost_value"] = df_inv["quantity"] * df_inv["cost_price"]
            df_inv["sell_value"] = df_inv["quantity"] * df_inv["sell_price"]
            df_inv = df_inv.drop(columns=["created_at"], errors="ignore")
            df_inv.to_excel(writer, sheet_name="Inventory", index=False)
        else:
            pd.DataFrame({"info": ["No inventory items"]}).to_excel(
                writer, sheet_name="Inventory", index=False
            )

        # ── Supplier summary sheet ────────────────────────────────────────────
        sup_summary = _load_supplier_summary()
        if sup_summary:
            df_ss = pd.DataFrame(sup_summary)
            df_ss["balance_owed"] = (df_ss["total_purchased"] - df_ss["total_paid"]).clip(lower=0)
            df_ss["status"] = df_ss["balance_owed"].apply(
                lambda x: "Outstanding" if x > 0 else "Settled"
            )
            df_ss.to_excel(writer, sheet_name="Supplier Summary", index=False)

        # ── Supplier purchases sheet ──────────────────────────────────────────
        sp = _load_supplier_purchases()
        if sp:
            df_sp = pd.DataFrame(sp)
            df_sp = df_sp.drop(columns=["created_at"], errors="ignore")
            df_sp.to_excel(writer, sheet_name="Supplier Purchases", index=False)

        # ── Supplier payments sheet ───────────────────────────────────────────
        pay = _load_supplier_payments()
        if pay:
            df_pay = pd.DataFrame(pay)
            df_pay = df_pay.drop(columns=["created_at"], errors="ignore")
            df_pay.to_excel(writer, sheet_name="Supplier Payments", index=False)

        # ── Monthly P&L sheet ─────────────────────────────────────────────────
        conn = get_connection()
        c = conn.cursor()
        c.execute("""
            SELECT strftime('%Y-%m', date) as month, type, COALESCE(SUM(amount),0) as total
            FROM transactions GROUP BY month, type ORDER BY month ASC
        """)
        pnl_rows = [dict(r) for r in c.fetchall()]
        conn.close()
        if pnl_rows:
            df_pnl = pd.DataFrame(pnl_rows)
            pivot = df_pnl.pivot_table(
                index="month", columns="type", values="total", aggfunc="sum"
            ).fillna(0).reset_index()
            pivot.columns.name = None
            for col in ["income", "expense"]:
                if col not in pivot.columns:
                    pivot[col] = 0.0
            pivot["profit"] = pivot["income"] - pivot["expense"]
            pivot.rename(columns={"month": "Month", "income": "Sales", "expense": "Expenses", "profit": "Net Profit"}, inplace=True)
            pivot.to_excel(writer, sheet_name="Monthly P&L", index=False)

    return buf.getvalue()


# ── PDF export (HTML → bytes fallback) ────────────────────────────────────────

def generate_pdf_html() -> str:
    """Generate an HTML report string that users can print-to-PDF from browser."""
    sym = get_currency_symbol(get_default_currency())
    summary = _get_financial_summary()
    settings = get_settings()
    biz_name = settings["business_name"] if settings else "Business"
    generated_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    tx = _load_transactions()
    inv = _load_inventory()
    sup_summary = _load_supplier_summary()

    # Financial summary rows
    fin_rows_html = ""
    fin_data = [
        ("Total Sales", f"{sym}{summary['total_sales']:,.2f}", "#22c55e"),
        ("Total Expenses", f"{sym}{summary['total_expenses']:,.2f}", "#ef4444"),
        ("Net Profit", f"{sym}{summary['total_profit']:,.2f}",
         "#22c55e" if summary["total_profit"] >= 0 else "#ef4444"),
        ("Inventory Value", f"{sym}{summary['inventory_value']:,.2f}", "#6366f1"),
        ("Outstanding Supplier Balance", f"{sym}{summary['outstanding_balance']:,.2f}", "#f97316"),
    ]
    for label, value, color in fin_data:
        fin_rows_html += f"""
        <tr>
            <td style="padding:10px 14px;border-bottom:1px solid #334155">{label}</td>
            <td style="padding:10px 14px;border-bottom:1px solid #334155;
                       color:{color};font-weight:700;text-align:right">{value}</td>
        </tr>"""

    # Top transactions table (last 20)
    tx_rows_html = ""
    for r in tx[:20]:
        color = "#22c55e" if r["type"] == "income" else "#ef4444"
        tx_rows_html += f"""
        <tr>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b">{r['date']}</td>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b;color:{color}">{r['type'].capitalize()}</td>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b">{r.get('category','')}</td>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b">{r.get('description','')}</td>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b;
                       text-align:right;color:{color};font-weight:600">
                {get_currency_symbol(r['currency'])}{r['amount']:,.2f}
            </td>
        </tr>"""

    # Top inventory table
    inv_rows_html = ""
    for r in inv[:20]:
        cost_val = r["quantity"] * r["cost_price"]
        inv_rows_html += f"""
        <tr>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b">{r['name']}</td>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b">{r.get('category','')}</td>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b;text-align:right">{r['quantity']:,.2f} {r['unit']}</td>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b;text-align:right">
                {get_currency_symbol(r['currency'])}{r['cost_price']:,.2f}
            </td>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b;text-align:right;
                       color:#6366f1;font-weight:600">
                {get_currency_symbol(r['currency'])}{cost_val:,.2f}
            </td>
        </tr>"""

    # Supplier summary
    sup_rows_html = ""
    for r in sup_summary:
        balance = max(0.0, r["total_purchased"] - r["total_paid"])
        color = "#ef4444" if balance > 0 else "#22c55e"
        status = "Outstanding" if balance > 0 else "Settled"
        sup_rows_html += f"""
        <tr>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b">{r['name']}</td>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b;text-align:right">{sym}{r['total_purchased']:,.2f}</td>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b;text-align:right">{sym}{r['total_paid']:,.2f}</td>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b;text-align:right;
                       color:{color};font-weight:700">{sym}{balance:,.2f}</td>
            <td style="padding:8px 10px;border-bottom:1px solid #1e293b;color:{color}">{status}</td>
        </tr>"""

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>{biz_name} — Business Report</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: #0f172a; color: #e2e8f0; font-family: 'Segoe UI', Arial, sans-serif;
          font-size: 14px; padding: 40px; }}
  h1 {{ color: #f1f5f9; font-size: 2rem; margin-bottom: 4px; }}
  h2 {{ color: #94a3b8; font-size: 0.85rem; font-weight: 400; margin-bottom: 30px; }}
  h3 {{ color: #cbd5e1; font-size: 1.1rem; margin: 30px 0 12px; border-bottom: 1px solid #334155;
        padding-bottom: 8px; }}
  table {{ width: 100%; border-collapse: collapse; background: #1e293b;
           border-radius: 8px; overflow: hidden; }}
  th {{ background: #334155; color: #94a3b8; padding: 10px 14px; text-align: left;
        font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; }}
  tr:last-child td {{ border-bottom: none !important; }}
  .header {{ margin-bottom: 30px; padding-bottom: 20px; border-bottom: 1px solid #334155; }}
  .badge {{ display: inline-block; padding: 4px 12px; border-radius: 20px;
            background: #1e293b; color: #94a3b8; font-size: 0.75rem; margin-top: 6px; }}
  @media print {{
    body {{ background: white; color: black; }}
    table {{ background: #f8fafc; }}
    th {{ background: #e2e8f0; color: #1e293b; }}
  }}
</style>
</head>
<body>
<div class="header">
  <h1>🏢 {biz_name}</h1>
  <h2>Business Report — Generated: {generated_at}</h2>
  <span class="badge">AI Business Time Machine Pro</span>
</div>

<h3>📊 Financial Summary</h3>
<table>
  <thead><tr><th>Metric</th><th style="text-align:right">Value</th></tr></thead>
  <tbody>{fin_rows_html}</tbody>
</table>

<h3>💰 Recent Transactions (Last 20)</h3>
<table>
  <thead><tr><th>Date</th><th>Type</th><th>Category</th><th>Description</th><th style="text-align:right">Amount</th></tr></thead>
  <tbody>{tx_rows_html if tx_rows_html else '<tr><td colspan="5" style="padding:12px;color:#64748b;text-align:center">No transactions recorded</td></tr>'}</tbody>
</table>

<h3>📦 Inventory (Top 20 by Name)</h3>
<table>
  <thead><tr><th>Product</th><th>Category</th><th style="text-align:right">Stock</th>
  <th style="text-align:right">Cost Price</th><th style="text-align:right">Cost Value</th></tr></thead>
  <tbody>{inv_rows_html if inv_rows_html else '<tr><td colspan="5" style="padding:12px;color:#64748b;text-align:center">No inventory recorded</td></tr>'}</tbody>
</table>

<h3>🤝 Supplier Summary</h3>
<table>
  <thead><tr><th>Supplier</th><th style="text-align:right">Total Purchased</th>
  <th style="text-align:right">Total Paid</th><th style="text-align:right">Balance Owed</th>
  <th>Status</th></tr></thead>
  <tbody>{sup_rows_html if sup_rows_html else '<tr><td colspan="5" style="padding:12px;color:#64748b;text-align:center">No suppliers recorded</td></tr>'}</tbody>
</table>

<p style="margin-top:40px;color:#475569;font-size:0.75rem;text-align:center">
  Generated by AI Business Time Machine Pro • {generated_at} •
  <em>To save as PDF, use your browser's Print → Save as PDF feature.</em>
</p>
</body>
</html>"""
    return html


# ── UI ────────────────────────────────────────────────────────────────────────

def render_reports_page():
    require_login()

    sym = get_currency_symbol(get_default_currency())
    settings = get_settings()
    biz_name = settings["business_name"] if settings else "Business"
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    st.markdown("## 📄 Report Generator")
    st.markdown(
        "<p style='color:#94a3b8;margin-top:-10px;margin-bottom:22px'>"
        "Export your business data as Excel, CSV, or a printable HTML report.</p>",
        unsafe_allow_html=True,
    )

    # ── Summary preview ────────────────────────────────────────────────────────
    summary = _get_financial_summary()
    c1, c2, c3 = st.columns(3)
    c1.metric("Total Sales", f"{sym}{summary['total_sales']:,.2f}")
    c2.metric("Total Expenses", f"{sym}{summary['total_expenses']:,.2f}")
    profit_color = "normal" if summary["total_profit"] >= 0 else "inverse"
    c3.metric("Net Profit", f"{sym}{summary['total_profit']:,.2f}")

    c4, c5, _ = st.columns(3)
    c4.metric("Inventory Value", f"{sym}{summary['inventory_value']:,.2f}")
    c5.metric("Outstanding Balance", f"{sym}{summary['outstanding_balance']:,.2f}")

    st.divider()

    tab1, tab2, tab3 = st.tabs(["📊 Excel Report", "📋 CSV Export", "🖨️ PDF / Print Report"])

    # ── Excel ─────────────────────────────────────────────────────────────────
    with tab1:
        st.markdown("### 📊 Full Excel Report")
        st.markdown("""
        The Excel report includes the following sheets:
        - **Summary** — Key financial metrics at a glance
        - **Transactions** — All income and expense entries
        - **Inventory** — Full product list with cost and sell values
        - **Supplier Summary** — Balance owed per supplier
        - **Supplier Purchases** — All purchase records
        - **Supplier Payments** — All payment records
        - **Monthly P&L** — Month-by-month profit & loss
        """)
        if st.button("⬇️ Generate & Download Excel", use_container_width=True, key="gen_excel"):
            with st.spinner("Generating Excel report…"):
                excel_bytes = generate_excel()
            st.download_button(
                label="📥 Download Excel File",
                data=excel_bytes,
                file_name=f"{biz_name.replace(' ','_')}_Report_{timestamp}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

    # ── CSV ───────────────────────────────────────────────────────────────────
    with tab2:
        st.markdown("### 📋 CSV Exports")
        st.markdown("Download individual sections as CSV files:")

        csv_sections = {
            "transactions": ("💰 Transactions", "All income and expense transactions"),
            "inventory": ("📦 Inventory", "All inventory items"),
            "suppliers": ("🤝 Suppliers", "All supplier records"),
            "supplier_purchases": ("🛒 Supplier Purchases", "All supplier purchase records"),
            "supplier_payments": ("💳 Supplier Payments", "All supplier payment records"),
        }

        for section_key, (label, desc) in csv_sections.items():
            with st.expander(f"{label} — {desc}"):
                if st.button(f"⬇️ Download {label} CSV", key=f"csv_{section_key}", use_container_width=True):
                    csv_data = generate_csv(section_key)
                    st.download_button(
                        label=f"📥 Click to Download",
                        data=csv_data,
                        file_name=f"{biz_name.replace(' ','_')}_{section_key}_{timestamp}.csv",
                        mime="text/csv",
                        use_container_width=True,
                        key=f"dl_{section_key}",
                    )

    # ── PDF / Print ───────────────────────────────────────────────────────────
    with tab3:
        st.markdown("### 🖨️ Printable HTML Report")
        st.markdown("""
        This generates a full-page HTML report styled for printing.
        **To save as PDF:**
        1. Click **Generate Report** below
        2. Right-click the preview → **Save as…** or use the download button
        3. Open the HTML file in your browser
        4. Press **Ctrl+P** (or Cmd+P on Mac) → **Save as PDF**
        """)

        if st.button("⬇️ Generate HTML Report", use_container_width=True, key="gen_html"):
            with st.spinner("Building report…"):
                html_content = generate_pdf_html()

            st.download_button(
                label="📥 Download HTML Report",
                data=html_content.encode("utf-8"),
                file_name=f"{biz_name.replace(' ','_')}_Report_{timestamp}.html",
                mime="text/html",
                use_container_width=True,
            )

            st.markdown("#### 👁️ Report Preview")
            st.components.v1.html(html_content, height=600, scrolling=True)
