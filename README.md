# AI-controlled 5G network

A complete 5G standalone network with an O-RAN near-RT RIC, running on a MacBook M1. Built as a personal learning project. The end goal is AI agents (xApps) that save energy and heal faults in the network.

**Status:** Phase 2b done. The network controls itself: a closed-loop xApp reads live measurements from the base station over E2 and changes the cell's radio resource cap over E2 RAN Control, with no human in the loop.

![Closed-loop controller in Grafana](docs/images/closed-loop-controller.png)

*The red staircase is the controller's PRB cap; the yellow line is the PRB use it measures. It lowers the cap when the cell is quiet, raises it when traffic arrives, and settles at 40% under light traffic.*

## Architecture

```mermaid
flowchart TD
    UE["srsUE (phone)<br/>netns ue1 · 10.45.1.2"] -->|ZMQ simulated radio| GNB["OCUDU gNB (base station)<br/>10.53.1.1"]
    GNB -->|"N2 (NGAP) + N3 (GTP-U)"| CORE["Open5GS core in Docker<br/>AMF + UPF · 10.53.1.2"]
    CORE -->|NAT on the VM| NET["Internet"]
    GNB -->|"E2: KPM reports every 1 s"| RIC["FlexRIC near-RT RIC"]
    RIC -->|E42| MON["Monitor xApp (C) + kpm_to_csv.py"]
    MON --> DB["InfluxDB"] --> GF["Grafana dashboard"]
    DB -->|"average PRB use, every 15 s"| CTRL["prb_controller.py<br/>(rules + safety)"]
    CTRL -->|"MAX_PRB"| RCX["Control xApp (C)"]
    RCX -->|E42| RIC
    RIC -->|"E2: RC control (slice PRB quota)"| GNB
    CTRL -->|decision log| DB
```

| Part | Software | Role |
|---|---|---|
| UE | srsRAN 4G srsUE | Simulated phone with a test SIM |
| gNB | OCUDU 26.10 (successor of srsRAN Project) | 5G base station with an E2 agent (KPM + RC) |
| Core | Open5GS in Docker | AMF (control), UPF (data), AUSF/UDM (SIM check) |
| RIC | FlexRIC (`br-flexric`), built natively for ARM64, with my patches | Near-RT RIC: connects xApps to the gNB |
| Monitor xApp | FlexRIC `xapp_oran_moni` + `xapps/kpm_to_csv.py` | Subscribes to KPM every 1 s, saves to CSV and InfluxDB |
| Control xApp | FlexRIC `xapp_oran_slice_ctrl`, adapted for OCUDU | Sends one E2SM-RC slice PRB quota command |
| Controller | `xapps/prb_controller.py` | Measure → decide → act loop with safety limits |
| Dashboard | InfluxDB 2.7 + Grafana in Docker | Live throughput, PRB use and controller decisions |
| Host | Ubuntu 22.04 ARM64 in UTM | 4 cores, 10 GB RAM |

## Measurements (E2SM-KPM)

| Name | Meaning |
|---|---|
| `DRB.UEThpDl` / `DRB.UEThpUl` | Download / upload throughput (kbit/s) |
| `RRU.PrbTotDl` / `RRU.PrbTotUl` | Share of radio resources (PRBs) in use (%) |

Example: a 28.8 Mbit/s download fills about 84% of the cell's downlink PRBs.

## Control (E2SM-RC)

OCUDU supports RC control action **2.6 Slice-level PRB quota**. My control xApp sets the maximum share of PRBs (`MAX_PRB`, in %) for slice SST 1 on PLMN 00101.

Manual test: `MAX_PRB=30` cut a 28.8 Mbit/s download to about 9 Mbit/s and PRB use from 84% to about 22%. `MAX_PRB=100` restored full speed. The gNB answers with a CONTROL ACK in 1–5 ms.

![Manual PRB limit](docs/images/rc-control-prb-limit.png)

## Closed-loop controller

`xapps/prb_controller.py` runs every 15 seconds:

1. **Measure:** average DL PRB use over the last 15 s, from InfluxDB.
2. **Decide:** usage = PRB used ÷ PRB the cap allows.
   - usage above 0.80 → raise the cap by 30 points
   - usage below 0.30 for 2 windows in a row → lower the cap by 20 points
   - otherwise keep it (hysteresis, so it does not flip back and forth)
3. **Act:** run the control xApp with the new `MAX_PRB`. Exit code 0 means the gNB accepted it.
4. **Log:** every decision goes to a CSV in `data/` and to InfluxDB, shown on the dashboard.

Safety:

- The cap never goes below 20% or above 100%.
- **Kill switch:** if the file `CONTROL_OFF` exists, the controller restores 100% and pauses.
- Any exit (Ctrl+C, a crash, InfluxDB down) restores 100%, so the cell is never left throttled.
- A rejected command keeps the old cap.

Test results (27 Dec 2026, decisions in `data/decisions_20261227_210549.csv`):

