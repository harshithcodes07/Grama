"""Screen parts shared by all portals."""
import streamlit as st

import db
from places import DISTRICT, DISTRICTS, TALUK

STATUS = {"Received": "📥 ಸ್ವೀಕರಿಸಲಾಗಿದೆ", "Assigned": "👷 ವಹಿಸಲಾಗಿದೆ",
          "In Progress": "🛠️ ಪ್ರಗತಿಯಲ್ಲಿದೆ", "Resolved": "✅ ಪರಿಹರಿಸಲಾಗಿದೆ"}


def pick_panchayat(key):
    """District -> Taluk -> Gram Panchayat. Returns the panchayat id, or None."""
    district = st.selectbox("🗺️ ಜಿಲ್ಲೆ", DISTRICTS, index=DISTRICTS.index(DISTRICT), key=f"d_{key}",
                            format_func=lambda d: f"🗺️ {d}")
    if district != DISTRICT:
        st.info("ಈ ಜಿಲ್ಲೆಯ ಮಾಹಿತಿಯನ್ನು ಇನ್ನೂ ಸೇರಿಸಿಲ್ಲ. ತುಮಕೂರು ಜಿಲ್ಲೆ ಆಯ್ಕೆಮಾಡಿ.")
        return None
    st.selectbox("📍 ತಾಲ್ಲೂಕು", [TALUK], key=f"t_{key}", format_func=lambda t: f"📍 {t}")
    villages = {p["name"]: p["id"] for p in db.query("SELECT * FROM panchayats ORDER BY name")}
    return villages[st.selectbox("🏘️ ಗ್ರಾಮ ಪಂಚಾಯಿತಿ", list(villages), key=f"p_{key}",
                                  format_func=lambda v: f"🏡 {v}")]


def show_complaint(c):
    st.markdown(f"**{c['id']}** · {c['category']} · `{STATUS[c['status']]}`")
    # st.text shows typed text as plain text (no HTML or markdown)
    st.text(f"{DISTRICT} ಜಿಲ್ಲೆ, {TALUK} ತಾಲ್ಲೂಕು\n"
            f"ಗ್ರಾಮ ಪಂಚಾಯಿತಿ: {c['panchayat']}, ವಾರ್ಡ್/ಪ್ರದೇಶ: {c['ward']}\n"
            f"ನಾಗರಿಕ: {c['citizen']} | ಕೆಲಸಗಾರ: {c['worker'] or 'ಇನ್ನೂ ವಹಿಸಿಲ್ಲ'}\n"
            f"{c['description']}")
    with st.expander("🕒 ಪ್ರಗತಿಯ ವಿವರ"):
        for h in db.query("SELECT * FROM history WHERE complaint_id=? ORDER BY id",
                          (c["id"],)):
            st.text(f"{h['at']}  {STATUS[h['status']]}  ({h['by_user']})  {h['note']}")


def run(action, *args):
    """Call a db action and show its error instead of crashing."""
    try:
        action(*args)
    except (ValueError, PermissionError) as e:
        st.error(str(e))
        return
    st.session_state.flash = "ಉಳಿಸಲಾಗಿದೆ."
    st.rerun()


def progress_controls(user, c):
    new = db.NEXT.get(c["status"])
    if new:
        note = st.text_input("🗒️ ಟಿಪ್ಪಣಿ", key=f"note_{c['id']}")
        if st.button(f"ಸ್ಥಿತಿ ಬದಲಿಸಿ: {STATUS[new]}", key=f"move_{c['id']}"):
            run(db.advance, user, c["id"], note)
