# Wraps list entries in xapp_oran_slice_ctrl.c the way OCUDU expects:
# each RRM Policy Ratio List entry holds ONE structure item with ID 2 (Group),
# each RRM Policy Member List entry holds ONE structure item with ID 6 (Member).
from pathlib import Path

source_path = Path.home() / "flexric/examples/xApp/c/control/xapp_oran_slice_ctrl.c"
source_code = source_path.read_text()

def wrap_entry(entry_name, wrapper_id):
    return f'''  // Ebuka: OCUDU reads list entries by item ID, so wrap this entry's items
  // in ONE structure item with ID {wrapper_id}
  {{
    ran_param_struct_t* wrapped_items = calloc(1, sizeof(ran_param_struct_t));
    assert(wrapped_items != NULL && "Memory exhausted");
    *wrapped_items = {entry_name}->ran_param_struct;      // the items built above
    {entry_name}->ran_param_struct.sz_ran_param_struct = 1;
    {entry_name}->ran_param_struct.ran_param_struct = calloc(1, sizeof(seq_ran_param_t));
    assert({entry_name}->ran_param_struct.ran_param_struct != NULL && "Memory exhausted");
    seq_ran_param_t* wrapper_item = &{entry_name}->ran_param_struct.ran_param_struct[0];
    wrapper_item->ran_param_id = {wrapper_id};
    wrapper_item->ran_param_val.type = STRUCTURE_RAN_PARAMETER_VAL_TYPE;
    wrapper_item->ran_param_val.strct = wrapped_items;
  }}
'''

member_anchor = "  // Min PRB Policy Ratio, ELEMENT (RRM Policy Ratio Group -> Min PRB Policy Ratio)\n"
group_anchor = "Dedicated_PRB_Policy_Ratio->ran_param_val.flag_false->int_ran = dedicated_prb;\n"

for anchor in (member_anchor, group_anchor):
    if source_code.count(anchor) != 1:
        raise SystemExit(f"Not found exactly once, nothing changed: {anchor}")

# Member (ID 6): after PLMN and S-NSSAI are built, before the ratios
source_code = source_code.replace(member_anchor, wrap_entry("RRM_Policy_Member", 6) + member_anchor)
# Group (ID 2): at the very end, after the dedicated ratio is set
source_code = source_code.replace(group_anchor, group_anchor + wrap_entry("RRM_Policy_Ratio_Group", 2))

source_path.write_text(source_code)
print("Group (2) and Member (6) wrappers added.")
