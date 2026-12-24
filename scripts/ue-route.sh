#!/bin/bash
# Gives the phone (ue1) a default route to the internet.
# Run AFTER srsUE shows "PDU Session Establishment successful".

echo "Waiting for tun_srsue..."
until sudo ip netns exec ue1 ip link show tun_srsue >/dev/null 2>&1; do
  sleep 1
done

sudo ip netns exec ue1 ip route replace default via 10.45.1.1 dev tun_srsue
echo "Phone route ready. Test: sudo ip netns exec ue1 ping -c 4 8.8.8.8"
