"""
Builds the small data files the app reads from the master files.
Re-run this whenever you rebuild the master dataset (e.g. after adding real ERA5-Land CSVs).

python prepare_data.py --master-csv thermoshift_master_hourly.csv --xlsx ThermoShift_Master_Dataset.xlsx
"""
import argparse
from pathlib import Path

import pandas as pd

CITIES = ["Bengaluru", "Hyderabad", "Delhi"]

ap = argparse.ArgumentParser()
ap.add_argument("--master-csv", required=True)
ap.add_argument("--xlsx", required=True)
ap.add_argument("--out", default=str(Path(__file__).parent / "data"))
a = ap.parse_args()
out = Path(a.out)
out.mkdir(exist_ok=True)

w = pd.read_csv(a.master_csv)
w = w[w.city.isin(CITIES)]
w.to_csv(out / "weather_hourly.csv", index=False)
print("weather_hourly.csv", len(w))

sheets = pd.read_excel(a.xlsx, sheet_name=["Ops_Zone_Hourly", "Rider_Roster", "Rider_Duty_Daily", "Zone_Master"])
ops = sheets["Ops_Zone_Hourly"]
ops = ops[ops.city.isin(CITIES)]
ops.to_csv(out / "ops_zone_hourly.csv", index=False)
sheets["Rider_Roster"].query("city in @CITIES").to_csv(out / "rider_roster.csv", index=False)
sheets["Rider_Duty_Daily"].query("city in @CITIES").to_csv(out / "rider_duty_daily.csv", index=False)
sheets["Zone_Master"].query("city in @CITIES").to_csv(out / "zone_master.csv", index=False)
print("ops rows", len(ops))
