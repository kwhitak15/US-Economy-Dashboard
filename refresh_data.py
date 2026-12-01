import json
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


BASE_DIR = Path(__file__).resolve().parent
SNAPSHOT_PATH = BASE_DIR / "data" / "snapshot.json"

FRED_URL = "https://api.stlouisfed.org/fred/series/observations"
START_DATE = "1964-01-01"

SERIES = {
    "gdp": "A191RL1Q225SBEA",
    "inflation": "PCEPILFE",
    "fed_rate": "FEDFUNDS",
    "unemployment": "UNRATE",
    "dollar": "RNUSBIS",
    "recession": "USREC",
}


def create_session():
    session = requests.Session()

    retry = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )

    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def fetch_series(session, series_id, api_key, start_date):
    try:
        response = session.get(
            FRED_URL,
            params={
                "series_id": series_id,
                "api_key": api_key,
                "file_type": "json",
                "observation_start": start_date,
                "sort_order": "asc",
                "limit": 100000,
            },
            timeout=(10, 45),
        )

        response.raise_for_status()
        payload = response.json()

    except (requests.RequestException, ValueError):
        raise RuntimeError(
            f"Unable to retrieve {series_id} from FRED."
        ) from None

    observations = payload.get("observations", [])

    if not observations:
        raise ValueError(f"No observations returned for {series_id}.")

    rows = []

    for observation in observations:
        value = observation["value"]

        if value in (".", "", None):
            continue

        number = float(value)

        if not math.isfinite(number):
            raise ValueError(f"Invalid value in {series_id}.")

        rows.append({
            "date": observation["date"],
            "value": number,
        })

    if not rows:
        raise ValueError(f"No valid observations for {series_id}.")

    frame = pd.DataFrame(rows)
    frame["date"] = pd.to_datetime(frame["date"])
    frame = frame.sort_values("date")

    if frame["date"].duplicated().any():
        raise ValueError(f"Duplicate dates in {series_id}.")

    return frame.reset_index(drop=True)


def calculate_core_inflation(frame):
    prices = frame.set_index("date")["value"].sort_index()

    if (prices <= 0).any():
        raise ValueError("Invalid Core PCE price index.")

    previous_year = prices.reindex(
        prices.index - pd.DateOffset(years=1)
    ).to_numpy()

    inflation = (prices / previous_year - 1) * 100

    result = (
        inflation.dropna()
        .rename("value")
        .reset_index()
    )

    return result[result["date"] >= START_DATE]


def validate_series(name, frame):
    if frame.empty:
        raise ValueError(f"{name}: empty dataset.")

    if frame["date"].min() > pd.Timestamp(START_DATE):
        raise ValueError(f"{name}: incomplete historical coverage.")

    if not frame["value"].map(math.isfinite).all():
        raise ValueError(f"{name}: invalid numeric values.")

    if name == "gdp":
        valid_months = [1, 4, 7, 10]

        if not frame["date"].dt.month.isin(valid_months).all():
            raise ValueError("Invalid quarterly GDP dates.")

    if not frame["date"].dt.day.eq(1).all():
        raise ValueError(f"{name}: unexpected observation dates.")

    if name == "unemployment":
        if not frame["value"].between(0, 100).all():
            raise ValueError("Invalid unemployment rate.")

    if name == "dollar":
        if (frame["value"] <= 0).any():
            raise ValueError("Invalid real dollar index.")

    if name == "recession":
        if not frame["value"].isin([0, 1]).all():
            raise ValueError("Invalid recession indicator.")


def serialize_frame(frame):
    result = frame.copy()
    result["date"] = result["date"].dt.strftime("%Y-%m-%d")
    return result.to_dict(orient="records")


def load_snapshot(path=SNAPSHOT_PATH):
    with Path(path).open("r", encoding="utf-8") as file:
        return json.load(file)


def save_snapshot(snapshot, path=SNAPSHOT_PATH):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            delete=False,
        ) as file:
            temporary_path = Path(file.name)
            json.dump(snapshot, file, allow_nan=False)

        os.replace(temporary_path, path)

    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()


def refresh_data(api_key=None, path=SNAPSHOT_PATH):
    api_key = api_key or os.getenv("FRED_API_KEY")

    if not api_key:
        raise RuntimeError("FRED_API_KEY is not configured.")

    datasets = {}

    with create_session() as session:
        for name, series_id in SERIES.items():
            start = (
                "1963-01-01"
                if name == "inflation"
                else START_DATE
            )

            print(f"Retrieving {series_id}...")

            frame = fetch_series(
                session, series_id, api_key, start
            )

            if name == "inflation":
                datasets["core_pce_index"] = serialize_frame(frame)
                frame = calculate_core_inflation(frame)

            validate_series(name, frame)
            datasets[name] = serialize_frame(frame)

            latest = frame["date"].max().strftime("%Y-%m-%d")
            print(f"{series_id}: latest observation {latest}")

    path = Path(path)

    if path.exists():
        previous = load_snapshot(path)

        for name in SERIES:
            old_rows = previous["series"].get(name, [])
            new_rows = datasets[name]

            if old_rows and new_rows[-1]["date"] < old_rows[-1]["date"]:
                raise ValueError(
                    f"{name}: latest observation moved backward."
                )

    snapshot = {
        "schema_version": 1,
        "last_successful_refresh": datetime.now(
            timezone.utc
        ).isoformat(),
        "series_ids": SERIES,
        "series": datasets,
    }

    save_snapshot(snapshot, path)

    print(
        "Refresh successful:",
        snapshot["last_successful_refresh"]
    )

    return snapshot


if __name__ == "__main__":
    refresh_data()
