#!/usr/bin/env python3
# Reads the output of FlexRIC's C xApp (xapp_oran_moni) and saves
# each KPM report as one CSV row: time, download, upload.
import sys
import csv
import time
from datetime import datetime
from pathlib import Path

# Same order as the actions in configs/xapp_kpm_mon.conf
measurement_names = ["DRB.UEThpDl", "DRB.UEThpUl"]

data_folder = Path.home() / "5g-ai-network" / "data"
data_folder.mkdir(exist_ok=True)
csv_path = data_folder / f"kpm_{datetime.now():%Y%m%d_%H%M%S}.csv"

with open(csv_path, "w", newline="") as csv_file:
    csv_writer = csv.writer(csv_file)
    csv_writer.writerow(["unix_time", "time", "dl_thp_kbps", "ul_thp_kbps"])
    print(f"Saving KPM reports to {csv_path}")

    report_values = []
    for line in sys.stdin:                      # one line of xApp output at a time
        if line.startswith("KPM-v3 ind_msg"):   # a new report starts
            report_values = []
        elif line.startswith("meas record"):    # one value in the report
            value = float(line.split("value")[1])
            report_values.append(value)
            if len(report_values) == len(measurement_names):
                now = time.time()
                csv_writer.writerow([f"{now:.3f}",
                                     datetime.fromtimestamp(now).strftime("%H:%M:%S"),
                                     report_values[0], report_values[1]])
                csv_file.flush()                # save the row to disk now
                print(f"{datetime.now():%H:%M:%S}  DL {report_values[0]/1000:6.2f} Mbit/s   "
                      f"UL {report_values[1]/1000:6.2f} Mbit/s")
