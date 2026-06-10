import streamlit as st
import re
from database import get_connection
from settings import get_default_currency, get_currency_symbol
from auth import require_login


SAMPLE_QUESTIONS = [
    "What is my total profit?",
    "What are my total sales?",
    "What are my total expenses?",
    "What is my inventory value?",
    "Which expense category is highest?",
    "How many suppliers do I have?",
    "What is my outstanding supplier balance?",
    "What is my net profit this month?",
    "Which income category earns the most?",
    "How many low stock items do I have?",
    "What is my profit margin?",
    "What is the total I owe suppliers?",
]

# ── Data helpers ──────────────────────────────────────────────────────────────

def _q(sql, params=()):
    conn = get_connection()
    c = conn.cursor()
    c.execute(sql, params)
    row = c.fetchone()
    conn.close()
    return row[0] if row and row[0] is not None else 0


def _qall(sql, params=()):
    conn = get_connection()
    c = conn.cursor()
    c.execute(sql, params)
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def _get_business_context():
    sym = get_currency_symbol(get_default_currency())
    total_sales = _q("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='income'")
    total_expenses = _q("SELECT COALESCE(SUM(amount),0) FROM transactions WHERE type='expense'")
    total_profit = total_sales - total_expenses
    inventory_value = _q("SELECT COALESCE(SUM(quantity*cost_price),0) FROM inventory")
    total_suppliers = _q("SELECT COUNT(*) FROM suppliers")
    total_purchased = _q("SELECT COALESCE(SUM(purchase_amount),0) FROM supplier_purchases")
    total_paid = _q("SELECT COALESCE(SUM(amount_paid),0) FROM supplier_payments")
    outstanding = max(0.0, total_purchased - total_paid)
    total_inventory_items = _q("SELECT COUNT(*) FROM inventory")
    low_stock_count = _q("SELECT COUNT(*) FROM inventory WHERE quantity <= low_stock_alert")

    top_income_cat = _qall("""
        SELECT category, SUM(amount) as total FROM transactions
        WHERE type='income' GROUP BY category ORDER BY total DESC LIMIT 3
    """)
    top_expense_cat = _qall("""
        SELECT category, SUM(amount) as total FROM transactions
        WHERE type='expense' GROUP BY category ORDER BY total DESC LIMIT 3
    """)

    this_month_income = _q("""
        SELECT COALESCE(SUM(amount),0) FROM transactions
        WHERE type='income' AND strftime('%Y-%m', date) = strftime('%Y-%m', 'now')
    """)
    this_month_expense = _q("""
        SELECT COALESCE(SUM(amount),0) FROM transactions
        WHERE type='expense' AND strftime('%Y-%m', date) = strftime('%Y-%m', 'now')
    """)

    return {
        "sym": sym,
        "total_sales": total_sales,
        "total_expenses": total_expenses,
        "total_profit": total_profit,
        "inventory_value": inventory_value,
        "total_suppliers": total_suppliers,
        "outstanding": outstanding,
        "total_purchased": total_purchased,
        "total_paid": total_paid,
        "total_inventory_items": total_inventory_items,
        "low_stock_count": low_stock_count,
        "top_income_cat": top_income_cat,
        "top_expense_cat": top_expense_cat,
        "this_month_income": this_month_income,
        "this_month_expense": this_month_expense,
        "this_month_profit": this_month_income - this_month_expense,
    }


# ── Intent matcher ────────────────────────────────────────────────────────────

def _match(text, *keywords):
    text = text.lower()
    return any(k in text for k in keywords)


