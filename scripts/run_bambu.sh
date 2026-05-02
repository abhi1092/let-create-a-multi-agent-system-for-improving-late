#!/bin/bash
set -e

BAMBU=/tmp/bambu-latest.AppImage
SRC_DIR="$(cd "$(dirname "$0")/../hls" && pwd)"
RESULTS_DIR="$(cd "$(dirname "$0")/.." && pwd)/results"
WORK_DIR="/tmp/bambu_aes_work"

mkdir -p "$WORK_DIR" "$RESULTS_DIR"
cd "$WORK_DIR"

cp "$SRC_DIR/bambu_aes_v4.c" .
cp "$SRC_DIR/bambu_tb.c" .

DEVICE="${BAMBU_DEVICE:-xcu280-2Lfsvh2892-VVD}"
CLOCK="${BAMBU_CLOCK:-3.33}"
CHANNELS="${BAMBU_CHANNELS:-64}"

echo "=== Running Bambu HLS on AES-128 (scalar round keys) ==="
echo "Device: $DEVICE"
echo "Clock: ${CLOCK}ns"
echo "Memory channels: $CHANNELS"
echo ""

# Create stubs-32.h workaround if needed
mkdir -p /tmp/bambu_include/gnu
touch /tmp/bambu_include/gnu/stubs-32.h

$BAMBU bambu_aes_v4.c \
    --top-fname=aes_encrypt_scalar_rk \
    --device-name="$DEVICE" \
    --clock-period="$CLOCK" \
    --experimental-setup=VVD \
    --channels-number="$CHANNELS" \
    --speculative-sdc-scheduling \
    --post-rescheduling \
    --extra-gcc-options="-I/tmp/bambu_include" \
    -v2 \
    2>&1 | tee bambu_output.log

echo ""
echo "=== Parsing Results ==="

python3 - <<'PYEOF'
import re, json, os, sys

log_file = "bambu_output.log"
results = {
    "tool": "bambu",
    "status": "UNKNOWN",
    "latency_cycles": None,
    "clock_period_ns": None,
    "frequency_mhz": None,
    "luts": None,
    "ffs": None,
    "brams": None,
    "dsps": None,
    "simulation": None
}

with open(log_file) as f:
    text = f.read()

states = re.findall(r'Number of states:\s*(\d+)', text)
if states:
    results["latency_cycles"] = int(states[-1])
lat = re.findall(r'(?:Total cycles|Average execution|Minimum execution).*?(\d+)\s*cycles', text, re.I)
if lat:
    results["latency_cycles"] = int(lat[0])

clk = re.findall(r'(?:clock period|Clock Period)[:\s]*([0-9.]+)', text, re.I)
if clk:
    results["clock_period_ns"] = float(clk[0])

freq = re.findall(r'(?:frequency|Frequency)[:\s]*([0-9.]+)', text, re.I)
if freq:
    results["frequency_mhz"] = float(freq[0])

lut_m = re.findall(r'(?:LUT|Slice_Luts|slice_luts)[:\s]*(\d+)', text, re.I)
if lut_m:
    results["luts"] = int(lut_m[-1])

ff_m = re.findall(r'(?:FF|Register|Slice_Registers|slice_registers)[:\s]*(\d+)', text, re.I)
if ff_m:
    results["ffs"] = int(ff_m[-1])

bram_m = re.findall(r'(?:BRAM|bram)[:\s]*(\d+)', text, re.I)
if bram_m:
    results["brams"] = int(bram_m[-1])

dsp_m = re.findall(r'(?:DSP|dsp)[:\s]*(\d+)', text, re.I)
if dsp_m:
    results["dsps"] = int(dsp_m[-1])

if "simulation ended correctly" in text.lower() or "PASSED" in text:
    results["simulation"] = "PASS"
    results["status"] = "PASS"
elif "simulation failed" in text.lower() or "FAILED" in text:
    results["simulation"] = "FAIL"
    results["status"] = "FAIL"
else:
    results["status"] = "COMPLETED"

results_dir = os.environ.get("RESULTS_DIR", ".")
out_path = os.path.join(results_dir, "output.json") if "RESULTS_DIR" in os.environ else "output.json"

with open(out_path, "w") as f:
    json.dump(results, f, indent=2)

print(json.dumps(results, indent=2))
PYEOF

echo ""
echo "Results written to $RESULTS_DIR/output.json"
