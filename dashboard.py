import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from database import get_connection, get_settings
from settings import get_default_currency, get_currency_symbol
from auth import require_login
import datetime


# ── Data fetchers ─────────────────────────────────────────────────────────────

def get_dashboard_kpis():
    conn = get_connection()
    c = conn.cursor()

    c.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='income'")
    total_sales = c.fetchone()[0]

    c.execute("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='expense'")
    total_expenses = c.fetchone()[0]

    c.execute("SELECT COALESCE(SUM(quantity * cost_price), 0) FROM inventory")
    inventory_value = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM suppliers")
    total_suppliers = c.fetchone()[0]

    c.execute("SELECT COALESCE(SUM(purchase_amount), 0) FROM supplier_purchases")
    total_purchased = c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(amount_paid), 0) FROM supplier_payments")
    total_paid = c.fetchone()[0]
    outstanding = max(0.0, total_purchased - total_paid)

    conn.close()

    return {
        "total_sales": total_sales,
        "total_expenses": total_expenses,
        "total_profit": total_sales - total_expenses,
        "inventory_value": inventory_value,
        "total_suppliers": total_suppliers,
        "outstanding_balance": outstanding,
    }


def get_monthly_trend(months=12):
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT strftime('%Y-%m', date) as month, type,
               COALESCE(SUM(amount), 0) as total
        FROM transactions
        WHERE date >= date('now', ?)
        GROUP BY month, type
        ORDER BY month ASC
    """, (f"-{months} months",))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_top_income_categories():
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        SELECT category, COALESCE(SUM(amount), 0) as total
        FROM transactions WHERE type='income'
        GROUP BY category ORDER BY total DESC LIMIT 8
    """)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_recent_transactions(limit=8):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM transactions ORDER BY date DESC, id DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_low_stock_count():
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM inventory WHERE quantity <= low_stock_alert")
    count = c.fetchone()[0]
    conn.close()
    return count


def get_chart_theme():
    return dict(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", size=12),
        margin=dict(l=10, r=10, t=30, b=10),
    )


def _kpi_card(label, value, icon="", color="#6366f1"):
    st.markdown(f"""
    <div style="
        background: linear-gradient(135deg, {color}22 0%, {color}0a 100%);
        border: 1px solid {color}35;
        border-left: 4px solid {color};
        border-radius: 12px;
        padding: 18px 20px;
        min-height: 105px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
        margin-bottom: 4px;
    ">
        <div style="font-size:0.78rem;color:#94a3b8;font-weight:600;
                    letter-spacing:0.06em;text-transform:uppercase">{icon} {label}</div>
        <div style="font-size:1.5rem;font-weight:700;color:#f1f5f9;
                    margin-top:10px;letter-spacing:-0.02em;word-break:break-word">{value}</div>
    </div>
    """, unsafe_allow_html=True)


def render_dashboard():
    require_login()

    settings = get_settings()
    biz_name = settings["business_name"] if settings else "Your Business"
    default_currency = get_default_currency()
    sym = get_currency_symbol(default_currency)

    st.markdown("## 📊 Dashboard")
    st.markdown(
        f"<p style='color:#94a3b8;margin-top:-10px;margin-bottom:22px'>"
        f"Overview for <strong style='color:#cbd5e1'>{biz_name}</strong></p>",
        unsafe_allow_html=True,
    )

    kpis = get_dashboard_kpis()
    low_stock = get_low_stock_count()

    c1, c2, c3 = st.columns(3)
    with c1:
        _kpi_card("Total Sales", f"{sym}{kpis['total_sales']:,.2f}", "💰", "#22c55e")
    with c2:
        _kpi_card("Total Expenses", f"{sym}{kpis['total_expenses']:,.2f}", "💸", "#ef4444")
    with c3:
        pc = "#22c55e" if kpis["total_profit"] >= 0 else "#ef4444"
        _kpi_card("Net Profit", f"{sym}{kpis['total_profit']:,.2f}", "📈", pc)

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    c4, c5, c6 = st.columns(3)
    with c4:
        _kpi_card("Inventory Value", f"{sym}{kpis['inventory_value']:,.2f}", "📦", "#6366f1")
    with c5:
        _kpi_card("Total Suppliers", str(kpis["total_suppliers"]), "🤝", "#f59e0b")
    with c6:
        _kpi_card("Outstanding Balance", f"{sym}{kpis['outstanding_balance']:,.2f}", "⚠️", "#f97316")

    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)

    if low_stock > 0:
        st.markdown(
            f"<div style='background:#ef444418;border:1px solid #ef444438;border-radius:8px;"
            f"padding:10px 16px;margin-bottom:18px;color:#fca5a5;font-size:0.9rem'>"
            f"🔴 <strong>{low_stock} item(s)</strong> are below their low-stock threshold. "
            f"Go to Inventory to restock.</div>",
            unsafe_allow_html=True,
        )

    col_left, col_right = st.columns([3, 2])

    with col_left:
        st.markdown("#### Sales vs Expenses — Last 12 Months")
        trend = get_monthly_trend(12)
        if trend:
            df = pd.DataFrame(trend)
            pivot = df.pivot_table(
                index="month", columns="type", values="total", aggfunc="sum"
            ).fillna(0).reset_index()
            pivot.columns.name = None
            for col in ["income", "expense"]:
                if col not in pivot.columns:
                    pivot[col] = 0
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=pivot["month"], y=pivot["income"],
                name="Sales", mode="lines+markers",
                line=dict(color="#22c55e", width=2.5), marker=dict(size=6),
                fill="tozeroy", fillcolor="rgba(34,197,94,0.07)",
            ))
            fig.add_trace(go.Scatter(
                x=pivot["month"], y=pivot["expense"],
                name="Expenses", mode="lines+markers",
                line=dict(color="#ef4444", width=2.5), marker=dict(size=6),
                fill="tozeroy", fillcolor="rgba(239,68,68,0.07)",
            ))
            fig.update_layout(**get_chart_theme(), height=280,
                              legend=dict(orientation="h", y=1.12, x=0))
            fig.update_xaxes(showgrid=False, tickangle=-30, tickfont=dict(size=11))
            fig.update_yaxes(showgrid=True, gridcolor="rgba(148,163,184,0.1)")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No transaction data yet.")

    with col_right:
        st.markdown("#### Top Income Categories")
        cats = get_top_income_categories()
        if cats:
            df_cat = pd.DataFrame(cats)
            fig2 = go.Figure(go.Bar(
                x=df_cat["total"], y=df_cat["category"],
                orientation="h",
                marker=dict(color="#6366f1", line=dict(width=0)),
            ))
            fig2.update_layout(**get_chart_theme(), height=280)
            fig2.update_xaxes(showgrid=False)
            fig2.update_yaxes(showgrid=False)
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.info("No income data yet.")

    st.markdown("#### 🕐 Recent Transactions")
    recent = get_recent_transactions(8)
    if recent:
        df_r = pd.DataFrame(recent)
        df_r["Amount"] = df_r.apply(
            lambda r: f"{get_currency_symbol(r['currency'])}{r['amount']:,.2f}", axis=1
        )
        df_r["Type"] = df_r["type"].apply(
            lambda t: "🟢 Income" if t == "income" else "🔴 Expense"
        )
        st.dataframe(
            df_r[["date", "Type", "category", "description", "Amount"]].rename(columns={
                "date": "Date", "category": "Category", "description": "Description",
            }),
            use_container_width=True, hide_index=True,
        )
    else:
        st.info("No transactions recorded yet.")
