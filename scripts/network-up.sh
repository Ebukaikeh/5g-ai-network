#!/bin/bash
# Sets up host networking for the 5G lab.
# Run AFTER the core (docker) is running.

# 1. Phone's network namespace
sudo ip netns add ue1 2>/dev/null

# 2. Route to phone IPs via the core (UPF)
sudo ip route replace 10.45.0.0/16 via 10.53.1.2

# 3. NAT so phone traffic can reach the internet
sudo iptables -t nat -C POSTROUTING -s 10.45.0.0/16 -o enp0s1 -j MASQUERADE 2>/dev/null || \
sudo iptables -t nat -A POSTROUTING -s 10.45.0.0/16 -o enp0s1 -j MASQUERADE
sudo iptables -C FORWARD -s 10.45.0.0/16 -j ACCEPT 2>/dev/null || \
sudo iptables -I FORWARD -s 10.45.0.0/16 -j ACCEPT
sudo iptables -C FORWARD -d 10.45.0.0/16 -j ACCEPT 2>/dev/null || \
sudo iptables -I FORWARD -d 10.45.0.0/16 -j ACCEPT

echo "Host network ready. Start gNB, then srsUE."
