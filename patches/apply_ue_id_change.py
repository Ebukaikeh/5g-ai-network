# Makes xapp_oran_slice_ctrl send a gNB-DU UE ID (what OCUDU's 2.6 executor requires)
# instead of a gNB UE ID. F1AP ID comes from UE_F1AP_ID (default 0 = first phone).
from pathlib import Path

source_path = Path.home() / "flexric/examples/xApp/c/control/xapp_oran_slice_ctrl.c"
source_code = source_path.read_text()

gnb_du_branch = '''  } else if (type == GNB_DU_UE_ID_E2SM) {
    // Ebuka: OCUDU's RC 2.6 executor only accepts a gNB-DU UE ID
    const char* f1ap_id_text = getenv("UE_F1AP_ID");
    ue_id.type = GNB_DU_UE_ID_E2SM;
    ue_id.gnb_du.gnb_cu_ue_f1ap = f1ap_id_text != NULL ? (uint32_t)atoi(f1ap_id_text) : 0;
    ue_id.gnb_du.ran_ue_id = NULL;   // optional field: not present
  } else {
    assert(0!=0 && "not supported UE ID type");'''

changes = [
    ('''  } else {
    assert(0!=0 && "not supported UE ID type");''', gnb_du_branch),
    ("ue_id_e2sm_t ue_id = gen_rc_ue_id(GNB_UE_ID_E2SM);",
     "ue_id_e2sm_t ue_id = gen_rc_ue_id(GNB_DU_UE_ID_E2SM); // Ebuka: gNB-DU UE ID for OCUDU"),
]

for old_text, new_text in changes:
    if source_code.count(old_text) != 1:
        raise SystemExit(f"Not found exactly once, nothing changed: {old_text}")
for old_text, new_text in changes:
    source_code = source_code.replace(old_text, new_text)

source_path.write_text(source_code)
print("UE ID change applied.")
