import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from database import get_connection
from settings import get_default_currency, get_currency_symbol
from auth import require_login


# ── Data helpers ──────────────────────────────────────────────────────────────

def _fetch(query, params=()):
    conn = get_connection()
    c = conn.cursor()
    c.execute(query, params)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_monthly_transactions():
    return _fetch("""
        SELECT strftime('%Y-%m', date) as month, type,
               COALESCE(SUM(amount), 0) as total,
               COUNT(*) as count
        FROM transactions
        GROUP BY month, type
        ORDER BY month ASC
    """)


def get_category_breakdown(tx_type):
    return _fetch("""
        SELECT category, COALESCE(SUM(amount),0) as total, COUNT(*) as count
        FROM transactions WHERE type=?
        GROUP BY category ORDER BY total DESC
    """, (tx_type,))


def get_daily_transactions(days=90):
    return _fetch("""
        SELECT date, type, COALESCE(SUM(amount),0) as total
        FROM transactions
        WHERE date >= date('now', ?)
        GROUP BY date, type
        ORDER BY date ASC
    """, (f"-{days} days",))


def get_inventory_data():
    return _fetch("SELECT * FROM inventory ORDER BY quantity * cost_price DESC")


def get_supplier_balance_data():
    return _fetch("""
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


def get_profit_monthly():
    rows = get_monthly_transactions()
    if not rows:
        return []
    df = pd.DataFrame(rows)
    pivot = df.pivot_table(index="month", columns="type", values="total", aggfunc="sum").fillna(0).reset_index()
    pivot.columns.name = None
    for col in ["income", "expense"]:
        if col not in pivot.columns:
            pivot[col] = 0.0
    pivot["profit"] = pivot["income"] - pivot["expense"]
    return pivot.to_dict("records")


def _chart_theme():
    return dict(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", size=12, color="#94a3b8"),
        margin=dict(l=10, r=10, t=40, b=10),
    )


# ── Individual chart renderers ────────────────────────────────────────────────

def render_sales_trend():
    st.markdown("#### 📈 Sales Trend")
    data = get_monthly_transactions()
    if not data:
        st.info("No sales data available.")
        return
    df = pd.DataFrame(data)
    income = df[df["type"] == "income"].copy()
    if income.empty:
        st.info("No income transactions recorded.")
        return
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=income["month"], y=income["total"],
        mode="lines+markers",
        name="Sales",
        line=dict(color="#22c55e", width=3),
        marker=dict(size=7, color="#22c55e"),
        fill="tozeroy", fillcolor="rgba(34,197,94,0.1)",
    ))
    fig.add_trace(go.Bar(
        x=income["month"], y=income["total"],
        name="Monthly Sales",
        marker_color="rgba(34,197,94,0.25)",
        marker_line_width=0,
        yaxis="y",
    ))
    fig.update_layout(
        **_chart_theme(), height=340,
        title="Monthly Sales Revenue",
        legend=dict(orientation="h", y=1.1, x=0),
        barmode="overlay",
    )
    fig.update_xaxes(showgrid=False, tickangle=-30)
    fig.update_yaxes(showgrid=True, gridcolor="rgba(148,163,184,0.1)")
    st.plotly_chart(fig, use_container_width=True)

    # Category donut
    cats = get_category_breakdown("income")
    if cats:
        df_c = pd.DataFrame(cats)
        fig2 = go.Figure(go.Pie(
            labels=df_c["category"], values=df_c["total"],
            hole=0.55,
            marker=dict(colors=px.colors.qualitative.Vivid),
        ))
        fig2.update_layout(**_chart_theme(), height=300,
                           title="Sales by Category",
                           legend=dict(orientation="v", x=1))
        st.plotly_chart(fig2, use_container_width=True)


def render_expense_trend():
    st.markdown("#### 💸 Expense Trend")
    data = get_monthly_transactions()
    if not data:
        st.info("No expense data available.")
        return
    df = pd.DataFrame(data)
    expenses = df[df["type"] == "expense"].copy()
    if expenses.empty:
        st.info("No expense transactions recorded.")
        return
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=expenses["month"], y=expenses["total"],
        mode="lines+markers", name="Expenses",
        line=dict(color="#ef4444", width=3),
        marker=dict(size=7, color="#ef4444"),
        fill="tozeroy", fillcolor="rgba(239,68,68,0.1)",
    ))
    fig.update_layout(
        **_chart_theme(), height=340, title="Monthly Expenses",
        legend=dict(orientation="h", y=1.1, x=0),
    )
    fig.update_xaxes(showgrid=False, tickangle=-30)
    fig.update_yaxes(showgrid=True, gridcolor="rgba(148,163,184,0.1)")
    st.plotly_chart(fig, use_container_width=True)

    cats = get_category_breakdown("expense")
    if cats:
        df_c = pd.DataFrame(cats)
        fig2 = go.Figure(go.Pie(
            labels=df_c["category"], values=df_c["total"],
            hole=0.55,
            marker=dict(colors=px.colors.qualitative.Pastel),
        ))
        fig2.update_layout(**_chart_theme(), height=300,
                           title="Expenses by Category",
                           legend=dict(orientation="v", x=1))
        st.plotly_chart(fig2, use_container_width=True)


def render_profit_trend():
    st.markdown("#### 📊 Profit Trend")
    data = get_profit_monthly()
    if not data:
        st.info("No data available.")
        return
    df = pd.DataFrame(data)
    colors = ["#22c55e" if v >= 0 else "#ef4444" for v in df["profit"]]
    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["month"], y=df["profit"],
        name="Net Profit",
        marker_color=colors,
        marker_line_width=0,
    ))
    fig.add_trace(go.Scatter(
        x=df["month"], y=df["profit"],
        mode="lines", name="Trend",
        line=dict(color="#6366f1", width=2, dash="dot"),
    ))
    fig.add_hline(y=0, line_dash="dash", line_color="rgba(148,163,184,0.4)")
    fig.update_layout(
        **_chart_theme(), height=340, title="Monthly Net Profit / Loss",
        legend=dict(orientation="h", y=1.1, x=0),
    )
    fig.update_xaxes(showgrid=False, tickangle=-30)
    fig.update_yaxes(showgrid=True, gridcolor="rgba(148,163,184,0.1)")
    st.plotly_chart(fig, use_container_width=True)

    sym = get_currency_symbol(get_default_currency())
    df_disp = df[["month", "income", "expense", "profit"]].copy()
    df_disp.columns = ["Month", "Sales", "Expenses", "Net Profit"]
    for col in ["Sales", "Expenses", "Net Profit"]:
        df_disp[col] = df_disp[col].apply(lambda x: f"{sym}{x:,.2f}")
    st.dataframe(df_disp, use_container_width=True, hide_index=True)


def render_inventory_analysis():
    st.markdown("#### 📦 Inventory Analysis")
    items = get_inventory_data()
    if not items:
        st.info("No inventory data available.")
        return
    df = pd.DataFrame(items)
    sym = get_currency_symbol(get_default_currency())

    df["cost_value"] = df["quantity"] * df["cost_price"]
    df["sell_value"] = df["quantity"] * df["sell_price"]
    df["margin"] = df.apply(
        lambda r: ((r["sell_price"] - r["cost_price"]) / r["sell_price"] * 100)
        if r["sell_price"] > 0 else 0, axis=1
    )

    col1, col2 = st.columns(2)
    with col1:
        top10 = df.nlargest(10, "cost_value")
        fig = go.Figure(go.Bar(
            x=top10["cost_value"], y=top10["name"],
            orientation="h",
            marker=dict(
                color=top10["cost_value"],
                colorscale="Purples",
                showscale=False,
                line=dict(width=0),
            ),
        ))
        fig.update_layout(**_chart_theme(), height=340, title="Top 10 by Cost Value")
        fig.update_xaxes(showgrid=False)
        fig.update_yaxes(showgrid=False)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        low_stock = df[df["quantity"] <= df["low_stock_alert"]].copy()
        fig2 = go.Figure(go.Bar(
            x=df.nlargest(10, "quantity")["quantity"],
            y=df.nlargest(10, "quantity")["name"],
            orientation="h",
            marker=dict(color="#6366f1", line=dict(width=0)),
        ))
        fig2.update_layout(**_chart_theme(), height=340, title="Top 10 by Stock Quantity")
        fig2.update_xaxes(showgrid=False)
        fig2.update_yaxes(showgrid=False)
        st.plotly_chart(fig2, use_container_width=True)

    # Category scatter
    if "category" in df.columns:
        fig3 = px.scatter(
            df, x="cost_price", y="quantity", size="cost_value",
            color="category", hover_name="name",
            title="Price vs Quantity (bubble = total value)",
            color_discrete_sequence=px.colors.qualitative.Vivid,
        )
        fig3.update_layout(**_chart_theme(), height=350)
        st.plotly_chart(fig3, use_container_width=True)

    # Low stock table
    if not low_stock.empty:
        st.markdown("##### ⚠️ Low Stock Items")
        low_stock["Stock"] = low_stock["quantity"].map("{:,.2f}".format) + " " + low_stock["unit"]
        st.dataframe(
            low_stock[["name", "category", "Stock", "low_stock_alert"]].rename(columns={
                "name": "Product", "category": "Category", "low_stock_alert": "Alert At"
            }),
            use_container_width=True, hide_index=True,
        )


def render_supplier_analysis():
    st.markdown("#### 🤝 Supplier Balance Analysis")
    data = get_supplier_balance_data()
    if not data:
        st.info("No supplier data available.")
        return
    df = pd.DataFrame(data)
    sym = get_currency_symbol(get_default_currency())
    df["balance"] = (df["total_purchased"] - df["total_paid"]).clip(lower=0)

    col1, col2 = st.columns(2)
    with col1:
        fig = go.Figure()
        fig.add_trace(go.Bar(
            name="Total Purchased", x=df["name"], y=df["total_purchased"],
            marker_color="#f97316", marker_line_width=0,
        ))
        fig.add_trace(go.Bar(
            name="Total Paid", x=df["name"], y=df["total_paid"],
            marker_color="#22c55e", marker_line_width=0,
        ))
        fig.update_layout(
            **_chart_theme(), height=340, barmode="group",
            title="Purchased vs Paid per Supplier",
            legend=dict(orientation="h", y=1.12, x=0),
        )
        fig.update_xaxes(tickangle=-30)
        fig.update_yaxes(showgrid=True, gridcolor="rgba(148,163,184,0.1)")
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        outstanding = df[df["balance"] > 0]
        if not outstanding.empty:
            fig2 = go.Figure(go.Pie(
                labels=outstanding["name"], values=outstanding["balance"],
                hole=0.5,
                marker=dict(colors=px.colors.qualitative.Bold),
            ))
            fig2.update_layout(**_chart_theme(), height=340, title="Outstanding Balance Share")
            st.plotly_chart(fig2, use_container_width=True)
        else:
            st.success("✅ All supplier balances are settled!")

    df["Total Purchased"] = df["total_purchased"].apply(lambda x: f"{sym}{x:,.2f}")
    df["Total Paid"] = df["total_paid"].apply(lambda x: f"{sym}{x:,.2f}")
    df["Balance Owed"] = df["balance"].apply(lambda x: f"{sym}{x:,.2f}")
    df["Status"] = df["balance"].apply(lambda x: "🔴 Outstanding" if x > 0 else "🟢 Settled")
    st.dataframe(
        df[["name", "Total Purchased", "Total Paid", "Balance Owed", "Status"]].rename(
            columns={"name": "Supplier"}
        ),
        use_container_width=True, hide_index=True,
    )


# ── Main page ─────────────────────────────────────────────────────────────────

def render_analytics_page():
    require_login()
    st.markdown("## 📉 Analytics")
    st.markdown(
        "<p style='color:#94a3b8;margin-top:-10px;margin-bottom:22px'>"
        "Deep-dive charts across sales, expenses, profit, inventory, and suppliers.</p>",
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📈 Sales Trend",
        "💸 Expense Trend",
        "📊 Profit Trend",
        "📦 Inventory",
        "🤝 Suppliers",
    ])

    with tab1:
        render_sales_trend()
    with tab2:
        render_expense_trend()
    with tab3:
        render_profit_trend()
    with tab4:
        render_inventory_analysis()
    with tab5:
        render_supplier_analysis()
