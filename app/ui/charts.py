"""Plotly figures that stay readable on a 375 px screen.

Category names sit above their marks instead of in a left margin, axes cannot be
dragged (so a finger scrolls the page), and every figure has a table twin that is
drawn by ``ui.layout.figure``.
"""

from collections.abc import Sequence

import plotly.graph_objects as go

BLUE = "#1f5fbf"
ORANGE = "#b04e16"
GREEN = "#0a7b5c"
GREY = "#8f8b80"
BAND = "#b9cdee"
INK = "#1c1b19"
MUTED = "#57534a"
GRID = "#e4e0d5"
SURFACE = "#fbfaf7"

ROW_HEIGHT = 54
CONFIG = {"displayModeBar": False, "scrollZoom": False, "doubleClick": False}
FONT = '"Source Sans", "Source Sans 3", "Segoe UI", sans-serif'


def _base(height: int) -> go.Figure:
    figure = go.Figure()
    figure.update_layout(
        height=height,
        margin={"l": 4, "r": 8, "t": 4, "b": 4},
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        font={"family": FONT, "size": 14, "color": INK},
        separators=",.",
        showlegend=False,
        dragmode=False,
        hoverlabel={"bgcolor": "#ffffff", "font": {"family": FONT, "color": INK}},
    )
    axis = {"fixedrange": True, "zeroline": False, "gridcolor": GRID, "tickfont": {"color": MUTED}}
    figure.update_xaxes(**axis)
    figure.update_yaxes(**axis)
    return figure


def _rows(labels: Sequence[str], x_min: float, x_max: float) -> go.Figure:
    """An empty figure with one band per label, the label written above its mark."""
    figure = _base(len(labels) * ROW_HEIGHT + 8)
    figure.update_xaxes(range=[x_min, x_max], visible=False)
    figure.update_yaxes(range=[len(labels) - 0.6, -0.75], visible=False)
    for index, label in enumerate(labels):
        _note(figure, x_min, index - 0.16, label, anchor="left", yanchor="bottom")
        # A label may cross the zero line, so it sits on its own patch of background.
        figure.layout.annotations[-1].bgcolor = SURFACE
    return figure


def _note(
    figure: go.Figure,
    x: float,
    y: float,
    text: str,
    *,
    anchor: str = "left",
    yanchor: str = "middle",
    color: str = INK,
) -> None:
    figure.add_annotation(
        x=x,
        y=y,
        text=text,
        showarrow=False,
        xanchor=anchor,
        yanchor=yanchor,
        font={"color": color, "size": 14},
    )


def _segment(figure: go.Figure, x0: float, x1: float, y: float, color: str, width: int) -> None:
    figure.add_shape(
        type="line", x0=x0, x1=x1, y0=y, y1=y, line={"color": color, "width": width}, layer="below"
    )


def _dot(figure: go.Figure, x: float, y: float, color: str, hover: str) -> None:
    figure.add_trace(
        go.Scatter(
            x=[x],
            y=[y],
            mode="markers",
            marker={"size": 12, "color": color, "line": {"color": SURFACE, "width": 2}},
            hovertext=[hover],
            hoverinfo="text",
        )
    )


def ranked_bars(
    labels: Sequence[str],
    values: Sequence[float],
    texts: Sequence[str],
    *,
    colors: Sequence[str] | None = None,
    intervals: Sequence[tuple[float, float]] | None = None,
) -> go.Figure:
    """Horizontal bars from zero; an interval is a thin whisker over the bar end."""
    reach = max(high for _, high in intervals) if intervals else max(values)
    figure = _rows(labels, 0, reach * 1.22 or 1)
    colors = colors or [BLUE] * len(values)
    figure.add_trace(
        go.Bar(
            x=list(values),
            y=[i + 0.08 for i in range(len(values))],
            orientation="h",
            width=0.32,
            marker={"color": list(colors), "cornerradius": 4},
            hovertext=[f"{label}: {text}" for label, text in zip(labels, texts, strict=True)],
            hoverinfo="text",
        )
    )
    for index, (value, text) in enumerate(zip(values, texts, strict=True)):
        end = value
        if intervals:
            low, end = intervals[index]
            _segment(figure, low, end, index + 0.08, INK, 2)
            figure.data[0].update(marker={"opacity": 0.85})
        _note(figure, max(end, value) + reach * 0.02, index + 0.08, text)
    return figure


def ranges(
    labels: Sequence[str],
    lows: Sequence[float],
    middles: Sequence[float],
    highs: Sequence[float],
    texts: Sequence[str],
    *,
    colors: Sequence[str] | None = None,
    zero_line: bool = False,
    suffix: str = " triệu",
) -> go.Figure:
    """A dot for the middle value and a thick line for the range around it."""
    x_min, x_max = min(0, min(lows)), max(highs)
    pad = (x_max - x_min) * 0.24
    figure = _rows(labels, x_min - (pad / 6 if x_min < 0 else 0), x_max + pad)
    colors = colors or [BLUE] * len(labels)
    for index, label in enumerate(labels):
        y = index + 0.1
        _segment(figure, lows[index], highs[index], y, BAND, 8)
        _dot(figure, middles[index], y, colors[index], f"{label}: {texts[index]}")
        _note(figure, highs[index] + (x_max - x_min) * 0.025, y, texts[index])
        figure.layout.annotations[-1].bgcolor = SURFACE
    if zero_line:
        figure.add_shape(
            type="line",
            x0=0,
            x1=0,
            y0=-0.2,
            y1=len(labels) - 0.7,
            line={"color": INK, "width": 1.5},
        )
        _note(figure, 0, len(labels) - 0.5, "0 = không đổi", anchor="center", color=MUTED)
        figure.update_layout(height=len(labels) * ROW_HEIGHT + 28)
        figure.update_yaxes(range=[len(labels) - 0.3, -0.75])
    _value_axis(figure, suffix)
    return figure


