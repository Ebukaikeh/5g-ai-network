#!/bin/bash
(cd ~/5g-ai-network/monitoring && docker compose up -d)
# Starts the whole 5G lab in one tmux session called "5g".
# Windows: core, ric, gnb, phone, cmd
# gNB, phone and cmd will ask for your sudo password: answer gnb first, then phone.
SESSION=5g

if tmux has-session -t $SESSION 2>/dev/null; then
  echo "Session $SESSION already running. Attach with: tmux attach -t $SESSION"
  exit 1
fi


echo "2/5 Core..."
tmux new-session -d -s $SESSION -n core "cd ~/ocudu/docker && docker compose up 5gc; bash"
sleep 20                                   # give the core time to start
echo "Host network (route + NAT)..."
~/5g-ai-network/scripts/network-up.sh
echo "Host network (route + NAT)..."

echo "3/5 RIC..."
tmux new-window -t $SESSION -n ric "cd ~/flexric/build/examples/ric && ./nearRT-RIC; bash"
sleep 3

echo "4/5 gNB and phone..."
tmux new-window -t $SESSION -n gnb "cd ~/ocudu/build/apps/gnb && sudo ./gnb -c gnb_zmq.yaml; bash"
tmux new-window -t $SESSION -n phone "cd ~/srsRAN_4G/build/srsue && sudo ./src/srsue ue_zmq.conf; bash"

echo "5/5 Command window (adds the phone route once the phone is online)..."
tmux new-window -t $SESSION -n cmd
tmux send-keys -t $SESSION:cmd "~/5g-ai-network/scripts/ue-route.sh" Enter

tmux select-window -t $SESSION:gnb
tmux attach -t $SESSION
