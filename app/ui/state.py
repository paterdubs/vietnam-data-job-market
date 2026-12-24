"""Choices kept in the URL, so that a view can be shared as a link."""

from collections.abc import Callable, Sequence

import streamlit as st

# Roles with enough postings to be described one by one.
ROLES = ("Data Analyst", "AI/ML Engineer", "Data Engineer", "Data Scientist")
DEFAULT_ROLE = ROLES[0]


def role_picker(label: str, roles: Sequence[str] = ROLES) -> str:
    """A role chooser bound to ``?vi-tri=``; anything unknown in the URL means the default."""
    chosen = st.segmented_control(
        label,
        roles,
        default=DEFAULT_ROLE,
        required=True,
        key="vi-tri",
        bind="query-params",
        wrap=True,
    )
    return chosen if chosen in roles else DEFAULT_ROLE


# The widgets below are not bound to the URL by Streamlit: their option lists depend on other
# choices, so the URL holds the value and the widget is filled from it on every run.


def url_values(param: str, allowed: Sequence[str]) -> list[str]:
    """The values of ``?param=`` that are on the list; anything else is ignored."""
    given = st.query_params.get_all(param)
    return [value for value in dict.fromkeys(given) if value in allowed]


def _store(param: str, keys: Sequence[str]) -> None:
    chosen: list[str] = []
    for key in keys:
        value = st.session_state.get(key) or []
        chosen += [value] if isinstance(value, str) else list(value)
    if chosen:
        st.query_params[param] = chosen
    else:
        st.query_params.pop(param, None)


def url_select(
    label: str,
    param: str,
    options: Sequence[str],
    default: str,
    text: Callable[[str], str] = str,
) -> str:
    """One choice kept in ``?param=``."""
    key = f"chon-{param}"
    given = url_values(param, options)
    st.session_state[key] = given[0] if given else default
    return st.selectbox(
        label, options, key=key, format_func=text, on_change=_store, args=(param, (key,))
    )


def url_multiselect(label: str, param: str, options: Sequence[str], **style: str) -> list[str]:
    """Several choices kept in ``?param=``."""
    key = f"chon-{param}"
    st.session_state[key] = url_values(param, options)
    return st.multiselect(label, options, key=key, on_change=_store, args=(param, (key,)), **style)


def url_split_choices(
    param: str, quick: Sequence[str], others: Sequence[str], labels: tuple[str, str], hint: str
) -> list[str]:
    """One list kept in ``?param=``, offered as tick-boxes plus a search box for the rest."""
    keys = (f"nhanh-{param}", f"them-{param}")
    chosen = url_values(param, [*quick, *others])
    st.session_state[keys[0]] = [value for value in chosen if value in quick]
    st.session_state[keys[1]] = [value for value in chosen if value in others]
    st.pills(
        labels[0], quick, selection_mode="multi", key=keys[0], on_change=_store, args=(param, keys)
    )
    st.multiselect(
        labels[1], others, key=keys[1], placeholder=hint, on_change=_store, args=(param, keys)
    )
    return chosen
