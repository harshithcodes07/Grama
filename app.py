"""Gram Panchayat Seva: login page and portal router."""
import streamlit as st

import admin
import citizen
import db
import officer
import worker

PORTALS = {"Citizen": citizen, "Worker": worker,
           "Panchayat Officer": officer, "Admin": admin}
ROLES = {"Citizen": "citizen", "Worker": "worker",
         "Panchayat Officer": "officer", "Admin": "admin"}

st.set_page_config(page_title="Gram Panchayat Seva", layout="centered")
db.init_db()
st.title("ಗ್ರಾಮ ಪಂಚಾಯತ್ ಸೇವಾ")
st.caption("Gram Panchayat Seva")
if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

user = st.session_state.get("user")

if not user:
    portal = st.radio("Login as", list(PORTALS), horizontal=True)
    with st.form("login"):
        name = st.text_input("Username")
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Login"):
            found = db.login(name, password, ROLES[portal])
            if found:
                st.session_state.user = found
                st.rerun()
            st.error("Wrong username or password.")
    if portal == "Citizen":
        with st.expander("New citizen? Register"):
            with st.form("register"):
                name = st.text_input("Choose a username")
                password = st.text_input("Choose a password (8+ characters)", type="password")
                if st.form_submit_button("Register"):
                    try:
                        db.create_user(None, name, password, "citizen")
                        st.success("Registered. Now log in above.")
                    except ValueError as e:
                        st.error(str(e))
else:
    label = next(k for k, v in ROLES.items() if v == user["role"])
    st.subheader(f"{label} Portal: {user['username']}")
    if st.button("Logout"):
        st.session_state.clear()
        st.rerun()
    PORTALS[label].render(user)
