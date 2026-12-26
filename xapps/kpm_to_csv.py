#!/usr/bin/env python3
# Reads the output of FlexRIC's C xApp (xapp_oran_moni) and saves each
# KPM report: one CSV row, and one data point in InfluxDB (for Grafana).
import sys
import csv
import time
import urllib.request
from datetime import datetime
from pathlib import Path

# Same order as the actions in configs/xapp_kpm_mon.conf
measurement_names = ["DRB.UEThpDl", "DRB.UEThpUl"]

INFLUX_URL = "http://localhost:8086/api/v2/write?org=lab&bucket=kpm&precision=ms"
INFLUX_TOKEN = "lab-token-change-me"

def send_to_influx(dl_kbps, ul_kbps, unix_time):
    # InfluxDB "line protocol": measurement field=value,field=value timestamp
    line = f"kpm dl_thp_kbps={dl_kbps},ul_thp_kbps={ul_kbps} {int(unix_time * 1000)}"
    request = urllib.request.Request(
        INFLUX_URL, data=line.encode(), method="POST",
        headers={"Authorization": f"Token {INFLUX_TOKEN}",
                 "Content-Type": "text/plain; charset=utf-8"})
    try:
        urllib.request.urlopen(request, timeout=2)
    except Exception as error:          # keep saving CSV even if InfluxDB is down
        print(f"InfluxDB write failed: {error}")

data_folder = Path.home() / "5g-ai-network" / "data"
data_folder.mkdir(exist_ok=True)
csv_path = data_folder / f"kpm_{datetime.now():%Y%m%d_%H%M%S}.csv"

try:
    with open(csv_path, "w", newline="") as csv_file:
        csv_writer = csv.writer(csv_file)
        csv_writer.writerow(["unix_time", "time", "dl_thp_kbps", "ul_thp_kbps"])
        print(f"Saving KPM reports to {csv_path} and InfluxDB")

        report_values = []
        for line in sys.stdin:
            if line.startswith("KPM-v3 ind_msg"):      # a new report starts
                report_values = []
            elif line.startswith("meas record"):       # one value in the report
                report_values.append(float(line.split("value")[1]))
                if len(report_values) == len(measurement_names):
                    now = time.time()
                    dl_kbps, ul_kbps = report_values
                    csv_writer.writerow([f"{now:.3f}",
                                         datetime.fromtimestamp(now).strftime("%H:%M:%S"),
                                         dl_kbps, ul_kbps])
                    csv_file.flush()
                    send_to_influx(dl_kbps, ul_kbps, now)
                    print(f"{datetime.now():%H:%M:%S}  DL {dl_kbps/1000:6.2f} Mbit/s   "
                          f"UL {ul_kbps/1000:6.2f} Mbit/s")
except KeyboardInterrupt:
    print(f"\nStopped. Data saved in {csv_path}")
