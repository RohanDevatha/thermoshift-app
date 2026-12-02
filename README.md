# ThermoShift app (Bengaluru, Hyderabad, Delhi)

## Run
```
pip install -r requirements.txt
streamlit run app.py
```
Opens at http://localhost:8501. Pages: Manager dashboard, Rider app, Customer checkout.

## Data
`data/` holds the files the app reads (built from the master dataset by `prepare_data.py`):
weather_hourly.csv, ops_zone_hourly.csv, rider_roster.csv, rider_duty_daily.csv, zone_master.csv.

After you add real ERA5-Land downloads for Delhi and Hyderabad and rebuild the master dataset:
```
python prepare_data.py --master-csv thermoshift_master_hourly.csv --xlsx ThermoShift_Master_Dataset.xlsx
```

## What is real and what is not
- Weather: ERA5-Land / ERA5 reanalysis. Bengaluru is fully real; Hyderabad and Delhi are mostly synthetic (flagged in `data_source`).
- "Live" status is a replay of historical hours, not a forecast.
- Orders, riders, zones and duty logs are simulated, for May-June 2026 only.
- Heat-zone thresholds (28/31/33 C WBGT) and all money levers are placeholders: change them in the sidebar.
