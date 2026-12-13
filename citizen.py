"""Citizen portal: report and view own complaints. No status controls."""
import streamlit as st

import db
from common import run, show_complaint


def render(user):
    report, mine = st.tabs(["Report a Problem", "My Complaints"])
    with report:
        villages = {p["name"]: p["id"] for p in db.query("SELECT * FROM panchayats ORDER BY name")}
        with st.form("report", clear_on_submit=False):
            village = st.selectbox("Gram Panchayat", list(villages))
            category = st.selectbox("Problem", db.CATEGORIES)
            ward = st.text_input("Ward / Area *")
            text = st.text_area("Describe the problem", max_chars=500)
            if st.form_submit_button("Submit Complaint"):
                run(db.add_complaint, user, villages[village], category, ward, text)
    with mine:
        rows = db.complaints("c.citizen_id=?", (user["id"],))
        if not rows:
            st.info("No complaints yet.")
        for c in rows:
            with st.container(border=True):
                show_complaint(c)
