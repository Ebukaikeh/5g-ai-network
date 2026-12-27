# Implements FlexRIC's missing RIC Control Failure handler: stop the pending
# event and log it, instead of crashing the whole RIC.
from pathlib import Path

source_path = Path.home() / "flexric/src/ric/msg_handler_ric.c"
source_code = source_path.read_text()

old_block = '''  assert(msg->type == RIC_CONTROL_FAILURE);
  assert(0!=0 && "not implemented" );

  e2ap_msg_t ans = {0};
  return ans;'''

new_block = '''  assert(msg->type == RIC_CONTROL_FAILURE);

  // Ebuka: handle a rejected control request instead of crashing the RIC
  ric_control_failure_t const* failure = &msg->u_msgs.ric_ctrl_fail;
  pending_event_ric_t ev = {.ev = CONTROL_REQUEST_PENDING_EVENT, .id = failure->ric_id };
  stop_pending_event(ric, &ev);

  printf("[NEAR-RIC]: CONTROL FAILURE rx (the E2 node rejected the control request)\\n");

  e2ap_msg_t ans = {.type = NONE_E2_MSG_TYPE};
  return ans;'''

if source_code.count(old_block) != 1:
    raise SystemExit("Not found exactly once, nothing changed.")
source_path.write_text(source_code.replace(old_block, new_block))
print("Control Failure handler implemented.")
