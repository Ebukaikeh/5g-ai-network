# AI-controlled 5G network

A complete 5G standalone network with an O-RAN near-RT RIC, running on a MacBook M1. Built as a personal learning project. The end goal is AI agents (xApps) that save energy and heal faults in the network.

**Status:** Phase 2 done. An xApp reads live measurements from the base station over E2, saves them, and shows them on a live Grafana dashboard.

## Architecture

```mermaid
flowchart TD
    UE["srsUE (phone)<br/>netns ue1 · 10.45.1.2"] -->|ZMQ simulated radio| GNB["OCUDU gNB (base station)<br/>10.53.1.1"]
    GNB -->|"N2 (NGAP) + N3 (GTP-U)"| CORE["Open5GS core in Docker<br/>AMF + UPF · 10.53.1.2"]
    CORE -->|NAT on the VM| NET["Internet"]
    GNB -->|"E2 (KPM reports)"| RIC["FlexRIC near-RT RIC"]
    RIC -->|E42| XAPP["KPM xApp (C)"]
    XAPP -->|pipe| PY["kpm_to_csv.py"]
    PY --> CSV["CSV files"]
    PY --> DB["InfluxDB"] --> GF["Grafana dashboard"]
```

| Part | Software | Role |
|---|---|---|
| UE | srsRAN 4G srsUE | Simulated phone with a test SIM |
| gNB | OCUDU 26.10 (successor of srsRAN Project) | 5G base station with an E2 agent |
| Core | Open5GS in Docker | AMF (control), UPF (data), AUSF/UDM (SIM check) |
| RIC | FlexRIC (`br-flexric`), built natively for ARM64 | Near-RT RIC: connects xApps to the gNB |
| xApp | FlexRIC `xapp_oran_moni` + my Python script | Subscribes to KPM every 1 s, saves to CSV and InfluxDB |
| Dashboard | InfluxDB 2.7 + Grafana in Docker | Live throughput and radio resource use |
| Host | Ubuntu 22.04 ARM64 in UTM | 4 cores, 10 GB RAM |

## Measurements (E2SM-KPM)

| Name | Meaning |
|---|---|
| `DRB.UEThpDl` / `DRB.UEThpUl` | Download / upload throughput (kbit/s) |
| `RRU.PrbTotDl` / `RRU.PrbTotUl` | Share of radio resources (PRBs) in use (%) |

Example: a 28.8 Mbit/s download fills about 84% of the cell's downlink PRBs.

## How to run

1. Whole lab (core, RIC, gNB, phone) in tmux: `./scripts/start-lab.sh`
2. Dashboard: `cd monitoring && docker compose up -d`, then open `http://<VM-IP>:3000`
3. Traffic: `iperf3 -s` on the VM, then `sudo ip netns exec ue1 iperf3 -c 10.53.1.1 -R -t 300`
4. xApp: `./scripts/run-xapp.sh`
5. Plot a saved run: `python3 xapps/plot_kpm.py`

With ZMQ, restart the gNB every time you restart the phone.

## Problems I solved

- **Phone could not read the Registration Accept.** The core advertised three tracking areas, but srsUE only parses one. Found by decoding the NAS message byte by byte; confirmed in Wireshark (TAI list length 7 instead of 19).
- **No internet from the phone.** Added NAT and forwarding rules on the VM.
- **O-RAN SC RIC does not run on Apple M1.** Its images are amd64 only and crash under QEMU emulation. Switched to FlexRIC, built natively.
- **KPM reported 0 throughput.** The gNB's RLC metrics were off by default; enabling them fixed it (`metrics: layers: enable_rlc: true`).
- **FlexRIC Python xApps crash with a DU node.** The Python bridge drops the CU/DU ID. Worked around it by piping the C xApp into Python. My FlexRIC changes are in `patches/`.
- **gNB build failed on Apple M1.** GCC 11 does not recognise the M1; set `-DMCPU=cortex-a76+crypto`.

## Roadmap

- [x] Phase 0: Linux, Git, Docker basics
- [x] Phase 1: working 5G network with internet
- [x] Phase 2: RIC and xApp monitoring (KPM over E2, CSV, live Grafana)
- [ ] Phase 3: energy-aware traffic and resource control (main AI goal)
- [ ] Phase 3b: self-healing xApp (fault detection and recovery)
- [ ] Phase 4: package, test and demo
