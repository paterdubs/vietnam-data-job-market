"""Entry point of the web app.

On your own machine, keep it off the local network:
``uv run streamlit run app/Home.py --server.port 8502 --server.address localhost``
"""

import logging

import streamlit as st
from ui import layout
from ui.data import DataUnavailable, warm_up_salary_model
from ui.style import CSS

# (url path, script, title), in menu order. No page icons: a Material icon would become the
# browser-tab icon, which Streamlit downloads from a Google server.
PAGES = (
    ("lo-trinh", "app_pages/my_roadmap.py", "Lộ trình của tôi"),
    ("luong", "app_pages/salary.py", "Ước lượng lương"),
    ("toan-canh", "app_pages/overview.py", "Toàn cảnh"),
    ("nghe", "app_pages/roles.py", "Nghề Data/AI"),
    ("ky-nang", "app_pages/skills.py", "Kỹ năng"),
    ("do-tin-cay", "app_pages/trust.py", "Có tin được không?"),
)
# The page a visitor lands on.
DEFAULT_PAGE = "lo-trinh"

pages = [
    st.Page(script, title=title, url_path=path, default=path == DEFAULT_PAGE)
    for path, script, title in PAGES
]
page = st.navigation(pages, position="hidden")
st.set_page_config(page_title=f"{page.title} | {layout.SITE_NAME}", layout="centered")
st.html(CSS)
layout.masthead()
# Our own menu row: the built-in one turns into a drawer on phones, and that drawer stays open
# over the page after a choice is made.
with st.container(horizontal=True, gap="small", key="menu"):
    for entry in pages:
        st.page_link(entry)
try:
    page.run()
except (DataUnavailable, KeyError, IndexError):
    # A missing file, row or column. The log keeps the cause; the visitor gets plain words.
    logging.getLogger(__name__).exception("published data could not be used")
    layout.unavailable()
layout.footer()
# Last, so that the page a visitor asked for is already on screen.
warm_up_salary_model()