def process_question(question: str) -> str:
    q = question.strip()
    if not q:
        return _suggest_questions()

    ctx = _get_business_context()
    sym = ctx["sym"]

    # ── Profit ────────────────────────────────────────────────────────────────
    if _match(q, "profit", "earn", "net", "gain", "bottom line", "make money"):
        if _match(q, "this month", "current month", "monthly"):
            profit = ctx["this_month_profit"]
            label = "This Month's Net Profit"
        elif _match(q, "margin", "percentage", "%"):
            if ctx["total_sales"] > 0:
                margin = (ctx["total_profit"] / ctx["total_sales"]) * 100
                return (
                    f"📊 **Profit Margin Analysis**\n\n"
                    f"- Total Sales: **{sym}{ctx['total_sales']:,.2f}**\n"
                    f"- Total Expenses: **{sym}{ctx['total_expenses']:,.2f}**\n"
                    f"- Net Profit: **{sym}{ctx['total_profit']:,.2f}**\n"
                    f"- **Profit Margin: {margin:.1f}%**\n\n"
                    + ("✅ Healthy margin!" if margin > 20 else
                       "⚠️ Margin is thin — review your biggest expense categories." if margin > 0 else
                       "🔴 You are currently operating at a loss.")
                )
            else:
                return "ℹ️ No sales recorded yet to calculate profit margin."
        else:
            profit = ctx["total_profit"]
            label = "Total Net Profit"

        status = "✅ Profitable" if profit >= 0 else "🔴 Operating at a loss"
        return (
            f"📈 **{label}**\n\n"
            f"- Total Sales: **{sym}{ctx['total_sales']:,.2f}**\n"
            f"- Total Expenses: **{sym}{ctx['total_expenses']:,.2f}**\n"
            f"- **{label}: {sym}{profit:,.2f}**\n\n"
            f"{status}"
        )

    # ── Sales / Revenue / Income ───────────────────────────────────────────────
    if _match(q, "sale", "sales", "revenue", "income", "earning", "how much did i make"):
        if _match(q, "this month", "current month"):
            return (
                f"💰 **This Month's Sales**\n\n"
                f"- Sales Revenue: **{sym}{ctx['this_month_income']:,.2f}**\n"
                f"- Expenses This Month: **{sym}{ctx['this_month_expense']:,.2f}**\n"
                f"- Net This Month: **{sym}{ctx['this_month_profit']:,.2f}**"
            )
        cats = ctx["top_income_cat"]
        cat_lines = "\n".join(
            f"  {i+1}. **{r['category']}** — {sym}{r['total']:,.2f}"
            for i, r in enumerate(cats)
        ) if cats else "  No categories recorded."
        return (
            f"💰 **Total Sales / Revenue**\n\n"
            f"- **Total Sales: {sym}{ctx['total_sales']:,.2f}**\n\n"
            f"**Top Income Categories:**\n{cat_lines}"
        )

    # ── Expenses ──────────────────────────────────────────────────────────────
    if _match(q, "expense", "expenses", "cost", "costs", "spending", "spend"):
        if _match(q, "this month", "current month"):
            return (
                f"💸 **This Month's Expenses**\n\n"
                f"- Expenses: **{sym}{ctx['this_month_expense']:,.2f}**"
            )
        cats = ctx["top_expense_cat"]
        cat_lines = "\n".join(
            f"  {i+1}. **{r['category']}** — {sym}{r['total']:,.2f}"
            for i, r in enumerate(cats)
        ) if cats else "  No categories recorded."
        return (
            f"💸 **Total Expenses**\n\n"
            f"- **Total Expenses: {sym}{ctx['total_expenses']:,.2f}**\n\n"
            f"**Top Expense Categories:**\n{cat_lines}"
        )

    # ── Inventory ─────────────────────────────────────────────────────────────
    if _match(q, "inventory", "stock", "items", "products", "warehouse"):
        if _match(q, "low", "alert", "restock", "running out"):
            return (
                f"📦 **Low Stock Status**\n\n"
                f"- Items below alert threshold: **{ctx['low_stock_count']}**\n"
                f"- Total inventory items: **{ctx['total_inventory_items']}**\n\n"
                + ("⚠️ Please restock soon!" if ctx["low_stock_count"] > 0 else "✅ All items are sufficiently stocked.")
            )
        if _match(q, "value", "worth", "total value"):
            return (
                f"📦 **Inventory Value**\n\n"
                f"- Total Items: **{ctx['total_inventory_items']}**\n"
                f"- **Total Inventory Value (Cost): {sym}{ctx['inventory_value']:,.2f}**\n"
                f"- Low Stock Items: **{ctx['low_stock_count']}**"
            )
        return (
            f"📦 **Inventory Summary**\n\n"
            f"- Total Products: **{ctx['total_inventory_items']}**\n"
            f"- Total Value (Cost): **{sym}{ctx['inventory_value']:,.2f}**\n"
            f"- Low Stock Items: **{ctx['low_stock_count']}**"
        )

    # ── Suppliers ─────────────────────────────────────────────────────────────
    if _match(q, "supplier", "suppliers", "vendor", "vendors"):
        if _match(q, "outstanding", "owe", "balance", "unpaid", "due", "debt"):
            return (
                f"🤝 **Supplier Payment Status**\n\n"
                f"- Total Suppliers: **{ctx['total_suppliers']}**\n"
                f"- Total Purchased: **{sym}{ctx['total_purchased']:,.2f}**\n"
                f"- Total Paid: **{sym}{ctx['total_paid']:,.2f}**\n"
                f"- **Outstanding Balance: {sym}{ctx['outstanding']:,.2f}**\n\n"
                + ("✅ All supplier payments are up to date!" if ctx["outstanding"] == 0 else
                   f"⚠️ You owe **{sym}{ctx['outstanding']:,.2f}** to suppliers.")
            )
        return (
            f"🤝 **Supplier Summary**\n\n"
            f"- Total Suppliers: **{ctx['total_suppliers']}**\n"
            f"- Total Purchases from Suppliers: **{sym}{ctx['total_purchased']:,.2f}**\n"
            f"- Total Paid to Suppliers: **{sym}{ctx['total_paid']:,.2f}**\n"
            f"- Outstanding Balance: **{sym}{ctx['outstanding']:,.2f}**"
        )

    # ── Outstanding / owe ─────────────────────────────────────────────────────
    if _match(q, "outstanding", "owe", "unpaid", "due", "debt", "balance"):
        return (
            f"⚠️ **Outstanding Payments**\n\n"
            f"- Total Purchased from Suppliers: **{sym}{ctx['total_purchased']:,.2f}**\n"
            f"- Total Paid to Suppliers: **{sym}{ctx['total_paid']:,.2f}**\n"
            f"- **Amount Still Owed: {sym}{ctx['outstanding']:,.2f}**\n\n"
            + ("✅ No outstanding payments!" if ctx["outstanding"] == 0 else
               f"⚠️ Please settle **{sym}{ctx['outstanding']:,.2f}** with your suppliers.")
        )

    # ── Summary / overview ────────────────────────────────────────────────────
    if _match(q, "summary", "overview", "report", "status", "health", "how am i doing", "how is my business"):
        profit_status = "✅ Profitable" if ctx["total_profit"] >= 0 else "🔴 At a loss"
        return (
            f"🏢 **Business Summary**\n\n"
            f"**Financials:**\n"
            f"- Total Sales: **{sym}{ctx['total_sales']:,.2f}**\n"
            f"- Total Expenses: **{sym}{ctx['total_expenses']:,.2f}**\n"
            f"- Net Profit: **{sym}{ctx['total_profit']:,.2f}** ({profit_status})\n\n"
            f"**This Month:**\n"
            f"- Sales: **{sym}{ctx['this_month_income']:,.2f}**\n"
            f"- Expenses: **{sym}{ctx['this_month_expense']:,.2f}**\n"
            f"- Net: **{sym}{ctx['this_month_profit']:,.2f}**\n\n"
            f"**Inventory & Suppliers:**\n"
            f"- Inventory Items: **{ctx['total_inventory_items']}** (Value: {sym}{ctx['inventory_value']:,.2f})\n"
            f"- Low Stock Items: **{ctx['low_stock_count']}**\n"
            f"- Suppliers: **{ctx['total_suppliers']}**\n"
            f"- Outstanding Balance: **{sym}{ctx['outstanding']:,.2f}**"
        )

    # ── Fallback ──────────────────────────────────────────────────────────────
    return _suggest_questions(
        f"🤔 I didn't quite understand **\"{question}\"**. Here are some questions I can answer:\n\n"
    )


