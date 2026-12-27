#!/usr/bin/env python3
# Rule-based closed-loop controller (Phase 2b).
# Measure (KPM from InfluxDB) -> decide (rules with hysteresis) -> act (RC slice PRB quota).
import csv
import os
import subprocess
import time
import urllib.request
from datetime import datetime
from pathlib import Path

# ---- Settings ----
DECISION_PERIOD_S   = 15      # how often the controller decides
RAISE_ABOVE         = 0.80    # raise the cap if usage > 80% of what the cap allows
LOWER_BELOW         = 0.30    # lower the cap if usage < 30% of what the cap allows...
LOW_WINDOWS_NEEDED  = 2       # ...for this many windows in a row
RAISE_STEP          = 30      # % points
LOWER_STEP          = 20      # % points
MIN_CAP, MAX_CAP    = 20, 100 # safety limits (%)
FULL_CELL_PRB_PCT   = 84.0    # measured: DL PRB use at full load with no cap (25 Dec 2026)

PROJECT_FOLDER = Path.home() / "5g-ai-network"
KILL_SWITCH    = PROJECT_FOLDER / "CONTROL_OFF"   # create this file to stop control
CONTROL_XAPP_FOLDER = Path.home() / "flexric/build/examples/xApp/c/control"
XAPP_CONFIG    = PROJECT_FOLDER / "configs/xapp_kpm_mon.conf"

INFLUX = "http://localhost:8086/api/v2"
INFLUX_TOKEN = "lab-token-change-me"
INFLUX_HEADERS = {"Authorization": f"Token {INFLUX_TOKEN}"}


def read_average_dl_prb(window_s):
    """Average DL PRB use (%) over the last window_s seconds, or None if no data."""
    flux_query = f'''from(bucket: "kpm")
  |> range(start: -{window_s}s)
  |> filter(fn: (r) => r._measurement == "kpm" and r._field == "dl_prb_pct")
  |> mean()'''
    request = urllib.request.Request(
        f"{INFLUX}/query?org=lab", data=flux_query.encode(), method="POST",
        headers={**INFLUX_HEADERS, "Content-Type": "application/vnd.flux",
                 "Accept": "application/csv"})
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            csv_lines = response.read().decode().strip().splitlines()
    except Exception as error:
        print(f"InfluxDB read failed: {error}")
        return None
    if len(csv_lines) < 2:
        return None
    header = csv_lines[0].split(",")
    values = csv_lines[1].split(",")
    return float(values[header.index("_value")])


def send_prb_cap(cap_pct):
    """Run the control xApp. Returns True if the gNB accepted (CONTROL ACK)."""
    try:
        result = subprocess.run(
            ["./xapp_oran_slice_ctrl", "-c", str(XAPP_CONFIG)],
            cwd=CONTROL_XAPP_FOLDER, env={**os.environ, "MAX_PRB": str(cap_pct)},
            capture_output=True, text=True, timeout=20)
        return result.returncode == 0 and "CONTROL-ACK" in result.stdout
    except subprocess.TimeoutExpired:
        return False


def log_decision_to_influx(cap_before, cap_after, average_prb, usage, accepted, reason_code):
    line = (f"decision cap_before={cap_before},cap_after={cap_after},"
            f"avg_dl_prb={average_prb},usage={usage},accepted={int(accepted)},"
            f"reason_code={reason_code} {int(time.time() * 1000)}")
    request = urllib.request.Request(
        f"{INFLUX}/write?org=lab&bucket=kpm&precision=ms", data=line.encode(),
        method="POST", headers={**INFLUX_HEADERS, "Content-Type": "text/plain"})
    try:
        urllib.request.urlopen(request, timeout=2)
    except Exception as error:
        print(f"InfluxDB write failed: {error}")


def decide(current_cap, average_prb, low_window_count):
    """The rules. Returns (new_cap, new_low_window_count, reason, reason_code)."""
    allowed_prb = FULL_CELL_PRB_PCT * current_cap / 100   # max PRB % the cap allows
    usage = average_prb / allowed_prb                       # 0 = idle, 1 = cap is full
    if usage > RAISE_ABOVE and current_cap < MAX_CAP:
        return min(MAX_CAP, current_cap + RAISE_STEP), 0, f"busy (usage {usage:.2f})", 1
    if usage < LOWER_BELOW:
        low_window_count += 1
        if low_window_count >= LOW_WINDOWS_NEEDED and current_cap > MIN_CAP:
            return max(MIN_CAP, current_cap - LOWER_STEP), 0, f"quiet (usage {usage:.2f})", -1
        return current_cap, low_window_count, f"quiet window {low_window_count} (usage {usage:.2f})", 0
    return current_cap, 0, f"ok (usage {usage:.2f})", 0


def main():
    decision_log_path = PROJECT_FOLDER / "data" / f"decisions_{datetime.now():%Y%m%d_%H%M%S}.csv"
    current_cap = MAX_CAP
    low_window_count = 0
    print(f"Controller started. Cap {current_cap}%. Kill switch: touch {KILL_SWITCH}")
    send_prb_cap(current_cap)

    with open(decision_log_path, "w", newline="") as log_file:
        log_writer = csv.writer(log_file)
        log_writer.writerow(["time", "avg_dl_prb", "usage", "cap_before", "cap_after",
                             "accepted", "reason"])
        try:
            while True:
                time.sleep(DECISION_PERIOD_S)
                now_text = datetime.now().strftime("%H:%M:%S")

                if KILL_SWITCH.exists():                   # safety: control switched off
                    if current_cap != MAX_CAP:
                        send_prb_cap(MAX_CAP)
                        current_cap = MAX_CAP
                    print(f"{now_text}  kill switch on, cap {MAX_CAP}%, paused")
                    continue

                average_prb = read_average_dl_prb(DECISION_PERIOD_S)
                if average_prb is None:
                    print(f"{now_text}  no KPM data, no decision (is the monitor running?)")
                    continue

                new_cap, low_window_count, reason, reason_code = decide(
                    current_cap, average_prb, low_window_count)
                usage = average_prb / (FULL_CELL_PRB_PCT * current_cap / 100)

                accepted = True
                if new_cap != current_cap:
                    accepted = send_prb_cap(new_cap)
                    if not accepted:
                        reason += " - REJECTED, keeping old cap"
                        new_cap = current_cap

                print(f"{now_text}  PRB {average_prb:5.1f}%  cap {current_cap:3d}% -> {new_cap:3d}%  {reason}")
                log_writer.writerow([now_text, f"{average_prb:.1f}", f"{usage:.2f}",
                                     current_cap, new_cap, accepted, reason])
                log_file.flush()
                log_decision_to_influx(current_cap, new_cap, average_prb, usage, accepted, reason_code)
                current_cap = new_cap
        except KeyboardInterrupt:
            print("\nStopping (Ctrl+C)")
        finally:
            # Runs on ANY exit (Ctrl+C, crash, error): never leave the cell throttled
            print("Restoring cap to 100%")
            send_prb_cap(MAX_CAP)
            print(f"Decisions saved in {decision_log_path}")


if __name__ == "__main__":
    main()
