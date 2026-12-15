import base64

import streamlit as st


def show_header():
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        '<circle cx="50" cy="50" r="48" fill="#FFF8E1" stroke="#1B7F4B" stroke-width="4"/>'
        '<circle cx="50" cy="31" r="13" fill="#F9A825"/>'
        '<path d="M28 58 L50 40 L72 58 Z" fill="#C62828"/>'
        '<rect x="34" y="58" width="32" height="18" fill="#6D4C41"/>'
        '<rect x="45" y="63" width="10" height="13" fill="#FFF8E1"/>'
        '<path d="M14 76 Q50 66 86 76 Q70 94 50 94 Q30 94 14 76 Z" fill="#1B7F4B"/>'
        '</svg>'
    )
    logo = base64.b64encode(svg.encode()).decode()
    st.markdown(
        '<style>'
        '.hero{background:linear-gradient(135deg,#C62828,#E65100);border-bottom:8px solid #FFCA28;'
        'border-radius:18px;padding:20px;text-align:center;margin-bottom:16px}'
        '.hero img{width:100px}'
        '.hero h2,.hero p{color:#fff;margin:4px 0}'
        '[data-testid="stForm"]{border:2px solid #1B7F4B;border-radius:16px}'
        '</style>'
        '<div class="hero">'
        f'<img alt="Village emblem" src="data:image/svg+xml;base64,{logo}">'
        '<h2>ಗ್ರಾಮ ಪಂಚಾಯತ್ ಸೇವಾ</h2>'
        '<p>Gram Panchayat Seva</p>'
        '<p><small>Student project. Not an official government website.</small></p>'
        '</div>',
        unsafe_allow_html=True,
    )