def _suggest_questions(prefix="💡 **Here are some questions you can ask me:**\n\n"):
    lines = "\n".join(f"- {q}" for q in SAMPLE_QUESTIONS)
    return prefix + lines


# ── UI ────────────────────────────────────────────────────────────────────────

def render_ai_memory_page():
    require_login()

    st.markdown("## 🤖 AI Business Memory")
    st.markdown(
        "<p style='color:#94a3b8;margin-top:-10px;margin-bottom:22px'>"
        "Ask anything about your business — no API key required. "
        "Powered by rule-based intelligence.</p>",
        unsafe_allow_html=True,
    )

    # Chat history in session state
    if "ai_chat_history" not in st.session_state:
        st.session_state["ai_chat_history"] = []

    # Quick question chips
    st.markdown("**💡 Quick Questions:**")
    chip_cols = st.columns(3)
    quick_questions = [
        "What is my total profit?",
        "What are my total sales?",
        "What is my outstanding balance?",
        "What is my inventory value?",
        "How is my business doing?",
        "What are my top expenses?",
    ]
    for i, qst in enumerate(quick_questions):
        with chip_cols[i % 3]:
            if st.button(qst, key=f"chip_{i}", use_container_width=True):
                answer = process_question(qst)
                st.session_state["ai_chat_history"].append({"role": "user", "content": qst})
                st.session_state["ai_chat_history"].append({"role": "assistant", "content": answer})
                st.rerun()

    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)

    # Chat input
    with st.form("ai_question_form", clear_on_submit=True):
        col_input, col_btn = st.columns([5, 1])
        with col_input:
            user_input = st.text_input(
                "Ask a question", placeholder="e.g. What is my profit this month?",
                label_visibility="collapsed",
            )
        with col_btn:
            submitted = st.form_submit_button("Ask →", use_container_width=True)

        if submitted and user_input.strip():
            answer = process_question(user_input.strip())
            st.session_state["ai_chat_history"].append({"role": "user", "content": user_input.strip()})
            st.session_state["ai_chat_history"].append({"role": "assistant", "content": answer})
            st.rerun()

    # Clear button
    if st.session_state["ai_chat_history"]:
        if st.button("🗑️ Clear Chat", key="clear_chat"):
            st.session_state["ai_chat_history"] = []
            st.rerun()

    # Render chat history (newest first)
    history = st.session_state["ai_chat_history"]
    for msg in reversed(history):
        if msg["role"] == "user":
            st.markdown(
                f"<div style='background:rgba(99,102,241,0.12);border:1px solid rgba(99,102,241,0.25);"
                f"border-radius:10px;padding:12px 16px;margin:8px 0;color:#c7d2fe'>"
                f"👤 <strong>You:</strong> {msg['content']}</div>",
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"<div style='background:rgba(34,197,94,0.07);border:1px solid rgba(34,197,94,0.2);"
                f"border-radius:10px;padding:14px 16px;margin:8px 0;color:#d1fae5'>"
                f"🤖 <strong>AI Memory:</strong><br><br>{msg['content']}</div>",
                unsafe_allow_html=True,
            )

    # Show sample questions if chat is empty
    if not history:
        st.markdown("---")
        st.markdown("##### 📋 All Sample Questions")
        for sq in SAMPLE_QUESTIONS:
            st.markdown(f"- {sq}")
