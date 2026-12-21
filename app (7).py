from __future__ import annotations

import json
import math
import re
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

try:
    from sgp4.api import Satrec, jday
    SGP4_AVAILABLE = True
except Exception:
    SGP4_AVAILABLE = False


# ============================================================
# ORBIT//KEEPER CONTROL
# File-driven research dashboard for the exported project.
# It displays archived results and offers a separate SGP4
# experiment using user-supplied TLEs.
# ============================================================

st.set_page_config(
    page_title="ORBIT//KEEPER CONTROL",
    page_icon="🛰️",
    layout="wide",
    initial_sidebar_state="expanded",
)

APP_DIR = Path(__file__).resolve().parent
DEFAULT_ARCHIVE = APP_DIR / "ORBIT_KEEPER_COMPLETE_20261221_054101.zip"
DATA_DIR = APP_DIR / "ORBIT_KEEPER_DATA"
SUPPORTED_TABLES = {".csv", ".parquet"}
SUPPORTED_TEXT = {".json", ".txt", ".md", ".log"}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


# ------------------------- Styling -------------------------

st.markdown("""
<style>
    .stApp { background: #080d18; color: #e8eefc; }
    [data-testid="stSidebar"] { background: #0d1526; }
    h1, h2, h3 { letter-spacing: .04em; }
    .hero {
        padding: 1.3rem 1.5rem;
        border: 1px solid #263957;
        border-radius: 14px;
        background: linear-gradient(120deg, #101d35, #11152a);
        margin-bottom: 1rem;
    }
    .hero small { color: #91a9d0; letter-spacing: .18em; }
    .muted { color: #91a0bb; }
    div[data-testid="stMetric"] {
        background: #101a2d;
        border: 1px solid #263957;
        padding: 12px;
        border-radius: 10px;
    }
    code { color: #9fd7ff !important; }
</style>
""", unsafe_allow_html=True)


# --------------------- Archive management ------------------

def safe_extract_zip(zip_path: Path, destination: Path) -> tuple[bool, str]:
    """Extract a ZIP without allowing paths to escape destination."""
    try:
        destination.mkdir(parents=True, exist_ok=True)
        root = destination.resolve()

        with zipfile.ZipFile(zip_path) as zf:
            bad = zf.testzip()
            if bad:
                return False, f"Archive integrity check failed at: {bad}"

            for member in zf.infolist():
                target = (destination / member.filename).resolve()
                if target != root and root not in target.parents:
                    return False, f"Unsafe archive path rejected: {member.filename}"

            zf.extractall(destination)

        return True, "Archive extracted and integrity checked."
    except zipfile.BadZipFile:
        return False, "The selected file is not a valid ZIP archive."
    except Exception as exc:
        return False, f"Extraction failed: {exc}"


def find_project_root(base: Path) -> Path:
    """Find the extracted folder containing the largest set of project files."""
    candidates = [base] + [p for p in base.iterdir() if p.is_dir()]
    best = base
    best_count = -1

    for candidate in candidates:
        try:
            count = sum(1 for p in candidate.rglob("*") if p.is_file())
        except Exception:
            count = 0
        if count > best_count:
            best, best_count = candidate, count

    return best


def discover_files(root: Path) -> list[Path]:
    ignored = {".git", "__pycache__", ".ipynb_checkpoints", ".venv", "venv"}
    found = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if any(part in ignored for part in path.parts):
            continue
        found.append(path)
    return sorted(found)


def read_table(path: Path) -> pd.DataFrame | None:
    try:
        if path.suffix.lower() == ".csv":
            return pd.read_csv(path, low_memory=False)
        if path.suffix.lower() == ".parquet":
            return pd.read_parquet(path)
    except Exception:
        return None
    return None


def read_json(path: Path):
    try:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            return json.load(f)
    except Exception as exc:
        return {"_read_error": str(exc)}


