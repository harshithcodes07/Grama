"""Officer portal: sees own panchayat's complaints, gives work to workers, adds remarks."""
import streamlit as st

import db
from common import assign_controls, run, show_complaint


def render(user):
    rows = db.complaints("c.panchayat_id=?", (user["panchayat_id"],))
    open_tab, done_tab = st.tabs(["📋 ಬಾಕಿ ದೂರುಗಳು", "✅ ಪರಿಹರಿಸಿದವು"])
    with open_tab:
        pending = [r for r in rows if r["status"] != "Resolved"]
        if not pending:
            st.info("ಯಾವುದೇ ಬಾಕಿ ದೂರುಗಳಿಲ್ಲ.")
        for c in pending:
            with st.container(border=True):
                show_complaint(c)
                assign_controls(user, c)
                note = st.text_input("🗒️ ಅಧಿಕಾರಿಯ ಟಿಪ್ಪಣಿ", key=f"remark_{c['id']}")
                if st.button("ಟಿಪ್ಪಣಿ ಸೇರಿಸಿ", key=f"addremark_{c['id']}"):
                    run(db.add_remark, user, c["id"], note)
    with done_tab:
        for c in [r for r in rows if r["status"] == "Resolved"]:
            with st.container(border=True):
                show_complaint(c)