| Phase | Traffic | PRB used | What the cap did |
|---|---|---|---|
| A | none | 0% | 100 → 80 → 60 → 40 → 20, then held at the 20% floor |
| B | full iperf3 download | 17% → 84% | 20 → 50 → 80 → 100 in about 45 s |
| C | 5 Mbit/s | 15% | settled at 40% (usage 0.45), no flapping |
| Kill switch | none | 0% | back to 100%, paused while the file existed |

A PRB cap right-sizes capacity to demand; it does not save energy by itself. Phase 3 links the unused capacity to energy saving.

## How to run

1. Whole lab (monitoring, core, RIC, gNB, phone) in tmux: `./scripts/start-lab.sh`
2. Dashboard: open `http://<VM-IP>:3000`
3. Monitor xApp: `./scripts/run-xapp.sh`
4. Traffic: `iperf3 -s` on the VM, then `sudo ip netns exec ue1 iperf3 -c 10.53.1.1 -R -t 300`
5. Controller: `python3 xapps/prb_controller.py` (stop with Ctrl+C; kill switch: `touch CONTROL_OFF`)
6. One manual control command, from FlexRIC's `build/examples/xApp/c/control`: `MAX_PRB=30 ./xapp_oran_slice_ctrl -c ~/5g-ai-network/configs/xapp_kpm_mon.conf`
7. Plot a saved run: `python3 xapps/plot_kpm.py`

With ZMQ, restart the gNB every time you restart the phone. FlexRIC must be built with my patch: `git apply patches/flexric-ebuka.patch`.

## Problems I solved

- **Phone could not read the Registration Accept.** The core advertised three tracking areas, but srsUE only parses one. Found by decoding the NAS message byte by byte; confirmed in Wireshark (TAI list length 7 instead of 19).
- **No internet from the phone.** Added NAT and forwarding rules on the VM.
- **O-RAN SC RIC does not run on Apple M1.** Its images are amd64 only and crash under QEMU emulation. Switched to FlexRIC, built natively.
- **KPM reported 0 throughput.** The gNB's RLC metrics were off by default; enabling them fixed it (`metrics: layers: enable_rlc: true`).
- **FlexRIC Python xApps crash with a DU node.** The Python bridge drops the CU/DU ID. Worked around it by piping the C xApp into Python.
- **gNB build failed on Apple M1.** GCC 11 does not recognise the M1; set `-DMCPU=cortex-a76+crypto`.
- **The gNB silently ignored my RC control commands.** Turned on E2AP debug logs, then fixed FlexRIC's example to match OCUDU: use a gNB-DU UE ID, and wrap the parameters in the RRM Policy Ratio Group (ID 2) and Member (ID 6) structures the gNB expects.
- **A rejected control command crashed the whole RIC.** FlexRIC had no handler for RIC Control Failure. I removed the "untested code" assert in the decoder and wrote the missing handler, so the RIC logs the failure and keeps running.
- **The controller crashed when InfluxDB was down,** which could have left the cell throttled. Now a failed read means "no decision", and every exit restores 100%.

All my FlexRIC changes are in `patches/flexric-ebuka.patch`; the scripts that made them are in `patches/`.

## Repository layout

| Folder | Contents |
|---|---|
| `configs/` | gNB, UE, core and xApp configuration |
| `scripts/` | Start the lab, network setup, run the monitor xApp |
| `xapps/` | Monitor parser, plotter and the closed-loop controller |
| `monitoring/` | InfluxDB + Grafana (Docker Compose) and the dashboard JSON |
| `patches/` | My FlexRIC changes |
| `data/` | Example measurement and decision logs |
| `captures/` | Wireshark capture of the NAS registration |
| `docs/` | Notes and screenshots |

## Roadmap

- [x] Phase 0: Linux, Git, Docker basics
- [x] Phase 1: working 5G network with internet
- [x] Phase 2: RIC and xApp monitoring (KPM over E2, CSV, live Grafana)
- [x] Phase 2b: closed-loop control (RC over E2, rule-based controller, safety limits)
- [ ] Phase 3: energy-aware traffic and resource control with a learning agent (main AI goal)
- [ ] Phase 3b: self-healing xApp (fault detection and recovery)
- [ ] Phase 4: package, test and demo

## Credits

This project is built on open-source software written by others:

- [OCUDU](https://gitlab.com/ocudu): 5G base station (gNB)
- [Open5GS](https://github.com/open5gs/open5gs): 5G core
- [srsRAN 4G](https://github.com/srsran/srsRAN_4G): srsUE, the simulated phone
- [FlexRIC](https://gitlab.eurecom.fr/mosaic5g/flexric): near-RT RIC and the example xApps I adapted
- InfluxDB and Grafana: data storage and dashboard

My own work is the integration, the closed-loop controller, the monitoring scripts, the dashboard and the FlexRIC fixes.

## License

My own code is under the [MIT License](LICENSE), with these exceptions:

- FlexRIC code in `patches/`, and `configs/xapp_kpm_mon.conf`, stay under [FlexRIC's license](licenses/FlexRIC-LICENSE).
- Files in `configs/` with a Software Radio Systems or OCUDU copyright header stay under [OCUDU's license](licenses/OCUDU-LICENSE). I changed some of them for this lab.
