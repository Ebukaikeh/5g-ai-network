# AI-controlled 5G network

A complete 5G standalone network running on a MacBook M1, built as a personal learning project. The end goal is AI agents (xApps) that save energy and heal faults in the network.

**Status:** Phase 1 done. A simulated phone registers, gets an IP and reaches the internet.

## Architecture

```mermaid
flowchart TD
    UE["srsUE (phone)<br/>netns ue1 · 10.45.1.2"] -->|ZMQ simulated radio| GNB["OCUDU gNB (base station)<br/>10.53.1.1"]
    GNB -->|"N2 (NGAP, control) + N3 (GTP-U, data)"| CORE["Open5GS core in Docker<br/>AMF + UPF · 10.53.1.2"]
    CORE -->|NAT on the VM| NET["Internet"]
```

| Part | Software | Role |
|---|---|---|
| UE | srsRAN 4G srsUE | Simulated phone with a test SIM |
| gNB | OCUDU 26.10 (successor of srsRAN Project) | 5G base station |
| Core | Open5GS in Docker | AMF (control), UPF (data), AUSF/UDM (SIM check) |
| Host | Ubuntu 22.04 ARM64 in UTM | 4 cores, 10 GB RAM |

## How to run

1. Core: `cd ~/ocudu/docker && docker compose up 5gc`
2. Host network: `./scripts/network-up.sh`
3. gNB: `cd ~/ocudu/build/apps/gnb && sudo ./gnb -c gnb_zmq.yaml`
4. Phone: `cd ~/srsRAN_4G/build/srsue && sudo ./src/srsue ue_zmq.conf`
5. Phone route: `./scripts/ue-route.sh`
6. Test: `sudo ip netns exec ue1 ping -c 4 8.8.8.8`

With ZMQ, restart the gNB every time you restart the phone.

Config files are in `configs/`. A NAS capture of a full registration (11 messages) is in `captures/`.

## Problems I solved

- **Phone could not read the Registration Accept.** The core advertised three tracking areas (TAC 7, 8, 9), but srsUE only parses one. Found by decoding the NAS message byte by byte, then fixed by removing TACs 8 and 9 from `open5gs-5gc.yml`. Confirmed in Wireshark: TAI list length 7 instead of 19.
- **No internet from the phone.** The core container has no NAT, so I added MASQUERADE and FORWARD rules on the VM.
- **gNB build failed on Apple M1.** GCC 11 does not recognise the M1, so I set the CPU with `-DMCPU=cortex-a76+crypto`.
- **srsRAN Project repo was empty.** It moved to OCUDU on GitLab.

## Roadmap

- [x] Phase 0: Linux, Git, Docker basics
- [x] Phase 1: working 5G network with internet
- [ ] Phase 2: RIC and xApp monitoring (live network data, Grafana)
- [ ] Phase 3: energy-aware traffic and resource control (main AI goal)
- [ ] Phase 3b: self-healing xApp (fault detection and recovery)
- [ ] Phase 4: package, test and demo
