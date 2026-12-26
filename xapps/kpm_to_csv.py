#!/usr/bin/env python3
# Reads the output of FlexRIC's C xApp (xapp_oran_moni) and saves each
# KPM report: one CSV row, and one data point in InfluxDB (for Grafana).
import sys
import csv
import time
import urllib.request
from datetime import datetime
from pathlib import Path

# Same order as the actions in configs/xapp_kpm_mon.conf -> (KPM name, column name)
measurements = [
    ("DRB.UEThpDl",  "dl_thp_kbps"),
    ("DRB.UEThpUl",  "ul_thp_kbps"),
    ("RRU.PrbTotDl", "dl_prb_pct"),
    ("RRU.PrbTotUl", "ul_prb_pct"),
]
column_names = [column for _, column in measurements]

INFLUX_URL = "http://localhost:8086/api/v2/write?org=lab&bucket=kpm&precision=ms"
INFLUX_TOKEN = "lab-token-change-me"

def send_to_influx(report_values, unix_time):
    # Line protocol: kpm dl_thp_kbps=28843,ul_thp_kbps=410,... 1735214000000
    fields = ",".join(f"{name}={value}" for name, value in zip(column_names, report_values))
    line = f"kpm {fields} {int(unix_time * 1000)}"
    request = urllib.request.Request(
        INFLUX_URL, data=line.encode(), method="POST",
        headers={"Authorization": f"Token {INFLUX_TOKEN}",
                 "Content-Type": "text/plain; charset=utf-8"})
    try:
        urllib.request.urlopen(request, timeout=2)
    except Exception as error:
        print(f"InfluxDB write failed: {error}")

data_folder = Path.home() / "5g-ai-network" / "data"
data_folder.mkdir(exist_ok=True)
csv_path = data_folder / f"kpm_{datetime.now():%Y%m%d_%H%M%S}.csv"

try:
    with open(csv_path, "w", newline="") as csv_file:
        csv_writer = csv.writer(csv_file)
        csv_writer.writerow(["unix_time", "time"] + column_names)
        print(f"Saving KPM reports to {csv_path} and InfluxDB")

        report_values = []
        for line in sys.stdin:
            if line.startswith("KPM-v3 ind_msg"):
                report_values = []
            elif line.startswith("meas record"):
                report_values.append(float(line.split("value")[1]))
                if len(report_values) == len(measurements):
                    now = time.time()
                    csv_writer.writerow([f"{now:.3f}",
                                         datetime.fromtimestamp(now).strftime("%H:%M:%S")]
                                        + report_values)
                    csv_file.flush()
                    send_to_influx(report_values, now)
                    dl_kbps, ul_kbps, dl_prb, ul_prb = report_values
                    print(f"{datetime.now():%H:%M:%S}  DL {dl_kbps/1000:6.2f} Mbit/s  "
                          f"UL {ul_kbps/1000:5.2f} Mbit/s  PRB DL {dl_prb:5.1f}%  UL {ul_prb:5.1f}%")
except KeyboardInterrupt:
    print(f"\nStopped. Data saved in {csv_path}")
