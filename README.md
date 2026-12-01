# U.S. Economy at a Glance

What do key economic and financial indicators reveal about the U.S. economy and the strength of the U.S. dollar?

## Overview

An interactive dashboard for exploring U.S. economic conditions and the strength of the dollar through five key indicators.

## Indicators

| Indicator | Source | FRED ID | Frequency |
|---|---|---|---|
| Real GDP growth | BEA | A191RL1Q225SBEA | Quarterly |
| Core PCE inflation | BEA | PCEPILFE | Monthly |
| Federal funds rate | Federal Reserve | FEDFUNDS | Monthly |
| Unemployment rate | BLS | UNRATE | Monthly |
| Real dollar index | BIS | RNUSBIS | Monthly |

All data are retrieved through FRED.

## Methodology

- GDP growth is reported at an annualized quarterly rate.
- Core inflation is calculated as the year-over-year percentage change in the Core PCE price index.
- The federal funds rate is a monthly average.
- Unemployment is seasonally adjusted.
- The BIS real dollar index is rebased so its latest 30-year average equals 100. Higher values indicate stronger real dollar purchasing power relative to this historical benchmark. Original BIS values are preserved for verification, and the benchmark updates as new observations become available.
- Historical coverage begins in 1964. Original observation frequencies are preserved.

## Automatic Updates

GitHub Actions retrieves updated data daily at 13:00 UTC. Successful refreshes are saved to `data/snapshot.json`.

If retrieval fails, the previous successful dataset is preserved.

## Local Setup

1. Clone or download this repository.
2. Install Python 3.12.
3. Install dependencies:

   `pip install -r requirements.txt`

4. Configure the `FRED_API_KEY` environment variable.
5. Retrieve data:

   `python refresh_data.py`

6. Launch the dashboard:

   `streamlit run app.py`

## Technology

Python, Streamlit, Plotly, pandas, FRED API and GitHub Actions.

## Limitations

Economic data are subject to publication delays and revisions. The BIS narrow dollar index covers a limited basket of trading partners. Historical relationships do not necessarily imply causation.
