"""Screen parts shared by all portals."""
import streamlit as st

import db


def show_complaint(c):
    st.markdown(f"**{c['id']}** · {c['category']} · `{c['status']}`")
    # st.text shows typed text as plain text (no HTML or markdown)
    st.text(f"{c['panchayat']}, Ward/Area: {c['ward']}\n"
            f"Citizen: {c['citizen']} | Worker: {c['worker'] or 'not assigned'}\n"
            f"{c['description']}")
    with st.expander("Timeline"):
        for h in db.query("SELECT * FROM history WHERE complaint_id=? ORDER BY id",
                          (c["id"],)):
            st.text(f"{h['at']}  {h['status']}  ({h['by_user']})  {h['note']}")


def run(action, *args):
    """Call a db action and show its error instead of crashing."""
    try:
        action(*args)
    except (ValueError, PermissionError) as e:
        st.error(str(e))
        return
    st.session_state.flash = "Saved."
    st.rerun()


def progress_controls(user, c):
    new = db.NEXT.get(c["status"])
    if new:
        note = st.text_input("Note", key=f"note_{c['id']}")
        if st.button(f"Mark as {new}", key=f"move_{c['id']}"):
            run(db.advance, user, c["id"], note)
