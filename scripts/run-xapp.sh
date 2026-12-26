#!/bin/bash
# Runs the FlexRIC KPM xApp and saves each report to CSV and InfluxDB.
cd ~/flexric/build/examples/xApp/c/monitor
stdbuf -oL ./xapp_oran_moni -c ~/5g-ai-network/configs/xapp_kpm_mon.conf | python3 ~/5g-ai-network/xapps/kpm_to_csv.py
