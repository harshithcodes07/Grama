"""Admin portal: assign work, update progress, manage accounts."""
import streamlit as st

import db
from common import progress_controls, run, show_complaint


def render(user):
    work, staff, villages_tab = st.tabs(["Complaints", "Staff Accounts", "Panchayats"])
    villages = {p["name"]: p["id"] for p in db.query("SELECT * FROM panchayats ORDER BY name")}

    with work:
        for c in db.complaints():
            with st.container(border=True):
                show_complaint(c)
                if c["status"] in ("Received", "Assigned"):
                    workers = {w["username"]: w["id"] for w in db.query(
                        "SELECT * FROM users WHERE role='worker' AND panchayat_id=?",
                        (c["panchayat_id"],))}
                    if workers:
                        who = st.selectbox("Worker", list(workers), key=f"w_{c['id']}")
                        if st.button("Assign", key=f"assign_{c['id']}"):
                            run(db.assign, user, c["id"], workers[who])
                    else:
                        st.warning("Create a worker for this panchayat first.")
                progress_controls(user, c)

    with staff:
        with st.form("staff", clear_on_submit=False):
            role = st.selectbox("Role", ["officer", "worker"])
            village = st.selectbox("Gram Panchayat", list(villages))
            name = st.text_input("Username")
            password = st.text_input("Password (8+ characters)", type="password")
            if st.form_submit_button("Create account"):
                run(db.create_user, user, name, password, role, villages[village])

    with villages_tab:
        name = st.text_input("New panchayat name")
        if st.button("Add panchayat"):
            run(db.add_panchayat, user, name)
        st.text("\n".join(villages))