def classify_file(path: Path) -> str:
    name = path.name.lower()
    parts = [x.lower() for x in path.parts]
    joined = " ".join(parts)

    if "tle" in name or "raw" in joined:
        return "TLE / Raw data"
    if any(x in joined for x in ["frozen", "forecast"]):
        return "Forecasts"
    if any(x in joined for x in ["audit", "validation", "backtest", "error"]):
        return "Validation / Audits"
    if any(x in name for x in ["j2", "drag", "bstar", "physics", "energy", "raan", "orbit"]):
        return "Physics"
    if path.suffix.lower() in IMAGE_EXTENSIONS:
        return "Figures"
    if path.suffix.lower() in {".json", ".md", ".txt", ".log"}:
        return "Reports / Metadata"
    if path.suffix.lower() in SUPPORTED_TABLES:
        return "Tables / Results"
    return "Other"


def format_bytes(value: int) -> str:
    size = float(value)
    for unit in ["B", "KB", "MB", "GB"]:
        if size < 1024 or unit == "GB":
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} GB"


# ------------------------- TLE / SGP4 -----------------------

def parse_tle_text(text: str):
    """Return valid (name, line1, line2) TLE records."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    records = []
    i = 0

    while i < len(lines):
        if lines[i].startswith("1 ") and i + 1 < len(lines) and lines[i + 1].startswith("2 "):
            records.append((f"TLE_{len(records)+1}", lines[i], lines[i + 1]))
            i += 2
        elif (
            i + 2 < len(lines)
            and lines[i + 1].startswith("1 ")
            and lines[i + 2].startswith("2 ")
        ):
            records.append((lines[i], lines[i + 1], lines[i + 2]))
            i += 3
        else:
            i += 1

    return records


def tle_metadata(record):
    """Extract catalogue number and UTC epoch directly from a TLE."""
    _, line1, line2 = record
    catalog_line1 = line1[2:7].strip()
    catalog_line2 = line2[2:7].strip()
    epoch_field = line1[18:32].strip()

    if len(epoch_field) < 5:
        raise ValueError("TLE epoch field is missing or malformed.")

    year_short = int(epoch_field[:2])
    year = 2000 + year_short if year_short < 57 else 1900 + year_short
    day_of_year = float(epoch_field[2:])

    if not (1.0 <= day_of_year < 367.0):
        raise ValueError("TLE day-of-year value is outside the valid range.")

    epoch = datetime(year, 1, 1, tzinfo=timezone.utc) + timedelta(days=day_of_year - 1)

    return {
        "catalog_number": catalog_line1,
        "catalog_match": catalog_line1 == catalog_line2,
        "epoch": epoch,
    }


def describe_epoch_offset(epoch: datetime, evaluation_start: datetime) -> str:
    """Describe whether the selected evaluation starts before or after a TLE epoch."""
    delta_days = (evaluation_start - epoch).total_seconds() / 86400.0
    if abs(delta_days) < 1 / 24:
        return "within about one hour of the TLE epoch"
    direction = "after" if delta_days > 0 else "before"
    return f"{abs(delta_days):.2f} days {direction} the TLE epoch"


def datetime_to_jd(dt: datetime):
    dt = dt.astimezone(timezone.utc)
    sec = dt.second + dt.microsecond / 1_000_000
    return jday(dt.year, dt.month, dt.day, dt.hour, dt.minute, sec)


def propagate_tle(record, times: list[datetime]):
    name, line1, line2 = record
    satellite = Satrec.twoline2rv(line1, line2)

    rows = []
    for dt in times:
        jd, fr = datetime_to_jd(dt)
        error, position, velocity = satellite.sgp4(jd, fr)

        if error == 0:
            rows.append({
                "time_utc": dt,
                "x_km": position[0],
                "y_km": position[1],
                "z_km": position[2],
                "vx_km_s": velocity[0],
                "vy_km_s": velocity[1],
                "vz_km_s": velocity[2],
                "status": "OK",
            })
        else:
            rows.append({
                "time_utc": dt,
                "x_km": np.nan,
                "y_km": np.nan,
                "z_km": np.nan,
                "vx_km_s": np.nan,
                "vy_km_s": np.nan,
                "vz_km_s": np.nan,
                "status": f"SGP4 error {error}",
            })

    return pd.DataFrame(rows)


def score_two_tle(source_record, reference_record, start: datetime, hours: int, step_minutes: int):
    count = int(hours * 60 / step_minutes) + 1
    times = [start + timedelta(minutes=i * step_minutes) for i in range(count)]

    source = propagate_tle(source_record, times)
    reference = propagate_tle(reference_record, times)

    result = pd.DataFrame({"time_utc": times})
    for col in ["x_km", "y_km", "z_km"]:
        result[f"source_{col}"] = source[col]
        result[f"reference_{col}"] = reference[col]

    delta = result[
        ["source_x_km", "source_y_km", "source_z_km"]
    ].to_numpy() - result[
        ["reference_x_km", "reference_y_km", "reference_z_km"]
    ].to_numpy()

    result["position_difference_km"] = np.linalg.norm(delta, axis=1)
    result["status"] = np.where(
        np.isfinite(result["position_difference_km"]), "OK", "Propagation error"
    )
    return result


# ----------------------- Load project -----------------------

st.sidebar.markdown("## 🛰️ ORBIT//KEEPER")
st.sidebar.caption("ORBITAL RESEARCH & FORECAST CONTROL")

archive_candidates = [p for p in APP_DIR.glob("*.zip")]
selected_archive = None

if DEFAULT_ARCHIVE.exists():
    selected_archive = DEFAULT_ARCHIVE
elif archive_candidates:
    selected_archive = sorted(archive_candidates)[0]

uploaded_archive = st.sidebar.file_uploader(
    "Upload project ZIP (optional)",
    type=["zip"],
    help="Use this if the archive is not beside app.py.",
)

if uploaded_archive is not None:
    uploaded_path = APP_DIR / "_uploaded_orbit_archive.zip"
    uploaded_path.write_bytes(uploaded_archive.getbuffer())
    selected_archive = uploaded_path

if selected_archive:
    st.sidebar.success(f"Archive: {selected_archive.name}")
    if st.sidebar.button("Extract / refresh project data", use_container_width=True):
        ok, message = safe_extract_zip(selected_archive, DATA_DIR)
        if ok:
            st.sidebar.success(message)
            st.rerun()
        else:
            st.sidebar.error(message)

if not DATA_DIR.exists() or not any(DATA_DIR.iterdir()):
    if selected_archive:
        ok, message = safe_extract_zip(selected_archive, DATA_DIR)
        if not ok:
            st.error(message)
    else:
        st.warning(
            "No project ZIP found. Place "
            "`ORBIT_KEEPER_COMPLETE_20261221_054101.zip` "
            "in the same folder as app.py, or upload it in the sidebar."
        )

PROJECT_ROOT = find_project_root(DATA_DIR) if DATA_DIR.exists() else DATA_DIR
FILES = discover_files(PROJECT_ROOT) if PROJECT_ROOT.exists() else []

tables = {}
json_files = []
images = []
text_files = []

for file in FILES:
    ext = file.suffix.lower()
    if ext in SUPPORTED_TABLES:
        df = read_table(file)
        if df is not None:
            tables[str(file)] = df
    elif ext == ".json":
        json_files.append(file)
    elif ext in IMAGE_EXTENSIONS:
        images.append(file)
    elif ext in {".txt", ".md", ".log"}:
        text_files.append(file)

# -------------------------- Header --------------------------

st.markdown("""
<div class="hero">
  <small>ORBITAL DYNAMICS • NUMERICAL PROPAGATION • VALIDATION</small>
  <h1>ORBIT//KEEPER CONTROL</h1>
  <p class="muted">ISS orbital forecasting, physics comparison and empirical error analysis.</p>
