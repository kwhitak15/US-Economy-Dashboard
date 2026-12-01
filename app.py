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
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# ── Visual design ──────────────────────────────

st.markdown(
    """
    <style>
    .block-container {
        max-width: 1440px;
        padding-top: 2.5rem;
        padding-bottom: 3rem;
        padding-left: 2rem;
        padding-right: 2rem;
    }

    h1 {
        font-size: clamp(2rem, 4vw, 3.2rem) !important;
        font-weight: 750 !important;
        letter-spacing: -0.055em;
        line-height: 1.1;
    }

    h2, h3 {
        letter-spacing: -0.035em;
    }

    [data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 16px;
    }

    [data-testid="stMetricValue"] {
        font-weight: 650;
        letter-spacing: -0.04em;
        font-variant-numeric: tabular-nums;
    }

    [data-testid="stMetricLabel"] {
        font-weight: 600;
    }

    .stButton button,
    .stDownloadButton button {
        border-radius: 9px;
        font-weight: 550;
        transition: all 150ms ease;
    }

    .stButton button:hover,
    .stDownloadButton button:hover {
        transform: translateY(-1px);
    }

    .stButton button:active,
    .stDownloadButton button:active {
        transform: scale(0.98);
    }

    [data-testid="stCaptionContainer"] {
        line-height: 1.5;
    }

    .dashboard-eyebrow {
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.16em;
        opacity: 0.65;
        margin-bottom: 0.6rem;
    }

    .dashboard-subtitle {
        max-width: 750px;
        font-size: 1rem;
        line-height: 1.6;
        opacity: 0.78;
        margin-bottom: 1.4rem;
    }

    @media (max-width: 640px) {
        .block-container {
            padding-left: 1rem;
            padding-right: 1rem;
            padding-top: 1.5rem;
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


# ── Indicator definitions ──────────────────────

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
        "axis": "%",
        "color": "#5683B5",
        "reference": 0,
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
        "axis": "%",
        "color": "#B68A52",
        "reference": None,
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
        "axis": "%",
        "color": "#8273B4",
        "reference": None,
    },
    "unemployment": {
        "title": "Unemployment",
        "description": (
            "The share of the labor force looking for "
            "work but without a job."
        ),
        "series": "UNRATE",
        "source": "BLS",
        "frequency": "Monthly",
        "units": "Seasonally adjusted rate (%)",
        "axis": "%",
        "color": "#BF7979",
        "reference": None,
    },
    "dollar": {
        "title": "Dollar Strength",
        "description": (
            "The dollar's value against trading-partner "
            "currencies, adjusted for relative prices. "
            "A higher index means a stronger dollar "
            "in real terms."
        ),
        "series": "RNUSBIS",
        "source": "BIS",
        "frequency": "Monthly",
        "units": "Real effective exchange rate (2020 = 100)",
        "axis": "Index",
        "color": "#38968B",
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

    for path in (SNAPSHOT_PATH, MANUAL_SNAPSHOT):
        if path.exists():
            try:
                snapshot = load_snapshot(path)

                if all(
                    snapshot["series"].get(key)
                    for key in ORDER
                ):
                    snapshots.append(snapshot)

            except (OSError, ValueError, KeyError):
                continue

    if not snapshots:
        raise RuntimeError("No valid data snapshot available.")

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
    api_key = get_api_key()

    if not api_key:
        raise RuntimeError(
            "Manual refresh is not configured."
        )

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
            api_key=api_key,
            path=MANUAL_SNAPSHOT,
        )

    return True


def make_frame(rows):
    frame = pd.DataFrame(rows)
    frame["date"] = pd.to_datetime(frame["date"])

    return frame.sort_values("date").reset_index(drop=True)


# ── Header ─────────────────────────────────────

st.markdown(
    '<div class="dashboard-eyebrow">UNITED STATES / ECONOMY</div>',
    unsafe_allow_html=True,
)

st.title("U.S. Economy at a Glance")

st.markdown(
    """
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

status_col, refresh_col = st.columns([4, 1])

with refresh_col:
    refresh_clicked = st.button(
        "↻ Refresh data",
        use_container_width=True,
        help="Retrieve the latest available economic data.",
    )

if refresh_clicked:
    try:
        with st.spinner("Checking for updated data..."):
            refreshed = run_manual_refresh()

        snapshot = latest_snapshot()

        if refreshed:
            st.toast(
                "Data refreshed successfully.",
                icon="✅",
            )
        else:
            st.toast("Data were refreshed within the last minute.")

    except Exception:
        st.warning(
            "Refresh unavailable. Showing the last "
            "successful dataset."
        )

frames = {
    key: make_frame(snapshot["series"][key])
    for key in ORDER
}

refresh_time = pd.Timestamp(
    snapshot["last_successful_refresh"]
).tz_convert("UTC")

with status_col:
    st.caption(
        "Last successful refresh: "
        + refresh_time.strftime("%b %d, %Y · %H:%M UTC")
    )


# ── Shared date range ──────────────────────────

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


def parse_date(value, default):
    try:
        result = pd.Timestamp(value).date()
        return max(min_date, min(max_date, result))
    except Exception:
        return default


if "time_range" not in st.session_state:
    requested = st.query_params.get("range", "5Y")

    st.session_state.time_range = (
        requested if requested in RANGES else "5Y"
    )

if "custom_start" not in st.session_state:
    st.session_state.custom_start = parse_date(
        st.query_params.get("start"),
        (latest - pd.DateOffset(years=5)).date(),
    )

if "custom_end" not in st.session_state:
    st.session_state.custom_end = parse_date(
        st.query_params.get("end"),
        max_date,
    )


def reset_controls():
    st.session_state.time_range = "5Y"
    st.session_state.recessions = False
    st.session_state.dashboard_view = "Overview"
    st.session_state.custom_start = max(
        min_date,
        (latest - pd.DateOffset(years=5)).date(),
    )
    st.session_state.custom_end = max_date


with st.container(border=True):
    control_col, reset_col = st.columns([5, 1])

    with control_col:
        selected_range = st.radio(
            "Time range",
            RANGES,
            horizontal=True,
            key="time_range",
        )

    with reset_col:
        st.button(
            "Reset view",
            on_click=reset_controls,
            use_container_width=True,
        )

    if selected_range == "Custom":
        start_col, end_col = st.columns(2)

        with start_col:
            start = pd.Timestamp(
                st.date_input(
                    "From",
                    min_value=min_date,
                    max_value=max_date,
                    key="custom_start",
                )
            )

        with end_col:
            end = pd.Timestamp(
                st.date_input(
                    "To",
                    min_value=min_date,
                    max_value=max_date,
                    key="custom_end",
                )
            )

    else:
        end = latest

        if selected_range == "All":
            start = earliest
        else:
            years = int(selected_range[:-1])
            start = max(
                earliest,
                latest - pd.DateOffset(years=years),
            )

    if start > end:
        st.warning("The start date must precede the end date.")
        st.stop()

    st.caption(
        start.strftime("%b %Y")
        + " – "
        + end.strftime("%b %Y")
        + " · Applies to all charts"
    )

    view_col, recession_col = st.columns([3, 2])

    with view_col:
        view = st.radio(
            "View",
            ["Overview", "Linked charts"],
            horizontal=True,
            key="dashboard_view",
            label_visibility="collapsed",
        )

    with recession_col:
        show_recessions = st.toggle(
            "Highlight recessions",
            key="recessions",
        )


# Preserve the selected date range in the URL.

query = {"range": selected_range}

if selected_range == "Custom":
    query["start"] = start.strftime("%Y-%m-%d")
    query["end"] = end.strftime("%Y-%m-%d")

if st.query_params.to_dict() != query:
    st.query_params.from_dict(query)


selected_frames = {
    key: frame[
        frame["date"].between(start, end)
    ].copy()
    for key, frame in frames.items()
}


# ── Recession intervals ────────────────────────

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
        intervals.append(
            (
                beginning,
                frame["date"].max()
                + pd.DateOffset(months=1),
            )
        )

    return intervals


RECESSIONS = recession_intervals(recession_frame)


# ── Formatting and chart functions ──────────────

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
        change = (current / previous - 1) * 100
        return f"{change:+.2f}%"

    return f"{current - previous:+.2f} pp"


def chart_theme():
    try:
        dark = st.context.theme.type == "dark"
    except (AttributeError, KeyError):
        dark = False

    return {
        "font": "#E5E7EB" if dark else "#394150",
        "grid": (
            "rgba(255,255,255,0.09)"
            if dark else "rgba(0,0,0,0.07)"
        ),
        "reference": (
            "rgba(255,255,255,0.35)"
            if dark else "rgba(0,0,0,0.25)"
        ),
    }


THEME = chart_theme()


def chart_trace(key, frame, yaxis="y"):
    info = INDICATORS[key]

    labels = [
        period_label(key, date)
        for date in frame["date"]
    ]

    suffix = "%" if key != "dollar" else ""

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
        hovertemplate=(
            "<b>" + info["title"] + "</b>"
            "<br>%{customdata}"
            "<br>%{y:.2f}" + suffix
            + "<extra></extra>"
        ),
    )


