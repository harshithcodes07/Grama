"""Admin portal: assign work, update progress, manage accounts."""
import streamlit as st

import db
from common import pick_panchayat, progress_controls, run, show_complaint


def render(user):
    work, staff, villages_tab = st.tabs(["📋 ದೂರುಗಳು", "👥 ಸಿಬ್ಬಂದಿ ಖಾತೆಗಳು", "🏘️ ಪಂಚಾಯಿತಿಗಳು"])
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
                        who = st.selectbox("ಕೆಲಸಗಾರ", list(workers), key=f"w_{c['id']}",
                                           format_func=lambda w: f"👷 {w}")
                        if st.button("📌 ಕೆಲಸ ವಹಿಸಿ", key=f"assign_{c['id']}"):
                            run(db.assign, user, c["id"], workers[who])
                    else:
                        st.warning("ಮೊದಲು ಈ ಪಂಚಾಯಿತಿಗೆ ಕೆಲಸಗಾರರ ಖಾತೆ ರಚಿಸಿ.")
                progress_controls(user, c)

    with staff:
        panchayat_id = pick_panchayat("staff")
        with st.form("staff", clear_on_submit=False):
            role = st.selectbox("ಹುದ್ದೆ", ["officer", "worker"], format_func={
                "officer": "🧑‍💼 ಪಂಚಾಯಿತಿ ಅಧಿಕಾರಿ", "worker": "👷 ಕೆಲಸಗಾರ"}.get)
            name = st.text_input("ಬಳಕೆದಾರ ಹೆಸರು")
            password = st.text_input("ಗುಪ್ತಪದ (ಕನಿಷ್ಠ 8 ಅಕ್ಷರ)", type="password")
            if st.form_submit_button("➕ ಖಾತೆ ರಚಿಸಿ"):
                if panchayat_id is None:
                    st.error("ಮೊದಲು ಗ್ರಾಮ ಪಂಚಾಯಿತಿ ಆಯ್ಕೆಮಾಡಿ.")
                else:
                    run(db.create_user, user, name, password, role, panchayat_id)

    with villages_tab:
        name = st.text_input("ಕುಣಿಗಲ್ ತಾಲ್ಲೂಕಿನ ಹೊಸ ಗ್ರಾಮ ಪಂಚಾಯಿತಿ ಹೆಸರು")
        if st.button("➕ ಪಂಚಾಯಿತಿ ಸೇರಿಸಿ"):
            run(db.add_panchayat, user, name)
        st.text("\n".join(f"🏡 {v}" for v in villages))