def _value_axis(figure: go.Figure, suffix: str) -> None:
    """A labelled scale under a range chart, so both ends of a line can be read."""
    figure.update_xaxes(
        visible=True,
        nticks=5,
        tickangle=0,
        ticksuffix=suffix,
        # A unit such as "triệu" is written once; a percent sign belongs to every tick.
        showticksuffix="all" if suffix == "%" else "last",
    )
    figure.update_layout(height=figure.layout.height + 26, margin={"b": 26, "r": 16})


def pairs(
    labels: Sequence[str],
    firsts: Sequence[float],
    seconds: Sequence[float],
    texts: Sequence[str],
) -> go.Figure:
    """Two shares per row: grey for the reference, blue for the group being read."""
    figure = _rows(labels, 0, max(*firsts, *seconds) * 1.35 or 1)
    for index, label in enumerate(labels):
        y = index + 0.1
        first, second = firsts[index], seconds[index]
        _segment(figure, first, second, y, GRID, 4)
        _dot(figure, second, y, GREY, f"{label}, mọi tin: {second:.0%}")
        _dot(figure, first, y, BLUE, f"{label}, tin cho người mới: {first:.0%}")
        _note(figure, max(first, second) * 1.04 + 0.012, y, texts[index])
    return figure


def lines(
    years: Sequence[str],
    series: Sequence[tuple[str, Sequence[float], str]],
    texts: Sequence[Sequence[str]],
    *,
    height: int = 240,
    tick_format: str = ",.0f",
    intervals: Sequence[tuple[float, float]] | None = None,
) -> go.Figure:
    """Lines over years, from zero, with their values written at both ends.

    ``series`` is (name, values, colour). Intervals, when given, belong to the first one.
    """
    figure = _base(height)
    top = max(max(values) for _, values, _ in series)
    if intervals:
        top = max(top, max(high for _, high in intervals))
    end_values = [values[-1] for _, values, _ in series]
    for order, (name, values, color) in enumerate(series):
        error = None
        if intervals and order == 0:
            error = {
                "type": "data",
                "symmetric": False,
                "array": [high - v for (_, high), v in zip(intervals, values, strict=True)],
                "arrayminus": [v - low for (low, _), v in zip(intervals, values, strict=True)],
                "color": GREY,
                "thickness": 1.5,
                "width": 5,
            }
        figure.add_trace(
            go.Scatter(
                x=list(years),
                y=list(values),
                name=name,
                mode="lines+markers",
                line={"color": color, "width": 2.5},
                marker={"size": 9},
                error_y=error,
                hovertext=[f"{name}, {y}: {t}" for y, t in zip(years, texts[order], strict=True)],
                hoverinfo="text",
            )
        )
        # The higher series is labelled above its point and the lower one below it.
        above = values[-1] >= max(end_values)
        for position, anchor in ((0, "right"), (len(values) - 1, "left")):
            if position == 0 and order > 0 and abs(values[0] - series[0][1][0]) < top * 0.06:
                continue  # both series start on the same point: write it once
            figure.add_annotation(
                x=position,
                y=values[position],
                text=texts[order][position],
                showarrow=False,
                xanchor=anchor,
                xshift=-9 if anchor == "right" else 9,
                yshift=(9 if above else -9) if position else 0,
                font={"color": INK, "size": 13},
                bgcolor=SURFACE,
                borderpad=0,
            )
    figure.update_layout(margin={"l": 40, "b": 28})
    figure.update_xaxes(type="category", showgrid=False, range=[-0.8, len(years) - 0.35])
    figure.update_yaxes(range=[0, top * 1.18], nticks=5, tickformat=tick_format)
    if len(series) > 1:
        figure.update_layout(
            showlegend=True,
            legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
            margin={"t": 34},
        )
    return figure


def stacked_shares(
    rows: Sequence[str], series: Sequence[tuple[str, Sequence[float], str]]
) -> go.Figure:
    """One full-width bar per row, split into the shares of each series."""
    figure = _base(len(rows) * 36 + 70)
    for name, shares, color in series:
        figure.add_trace(
            go.Bar(
                x=list(shares),
                y=list(rows),
                name=name,
                orientation="h",
                marker={"color": color, "line": {"color": SURFACE, "width": 2}},
                text=[f"{s:.0%}" if s >= 0.1 else "" for s in shares],
                textposition="inside",
                insidetextanchor="middle",
                textangle=0,
                textfont={"color": "#ffffff", "size": 13},
                hovertext=[f"{name}, {r}: {s:.1%}" for r, s in zip(rows, shares, strict=True)],
                hoverinfo="text",
            )
        )
    figure.update_layout(
        barmode="stack",
        bargap=0.3,
        showlegend=True,
        legend={
            "orientation": "h",
            "y": 1.02,
            "yanchor": "bottom",
            "x": 0,
            "traceorder": "normal",
        },
        margin={"l": 44, "t": 34},
    )
    figure.update_xaxes(range=[0, 1], visible=False)
    figure.update_yaxes(type="category", autorange="reversed", showgrid=False)
    return figure
