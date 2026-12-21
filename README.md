# ORBIT//KEEPER

**Historical ISS orbit analysis and short-term orbit forecasting**

[Open the live Streamlit interface](https://orbit-keeper-hvxw6myhdp5husxr8ee8gn.streamlit.app/) · [View the project on GitHub](https://github.com/amnafatimaa6-ops/Orbit-Keeper) · [View `app.py`](https://github.com/amnafatimaa6-ops/Orbit-Keeper/blob/main/app.py)

ORBIT//KEEPER is an undergraduate space-science project that studies the orbit of the International Space Station (ISS). It uses historical satellite tracking data, tests how well an orbit model follows later observations, investigates changes in the ISS orbit, and creates saved forecasts for future times.

---
## Project Demonstrations

### ORBIT//KEEPER CONTROL

<p align="center">
  <img src="demo.gif" width="100%" alt="ORBIT//KEEPER Dashboard Demo">
</p>

### Orbital Experiments

<p align="center">
  <img src="experiment.gif" width="100%" alt="ORBIT//KEEPER Experimental Demo">
</p>

## 1. The idea, in simple words

A satellite does not stay in one place. It travels around Earth along a path called an **orbit**.

Imagine throwing a ball. The ball moves forward, while gravity pulls it towards the ground. A satellite also moves forward while Earth's gravity continually pulls it towards Earth. Because it is moving very fast, it keeps travelling around the planet instead of simply falling straight down.

But a satellite's path is not perfectly fixed. Earth's shape is not perfectly round, and the very thin atmosphere at the ISS's altitude creates a small amount of drag. A spacecraft can also change its orbit by using its thrusters.

To calculate where a satellite may be later, we need information about its orbit and a mathematical model of how it moves. That is what this project explores.

## 2. What does ORBIT//KEEPER do?

Think of the project as keeping a history book of the ISS's orbit.

1. **Collects records:** It gathers historical tracking records for the ISS.
2. **Checks the records:** It checks whether the records are valid and removes exact duplicates.
3. **Studies the orbit:** It examines how orbital measurements change over time.
4. **Tests a prediction method:** It starts with an older tracking record, predicts a later position, and compares that prediction with a later tracking record.
5. **Investigates errors:** It studies cases where the prediction differs from the later reference, including possible data gaps and orbit changes.
6. **Makes a saved forecast:** It uses a selected tracking record to calculate the ISS's predicted position at future times.
7. **Checks forecasts later:** It can compare saved forecasts with tracking records that become available after the forecast was made.

The project focuses on the **ISS**, not every satellite in orbit.

**What kind of system is it?** The notebook is a physics-based orbit-analysis and forecasting project. It does not train a machine-learning model. Its main prediction method is SGP4, alongside separate numerical orbital-model experiments.

## 3. A few space terms, explained

| Term | Simple explanation |
|---|---|
| **ISS** | The International Space Station, a crewed research laboratory that orbits Earth. |
| **NORAD ID** | A catalogue number used to identify an object in space. The ISS number used here is `25544`. |
| **TLE** | Two Lines of Elements. A compact record containing information about a satellite's orbit at a particular time. Think of it as a dated snapshot of the orbit. |
| **TLE epoch** | The date and time to which that TLE record refers. It is not necessarily the time when the record was downloaded. |
| **SGP4** | A standard mathematical model used to calculate satellite positions from TLE data. |
| **Orbit propagation** | Calculating where an object is expected to be at another time using its current orbital information. |
| **Forecast horizon** | How far into the future a prediction is made, such as 6 or 24 hours. |
| **Backtesting** | Testing a method on past data in time order: make a prediction from an earlier record, then compare it with a later record. |
| **B\*** | A drag-related parameter included in a TLE. It is used in the SGP4 model and can also be studied when building approximate drag experiments. |
| **RAAN** | Right Ascension of the Ascending Node. It describes the direction of a satellite's orbital plane around Earth. |

## 4. Data used

The notebook collects historical TLE records for the ISS (NORAD ID `25544`) using the IAU CPS SatChecker TLE-data endpoint. The records include source labels for Space-Track and CelesTrak.

The requested historical interval begins on **1 July 2019** and ends at the **18 December 2026** boundary. The latest TLE epoch in the notebook's displayed acquisition audit is **17 December 2026 at 20:04:38 UTC**.

### Data-quality audit

The notebook's displayed acquisition report gives these results:

| Audit step | Records |
|---|---:|
| Raw records received | 14,625 |
| Valid records before duplicate removal | 14,521 |
| Rejected records | 104 |
| Exact duplicate records removed | 296 |
| Unique TLE records kept | 14,225 |
| Unique TLE epochs | 10,364 |
| Epochs with competing element sets | 3,861 |

A record is checked for the ISS catalogue number, TLE line format, line checksums, epoch range, and whether the SGP4 library can initialise it. Exact duplicate TLE line pairs are removed. Different TLE records that share an epoch are retained for the audit rather than silently treated as identical.

The report shows a median interval of about **3.25 hours** between the retained TLE records. It also records a maximum gap of about **631.22 hours**. This matters: the historical record is not evenly spaced, and a long gap can make a comparison less representative.

These counts describe the notebook run shown here. A new data download can produce different counts.

## 5. How the main forecast test works

The main historical test uses **SGP4**.

Here is the process:

1. Choose an earlier ISS TLE.
2. Use SGP4 to calculate the ISS position at a later time.
3. Find a later TLE whose epoch is close to the requested forecast time.
4. Use that later TLE with SGP4 to calculate a reference position at the same comparison time.
5. Measure the distance between the two calculated positions.

The notebook tests nominal forecast horizons of **3, 6, 12, 24, 48, and 72 hours**. A later reference is accepted only when its epoch is within the notebook's two-hour tolerance of the requested horizon.

The historical test is chronological: the later part of the ordered dataset is used for testing rather than randomly mixing past and future records. The displayed main backtest contains **303 comparisons**, covering test origins from **3 February 2025 to 17 December 2026**.

### Main backtest results

The table below reports the position-error statistics printed by the notebook. Lower error means the two calculated positions were closer.

| Forecast horizon | Comparisons | Median position error | 95th-percentile error |
|---:|---:|---:|---:|
| 3 hours | 22 | 0.212 km | 1.553 km |
| 6 hours | 43 | 0.240 km | 1.145 km |
| 12 hours | 36 | 0.380 km | 1.694 km |
| 24 hours | 63 | 0.703 km | 5.027 km |
| 48 hours | 76 | 2.550 km | 16.973 km |
| 72 hours | 63 | 5.908 km | 505.991 km |

The median error is the middle value when the errors are ordered. The 95th percentile helps show the size of the larger errors. The particularly large 72-hour 95th-percentile value shows that some long-horizon cases were much less accurate than the typical case.

**Important:** the later TLE is not a perfect measurement of the ISS's true position. It is another orbit solution, and the notebook uses SGP4 with that later TLE to create a comparison reference. The results are therefore a consistency test between orbit solutions, not a direct measurement of absolute real-world position error.

## 6. Other orbital work in the notebook

The project goes beyond generating forecasts. It also contains several investigations.

### A. Orbital data and event investigation

- Compares records from different data sources.
- Studies changes in orbital elements over time.
- Screens TLE changes for possible orbital events or manoeuvre-related patterns.
- Investigates unusually large forecast errors and checks nearby TLE records.
- Examines the November 2025 ISS reboost period against a NASA station update.

A change detected in TLE data is a **candidate event**, not automatic proof of a manoeuvre. The notebook treats event screening as an investigation that needs supporting evidence.

### B. Independent orbital models

The notebook implements and compares several models:

- **Two-body model:** includes Earth's basic gravitational attraction.
- **J2 model:** adds an approximation for the effect of Earth's equatorial bulge.
- **J2 plus atmospheric drag:** adds an approximate atmospheric-drag term.
- **SGP4:** propagates the orbit using the TLE-based SGP4 model.

The notebook also checks numerical integration behaviour, including convergence tests and conservation checks for energy and angular momentum where applicable.

### C. RAAN and Earth's shape

Earth is not a perfect sphere. Its equatorial bulge affects the orientation of satellite orbits over time. The notebook studies this effect through **RAAN precession** and compares a theoretical J2 rate with rates calculated from the numerical model and historical TLE data.

### D. Atmospheric-drag experiments

The notebook tests approximate drag models, including an experiment that uses the TLE B\* parameter to scale a drag term.

In the later displayed B\*-drag experiment, the model improved the J2-only model's median position error at 24, 48, and 72 hours. However, it did **not** outperform SGP4 in those comparisons:

| Horizon | J2 median error | J2 + B\* drag median error | SGP4 median error |
|---:|---:|---:|---:|
| 6 hours | 0.311 km | 0.295 km | 0.220 km |
| 12 hours | 0.626 km | 0.668 km | 0.553 km |
| 24 hours | 3.006 km | 1.109 km | 0.699 km |
| 48 hours | 14.016 km | 4.369 km | 2.044 km |
| 72 hours | 32.359 km | 9.966 km | 4.155 km |

This is an experimental result from the notebook's held-out comparison, not evidence that the custom drag model is a replacement for SGP4. The notebook's paired audit also labels the earlier fitted-drag experiment `EXPERIMENTAL_NO_GENERAL_IMPROVEMENT`. Different drag experiments should not be mixed together as if they were one model.

## 7. Saved future forecasts

The notebook can save a forecast using the most recent available TLE in its selected dataset. In the displayed run, it generated five forecast targets:

- 1 hour ahead
- 3 hours ahead
- 6 hours ahead
- 12 hours ahead
- 24 hours ahead

Each saved forecast includes information such as:

- the forecast creation time in UTC;
- the TLE epoch used as the starting information;
- the target time;
- the forecast horizon;
- the predicted position and velocity components;
- the coordinate frame (`TEME`);
- the model name (`SGP4`);
- the ISS catalogue number.

The notebook also records a SHA-256 hash of the source TLE lines so the exact input element set can be identified later.

### Why the age of the TLE matters

A forecast can be calculated at the current time even when its input TLE is old. But the calculation does not magically make that input new.

In the displayed frozen-forecast run, the source TLE was about **81.2 hours old** when the forecast was created. The notebook explicitly records this age. A forecast based on an older TLE should be interpreted with that limitation in mind.

The notebook also includes a later-scoring step. In the displayed run, **0 of the 5 forecast targets had been scored** because their target times had not yet been reached at the time of that scoring check. This is a pending evaluation, not a successful validation.

## 8. The Streamlit interface

The project includes a browser-based dashboard called **ORBIT//KEEPER CONTROL**. It is built with Streamlit and uses a dark, space-themed layout.

**[Open the live dashboard](https://orbit-keeper-hvxw6myhdp5husxr8ee8gn.streamlit.app/)**

The dashboard is designed to explore the files produced by the research notebook. It reads the exported project archive and displays the saved results. It does not silently rerun the notebook's original physics calculations, retrain models, or change archived scientific outputs.

### Loading the project archive

The app looks for the ZIP archive named `ORBIT_KEEPER_COMPLETE_20261221_054101.zip` in the same folder as `app.py`. If it is not there, a user can upload a project ZIP through the sidebar.

The sidebar includes an **Extract / refresh project data** button. The app checks the ZIP for basic archive integrity and rejects archive paths that would extract outside the intended data folder. It then searches the extracted project files and loads supported tables and reports.

The dashboard recognises:
- CSV and Parquet files as data tables;
- JSON files as structured results or metadata;
- PNG, JPG, JPEG and WEBP files as figures;
- TXT, Markdown and LOG files as notes and reports.

### Dashboard pages

The sidebar navigation contains eight pages:

| Page | What it lets the user do |
|---|---|
| **Mission Overview** | See the number of discovered project files, readable tables, figures and total extracted size. View a chart showing the file categories, inspect a summary of available tables, and see which types of project artefacts were detected. |
| **Forecast Archive** | Open a saved forecast or backtest table, inspect its rows, choose a horizontal axis and numeric series for an interactive line chart, and download the selected table. |
| **Physics Laboratory** | Browse saved physics-result tables, such as results identified as J2, drag, B\*, RAAN, energy or convergence outputs. Select a numeric quantity and plot it against another column or the row index. |
| **Validation & Error** | Inspect validation, audit, backtest and error tables. Select a numeric metric to view its count, mean, median and 90th percentile, and display a histogram. Download the selected table. |
| **Unseen TLE Experiment** | Upload a source TLE file and a separate later-reference TLE file, choose an element set from each, set a UTC start date and time, choose an evaluation horizon and sampling interval, and run an SGP4 comparison. View the resulting position-difference metrics, time-series plot and data table, then download the experiment as CSV. |
| **Data Explorer** | Select any readable CSV or Parquet table, search its displayed text for matching rows, inspect the filtered table and download the full selected table as CSV. |
| **Figures & Reports** | Open and download saved figures, inspect and download JSON results or metadata, and read text-based project notes and logs. |
| **Project Inventory** | Browse the discovered files with their relative paths, detected categories, file extensions and sizes. Download the inventory as CSV and inspect `EXPORT_MANIFEST.json` when it is included in the archive. |

### The Unseen TLE Experiment, step by step

This is the dashboard's interactive calculation feature. It is separate from the archived forecast tables.

1. Upload a **source TLE**: the orbital element set you want to start from.
2. Upload a **reference TLE**: a second element set used for comparison.
3. If a file contains multiple TLE records, select the record to use from each file.
4. Choose the evaluation start date and time in UTC.
5. Set the evaluation horizon from **1 to 168 hours**.
6. Choose a sampling interval of **1, 2, 5, 10, 15, 30 or 60 minutes**.
7. Select **Run SGP4 comparison**.

The app propagates both selected TLEs to the same timestamps using SGP4. It calculates the three-dimensional distance between the two propagated positions at each timestamp.

The results include:
- number of valid comparison samples;
- mean position difference in kilometres;
- median position difference in kilometres;
- 90th-percentile position difference in kilometres;
- an interactive plot of position difference over UTC time;
- a table of the calculated positions and differences;
- a downloadable CSV file.

**How to interpret this experiment:** it measures disagreement between two TLE-based SGP4 propagations. The later reference TLE is not perfect ground truth, so the result must not be described as the exact real-world position error. The app also requires the user to supply both TLE files; this page is not an automatic live satellite-tracking feed.

### What the dashboard does not do

It is important to separate the notebook's research pipeline from the dashboard's role:

- The notebook performs the original data collection, historical analysis, backtesting and physics experiments.
- The dashboard displays the saved project artefacts included in the ZIP archive.
- The dashboard's Unseen TLE Experiment performs a new, user-supplied two-TLE SGP4 comparison.
- The dashboard does not automatically download new TLE data.
- The dashboard does not rerun the notebook's J2 or atmospheric-drag numerical experiments.
- The dashboard does not automatically validate a frozen forecast against future observations.

This separation makes it clear which results are archived research outputs and which results are generated by a user's new experiment in the interface.

## 9. Tools and libraries

The notebook uses:

- **Python** for the project code.
- **NumPy** for numerical calculations.
- **Pandas** for handling and analysing tables of TLE data.
- **Requests** for retrieving historical records from the data endpoint.
- **Matplotlib** for notebook plots.
- **Plotly** for interactive charts in the Streamlit dashboard.
- **SciPy** for numerical integration and optimisation.
- **python-sgp4 (`sgp4`)** for satellite orbit propagation.
- **Google Colab and Google Drive** for running the notebook and storing project files.
- **Streamlit** for the web interface.

## 10. Running the notebook

The notebook was written for Google Colab and uses Google Drive for project storage.

1. Open the notebook in Google Colab.
2. Run the setup and data-acquisition cells.
3. Allow the notebook to mount Google Drive when prompted.
4. Run the analysis cells in order, because later cells use files and variables created earlier.
5. Review the saved audit tables, figures, backtest results, and frozen forecasts in the project data folders.

The notebook installs the main Python libraries it needs in its setup cells. The historical data-acquisition step requires an internet connection.

## 11. Project structure

The notebook creates the following main folders inside `ORBIT_KEEPER_V2`:

```text
ORBIT_KEEPER_V2/
└── DATA/
    ├── RAW/              Original downloaded responses
    ├── PROCESSED/        Cleaned TLE data and backtest results
    ├── AUDIT/            Data checks, comparisons, and investigation tables
    ├── FROZEN_FORECASTS/ Saved forecasts for later evaluation
    └── FIGURES/          Generated project plots
```

The complete export cell packages the project files into a ZIP archive. The exact files in an export can change as new analyses and forecasts are added.

## 12. Current limitations

ORBIT//KEEPER is a research and learning project. It is **not** an operational satellite-control or collision-avoidance system.

- It currently focuses on one object: the ISS.
- TLE data is an estimate of an orbit, not a continuous, perfect measurement.
- Historical comparisons use a later TLE propagated with SGP4 as the reference. This is useful for consistency testing but is not ground truth.
- Historical TLE records have uneven time gaps, including some long gaps.
- Long-horizon errors can be much larger than short-horizon errors.
- The age of the input TLE affects how a forecast should be interpreted.
- The custom drag models are experimental. The B\*-based experiment improved the J2-only model in the displayed longer-horizon tests, but SGP4 remained more accurate in those comparisons.
- A candidate event detected from TLE changes needs independent confirmation before it can be treated as a confirmed manoeuvre.
- A saved forecast is not validated until a suitable later reference becomes available and the scoring process can compare it.

## 13. Future work

Possible next steps for the project include:

1. **Keep collecting new TLE data.** This will extend the historical record and make future evaluations possible.
2. **Score every frozen forecast.** Compare each saved forecast with later TLE records once the target time has passed and a suitable reference is available.
3. **Track TLE age more carefully.** Show a clear warning when the input data is old, and study how forecast error changes with TLE age.
4. **Improve event verification.** Compare candidate events with more independent records and documented ISS manoeuvre information.
5. **Improve the drag experiments.** Test the assumptions against more held-out periods and different atmospheric conditions before making stronger claims.
6. **Expand the validation.** Use more test cases, report uncertainty and error distributions, and keep validation data separate from final test data.
7. **Extend beyond the ISS.** Adapt the data pipeline to additional satellites after the single-ISS workflow is reliable.
8. **Improve the interface.** Make data age, forecast time, model used, validation status, and known limitations easy to see.

## 14. Project links

- **Live interface:** https://orbit-keeper-hvxw6myhdp5husxr8ee8gn.streamlit.app/
- **GitHub repository:** https://github.com/amnafatimaa6-ops/Orbit-Keeper
- **Streamlit app source:** https://github.com/amnafatimaa6-ops/Orbit-Keeper/blob/main/app.py
- **NASA ISS update used in the November 2025 investigation:** https://www.nasa.gov/blogs/spacestation/2025/11/19/station-orbiting-higher-as-exercise-research-and-maintenance-continue/

---

## Unseen TLE Experiment — Independent Element-Set Disagreement

### Overview

The Unseen TLE Experiment evaluates the positional disagreement between two independently supplied Two-Line Element (TLE) sets describing the International Space Station (ISS), NORAD catalogue ID 25544.

Rather than comparing a forecast against an assumed exact orbital trajectory, this experiment propagates both element sets independently using the SGP4 orbital propagation model and compares their calculated positions at common evaluation timestamps.

The experiment is designed to investigate how differences in orbital element estimates and propagation intervals influence predicted satellite positions.

**Important:** This is a reference-TLE disagreement experiment. The later TLE is not treated as exact ground truth, and the resulting positional difference must not be interpreted as measured ISS orbital error.

### 1. Input Element Sets

Two independently supplied ISS element sets were used:

| Parameter | Source TLE | Reference TLE |
|---|---|---|
| File | ISS_SOURCE_TLE_20260513.txt | ISS_REFERENCE_TLE_20260810.txt |
| Satellite | ISS (ZARYA) | ISS (ZARYA) |
| NORAD ID | 25544 | 25544 |
| Epoch | 2026-05-13 10:11:17 UTC | 2026-08-10 04:21:53 UTC |
| Mean motion | 15.49203550 rev/day | 15.49401465 rev/day |

Both element sets identify the same satellite. Their epochs are separated by approximately 2,130.18 hours (88.76 days).

### 2. Evaluation Configuration

Both TLEs were independently propagated using SGP4 to a common evaluation window.

| Parameter | Configuration |
|---|---|
| Evaluation date | 2026-12-21 |
| Start time | 06:55 UTC |
| Evaluation horizon | 24 hours |
| Sampling interval | 10 minutes |
| Successful comparison samples | 145 |

The evaluation window begins after both TLE epochs, making this a forward-propagation experiment.

At the evaluation start:

- Source TLE age: 221.86 days.
- Reference TLE age: 133.11 days.

Both element sets therefore have substantial epoch offsets relative to the evaluation window. The application flags offsets exceeding 14 days as a caution condition. This is an interpretive warning threshold, not a universal SGP4 validity limit.

### 3. Methodology

Each TLE was independently propagated using SGP4 to calculate its predicted Cartesian position at the same UTC timestamps.

The positional disagreement was calculated using the Euclidean distance between the two propagated position vectors:

\[
\Delta r =
\sqrt{
(x_s-x_r)^2+
(y_s-y_r)^2+
(z_s-z_r)^2
}
\]

Where:

- \(s\) denotes the source TLE propagation.
- \(r\) denotes the reference TLE propagation.
- \(\Delta r\) is the distance between the two calculated positions, expressed in kilometres.

This produces a time series of positional disagreement throughout the evaluation window.

### 4. Experimental Results

The experiment produced 145 successful comparison samples.

| Metric | Result |
|---|---:|
| Mean positional disagreement | 13,578.828 km |
| Median positional disagreement | 13,579.169 km |
| 90th percentile disagreement | 13,582.326 km |

The mean and median are closely aligned, while the 90th percentile remains near the same magnitude. This indicates that the disagreement was consistently large throughout the sampled evaluation interval.

The two independently propagated trajectories therefore exhibited substantial positional divergence.

### 5. Interpretation

The observed disagreement is associated with the use of different initial orbital element sets and their propagation over substantial intervals beyond their respective epochs.

Small differences in orbital parameters, particularly those affecting orbital period and phase, can accumulate during propagation and produce large differences in predicted Cartesian positions.

The experiment demonstrates that two TLEs describing the same satellite can produce substantially different propagated positions when evaluated far beyond their original epochs.

However, the results do not establish which element set provides the more accurate representation of the ISS orbit. Neither TLE was independently validated against precise orbit determination data or contemporaneous tracking observations.

Consequently, the approximately 13,579 km mean disagreement represents model-to-model positional disagreement, not measured satellite positioning error.

### 6. Scientific Significance

This experiment highlights an important limitation of orbital forecasting based exclusively on historical TLE data: propagation results must be interpreted in the context of element-set age, orbital parameter differences and the availability of independent reference observations.

It also establishes a foundation for further ORBIT//KEEPER experiments involving:

- TLE age and propagation sensitivity.
- Positional disagreement across different element-set epochs.
- Short-term versus long-term propagation comparisons.
- Fresh-reference TLE validation.
- Error growth analysis against independently obtained orbital observations.

**Conclusion:** ORBIT//KEEPER successfully propagated two independently supplied ISS TLEs to a common evaluation window and quantified their positional disagreement. The resulting approximately 13,579 km mean separation demonstrates substantial divergence between the two long-range SGP4 predictions, while also highlighting the importance of TLE freshness and independent orbital validation.
