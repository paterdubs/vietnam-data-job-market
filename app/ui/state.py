"""Choices kept in the URL, so that a view can be shared as a link."""

import streamlit as st

# Roles with enough postings to be described one by one.
ROLES = ("Data Analyst", "AI/ML Engineer", "Data Engineer", "Data Scientist")
DEFAULT_ROLE = ROLES[0]


def role_picker(label: str) -> str:
    """A role chooser bound to ``?vi-tri=``; anything unknown in the URL means the default."""
    chosen = st.segmented_control(
        label,
        ROLES,
        default=DEFAULT_ROLE,
        required=True,
        key="vi-tri",
        bind="query-params",
        wrap=True,
    )
    return chosen if chosen in ROLES else DEFAULT_ROLE
