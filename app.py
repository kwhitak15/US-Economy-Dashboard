import os
import tempfile
import threading
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from refresh_data import (
    SNAPSHOT_PATH,
    load_snapshot,
    refresh_data,
    save_snapshot,
)


# ── PAGE CONFIGURATION ─────────────────────────

st.set_page_config(
    page_title="U.S. Economy at a Glance",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# ── DESIGN SYSTEM ──────────────────────────────

st.markdown(
    """
    <style>
    [data-testid="stMainBlockContainer"],
    .block-container {
        width: 100% !important;
        max-width: none !important;
        box-sizing: border-box !important;
        padding-top: 6rem !important;
        padding-bottom: 3rem !important;
        padding-left: clamp(1rem, 2.8vw, 3rem) !important;
        padding-right: clamp(1rem, 2.8vw, 3rem) !important;
    }

    h1 {
        font-size: clamp(2rem, 3vw, 3rem) !important;
        font-weight: 750 !important;
        letter-spacing: -0.05em !important;
        line-height: 1.2 !important;
        padding-top: 0 !important;
        margin-bottom: 0 !important;
    }

    [data-testid="stVerticalBlock"] {
        gap: 0.75rem;
    }

    [data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 15px;
    }

    .subtitle {
        font-size: 1rem;
        line-height: 1.55;
        color: #52637A;
        margin-bottom: 0.35rem;
    }

    .st-key-controls {
        background: #FFFFFF;
        border-radius: 14px;
        box-shadow: 0 2px 8px rgba(23,36,58,0.035);
    }

    [class*="st-key-card_"],
    .st-key-linked_panel {
        background: #FFFFFF !important;
        color: #17243A;
        border-radius: 15px;
        box-shadow:
            0 2px 5px rgba(23,36,58,0.035),
            0 6px 18px rgba(23,36,58,0.035);
        transition: box-shadow 160ms ease;
    }

    [class*="st-key-card_"]:hover {
        box-shadow:
            0 3px 8px rgba(23,36,58,0.045),
            0 8px 24px rgba(23,36,58,0.055);
    }

    .indicator-heading {
        display: flex;
        align-items: center;
        gap: 9px;
    }

    .indicator-accent {
        height: 20px;
        width: 4px;
        border-radius: 3px;
        flex-shrink: 0;
    }

    .indicator-title {
        font-size: 1.19rem;
        font-weight: 680;
        letter-spacing: -0.025em;
        line-height: 1.3;
        color: #17243A;
    }

    .indicator-description {
        color: #52637A;
        font-size: 0.86rem;
        line-height: 1.5;
        margin-top: 0.45rem;
        min-height: 2.4em;
    }

    .indicator-period {
        color: #64748B;
        font-size: 0.76rem;
        margin-top: 0.25rem;
    }

    .indicator-value {
        color: #17243A;
        font-size: 2.35rem;
        line-height: 1.18;
        font-weight: 700;
        letter-spacing: -0.05em;
        font-variant-numeric: tabular-nums;
    }

    .indicator-change {
        color: #52637A;
        font-size: 0.8rem;
        margin-top: 0.35rem;
    }

    .metadata {
        font-size: 0.79rem;
        line-height: 1.55;
        color: #52637A;
    }

    .metadata a {
        color: #356A9A !important;
        text-decoration: none;
        font-weight: 550;
    }

    .metadata a:hover {
        text-decoration: underline;
        text-underline-offset: 3px;
    }

    .card-footer {
        border-top: 1px solid #EDF0F4;
        padding-top: 10px;
        margin-top: 2px;
    }

    .benchmark-note {
        font-size: 0.79rem;
        color: #52637A;
        margin-top: 5px;
    }

    .section-title {
        color: #17243A;
        font-size: 1.3rem;
        font-weight: 680;
        letter-spacing: -0.025em;
    }

    .stButton button,
    .stDownloadButton button {
        border-radius: 9px;
        font-weight: 550;
        transition:
            transform 150ms ease,
            background-color 150ms ease,
            border-color 150ms ease,
            box-shadow 150ms ease;
    }

    .stButton button:hover,
    .stDownloadButton button:hover {
        border-color: #208F80;
        box-shadow: 0 2px 6px rgba(32,143,128,0.12);
        transform: translateY(-1px);
    }

    .stButton button:active,
    .stDownloadButton button:active {
        transform: scale(0.98);
    }

    button:focus-visible {
        outline: 2px solid #208F80;
        outline-offset: 3px;
    }

    .comparison-grid {
        display: grid;
        grid-template-columns:
            repeat(auto-fit, minmax(min(100%,245px),1fr));
        gap: 12px;
        margin: 12px 0;
    }

    .comparison-card {
        background: #FFFFFF;
        color: #17243A;
        border: 1px solid #E1E7EE;
        border-radius: 12px;
        padding: 16px;
        min-width: 0;
        box-shadow: 0 2px 8px rgba(23,36,58,0.025);
    }

    .comparison-title {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 0.88rem;
        font-weight: 650;
        margin-bottom: 14px;
    }

    .indicator-dot {
        width: 8px;
        height: 8px;
        flex-shrink: 0;
        border-radius: 50%;
    }

    .comparison-values {
        display: grid;
        grid-template-columns: 1fr 20px 1fr;
        align-items: center;
        gap: 5px;
    }

    .comparison-number {
        font-size: 1.4rem;
        font-weight: 650;
        letter-spacing: -0.04em;
        font-variant-numeric: tabular-nums;
    }

    .comparison-period {
        font-size: 0.75rem;
        color: #64748B;
        margin-top: 4px;
    }

    .comparison-arrow {
        color: #8795A5;
        text-align: center;
    }

    .comparison-change {
        display: inline-block;
        color: #34465B;
        font-size: 0.82rem;
        font-weight: 650;
        padding: 5px 9px;
        margin-top: 13px;
        border-radius: 6px;
        background: #EDF1F5;
    }

    .methodology-grid {
        display: grid;
        grid-template-columns:
            repeat(auto-fit,minmax(min(100%,280px),1fr));
        gap: 12px;
        margin: 8px 0 16px;
    }

    .methodology-card {
        padding: 14px;
        background: #FFFFFF;
        border: 1px solid #E1E7EE;
        border-radius: 10px;
    }

    .methodology-title {
        color: #17243A;
        font-weight: 650;
        font-size: 0.9rem;
        margin-bottom: 6px;
    }

    .methodology-text {
        color: #52637A;
        font-size: 0.84rem;
        line-height: 1.55;
    }

    .modebar,
    .modebar-container {
        display: none !important;
    }

    @media (max-width:700px) {
        [data-testid="stMainBlockContainer"],
        .block-container {
            padding-top: 5.5rem !important;
            padding-left: 1rem !important;
            padding-right: 1rem !important;
        }

        .indicator-description {
            min-height: 0;
        }

        .comparison-grid {
            grid-template-columns: 1fr;
        }

        .indicator-value {
            font-size: 2rem;
        }
    }

    @media (prefers-reduced-motion: reduce) {
        * {
            transition: none !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ── INDICATOR DEFINITIONS ──────────────────────

INDICATORS = {
    "gdp": {
        "title": "Economic Growth",
        "description": (
            "How fast the economy is growing, "
            "adjusted for inflation."
        ),
        "series": "A191RL1Q225SBEA",
        "source": "BEA",
        "frequency": "Quarterly",
        "units": "Annualized quarterly growth (%)",
        "short_units": "Annualized growth %",
        "color": "#347FC4",
        "tint": "#F5F9FE",
        "reference": 0,
        "method": (
            "Real GDP growth from the previous quarter, "
            "expressed at an annualized rate."
        ),
    },
    "inflation": {
        "title": "Core Inflation",
        "description": (
            "How quickly prices are rising, "
            "excluding food and energy."
        ),
        "series": "PCEPILFE",
        "source": "BEA",
        "frequency": "Monthly",
        "units": "Year-over-year change (%)",
        "short_units": "Year-over-year %",
        "color": "#BC7C24",
        "tint": "#FCF9F3",
        "reference": None,
        "method": (
            "Percentage change in the Core PCE price "
            "index compared with the same month one year earlier."
        ),
    },
    "fed_rate": {
        "title": "Fed Interest Rate",
        "description": (
            "The Fed's key interest rate. Higher rates "
            "generally slow economic activity."
        ),
        "series": "FEDFUNDS",
        "source": "Federal Reserve",
        "frequency": "Monthly",
        "units": "Monthly average effective rate (%)",
        "short_units": "Effective rate %",
        "color": "#8465C4",
        "tint": "#F8F6FC",
        "reference": None,
        "method": (
            "Monthly average of the effective "
            "federal funds rate."
        ),
    },
    "unemployment": {
        "title": "Unemployment",
        "description": (
            "The share of the labor force without "
            "a job and actively looking for work."
        ),
        "series": "UNRATE",
        "source": "BLS",
        "frequency": "Monthly",
        "units": "Seasonally adjusted rate (%)",
        "short_units": "Unemployment %",
        "color": "#C9666D",
        "tint": "#FDF7F7",
        "reference": None,
        "method": (
            "Monthly unemployment rate, "
            "adjusted for seasonal patterns."
        ),
    },
    "dollar": {
        "title": "Real Dollar Strength",
        "description": (
            "The dollar's value against trading-partner "
            "currencies, adjusted for relative prices."
        ),
        "series": "RNUSBIS",
        "source": "BIS",
        "frequency": "Monthly",
        "units": "Real index · 30-year average = 100",
        "short_units": "Real index",
        "color": "#138D80",
        "tint": "#F2FAF8",
        "reference": 100,
        "method": (
            "BIS real narrow effective exchange rate, "
            "rebased to its latest 30-year average."
        ),
    },
}

ORDER = list(INDICATORS)
RANGES = ["1Y", "5Y", "10Y", "20Y", "All"]

MANUAL_SNAPSHOT = (
    Path(tempfile.gettempdir())
    / "us_economy_dashboard_snapshot.json"
)


# ── DATA LOADING AND REFRESH ───────────────────

@st.cache_resource
def refresh_lock():
    return threading.Lock()


def make_frame(rows):
    frame = pd.DataFrame(rows)
    frame["date"] = pd.to_datetime(frame["date"])
    frame["value"] = pd.to_numeric(
        frame["value"], errors="raise"
    )
    return frame.sort_values("date").reset_index(drop=True)


def latest_snapshot():
    candidates = []
    required = ORDER + ["recession", "core_pce_index"]

    for path in (SNAPSHOT_PATH, MANUAL_SNAPSHOT):
        try:
            if not path.exists():
                continue

            candidate = load_snapshot(path)

            if not all(
                candidate["series"].get(key)
                for key in required
            ):
                continue

            timestamp = pd.Timestamp(
                candidate["last_successful_refresh"]
            )

            if timestamp.tzinfo is None:
                continue

            candidates.append(candidate)

        except (OSError, ValueError, KeyError, TypeError):
            continue

    if not candidates:
        raise RuntimeError("No valid snapshot available.")

    return max(
        candidates,
        key=lambda item: pd.Timestamp(
            item["last_successful_refresh"]
        ),
    )


def get_api_key():
    key = os.getenv("FRED_API_KEY")

    if not key:
        try:
            key = st.secrets.get("FRED_API_KEY")
        except Exception:
            key = None

    return key


def run_manual_refresh():
    key = get_api_key()

    if not key:
        raise RuntimeError("Manual refresh is not configured.")

    with refresh_lock():
        previous = latest_snapshot()

        elapsed = (
            pd.Timestamp.now(tz="UTC")
            - pd.Timestamp(
                previous["last_successful_refresh"]
            )
        ).total_seconds()

        if elapsed < 60:
            return False

        save_snapshot(previous, MANUAL_SNAPSHOT)

        refresh_data(
            api_key=key,
            path=MANUAL_SNAPSHOT,
        )

    return True


def metadata(text):
    st.markdown(
        f'<div class="metadata">{text}</div>',
        unsafe_allow_html=True,
    )


# ── HEADER ─────────────────────────────────────

st.title("U.S. Economy at a Glance")

st.markdown(
    """
    <div class="subtitle">
    What do key economic and financial indicators reveal
    about the U.S. economy and the strength of the U.S. dollar?
    </div>
    """,
    unsafe_allow_html=True,
)

try:
    snapshot = latest_snapshot()
except RuntimeError:
    st.error("Economic data are temporarily unavailable.")
    st.stop()

status_col, refresh_col = st.columns(
    [6, 1], vertical_alignment="center"
)

with refresh_col:
    refresh_clicked = st.button(
        "↻ Refresh data",
        use_container_width=True,
        help="Retrieve the latest available observations.",
    )

if refresh_clicked:
    try:
        with st.spinner("Checking for updates…"):
            refreshed = run_manual_refresh()

        snapshot = latest_snapshot()

        if refreshed:
            st.toast("Data refreshed successfully.")
        else:
            st.toast("Data were refreshed within the last minute.")

    except Exception:
        st.warning(
            "Refresh unavailable. Showing the last "
            "successful dataset."
        )

refresh_time = pd.Timestamp(
    snapshot["last_successful_refresh"]
).tz_convert("UTC")

with status_col:
    metadata(
        "Last successful refresh: "
        + refresh_time.strftime("%b %d, %Y · %H:%M UTC")
        + " · Automatic daily updates"
    )


# ── DATA PREPARATION ──────────────────────────

raw_frames = {
    key: make_frame(snapshot["series"][key])
    for key in ORDER
}

frames = {
    key: frame.copy()
    for key, frame in raw_frames.items()
}

core_pce_index = make_frame(
    snapshot["series"]["core_pce_index"]
)

# Rebase the BIS index using its latest 360 calendar
# months. The benchmark is independent of the viewing range.

dollar_raw = raw_frames["dollar"].set_index("date")["value"]

benchmark_end = dollar_raw.index.max()

benchmark_dates = pd.date_range(
    end=benchmark_end,
    periods=360,
    freq="MS",
)

benchmark_values = dollar_raw.reindex(benchmark_dates)

if benchmark_values.isna().any():
    st.error(
        "A complete 30-year dollar benchmark "
        "is not currently available."
    )
    st.stop()

benchmark = float(benchmark_values.mean())

if benchmark <= 0:
    st.error("Invalid dollar benchmark.")
    st.stop()

benchmark_label = (
    benchmark_dates.min().strftime("%b %Y")
    + " – "
    + benchmark_end.strftime("%b %Y")
)

frames["dollar"]["value"] = (
    raw_frames["dollar"]["value"]
    / benchmark
    * 100
)

earliest = max(
    frame["date"].min()
    for frame in frames.values()
)

latest = max(
    frame["date"].max()
    for frame in frames.values()
)

min_date = earliest.date()
max_date = latest.to_period("M").end_time.date()

default_start = max(
    earliest,
    latest - pd.DateOffset(years=5),
).date()

default_end = latest.date()


# ── GLOBAL CONTROLS ────────────────────────────

if "time_range" not in st.session_state:
    requested = st.query_params.get("range", "5Y")
    st.session_state.time_range = (
        requested if requested in RANGES else "5Y"
    )

if st.session_state.time_range not in RANGES:
    st.session_state.time_range = "5Y"

if st.session_state.get("dashboard_view") not in [
    "Overview", "Linked charts"
]:
    st.session_state.dashboard_view = "Overview"

if "recessions" not in st.session_state:
    st.session_state.recessions = False


def reset_controls():
    st.session_state.time_range = "5Y"
    st.session_state.dashboard_view = "Overview"
    st.session_state.recessions = False
    st.session_state.compare_first = default_start
    st.session_state.compare_second = default_end


def keep_range_selected():
    if st.session_state.time_range is None:
        st.session_state.time_range = "5Y"


def keep_view_selected():
    if st.session_state.dashboard_view is None:
        st.session_state.dashboard_view = "Overview"


with st.container(border=True, key="controls"):

    range_col, view_col, recession_col, reset_col = st.columns(
        [3, 2.3, 1.8, 1],
        vertical_alignment="bottom",
    )

    with range_col:
        selected_range = st.segmented_control(
            "Time range",
            RANGES,
            key="time_range",
            on_change=keep_range_selected,
        ) or "5Y"

    with view_col:
        view = st.segmented_control(
            "Chart view",
            ["Overview", "Linked charts"],
            key="dashboard_view",
            on_change=keep_view_selected,
        ) or "Overview"

    with recession_col:
        show_recessions = st.toggle(
            "Highlight recessions",
            key="recessions",
        )

    with reset_col:
        st.button(
            "Reset view",
            on_click=reset_controls,
            use_container_width=True,
        )

    end = latest

    if selected_range == "All":
        start = earliest
    else:
        start = max(
            earliest,
            latest - pd.DateOffset(
                years=int(selected_range[:-1])
            ),
        )

    metadata(
        start.strftime("%b %Y")
        + " – "
        + end.strftime("%b %Y")
        + " · Applies to all charts"
    )

query = {"range": selected_range}

if st.query_params.to_dict() != query:
    st.query_params.from_dict(query)

selected_frames = {
    key: frame[frame["date"].between(start, end)].copy()
    for key, frame in frames.items()
}


# ── FORMATTING ─────────────────────────────────

def period_label(key, value):
    date = pd.Timestamp(value)

    if key == "gdp":
        return f"Q{date.quarter} {date.year}"

    return date.strftime("%b %Y")


def format_value(key, value):
    if key == "dollar":
        return f"{value:,.2f}"

    return f"{value:,.2f}%"


def format_change(key, previous, current):
    if key == "dollar":
        return f"{(current / previous - 1) * 100:+.2f}%"

    return f"{current - previous:+.2f} pp"


# ── RECESSION PERIODS ──────────────────────────

recession_frame = make_frame(
    snapshot["series"]["recession"]
)


def recession_intervals(frame):
    intervals = []
    beginning = None

    for row in frame.itertuples():
        if row.value == 1 and beginning is None:
            beginning = row.date

        elif row.value == 0 and beginning is not None:
            intervals.append((beginning, row.date))
            beginning = None

    if beginning is not None:
        intervals.append((
            beginning,
            frame["date"].max() + pd.DateOffset(months=1),
        ))

    return intervals


RECESSIONS = recession_intervals(recession_frame)


def shade_recessions(fig, bands=None):
    if not show_recessions:
        return

    if bands is None:
        bands = [(0, 1)]

    for left, right in RECESSIONS:
        if right > start and left < end:
            for bottom, top in bands:
                fig.add_shape(
                    type="rect",
                    xref="x",
                    yref="paper",
                    x0=max(left, start),
                    x1=min(right, end),
                    y0=bottom,
                    y1=top,
                    fillcolor="rgba(100,116,139,0.16)",
                    line_width=0,
                    layer="below",
                )


# ── CHART DESIGN ───────────────────────────────

CHART_CONFIG = {
    "displayModeBar": False,
    "displaylogo": False,
    "responsive": True,
    "scrollZoom": False,
    "doubleClick": False,
    "showTips": False,
}


def chart_trace(key, frame, yaxis="y", linked=False):
    info = INDICATORS[key]

    # Retain missing observations as gaps.
    frequency = "QS-JAN" if key == "gdp" else "MS"

    if not frame.empty:
        dates = pd.date_range(
            frame["date"].min(),
            frame["date"].max(),
            freq=frequency,
        )

        frame = (
            frame.set_index("date")
            .reindex(dates)
            .rename_axis("date")
            .reset_index()
        )

    labels = [
        period_label(key, date)
        for date in frame["date"]
    ]

    suffix = "" if key == "dollar" else "%"

    if linked:
        hover = (
            "<b>" + info["title"] + "</b>: "
            "%{y:.2f}" + suffix
            + " · %{customdata}<extra></extra>"
        )
    else:
        hover = (
            "%{customdata}<br>"
            "<b>%{y:.2f}" + suffix
            + "</b><extra></extra>"
        )

    return go.Scatter(
        x=frame["date"],
        y=frame["value"],
        customdata=labels,
        xaxis="x",
        yaxis=yaxis,
        name=info["title"],
        mode=(
            "lines+markers"
            if len(frame) <= 24
            else "lines"
        ),
        line=dict(
            color=info["color"],
            width=2.5,
            shape="linear",
        ),
        marker=dict(size=4),
        connectgaps=False,
        hovertemplate=hover,
    )


def y_axis_range(key, frame):
    reference = INDICATORS[key]["reference"]

    if reference is None or frame.empty:
        return None

    lower = min(frame["value"].min(), reference)
    upper = max(frame["value"].max(), reference)

    padding = max((upper - lower) * 0.07, 0.1)

    return [lower - padding, upper + padding]


def base_layout(fig, height, linked=False):
    years = (end - start).days / 365.25

    tick_format = "%Y" if years >= 10 else "%b %Y"

    fig.update_layout(
        height=height,
        margin=dict(
            l=16,
            r=20,
            t=45 if linked else 15,
            b=35,
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Arial, sans-serif",
            color="#52637A",
            size=12,
        ),
        showlegend=False,
        hovermode="x unified" if linked else "closest",
        hoverdistance=45,
        dragmode=False,
        hoverlabel=dict(
            bgcolor="#FFFFFF",
            bordercolor="#B8C5D3",
            font=dict(
                family="Arial, sans-serif",
                color="#17243A",
                size=13,
            ),
            align="left",
            namelength=-1,
        ),
    )

    fig.update_xaxes(
        type="date",
        range=[start, end],
        fixedrange=True,
        showgrid=False,
        showspikes=True,
        spikemode="across",
        spikesnap="data",
        spikecolor="#64748B",
        spikedash="dot",
        spikethickness=1,
        nticks=7,
        tickformat=tick_format,
        hoverformat="%b %Y",
        tickfont=dict(size=12, color="#52637A"),
        automargin=True,
    )

    fig.update_yaxes(
        fixedrange=True,
        zeroline=False,
        automargin=True,
        nticks=5,
        showline=False,
        gridcolor="#E6EBF1",
        tickfont=dict(size=12, color="#52637A"),
    )

    return fig


def add_reference_line(fig, key, axis="y"):
    reference = INDICATORS[key]["reference"]

    if reference is None:
        return

    # Dollar benchmark receives greater visual emphasis.
    # No annotation or label is added to the line.

    dollar = key == "dollar"

    fig.add_shape(
        type="line",
        xref="paper",
        yref=axis,
        x0=0,
        x1=1,
        y0=reference,
        y1=reference,
        line=dict(
            color="#475569" if dollar else "#9AA8B8",
            dash="dash" if dollar else "dot",
            width=2.2 if dollar else 1.1,
        ),
        layer="above" if dollar else "below",
    )


def individual_chart(key, frame):
    fig = go.Figure(chart_trace(key, frame))

    base_layout(
        fig,
        height=315 if key == "dollar" else 245,
    )

    fig.update_yaxes(
        ticksuffix="" if key == "dollar" else "%"
    )

    axis_range = y_axis_range(key, frame)

    if axis_range is not None:
        fig.update_yaxes(range=axis_range)

    shade_recessions(fig)
    add_reference_line(fig, key)

    return fig


def source_metadata(key):
    info = INDICATORS[key]

    latest_period = period_label(
        key, frames[key].iloc[-1]["date"]
    )

    metadata(
        f'{info["units"]} · {info["frequency"]} · '
        f'<a href="https://fred.stlouisfed.org/series/'
        f'{info["series"]}" target="_blank" '
        f'rel="noopener noreferrer">'
        f'{info["source"]}</a>'
        f' · Latest observation: {latest_period}'
    )


# ── OVERVIEW CARDS ─────────────────────────────

def render_card(key):
    info = INDICATORS[key]
    frame = selected_frames[key]
    full_frame = frames[key]

    with st.container(border=True, key=f"card_{key}"):

        st.markdown(
            f'<div class="indicator-heading">'
            f'<span class="indicator-accent" '
            f'style="background:{info["color"]}"></span>'
            f'<div class="indicator-title">'
            f'{info["title"]}</div></div>'
            f'<div class="indicator-description">'
            f'{info["description"]}</div>',
            unsafe_allow_html=True,
        )

        if frame.empty:
            st.info("No observations within this period.")

        else:
            current = frame.iloc[-1]

            period = period_label(key, current["date"])
            value = format_value(key, current["value"])

            earlier = full_frame[
                full_frame["date"] < current["date"]
            ]

            change = ""

            if not earlier.empty:
                previous = earlier.iloc[-1]

                change = (
                    format_change(
                        key,
                        previous["value"],
                        current["value"],
                    )
                    + " vs. previous observation"
                )

            st.markdown(
                f'<div class="indicator-period">'
                f'Latest in view · {period}</div>'
                f'<div class="indicator-value">{value}</div>'
                f'<div class="indicator-change">{change}</div>',
                unsafe_allow_html=True,
            )

            st.plotly_chart(
                individual_chart(key, frame),
                use_container_width=True,
                theme=None,
                config=CHART_CONFIG,
                key=f"chart_{key}",
            )

        st.markdown(
            '<div class="card-footer"></div>',
            unsafe_allow_html=True,
        )

        source_metadata(key)

        if key == "dollar":
            st.markdown(
                f'<div class="benchmark-note">'
                f'100 = average real dollar strength over '
                f'{benchmark_label}. Higher means stronger.'
                f'</div>',
                unsafe_allow_html=True,
            )


# ── LINKED CHARTS ──────────────────────────────

def linked_figure():
    fig = go.Figure()

    # A shared horizontal axis preserves synchronized
    # hovering without custom JavaScript.

    gap = 0.077
    band = (1 - gap * (len(ORDER) - 1)) / len(ORDER)
    bands = []

    years = (end - start).days / 365.25
    date_format = "%Y" if years >= 10 else "%b %Y"

    tick_dates = pd.date_range(
        start=start,
        end=end,
        periods=5,
    )

    for index, key in enumerate(ORDER):
        axis = "y" if index == 0 else f"y{index + 1}"

        layout_axis = (
            "yaxis" if index == 0
            else f"yaxis{index + 1}"
        )

        top = 1 - index * (band + gap)
        bottom = max(0, top - band)

        bands.append((bottom, top))

        info = INDICATORS[key]
        frame = selected_frames[key]

        # A very subtle tinted background separates
        # the five linked indicator panels.

        fig.add_shape(
            type="rect",
            xref="paper",
            yref="paper",
            x0=0,
            x1=1,
            y0=bottom,
            y1=top,
            fillcolor=info["tint"],
            line_width=0,
            layer="below",
        )

        fig.add_trace(
            chart_trace(
                key,
                frame,
                yaxis=axis,
                linked=True,
            )
        )

        axis_settings = dict(
            domain=[bottom, top],
            anchor="x",
            fixedrange=True,
            zeroline=False,
            nticks=4,
            ticksuffix="" if key == "dollar" else "%",
            automargin=True,
        )

        axis_range = y_axis_range(key, frame)

        if axis_range is not None:
            axis_settings["range"] = axis_range

        fig.update_layout({
            layout_axis: axis_settings
        })

        latest_period = period_label(
            key,
            frames[key].iloc[-1]["date"],
        )

        # Panel heading and compact source information.

        fig.add_annotation(
            x=0,
            y=top,
            xref="paper",
            yref="paper",
            text=f"<b>{info['title']}</b>",
            showarrow=False,
            xanchor="left",
            yanchor="bottom",
            yshift=7,
            font=dict(
                size=14,
                color=info["color"],
            ),
        )

        fig.add_annotation(
            x=1,
            y=top,
            xref="paper",
            yref="paper",
            text=(
                f"{info['short_units']} · "
                f"{info['source']} · "
                f"{latest_period}"
            ),
            showarrow=False,
            xanchor="right",
            yanchor="bottom",
            yshift=7,
            font=dict(
                size=10,
                color="#64748B",
            ),
        )

        # Repeat date labels beneath the upper four
        # panels while maintaining one shared x-axis.

        if index < len(ORDER) - 1:
            for tick_index, tick in enumerate(tick_dates):
                anchor = "center"

                if tick_index == 0:
                    anchor = "left"
                elif tick_index == len(tick_dates) - 1:
                    anchor = "right"

                fig.add_annotation(
                    x=tick,
                    y=bottom,
                    xref="x",
                    yref="paper",
                    text=tick.strftime(date_format),
                    showarrow=False,
                    xanchor=anchor,
                    yanchor="top",
                    yshift=-5,
                    font=dict(
                        size=10,
                        color="#64748B",
                    ),
                )

    base_layout(
        fig,
        height=890,
        linked=True,
    )

    fig.update_layout(
        hoversubplots="axis",
        hovermode="x unified",
    )

    fig.update_xaxes(
        anchor="y5",
        domain=[0, 1],
        tickmode="array",
        tickvals=list(tick_dates),
        ticktext=[
            tick.strftime(date_format)
            for tick in tick_dates
        ],
    )

    shade_recessions(fig, bands=bands)

    for index, key in enumerate(ORDER):
        axis = "y" if index == 0 else f"y{index + 1}"
        add_reference_line(fig, key, axis=axis)

    return fig


# ── MAIN DASHBOARD ─────────────────────────────

if view == "Overview":

    left, right = st.columns(2)

    with left:
        render_card("gdp")

    with right:
        render_card("inflation")

    left, right = st.columns(2)

    with left:
        render_card("fed_rate")

    with right:
        render_card("unemployment")

    render_card("dollar")

else:

    with st.container(border=True, key="linked_panel"):

        st.markdown(
            '<div class="section-title">Explore together</div>',
            unsafe_allow_html=True,
        )

        metadata(
            "Hover to explore the five indicators together. "
            "Tooltips identify actual observation periods."
        )

        st.plotly_chart(
            linked_figure(),
            use_container_width=True,
            theme=None,
            config=CHART_CONFIG,
            key="linked_charts",
        )

        metadata(
            f"Dollar benchmark: "
            f"{benchmark_label} = 100."
        )

        with st.expander("Chart sources & details"):
            for key in ORDER:
                st.markdown(
                    f"**{INDICATORS[key]['title']}**"
                )
                source_metadata(key)

if show_recessions:
    metadata(
        'Shaded areas indicate NBER recession periods · '
        '<a href="https://fred.stlouisfed.org/series/USREC" '
        'target="_blank" rel="noopener noreferrer">'
        'Recession data</a>'
    )


# ── DATE COMPARISON ────────────────────────────

with st.expander("Compare two dates", expanded=False):

    metadata(
        "Choose two months to see how economic "
        "conditions changed."
    )

    if "compare_first" not in st.session_state:
        st.session_state.compare_first = start.date()

    if "compare_second" not in st.session_state:
        st.session_state.compare_second = end.date()

    for key in ("compare_first", "compare_second"):
        st.session_state[key] = max(
            min_date,
            min(max_date, st.session_state[key]),
        )

    first_col, second_col = st.columns(2)

    with first_col:
        first_date = st.date_input(
            "From",
            min_value=min_date,
            max_value=max_date,
            key="compare_first",
        )

    with second_col:
        second_date = st.date_input(
            "To",
            min_value=min_date,
            max_value=max_date,
            key="compare_second",
        )

    first_month = pd.Timestamp(
        first_date
    ).to_period("M").start_time

    second_month = pd.Timestamp(
        second_date
    ).to_period("M").start_time

    if first_month > second_month:
        st.warning("Choose the earlier month first.")

    else:
        cards = []

        for key in ORDER:
            frame = frames[key]
            info = INDICATORS[key]

            first = frame[frame["date"] <= first_month]
            second = frame[frame["date"] <= second_month]

            heading = (
                '<div class="comparison-title">'
                f'<span class="indicator-dot" '
                f'style="background:{info["color"]}"></span>'
                f'{info["title"]}'
                '</div>'
            )

            if first.empty or second.empty:
                cards.append(
                    '<div class="comparison-card">'
                    + heading
                    + '<div class="metadata">'
                    'No comparable observations.</div></div>'
                )
                continue

            old = first.iloc[-1]
            new = second.iloc[-1]

            old_value = format_value(key, old["value"])
            new_value = format_value(key, new["value"])

            old_period = period_label(key, old["date"])
            new_period = period_label(key, new["date"])

            change = format_change(
                key, old["value"], new["value"]
            )

            cards.append(
                '<div class="comparison-card">'
                + heading
                + '<div class="comparison-values">'
                + '<div>'
                + f'<div class="comparison-number">{old_value}</div>'
                + f'<div class="comparison-period">{old_period}</div>'
                + '</div>'
                + '<div class="comparison-arrow">→</div>'
                + '<div>'
                + f'<div class="comparison-number">{new_value}</div>'
                + f'<div class="comparison-period">{new_period}</div>'
                + '</div>'
                + '</div>'
                + f'<div class="comparison-change">{change}</div>'
                + '</div>'
            )

        st.markdown(
            '<div class="comparison-grid">'
            + "".join(cards)
            + '</div>',
            unsafe_allow_html=True,
        )

        metadata(
            "pp = percentage points. Dollar changes are percentages."
        )

        metadata(
            "Values use the latest available observation period "
            "starting in or before each selected month. "
            "Dates describe observation periods, not release dates."
        )


# ── DATA EXPORT ────────────────────────────────

export_frames = []

for key in ORDER:
    info = INDICATORS[key]
    frame = selected_frames[key].copy()

    if key == "inflation":
        original = core_pce_index.set_index("date")["value"]
        published_units = "Core PCE price index"

        frame["prior_year_price_index"] = (
            frame["date"] - pd.DateOffset(years=1)
        ).map(original)

    elif key == "dollar":
        original = raw_frames[key].set_index("date")["value"]
        published_units = "BIS real index (2020 = 100)"

    else:
        original = raw_frames[key].set_index("date")["value"]
        published_units = info["units"]

    frame["published_value"] = frame["date"].map(original)
    frame["published_units"] = published_units
    frame["indicator"] = info["title"]
    frame["series_id"] = info["series"]
    frame["units"] = info["units"]
    frame["frequency"] = info["frequency"]
    frame["source"] = info["source"]

    frame["benchmark_raw_mean"] = (
        benchmark if key == "dollar" else None
    )

    frame["benchmark_period"] = (
        benchmark_label if key == "dollar" else ""
    )

    frame["last_successful_refresh"] = (
        snapshot["last_successful_refresh"]
    )

    export_frames.append(frame)

export_data = pd.concat(
    export_frames,
    ignore_index=True,
)

export_data["date"] = export_data["date"].dt.strftime(
    "%Y-%m-%d"
)

st.divider()

st.download_button(
    "Download data (CSV)",
    data=export_data.to_csv(index=False).encode("utf-8"),
    file_name="us_economic_indicators.csv",
    mime="text/csv",
)


# ── DATA SOURCES AND METHODOLOGY ────────────────

with st.expander("Data sources & methodology"):

    method_cards = []

    for key in ORDER:
        info = INDICATORS[key]

        method_cards.append(
            '<div class="methodology-card">'
            f'<div class="methodology-title">'
            f'{info["title"]}</div>'
            f'<div class="methodology-text">'
            f'{info["method"]}</div>'
            f'<div class="metadata" style="margin-top:8px">'
            f'<a href="https://fred.stlouisfed.org/series/'
            f'{info["series"]}" target="_blank" '
            f'rel="noopener noreferrer">'
            f'{info["source"]} · {info["series"]}</a>'
            f'</div></div>'
        )

    st.markdown(
        '<div class="methodology-grid">'
        + "".join(method_cards)
        + '</div>',
        unsafe_allow_html=True,
    )

    st.markdown("**Real dollar benchmark**")

    metadata(
        f"Benchmark period: {benchmark_label}<br>"
        f"Original BIS average: {benchmark:.4f}<br>"
        "Calculation: original index ÷ benchmark × 100"
    )

    metadata(
        "Above 100 means stronger than the historical "
        "average; below 100 means weaker. This is a "
        "historical reference, not an estimate of fair value."
    )

    metadata(
        "The benchmark updates with new monthly observations, "
        "not when the chart range changes. Original BIS values "
        "are preserved in the CSV download."
    )

    st.markdown("**Coverage & updates**")

    metadata(
        "Common history begins in 1964. GDP is quarterly; "
        "the remaining indicators are monthly. Missing "
        "observations are not interpolated."
    )

    metadata(
        "Data are retrieved through FRED daily at 13:00 UTC. "
        "Manual refresh is also available. Failed updates "
        "preserve the previous successful dataset."
    )

    st.markdown("**Limitations**")

    metadata(
        "Economic data are subject to publication delays "
        "and revisions. The BIS narrow index covers a "
        "limited basket of trading partners. Historical "
        "relationships do not establish causation."
    )

    st.markdown("**Original data providers**")

    metadata(
        '<a href="https://apps.bea.gov/iTable/" '
        'target="_blank">BEA</a> · '
        '<a href="https://www.federalreserve.gov/releases/h15/" '
        'target="_blank">Federal Reserve</a> · '
        '<a href="https://data.bls.gov/timeseries/LNS14000000" '
        'target="_blank">BLS</a> · '
        '<a href="https://data.bis.org/topics/EER" '
        'target="_blank">BIS</a> · '
        '<a href="https://fred.stlouisfed.org/" '
        'target="_blank">FRED</a>'
    )

metadata(
    "U.S. Economy at a Glance · Economic data from official sources"
)
