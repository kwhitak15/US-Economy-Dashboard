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

st.set_page_config(
    page_title="U.S. Economy at a Glance",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Theme and design ───────────────────────────

try:
    DARK = st.context.theme.type == "dark"
except AttributeError:
    DARK = False

THEME = {
    "text": "#F1F5F9" if DARK else "#17243A",
    "muted": "#A5B0BF" if DARK else "#64748B",
    "card": "#1C2430" if DARK else "#FFFFFF",
    "border": "#354151" if DARK else "#E0E6ED",
    "grid": "rgba(160,175,195,0.13)" if DARK
            else "rgba(70,90,120,0.10)",
    "tooltip": "#263344" if DARK else "#FFFFFF",
    "reference": "#8995A5" if DARK else "#94A3B8",
    "accent": "#58C5B5" if DARK else "#167D72",
}

st.markdown(
    f"""
    <style>
    .block-container {{
        max-width: 1400px;
        padding: 1.6rem 2rem 3rem;
    }}

    .dashboard-title {{
        font-size: clamp(1.9rem, 3.6vw, 3rem);
        font-weight: 750;
        letter-spacing: -0.055em;
        line-height: 1.12;
        margin: 0 0 0.55rem;
        color: {THEME["text"]};
    }}

    .dashboard-subtitle {{
        font-size: 0.98rem;
        line-height: 1.55;
        color: {THEME["muted"]};
        max-width: 950px;
        margin-bottom: 0.5rem;
    }}

    [data-testid="stVerticalBlock"] {{
        gap: 0.65rem;
    }}

    [data-testid="stVerticalBlockBorderWrapper"],
    [class*="st-key-card_"] {{
        border-radius: 14px;
        background-color: {THEME["card"]};
    }}

    [data-testid="stVerticalBlockBorderWrapper"] {{
        border-color: {THEME["border"]};
    }}

    .indicator-title {{
        font-size: 1.12rem;
        font-weight: 650;
        letter-spacing: -0.025em;
        margin: 0;
        color: {THEME["text"]};
    }}

    .indicator-description {{
        font-size: 0.83rem;
        line-height: 1.45;
        color: {THEME["muted"]};
        margin-top: 0.28rem;
        min-height: 2.4em;
    }}

    .indicator-value {{
        font-size: 2rem;
        font-weight: 700;
        letter-spacing: -0.055em;
        font-variant-numeric: tabular-nums;
        line-height: 1.2;
        color: {THEME["text"]};
    }}

    .indicator-period {{
        color: {THEME["muted"]};
        font-size: 0.75rem;
        margin-top: 0.55rem;
    }}

    .indicator-change {{
        font-size: 0.78rem;
        color: {THEME["muted"]};
        margin-top: 0.2rem;
    }}

    .stButton button,
    .stDownloadButton button {{
        border-radius: 9px;
        font-weight: 550;
        transition: background 150ms ease,
                    transform 150ms ease,
                    border-color 150ms ease;
    }}

    .stButton button:hover,
    .stDownloadButton button:hover {{
        border-color: {THEME["accent"]};
        transform: translateY(-1px);
    }}

    .stButton button:active,
    .stDownloadButton button:active {{
        transform: scale(0.98);
    }}

    button:focus-visible {{
        outline: 2px solid {THEME["accent"]};
        outline-offset: 3px;
    }}

    [data-testid="stCaptionContainer"] p {{
        color: {THEME["muted"]};
        line-height: 1.45;
        font-size: 0.78rem;
    }}

    .comparison-row {{
        display: grid;
        grid-template-columns:
            minmax(130px, 1.3fr)
            minmax(85px, 1fr)
            24px
            minmax(85px, 1fr)
            minmax(80px, 0.8fr);
        align-items: center;
        gap: 12px;
        padding: 15px 2px;
        border-bottom: 1px solid {THEME["border"]};
    }}

    .comparison-name {{
        color: {THEME["text"]};
        font-size: 0.9rem;
        font-weight: 600;
    }}

    .comparison-number {{
        font-size: 1.1rem;
        font-weight: 650;
        color: {THEME["text"]};
        font-variant-numeric: tabular-nums;
    }}

    .comparison-period {{
        font-size: 0.72rem;
        color: {THEME["muted"]};
    }}

    .comparison-arrow {{
        color: {THEME["muted"]};
        text-align: center;
    }}

    .comparison-change {{
        font-size: 0.9rem;
        font-weight: 650;
        text-align: right;
        color: {THEME["text"]};
        font-variant-numeric: tabular-nums;
    }}

    @media (max-width: 700px) {{
        .block-container {{
            padding: 1rem;
        }}

        .comparison-row {{
            grid-template-columns: 1fr 22px 1fr 1fr;
            gap: 7px;
        }}

        .comparison-name {{
            grid-column: 1 / -1;
        }}

        .comparison-number {{
            font-size: 1rem;
        }}

        .indicator-description {{
            min-height: 0;
        }}
    }}

    @media (prefers-reduced-motion: reduce) {{
        * {{ transition: none !important; }}
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Indicator definitions ──────────────────────

INDICATORS = {
    "gdp": {
        "title": "Economic Growth",
        "description": "How fast the economy is growing, adjusted for inflation.",
        "series": "A191RL1Q225SBEA",
        "source": "BEA",
        "frequency": "Quarterly",
        "units": "Annualized quarterly growth (%)",
        "color": "#70A9E5" if DARK else "#3979BC",
        "reference": 0,
    },
    "inflation": {
        "title": "Core Inflation",
        "description": "How quickly prices are rising, excluding food and energy.",
        "series": "PCEPILFE",
        "source": "BEA",
        "frequency": "Monthly",
        "units": "Year-over-year change (%)",
        "color": "#E5B56A" if DARK else "#B77C2F",
        "reference": None,
    },
    "fed_rate": {
        "title": "Fed Interest Rate",
        "description": "The Fed's key interest rate. Higher rates generally slow economic activity.",
        "series": "FEDFUNDS",
        "source": "Federal Reserve",
        "frequency": "Monthly",
        "units": "Monthly average effective rate (%)",
        "color": "#B6A0E6" if DARK else "#8061B8",
        "reference": None,
    },
    "unemployment": {
        "title": "Unemployment",
        "description": "The share of the labor force looking for work but without a job.",
        "series": "UNRATE",
        "source": "BLS",
        "frequency": "Monthly",
        "units": "Seasonally adjusted rate (%)",
        "color": "#E59C99" if DARK else "#BC6265",
        "reference": None,
    },
    "dollar": {
        "title": "Real Dollar Strength",
        "description": "The dollar's purchasing power against trading-partner currencies. Higher means stronger.",
        "series": "RNUSBIS",
        "source": "BIS",
        "frequency": "Monthly",
        "units": "Real index · 30-year average = 100",
        "color": "#59C5B3" if DARK else "#198D80",
        "reference": 100,
    },
}

ORDER = list(INDICATORS)
RANGES = ["1Y", "5Y", "10Y", "20Y", "All", "Custom"]

MANUAL_SNAPSHOT = (
    Path(tempfile.gettempdir())
    / "us_economy_dashboard_snapshot.json"
)

# ── Data loading and refresh ───────────────────

@st.cache_resource
def refresh_lock():
    return threading.Lock()


def latest_snapshot():
    snapshots = []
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

            pd.Timestamp(candidate["last_successful_refresh"])
            snapshots.append(candidate)

        except (OSError, ValueError, KeyError, TypeError):
            continue

    if not snapshots:
        raise RuntimeError("No valid snapshot available.")

    return max(
        snapshots,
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
            - pd.Timestamp(previous["last_successful_refresh"])
        ).total_seconds()

        if elapsed < 60:
            return False

        save_snapshot(previous, MANUAL_SNAPSHOT)

        refresh_data(
            api_key=key,
            path=MANUAL_SNAPSHOT,
        )

    return True


def make_frame(rows):
    frame = pd.DataFrame(rows)
    frame["date"] = pd.to_datetime(frame["date"])
    return frame.sort_values("date").reset_index(drop=True)


# ── Header ─────────────────────────────────────

st.markdown(
    """
    <div class="dashboard-title">
        U.S. Economy at a Glance
    </div>
    <div class="dashboard-subtitle">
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
    [5, 1], vertical_alignment="center"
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
    st.caption(
        "Last successful refresh: "
        + refresh_time.strftime("%b %d, %Y · %H:%M UTC")
        + " · Automatic daily updates"
    )

# ── Prepare economic data ──────────────────────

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

# Calculate a single 30-year real exchange rate benchmark.
# Use exactly 360 monthly observations ending with the latest
# available BIS observation, regardless of the selected view.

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
        "The dollar index does not contain a complete "
        "30-year benchmark period."
    )
    st.stop()

benchmark = float(benchmark_values.mean())

if benchmark <= 0:
    st.error("Invalid dollar benchmark.")
    st.stop()

benchmark_start = benchmark_dates.min()

benchmark_label = (
    benchmark_start.strftime("%b %Y")
    + " – "
    + benchmark_end.strftime("%b %Y")
)

frames["dollar"]["value"] = (
    raw_frames["dollar"]["value"] / benchmark * 100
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
max_date = latest.date()

# ── Global date controls ───────────────────────

def parse_date(value, fallback):
    try:
        date = pd.Timestamp(value).date()
        return max(min_date, min(max_date, date))
    except Exception:
        return fallback


default_start = max(
    earliest,
    latest - pd.DateOffset(years=5),
).date()

if "time_range" not in st.session_state:
    requested = st.query_params.get("range", "5Y")
    st.session_state.time_range = (
        requested if requested in RANGES else "5Y"
    )

if "custom_start" not in st.session_state:
    st.session_state.custom_start = parse_date(
        st.query_params.get("start"),
        default_start,
    )

if "custom_end" not in st.session_state:
    st.session_state.custom_end = parse_date(
        st.query_params.get("end"),
        max_date,
    )

if "dashboard_view" not in st.session_state:
    st.session_state.dashboard_view = "Overview"

if "recessions" not in st.session_state:
    st.session_state.recessions = False


def reset_controls():
    st.session_state.time_range = "5Y"
    st.session_state.custom_start = default_start
    st.session_state.custom_end = max_date
    st.session_state.recessions = False
    st.session_state.dashboard_view = "Overview"
    st.session_state.compare_first = default_start
    st.session_state.compare_second = max_date


def keep_range_selected():
    if st.session_state.time_range is None:
        st.session_state.time_range = "5Y"


def keep_view_selected():
    if st.session_state.dashboard_view is None:
        st.session_state.dashboard_view = "Overview"


with st.container(border=True):
    range_col, reset_col = st.columns(
        [5, 1], vertical_alignment="bottom"
    )

    with range_col:
        selected_range = st.segmented_control(
            "Time range",
            RANGES,
            key="time_range",
            on_change=keep_range_selected,
        ) or "5Y"

    with reset_col:
        st.button(
            "Reset view",
            on_click=reset_controls,
            use_container_width=True,
        )

    if selected_range == "Custom":
        a, b = st.columns(2)

        with a:
            start = pd.Timestamp(
                st.date_input(
                    "From",
                    min_value=min_date,
                    max_value=max_date,
                    key="custom_start",
                )
            ).to_period("M").start_time

        with b:
            end = pd.Timestamp(
                st.date_input(
                    "To",
                    min_value=min_date,
                    max_value=max_date,
                    key="custom_end",
                )
            ).to_period("M").start_time

    else:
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

    if start > end:
        st.warning("Choose an end date after the start date.")
        st.stop()

    st.caption(
        start.strftime("%b %Y")
        + " – "
        + end.strftime("%b %Y")
        + " · All charts"
    )

    view_col, recession_col = st.columns(
        [3, 2], vertical_alignment="center"
    )

    with view_col:
        view = st.segmented_control(
            "Chart view",
            ["Overview", "Linked charts"],
            key="dashboard_view",
            label_visibility="collapsed",
            on_change=keep_view_selected,
        ) or "Overview"

    with recession_col:
        show_recessions = st.toggle(
            "Highlight recessions",
            key="recessions",
        )

query = {"range": selected_range}

if selected_range == "Custom":
    query["start"] = start.strftime("%Y-%m-%d")
    query["end"] = end.strftime("%Y-%m-%d")

if st.query_params.to_dict() != query:
    st.query_params.from_dict(query)

selected_frames = {
    key: frame[frame["date"].between(start, end)].copy()
    for key, frame in frames.items()
}

# ── Formatting ─────────────────────────────────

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


# ── Compact comparison view ────────────────────

with st.expander("Compare two dates"):
    st.caption(
        "Choose two dates to compare economic conditions."
    )

    if "compare_first" not in st.session_state:
        st.session_state.compare_first = start.date()

    if "compare_second" not in st.session_state:
        st.session_state.compare_second = end.date()

    a, b = st.columns(2)

    with a:
        first_date = st.date_input(
            "From",
            min_value=min_date,
            max_value=max_date,
            key="compare_first",
        )

    with b:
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
        st.warning("Choose the earlier date first.")

    else:
        for key in ORDER:
            frame = frames[key]

            first = frame[frame["date"] <= first_month]
            second = frame[frame["date"] <= second_month]

            if first.empty or second.empty:
                st.caption(
                    INDICATORS[key]["title"]
                    + ": No comparable observations."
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

            st.markdown(
                f"""
                <div class="comparison-row">
                    <div class="comparison-name">
                        {INDICATORS[key]["title"]}
                    </div>
                    <div>
                        <div class="comparison-number">{old_value}</div>
                        <div class="comparison-period">{old_period}</div>
                    </div>
                    <div class="comparison-arrow">→</div>
                    <div>
                        <div class="comparison-number">{new_value}</div>
                        <div class="comparison-period">{new_period}</div>
                    </div>
                    <div class="comparison-change">{change}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.caption(
            "pp = percentage points. Dollar changes are "
            "percentage changes. Uses the latest published "
            "observation period starting in or before each "
            "selected month, not historical release vintages."
        )

# ── Recession shading ──────────────────────────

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


def shade_recessions(fig):
    if not show_recessions:
        return

    for left, right in RECESSIONS:
        if right > start and left <= end:
            fig.add_shape(
                type="rect",
                xref="x",
                yref="paper",
                x0=max(left, start),
                x1=min(right, end),
                y0=0,
                y1=1,
                fillcolor="rgba(125,140,160,0.16)",
                line_width=0,
                layer="below",
            )


# ── Chart design ───────────────────────────────

def chart_trace(key, frame, yaxis="y", linked=False):
    info = INDICATORS[key]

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
            width=2.3,
            shape="linear",
        ),
        marker=dict(size=4),
        connectgaps=False,
        hovertemplate=hover,
    )


def base_layout(fig, height, linked=False):
    axis_start = start
    axis_end = end

    if axis_start == axis_end:
        axis_end += pd.DateOffset(months=1)

    years = (end - start).days / 365.25
    tick_format = "%Y" if years >= 10 else "%b %Y"

    fig.update_layout(
        height=height,
        margin=dict(
            l=12, r=18,
            t=35 if linked else 25,
            b=32,
        ),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Arial, sans-serif",
            color=THEME["muted"],
            size=11,
        ),
        showlegend=False,
        hovermode="x unified" if linked else "closest",
        hoverdistance=30,
        dragmode="zoom",
        hoverlabel=dict(
            bgcolor=THEME["tooltip"],
            bordercolor=THEME["border"],
            font=dict(
                family="Arial, sans-serif",
                color=THEME["text"],
                size=13,
            ),
            align="left",
            namelength=-1,
        ),
        modebar=dict(
            bgcolor="rgba(0,0,0,0)",
            color=THEME["muted"],
            activecolor=THEME["accent"],
        ),
    )

    fig.update_xaxes(
        type="date",
        range=[axis_start, axis_end],
        showgrid=False,
        showspikes=True,
        spikemode="across",
        spikesnap="data",
        spikecolor=THEME["reference"],
        spikedash="dot",
        spikethickness=1,
        nticks=6,
        tickformat=tick_format,
        hoverformat="%b %Y",
        automargin=True,
    )

    fig.update_yaxes(
        gridcolor=THEME["grid"],
        zeroline=False,
        automargin=True,
        nticks=5,
        showline=False,
    )

    shade_recessions(fig)
    return fig


def individual_chart(key, frame):
    info = INDICATORS[key]

    fig = go.Figure(chart_trace(key, frame))

    base_layout(
        fig,
        height=300 if key == "dollar" else 225,
    )

    fig.update_yaxes(
        ticksuffix="%" if key != "dollar" else ""
    )

    if info["reference"] is not None:
        fig.add_hline(
            y=info["reference"],
            line_dash="dot",
            line_width=1,
            line_color=THEME["reference"],
            layer="below",
        )

    return fig


def chart_config(filename):
    return {
        "displaylogo": False,
        "displayModeBar": "hover",
        "responsive": True,
        "scrollZoom": False,
        "doubleClick": "reset",
        "modeBarButtonsToRemove": [
            "select2d",
            "lasso2d",
        ],
        "toImageButtonOptions": {
            "format": "png",
            "filename": filename,
            "scale": 2,
        },
    }


def source_caption(key):
    info = INDICATORS[key]
    latest_period = period_label(
        key,
        frames[key].iloc[-1]["date"],
    )

    st.caption(
        f"{info['units']} · {info['frequency']} · "
        f"[{info['source']}]"
        f"(https://fred.stlouisfed.org/series/{info['series']})"
        f" · Latest observation: {latest_period}"
    )


# ── Overview cards ─────────────────────────────

def render_card(key):
    info = INDICATORS[key]
    frame = selected_frames[key]
    full_frame = frames[key]

    with st.container(border=True, key=f"card_{key}"):
        st.markdown(
            f"""
            <div class="indicator-title">{info["title"]}</div>
            <div class="indicator-description">
                {info["description"]}
            </div>
            """,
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
                f"""
                <div class="indicator-period">
                    Latest in view · {period}
                </div>
                <div class="indicator-value">{value}</div>
                <div class="indicator-change">{change}</div>
                """,
                unsafe_allow_html=True,
            )

            st.plotly_chart(
                individual_chart(key, frame),
                use_container_width=True,
                theme=None,
                config=chart_config(key),
                key=f"chart_{key}",
            )

        source_caption(key)

        if key == "dollar":
            st.caption(
                "Benchmark: 100 = average real dollar strength "
                f"over {benchmark_label}."
            )


# ── Synchronized chart view ─────────────────────

def linked_figure():
    fig = go.Figure()

    gap = 0.045
    band = (1 - gap * (len(ORDER) - 1)) / len(ORDER)

    for index, key in enumerate(ORDER):
        axis = "y" if index == 0 else f"y{index + 1}"

        layout_axis = (
            "yaxis" if index == 0
            else f"yaxis{index + 1}"
        )

        top = 1 - index * (band + gap)
        bottom = max(0, top - band)

        info = INDICATORS[key]

        fig.add_trace(
            chart_trace(
                key,
                selected_frames[key],
                yaxis=axis,
                linked=True,
            )
        )

        fig.update_layout({
            layout_axis: dict(
                domain=[bottom, top],
                anchor="x",
                gridcolor=THEME["grid"],
                zeroline=False,
                nticks=4,
                ticksuffix="" if key == "dollar" else "%",
                automargin=True,
            )
        })

        fig.add_annotation(
            x=0,
            y=top,
            xref="paper",
            yref="paper",
            text=info["title"],
            showarrow=False,
            xanchor="left",
            yanchor="bottom",
            font=dict(
                size=13,
                color=info["color"],
            ),
        )

        if info["reference"] is not None:
            fig.add_shape(
                type="line",
                xref="paper",
                yref=axis,
                x0=0,
                x1=1,
                y0=info["reference"],
                y1=info["reference"],
                line=dict(
                    color=THEME["reference"],
                    dash="dot",
                    width=1,
                ),
                layer="below",
            )

    base_layout(fig, height=920, linked=True)

    fig.update_layout(
        hoversubplots="axis",
        hovermode="x unified",
    )

    fig.update_xaxes(
        anchor="y5",
        domain=[0, 1],
    )

    return fig


# ── Main dashboard ─────────────────────────────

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
    with st.container(border=True):
        st.subheader("Explore together")

        st.caption(
            "Hover to compare observations across time. "
            "GDP is quarterly; other indicators are monthly. "
            "Only available observations are shown."
        )

        st.plotly_chart(
            linked_figure(),
            use_container_width=True,
            theme=None,
            config=chart_config("linked-economic-charts"),
            key="linked_charts",
        )

        for key in ORDER:
            st.markdown(f"**{INDICATORS[key]['title']}**")
            source_caption(key)

        st.caption(
            "Dollar benchmark: "
            f"30-year average ({benchmark_label}) = 100."
        )

if show_recessions:
    st.caption(
        "Shaded areas indicate NBER recession periods "
        "([FRED USREC](https://fred.stlouisfed.org/series/USREC))."
    )

# ── Data export ────────────────────────────────

export_frames = []

for key in ORDER:
    info = INDICATORS[key]

    frame = selected_frames[key].copy()

    if key == "inflation":
        original = core_pce_index.set_index("date")["value"]
        published_units = "Core PCE price index"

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

# ── Data sources and methodology ────────────────

with st.expander("Data sources & methodology"):
    st.markdown(
        """
        **Economic Growth**

        Real GDP growth, reported as annualized quarterly
        percentage growth.

        **Core Inflation**

        Year-over-year percentage change in the Core PCE
        price index. Calculated before date filtering.

        **Fed Interest Rate**

        Monthly average effective federal funds rate.

        **Unemployment**

        Monthly, seasonally adjusted unemployment rate.
        """
    )

    st.markdown(
        f"""
        **Real Dollar Strength**

        BIS real narrow effective exchange rate, adjusted
        for relative consumer prices across trading partners.

        The original BIS index is rebased so the latest
        360-month average equals 100.

        **Benchmark period:** {benchmark_label}

        **Original BIS index average:** {benchmark:.4f}

        Divide each original BIS observation by this average
        and multiply by 100.

        Values above 100 indicate dollar strength above
        its historical benchmark. Values below 100 indicate
        strength below the benchmark. Neither conclusively
        establishes overvaluation or undervaluation.

        The benchmark is recalculated when new data arrive,
        not when the viewing period changes. Historical
        rebased values may therefore change over time.

        Original BIS values are preserved in the data export.
        """
    )

    st.markdown(
        """
        **Historical coverage**

        Common history begins in 1964. Quarterly and
        monthly frequencies are preserved. Missing values
        are not replaced with invented observations.

        **Updates**

        Data are retrieved through FRED daily at 13:00 UTC.
        Manual updates are also available. Failed refreshes
        preserve the previous valid dataset.

        **Limitations**

        Economic data are subject to publication lags
        and revisions. The BIS narrow index covers a limited
        basket of trading partners. Historical relationships
        do not necessarily establish causation.
        """
    )

    st.markdown(
        """
        **Original data providers**

        - [Bureau of Economic Analysis](https://apps.bea.gov/iTable/)
        - [Federal Reserve](https://www.federalreserve.gov/releases/h15/)
        - [Bureau of Labor Statistics](https://data.bls.gov/timeseries/LNS14000000)
        - [Bank for International Settlements](https://data.bis.org/topics/EER)
        - [FRED](https://fred.stlouisfed.org/)
        """
    )

st.caption(
    "U.S. Economy at a Glance · Economic data from official sources"
)
