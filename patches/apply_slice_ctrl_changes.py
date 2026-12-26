# Applies Ebuka's changes to FlexRIC's xapp_oran_slice_ctrl.c so it matches
# what OCUDU expects (3GPP byte encodings) for PLMN 001 01, SST 1, no SD.
from pathlib import Path

source_path = Path.home() / "flexric/examples/xApp/c/control/xapp_oran_slice_ctrl.c"
source_code = source_path.read_text()

helpers = '''#include <time.h>
#include <string.h>

// Ebuka: copy raw bytes into a FlexRIC byte_array_t (3GPP fields are bytes, not text)
static byte_array_t bytes_to_ba(const uint8_t* source_bytes, size_t byte_count)
{
  byte_array_t byte_array = {.len = byte_count, .buf = malloc(byte_count)};
  assert(byte_array.buf != NULL && "Memory exhausted");
  memcpy(byte_array.buf, source_bytes, byte_count);
  return byte_array;
}

// Ebuka: max PRB ratio (%) from the MAX_PRB environment variable, default 50
static int read_max_prb(void)
{
  const char* max_prb_text = getenv("MAX_PRB");
  return max_prb_text != NULL ? atoi(max_prb_text) : 50;
}
'''

changes = [
    ("#include <time.h>\n", helpers),
    ('char plmnid_str[] = "50501";',
     "const uint8_t plmn_bytes[3] = {0x00, 0xF1, 0x10}; // Ebuka: PLMN 001 01 (BCD)"),
    ("byte_array_t plmn_id = cp_str_to_ba(plmnid_str); // TODO",
     "byte_array_t plmn_id = bytes_to_ba(plmn_bytes, 3);"),
    ("byte_array_t sst = cp_str_to_ba(sst_str); //TODO",
     "(void)sst_str; const uint8_t sst_byte[1] = {0x01}; "
     "byte_array_t sst = bytes_to_ba(sst_byte, 1); // Ebuka: SST 1 as a byte"),
    ("byte_array_t sd = cp_str_to_ba(sd_str); //TODO",
     "(void)sd_str; const uint8_t sd_bytes[3] = {0xFF, 0xFF, 0xFF}; "
     "byte_array_t sd = bytes_to_ba(sd_bytes, 3); // Ebuka: FFFFFF = no SD"),
    ("int min_prb = 5; //TODO", "int min_prb = 0; // Ebuka"),
    ("int max_prb = 51; //TODO", "int max_prb = read_max_prb(); // Ebuka: from MAX_PRB"),
    ("int num_slice = 2;", "int num_slice = 1; // Ebuka: only the phone's slice"),
    ("int dedicated_prb[] = {70, 30};", "int dedicated_prb[] = {0}; // Ebuka: dedicated <= min <= max"),
]

for old_text, new_text in changes:
    if source_code.count(old_text) != 1:
        raise SystemExit(f"Not found exactly once, nothing changed: {old_text}")
for old_text, new_text in changes:
    source_code = source_code.replace(old_text, new_text)

source_path.write_text(source_code)
print("All 9 changes applied.")