def add_recession_shading(fig):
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
                fillcolor="rgba(130,140,155,0.15)",
                line_width=0,
                layer="below",
            )


def base_layout(fig, height):
    axis_start = start
    axis_end = end

    if axis_start == axis_end:
        axis_end += pd.Timedelta(days=1)

    fig.update_layout(
        height=height,
        margin=dict(l=12, r=12, t=12, b=35),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Inter, Arial, sans-serif",
            size=12,
            color=THEME["font"],
        ),
        showlegend=False,
        hovermode="x unified",
        dragmode="zoom",
        hoverlabel=dict(
            font_size=12,
            align="left",
        ),
    )

    fig.update_xaxes(
        type="date",
        range=[axis_start, axis_end],
        showgrid=False,
        showspikes=True,
        spikemode="across",
        spikesnap="cursor",
        spikedash="dot",
        spikethickness=1,
        nticks=6,
        tickformat="%b %Y",
    )

    fig.update_yaxes(
        gridcolor=THEME["grid"],
        zeroline=False,
        automargin=True,
        nticks=5,
    )

    add_recession_shading(fig)

    return fig


def individual_chart(key, frame):
    info = INDICATORS[key]

    fig = go.Figure(
        chart_trace(key, frame)
    )

    base_layout(
        fig,
        height=340 if key == "dollar" else 245,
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


# ── Individual indicator cards ─────────────────

def render_card(key):
    info = INDICATORS[key]
    frame = selected_frames[key]
    full_frame = frames[key]

    latest_published = period_label(
        key,
        full_frame.iloc[-1]["date"],
    )

    with st.container(border=True):
        st.subheader(info["title"])
        st.caption(info["description"])

        if frame.empty:
            st.info(
                "No observations within this date range."
            )
        else:
            current = frame.iloc[-1]

            st.metric(
                label=(
                    "Latest in view · "
                    + period_label(key, current["date"])
                ),
                value=format_value(
                    key, current["value"]
                ),
            )

            earlier = full_frame[
                full_frame["date"] < current["date"]
            ]

            if not earlier.empty:
                previous = earlier.iloc[-1]

                st.caption(
                    format_change(
                        key,
                        previous["value"],
                        current["value"],
                    )
                    + " vs. previous observation"
                )

            st.plotly_chart(
                individual_chart(key, frame),
                use_container_width=True,
                theme=None,
                config=chart_config(key),
                key=f"chart_{key}",
            )

        st.caption(
            info["units"]
            + " · "
            + info["frequency"]
        )

        st.caption(
            f"Source: [{info['source']}]"
            f"(https://fred.stlouisfed.org/series/"
            f"{info['series']})"
            f" · Latest observation: {latest_published}"
        )


# ── Linked chart exploration ───────────────────

def linked_figure():
    fig = go.Figure()

    count = len(ORDER)
    gap = 0.035
    band = (1 - gap * (count - 1)) / count

    for index, key in enumerate(ORDER):
        axis = "y" if index == 0 else f"y{index + 1}"
        layout_axis = (
            "yaxis" if index == 0
            else f"yaxis{index + 1}"
        )

        top = 1 - index * (band + gap)
        bottom = max(0, top - band)

        frame = selected_frames[key]
        info = INDICATORS[key]

        fig.add_trace(
            chart_trace(key, frame, yaxis=axis)
        )

        fig.update_layout({
            layout_axis: dict(
                domain=[bottom, top],
                anchor="x",
                gridcolor=THEME["grid"],
                zeroline=False,
                nticks=4,
                ticksuffix=(
                    "%" if key != "dollar" else ""
                ),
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

        reference = info["reference"]

        if reference is not None:
            fig.add_shape(
                type="line",
                xref="paper",
                yref=axis,
                x0=0,
                x1=1,
                y0=reference,
                y1=reference,
                line=dict(
                    color=THEME["reference"],
                    dash="dot",
                    width=1,
                ),
            )

    base_layout(fig, height=950)

    fig.update_layout(
        hoversubplots="axis",
        hovermode="x unified",
        margin=dict(l=12, r=12, t=35, b=35),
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
            "Hover over the charts to compare observations. "
            "GDP is quarterly; other indicators are monthly. "
            "Tooltips show the actual observation periods."
        )

        st.plotly_chart(
            linked_figure(),
            use_container_width=True,
            theme=None,
            config=chart_config("linked-economic-charts"),
            key="linked_charts",
        )

        for key in ORDER:
            info = INDICATORS[key]
            observation = period_label(
                key,
                frames[key].iloc[-1]["date"],
            )

            st.caption(
                f"**{info['title']}** · "
                f"{info['units']} · {info['frequency']} · "
                f"[{info['source']}]"
                f"(https://fred.stlouisfed.org/series/"
                f"{info['series']}) · "
                f"Latest: {observation}"
            )

if show_recessions:
    st.caption(
        "Shaded areas: NBER recession periods "
        "([FRED USREC](https://fred.stlouisfed.org/series/USREC))."
    )


# ── Date comparison ────────────────────────────

with st.expander("Compare two dates"):
    st.caption(
        "Compare the latest observation on or before "
        "each selected date."
    )

    first_col, second_col = st.columns(2)

    with first_col:
        first_date = st.date_input(
            "First date",
            value=start.date(),
            min_value=min_date,
            max_value=max_date,
            key="compare_first",
        )

    with second_col:
        second_date = st.date_input(
            "Second date",
            value=end.date(),
            min_value=min_date,
            max_value=max_date,
            key="compare_second",
        )

    if first_date > second_date:
        st.warning(
            "The first date must precede the second date."
        )

    else:
        comparison = []

        for key in ORDER:
            frame = frames[key]

            first = frame[
                frame["date"] <= pd.Timestamp(first_date)
            ]

            second = frame[
                frame["date"] <= pd.Timestamp(second_date)
            ]

            if first.empty or second.empty:
                continue

            a = first.iloc[-1]
            b = second.iloc[-1]

            comparison.append({
                "Indicator": INDICATORS[key]["title"],
                "First observation": (
                    format_value(key, a["value"])
                    + " · "
                    + period_label(key, a["date"])
                ),
                "Second observation": (
                    format_value(key, b["value"])
                    + " · "
                    + period_label(key, b["date"])
                ),
                "Change": format_change(
                    key,
                    a["value"],
                    b["value"],
                ),
            })

        st.dataframe(
            pd.DataFrame(comparison),
            hide_index=True,
            use_container_width=True,
        )

        st.caption(
            "pp = percentage points. Dollar changes "
            "are expressed as percentages. Comparisons "
            "use currently published data, not historical "
            "release vintages."
        )


# ── Data export and methodology ────────────────

export_frames = []

for key in ORDER:
    frame = selected_frames[key].copy()
    info = INDICATORS[key]

    frame["indicator"] = info["title"]
    frame["series_id"] = info["series"]
    frame["units"] = info["units"]
    frame["frequency"] = info["frequency"]
    frame["source"] = info["source"]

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
    "Download selected data (CSV)",
    data=export_data.to_csv(index=False).encode("utf-8"),
    file_name="us_economic_indicators.csv",
    mime="text/csv",
)

with st.expander("Data sources & methodology"):
    st.markdown(
        """
        **Economic Growth**  
        Real GDP growth from the BEA, reported as
        annualized quarterly percentage growth.

        **Core Inflation**  
        The percentage change in the Core PCE price
        index compared with the same month one year
        earlier. Calculated before date filtering.

        **Fed Interest Rate**  
        Monthly average effective federal funds rate.

        **Unemployment**  
        Monthly, seasonally adjusted unemployment rate.

        **Dollar Strength**  
        BIS real narrow effective exchange rate.
        The index adjusts for relative consumer prices
        across trading partners. A higher index indicates
        real dollar appreciation. The 2020 reference
        level of 100 does not represent fair value.

        **Historical coverage**  
        Common history begins in 1964. Quarterly and
        monthly observation frequencies are preserved.
        No monthly GDP values are fabricated.

        **Updates**  
        Data are retrieved through FRED on a daily
        schedule. Observation dates may differ due to
        publication schedules. Historical data can be
        revised. Failed refreshes preserve valid data.

        **Limitations**  
        The BIS narrow index covers a limited basket
        of trading partners. Historical relationships
        do not necessarily establish causation.
        """
    )

    st.markdown("**Original data providers**")

    st.markdown(
        """
        - [Bureau of Economic Analysis](https://apps.bea.gov/iTable/)
        - [Federal Reserve](https://www.federalreserve.gov/releases/h15/)
        - [Bureau of Labor Statistics](https://data.bls.gov/timeseries/LNS14000000)
        - [Bank for International Settlements](https://data.bis.org/topics/EER)
        - [FRED](https://fred.stlouisfed.org/)
        """
    )

st.caption(
    "U.S. Economy at a Glance · "
    "Economic data from official sources"
)
