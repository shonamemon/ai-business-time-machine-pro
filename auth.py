import bcrypt
import streamlit as st
from database import get_connection


# ── Password helpers ──────────────────────────────────────────────────────────

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt()).decode()


def verify_password(plain: str, hashed: str) -> bool:
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ── User CRUD ─────────────────────────────────────────────────────────────────

def create_user(username: str, password: str) -> bool:
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username.strip(), hash_password(password)),
        )
        conn.commit()
        return True
    except Exception:
        return False
    finally:
        conn.close()


def get_user(username: str):
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username=?", (username.strip(),))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def user_exists() -> bool:
    conn = get_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) as cnt FROM users")
    row = c.fetchone()
    conn.close()
    return row["cnt"] > 0


def login(username: str, password: str) -> bool:
    user = get_user(username)
    if user and verify_password(password, user["password_hash"]):
        st.session_state["logged_in"] = True
        st.session_state["username"] = user["username"]
        st.session_state["user_id"] = user["id"]
        return True
    return False


def logout():
    st.session_state["logged_in"] = False
    st.session_state["username"] = ""
    st.session_state["user_id"] = None


def change_password(username: str, old_password: str, new_password: str) -> tuple[bool, str]:
    user = get_user(username)
    if not user:
        return False, "User not found."
    if not verify_password(old_password, user["password_hash"]):
        return False, "Current password is incorrect."
    if len(new_password) < 6:
        return False, "New password must be at least 6 characters."
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "UPDATE users SET password_hash=? WHERE username=?",
        (hash_password(new_password), username),
    )
    conn.commit()
    conn.close()
    return True, "Password updated successfully."


def change_username(old_username: str, new_username: str, password: str) -> tuple[bool, str]:
    user = get_user(old_username)
    if not user:
        return False, "User not found."
    if not verify_password(password, user["password_hash"]):
        return False, "Password is incorrect."
    new_username = new_username.strip()
    if not new_username:
        return False, "New username cannot be empty."
    if get_user(new_username):
        return False, "Username already taken."
    conn = get_connection()
    c = conn.cursor()
    c.execute(
        "UPDATE users SET username=? WHERE username=?",
        (new_username, old_username),
    )
    conn.commit()
    conn.close()
    st.session_state["username"] = new_username
    return True, "Username updated successfully."


# ── Session helpers ───────────────────────────────────────────────────────────

def is_logged_in() -> bool:
    return st.session_state.get("logged_in", False)


def require_login():
    """Call at the top of any protected page."""
    if not is_logged_in():
        st.warning("Please log in to continue.")
        st.stop()


# ── Streamlit UI widgets ──────────────────────────────────────────────────────

def render_login_form():
    st.subheader("🔐 Login")
    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login", use_container_width=True)
        if submitted:
            if login(username, password):
                st.success("Logged in successfully!")
                st.rerun()
            else:
                st.error("Invalid username or password.")


def render_change_password():
    st.subheader("🔑 Change Password")
    with st.form("change_password_form"):
        old_pw = st.text_input("Current Password", type="password")
        new_pw = st.text_input("New Password", type="password")
        new_pw2 = st.text_input("Confirm New Password", type="password")
        submitted = st.form_submit_button("Update Password", use_container_width=True)
        if submitted:
            if new_pw != new_pw2:
                st.error("New passwords do not match.")
            else:
                ok, msg = change_password(st.session_state["username"], old_pw, new_pw)
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)


def render_change_username():
    st.subheader("👤 Change Username")
    with st.form("change_username_form"):
        new_username = st.text_input("New Username")
        password = st.text_input("Confirm with Password", type="password")
        submitted = st.form_submit_button("Update Username", use_container_width=True)
        if submitted:
            ok, msg = change_username(st.session_state["username"], new_username, password)
            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)
