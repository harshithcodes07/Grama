"""Panchayat officer portal: monitor own panchayat and add remarks."""
import streamlit as st

import db
from common import STATUS, run, show_complaint


def render(user):
    rows = db.complaints("c.panchayat_id=?", (user["panchayat_id"],))
    for col, status in zip(st.columns(4), ["Received", "Assigned", "In Progress", "Resolved"]):
        col.metric(STATUS[status], sum(r["status"] == status for r in rows))
    for c in rows:
        with st.container(border=True):
            show_complaint(c)
            note = st.text_input("ಅಭಿಪ್ರಾಯ", key=f"remark_{c['id']}")
            if st.button("ಅಭಿಪ್ರಾಯ ಸೇರಿಸಿ", key=f"add_{c['id']}"):
                run(db.add_remark, user, c["id"], note)