</div>
""", unsafe_allow_html=True)

if not FILES:
    st.info("The archive has not been extracted, or it contains no readable files.")
    st.stop()

total_size = sum(p.stat().st_size for p in FILES)
categories = {}
for file in FILES:
    category = classify_file(file)
    categories[category] = categories.get(category, 0) + 1

c1, c2, c3, c4 = st.columns(4)
c1.metric("Project files", f"{len(FILES):,}")
c2.metric("Readable tables", f"{len(tables):,}")
c3.metric("Figures", f"{len(images):,}")
c4.metric("Extracted size", format_bytes(total_size))

st.caption(f"Project root: `{PROJECT_ROOT}`")


# --------------------------- Pages ---------------------------

page = st.sidebar.radio(
    "NAVIGATION",
    [
        "Mission Overview",
        "Forecast Archive",
        "Physics Laboratory",
        "Validation & Error",
        "Unseen TLE Experiment",
        "Data Explorer",
        "Figures & Reports",
        "Project Inventory",
    ],
)

# Common selectors
table_paths = list(tables.keys())


if page == "Mission Overview":
    st.header("Mission overview")
    st.write(
        "This dashboard reads the exported ORBIT//KEEPER artefacts. "
        "Archived results are displayed as recorded; the app does not "
        "silently retrain models or rewrite scientific outputs."
    )

    category_df = pd.DataFrame(
        [{"Category": k, "Files": v} for k, v in categories.items()]
    )
    left, right = st.columns([1, 1])
    with left:
        st.subheader("Project composition")
        st.plotly_chart(
            px.pie(category_df, names="Category", values="Files", hole=0.55),
            use_container_width=True,
        )
    with right:
        st.subheader("Available data tables")
        if tables:
            table_summary = []
            for path, df in tables.items():
                table_summary.append({
                    "File": Path(path).name,
                    "Rows": len(df),
                    "Columns": len(df.columns),
                    "Size": format_bytes(Path(path).stat().st_size),
                })
            st.dataframe(pd.DataFrame(table_summary), use_container_width=True, hide_index=True)
        else:
            st.info("No CSV or Parquet tables were found.")

    st.subheader("Detected project capabilities")
    capability_items = [
        ("TLE / orbital source data", "TLE / Raw data"),
        ("Frozen forecasts", "Forecasts"),
        ("Physics outputs", "Physics"),
        ("Validation and backtests", "Validation / Audits"),
        ("Figures", "Figures"),
    ]
    for label, key in capability_items:
        count = categories.get(key, 0)
        st.write(f"{'🟢' if count else '⚪'} **{label}:** {count} file(s) detected")

    st.info(
        "Detection is based on filenames and folder names. A detected file is not "
        "proof that a particular model is executable; it means its saved artefact is present."
    )


elif page == "Forecast Archive":
    st.header("Forecast archive")
    forecast_paths = [
        p for p in table_paths
        if classify_file(Path(p)) == "Forecasts"
        or any(k in Path(p).name.lower() for k in ["forecast", "frozen", "backtest"])
    ]

    if not forecast_paths:
        st.warning("No forecast tables were detected in the extracted archive.")
    else:
        selected = st.selectbox(
            "Select a forecast / backtest table",
            forecast_paths,
            format_func=lambda x: Path(x).name,
        )
        df = tables[selected]
        st.caption(f"`{selected}` • {len(df):,} rows × {len(df.columns):,} columns")
        st.dataframe(df, use_container_width=True, height=430)

        numeric = df.select_dtypes(include=np.number).columns.tolist()
        if numeric:
            x_candidates = [c for c in df.columns if any(k in c.lower() for k in ["time", "date", "epoch", "step"])]
            x_col = st.selectbox("Horizontal axis", x_candidates or list(df.columns), key="forecast_x")
            y_cols = st.multiselect("Numeric series", numeric, default=numeric[: min(3, len(numeric))])
            if y_cols:
                try:
                    st.plotly_chart(
                        px.line(df, x=x_col, y=y_cols, title="Archived forecast values"),
                        use_container_width=True,
                    )
                except Exception as exc:
                    st.caption(f"Could not plot this table: {exc}")

        st.download_button(
            "Download selected table",
            data=Path(selected).read_bytes(),
            file_name=Path(selected).name,
            mime="text/csv" if Path(selected).suffix.lower() == ".csv" else "application/octet-stream",
        )


elif page == "Physics Laboratory":
    st.header("Physics laboratory")
    physics_paths = [
        p for p in table_paths
        if classify_file(Path(p)) == "Physics"
        or any(k in Path(p).name.lower() for k in ["j2", "drag", "bstar", "raan", "energy", "physics", "convergence"])
    ]

    if not physics_paths:
        st.warning("No physics result tables were detected. Check the extracted AUDIT and PROCESSED folders.")
    else:
        selected = st.selectbox(
            "Physics result",
            physics_paths,
            format_func=lambda x: Path(x).name,
        )
        df = tables[selected]
        st.dataframe(df, use_container_width=True, height=400)

        numeric = df.select_dtypes(include=np.number).columns.tolist()
        if numeric:
            y = st.selectbox("Quantity to inspect", numeric)
            x_options = [c for c in df.columns if c != y]
            x = st.selectbox("Independent variable / index", x_options) if x_options else None
            if x:
                fig = px.line(df, x=x, y=y, markers=True, title=f"{y} across {x}")
            else:
                fig = px.line(df, y=y, title=y)
            st.plotly_chart(fig, use_container_width=True)

    st.markdown("---")
    st.subheader("Physics model interpretation")
    st.write(
        "The archive viewer presents saved outputs for models such as two-body, "
        "J2 and drag variants when those results are included in the ZIP. "
        "It does not claim to rerun the original numerical integrators."
    )


elif page == "Validation & Error":
    st.header("Validation and error analysis")
    validation_paths = [
        p for p in table_paths
        if classify_file(Path(p)) == "Validation / Audits"
        or any(k in Path(p).name.lower() for k in ["error", "score", "validation", "backtest", "metric"])
    ]

    if not validation_paths:
        st.warning("No validation tables were detected.")
    else:
        selected = st.selectbox(
            "Validation / audit file",
            validation_paths,
            format_func=lambda x: Path(x).name,
        )
        df = tables[selected]
        st.dataframe(df, use_container_width=True, height=400)

        numeric = df.select_dtypes(include=np.number).columns.tolist()
        if numeric:
            st.subheader("Metric distribution")
            metric = st.selectbox("Numeric metric", numeric)
            values = pd.to_numeric(df[metric], errors="coerce").dropna()
            if not values.empty:
                a, b, c, d = st.columns(4)
                a.metric("Count", f"{len(values):,}")
                b.metric("Mean", f"{values.mean():.5g}")
                c.metric("Median", f"{values.median():.5g}")
                d.metric("P90", f"{values.quantile(.90):.5g}")
                st.plotly_chart(
                    px.histogram(values, nbins=35, title=f"Distribution: {metric}"),
                    use_container_width=True,
                )

        st.download_button(
            "Download validation table",
            data=Path(selected).read_bytes(),
            file_name=Path(selected).name,
            mime="text/csv" if Path(selected).suffix.lower() == ".csv" else "application/octet-stream",
        )

    st.warning(
        "Scientific caution: a later TLE is an estimated orbit solution, not perfect ground truth. "
        "Report TLE-to-TLE disagreement as a reference-based error, not absolute physical truth."
    )


elif page == "Unseen TLE Experiment":
    st.header("Unseen TLE experiment")
    st.write(
        "Compare two independently supplied TLE element sets by propagating both "
        "to common timestamps with SGP4. This is a reference-TLE disagreement "
        "experiment; it is not a claim that the later TLE is exact truth."
    )

    if not SGP4_AVAILABLE:
        st.error("The sgp4 package is unavailable. Install requirements.txt and restart Streamlit.")
    else:
        st.markdown("#### 1. Upload source and later reference TLEs")
        col_a, col_b = st.columns(2)
        with col_a:
            source_file = st.file_uploader("Source TLE file", type=["txt", "tle"], key="source_tle")
        with col_b:
            reference_file = st.file_uploader("Later reference TLE file", type=["txt", "tle"], key="reference_tle")

        source_records = parse_tle_text(source_file.getvalue().decode("utf-8", errors="replace")) if source_file else []
        reference_records = parse_tle_text(reference_file.getvalue().decode("utf-8", errors="replace")) if reference_file else []

        if source_records:
            source_labels = [f"{r[0]} | {r[1][2:7].strip()}" for r in source_records]
            source_idx = st.selectbox("Choose source element set", range(len(source_records)), format_func=lambda i: source_labels[i])
        else:
            source_idx = None
            st.info("Upload a TLE file containing one or more standard two-line element sets.")

        if reference_records:
            reference_labels = [f"{r[0]} | {r[1][2:7].strip()}" for r in reference_records]
            reference_idx = st.selectbox("Choose reference element set", range(len(reference_records)), format_func=lambda i: reference_labels[i])
        else:
            reference_idx = None

        st.markdown("#### TLE compatibility & epoch audit")
        source_meta = reference_meta = None
        compatible_satellites = False

        if source_records and reference_records and source_idx is not None and reference_idx is not None:
            try:
                source_meta = tle_metadata(source_records[source_idx])
                reference_meta = tle_metadata(reference_records[reference_idx])

                audit_a, audit_b = st.columns(2)
                audit_a.metric("Source catalogue number", source_meta["catalog_number"])
                audit_a.caption(f"Source epoch (UTC): {source_meta['epoch'].strftime('%Y-%m-%d %H:%M:%S')}")
                audit_b.metric("Reference catalogue number", reference_meta["catalog_number"])
                audit_b.caption(f"Reference epoch (UTC): {reference_meta['epoch'].strftime('%Y-%m-%d %H:%M:%S')}")

                compatible_satellites = (
                    source_meta["catalog_match"]
                    and reference_meta["catalog_match"]
                    and source_meta["catalog_number"] == reference_meta["catalog_number"]
                )

                if compatible_satellites:
                    epoch_gap = abs((reference_meta["epoch"] - source_meta["epoch"]).total_seconds()) / 3600
                    st.caption(f"Time between TLE epochs: {epoch_gap:.2f} hours")
                    st.success("Catalogue numbers match. Both element sets identify the same satellite.")
                else:
                    st.error(
                        "Satellite mismatch: the two selected TLEs must have matching catalogue "
                        "numbers on both lines and must identify the same satellite. Comparison is disabled."
                    )
            except Exception as exc:
                st.error(f"Could not audit the selected TLE metadata: {exc}")

        st.markdown("#### 2. Set evaluation window")
        now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
        default_start = now
        start_date = st.date_input("Start date (UTC)", value=default_start.date())
        start_time = st.time_input("Start time (UTC)", value=default_start.time())
        hours = st.slider("Evaluation horizon (hours)", 1, 168, 24)
        step = st.select_slider("Sampling interval (minutes)", options=[1, 2, 5, 10, 15, 30, 60], value=10)
        start_dt = datetime.combine(start_date, start_time).replace(tzinfo=timezone.utc)
        end_dt = start_dt + timedelta(hours=hours)

        if source_meta and reference_meta:
            st.markdown("#### Evaluation window relative to TLE epochs")
            epoch_cols = st.columns(2)
            epoch_cols[0].write(
                f"**Source:** {describe_epoch_offset(source_meta['epoch'], start_dt)}"
            )
            epoch_cols[1].write(
                f"**Reference:** {describe_epoch_offset(reference_meta['epoch'], start_dt)}"
            )

            source_distance_days = abs((start_dt - source_meta["epoch"]).total_seconds()) / 86400
            reference_distance_days = abs((start_dt - reference_meta["epoch"]).total_seconds()) / 86400
            if start_dt < source_meta["epoch"] and end_dt < source_meta["epoch"]:
                st.warning("The entire evaluation window is before the source TLE epoch: this is backward propagation.")
            elif start_dt < reference_meta["epoch"] and end_dt < reference_meta["epoch"]:
                st.warning("The entire evaluation window is before the reference TLE epoch: this includes backward propagation for that element set.")
            elif start_dt > source_meta["epoch"] and start_dt > reference_meta["epoch"]:
                st.info("The evaluation starts after both TLE epochs: this is forward propagation.")
            if max(source_distance_days, reference_distance_days) > 14:
                st.warning(
                    "At least one TLE epoch is more than 14 days from the evaluation start. "
                    "Large epoch offsets can make the disagreement difficult to interpret. "
                    "The 14-day threshold is a caution flag, not a universal validity limit."
                )

        run_disabled = not (
            source_records and reference_records and compatible_satellites
            and source_idx is not None and reference_idx is not None
        )
        if st.button("Run SGP4 comparison", type="primary", disabled=run_disabled):
            try:
                result = score_two_tle(
                    source_records[source_idx],
                    reference_records[reference_idx],
                    start_dt,
                    hours,
                    step,
                )
                valid = result["position_difference_km"].dropna()
                if valid.empty:
                    st.error("No valid propagation points were produced. Check the TLEs and date range.")
                else:
                    st.session_state["tle_experiment"] = result
                    st.session_state["tle_experiment_meta"] = {
                        "source": source_records[source_idx][0],
                        "reference": reference_records[reference_idx][0],
                        "start": start_dt.isoformat(),
                        "hours": hours,
                        "step": step,
                    }
            except Exception as exc:
                st.error(f"Experiment failed: {exc}")

        if "tle_experiment" in st.session_state:
            result = st.session_state["tle_experiment"]
            valid = result["position_difference_km"].dropna()
            st.markdown("---")
            st.subheader("Reference-based disagreement")
            a, b, c, d = st.columns(4)
            a.metric("Valid samples", f"{len(valid):,}")
            b.metric("Mean difference", f"{valid.mean():.3f} km")
            c.metric("Median difference", f"{valid.median():.3f} km")
            d.metric("P90 difference", f"{valid.quantile(.90):.3f} km")

            st.plotly_chart(
                px.line(
                    result,
                    x="time_utc",
                    y="position_difference_km",
                    title="3D position difference between the two SGP4 propagations",
                    labels={"position_difference_km": "Position difference (km)", "time_utc": "UTC"},
                ),
                use_container_width=True,
            )
            st.dataframe(result, use_container_width=True, height=320)
            st.download_button(
                "Download experiment CSV",
                data=result.to_csv(index=False).encode("utf-8"),
                file_name="orbit_keeper_unseen_tle_comparison.csv",
                mime="text/csv",
            )


elif page == "Data Explorer":
    st.header("Data explorer")
    if not tables:
        st.warning("No readable CSV or Parquet tables were found.")
    else:
        selected = st.selectbox(
            "Choose any project table",
            table_paths,
            format_func=lambda x: str(Path(x).relative_to(PROJECT_ROOT)),
        )
        df = tables[selected]
        st.caption(f"{len(df):,} rows × {len(df.columns):,} columns")
        search = st.text_input("Filter rows (searches displayed text)", "")
        view = df
        if search:
            mask = df.astype(str).apply(
                lambda col: col.str.contains(re.escape(search), case=False, na=False)
            ).any(axis=1)
            view = df[mask]

        st.dataframe(view, use_container_width=True, height=500)
        st.download_button(
            "Download table as CSV",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name=Path(selected).stem + ".csv",
            mime="text/csv",
        )


elif page == "Figures & Reports":
    st.header("Figures and reports")

    if images:
        st.subheader(f"Saved figures ({len(images)})")
        selected_image = st.selectbox(
            "Choose figure",
            images,
            format_func=lambda p: str(p.relative_to(PROJECT_ROOT)),
        )
        st.image(str(selected_image), use_container_width=True)
        st.download_button(
            "Download figure",
            data=selected_image.read_bytes(),
            file_name=selected_image.name,
        )
    else:
        st.info("No image files were found in the archive.")

    st.markdown("---")
    if json_files:
        st.subheader("JSON results and metadata")
        selected_json = st.selectbox(
            "Choose JSON file",
            json_files,
            format_func=lambda p: str(p.relative_to(PROJECT_ROOT)),
        )
        payload = read_json(selected_json)
        st.json(payload)
        st.download_button(
            "Download JSON",
            data=selected_json.read_bytes(),
            file_name=selected_json.name,
            mime="application/json",
        )

    if text_files:
        st.subheader("Project notes and logs")
        selected_text = st.selectbox(
            "Choose report / log",
            text_files,
            format_func=lambda p: str(p.relative_to(PROJECT_ROOT)),
        )
        content = selected_text.read_text(encoding="utf-8", errors="replace")
        st.text_area("File contents", content, height=350)


elif page == "Project Inventory":
    st.header("Complete project inventory")
    inventory = []
    for file in FILES:
        inventory.append({
            "Relative path": str(file.relative_to(PROJECT_ROOT)),
            "Category": classify_file(file),
            "Extension": file.suffix.lower(),
            "Size": format_bytes(file.stat().st_size),
        })

    inventory_df = pd.DataFrame(inventory)
    st.dataframe(inventory_df, use_container_width=True, height=550)
    st.download_button(
        "Download inventory CSV",
        data=inventory_df.to_csv(index=False).encode("utf-8"),
        file_name="orbit_keeper_file_inventory.csv",
        mime="text/csv",
    )

    st.subheader("Archive metadata")
    manifest_files = [p for p in FILES if p.name.upper() == "EXPORT_MANIFEST.JSON"]
    if manifest_files:
        st.json(read_json(manifest_files[0]))
    else:
        st.caption("No EXPORT_MANIFEST.json found. Inventory was generated from extracted files.")

st.sidebar.markdown("---")
st.sidebar.caption("ORBIT//KEEPER • Research dashboard")
st.sidebar.caption("Archived outputs are read-only. New TLE experiments are exported separately.")
