#!/usr/bin/env python3
# Plots the newest KPM CSV file: download and upload throughput over time.
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")                 # no screen on the VM: draw straight to a file
import matplotlib.pyplot as plt

data_folder = Path.home() / "5g-ai-network" / "data"
newest_csv = sorted(data_folder.glob("kpm_*.csv"))[-1]

seconds, dl_mbps, ul_mbps = [], [], []
with open(newest_csv) as csv_file:
    rows = list(csv.DictReader(csv_file))
start_time = float(rows[0]["unix_time"])
for row in rows:
    seconds.append(float(row["unix_time"]) - start_time)
    dl_mbps.append(float(row["dl_thp_kbps"]) / 1000)
    ul_mbps.append(float(row["ul_thp_kbps"]) / 1000)

plt.figure(figsize=(9, 4))
plt.plot(seconds, dl_mbps, label="Download (DRB.UEThpDl)")
plt.plot(seconds, ul_mbps, label="Upload (DRB.UEThpUl)")
plt.xlabel("Time since start (s)")
plt.ylabel("Throughput (Mbit/s)")
plt.title("Live KPM from my 5G network (FlexRIC xApp)")
plt.legend()
plt.grid(True)
png_path = newest_csv.with_suffix(".png")
plt.savefig(png_path, dpi=120, bbox_inches="tight")
print(f"Saved plot to {png_path}")
