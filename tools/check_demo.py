"""Print the decoded demo snapshot: a quick check of the decoder without the UI."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from regview import probe, stm32f1  # noqa: E402

path = sys.argv[1] if len(sys.argv) > 1 else ROOT / "snapshots" / "demo-rct6.json"
blocks, meta = probe.load_snapshot(path)
d = stm32f1.decode(blocks, meta.get("package", "LQFP64"))
print(json.dumps(d["chip"]))
c = d["clocks"]
print("sysclk", c["sysclk"], "pclk1", c["pclk1"], "tim_apb2", c["tim_apb2"], "adcclk", c["adcclk"])
for t in d["timers"]:
    if t["clock_enabled"]:
        print(t["name"], t["freq_hz"], t["deadtime_ns"], [(ch["oc_mode"], ch["duty"]) for ch in t["channels"]])
for a in d["adcs"]:
    if a["on"]:
        print(a["name"], a["dual_mode"], a["regular"]["trigger"],
              [(x["pin"], x.get("value")) for x in a["regular"]["channels"]])
print([(u["name"], u["baud"]) for u in d["usarts"] if u["on"]])
print(d["irqs"])
for p in d["pins"]:
    if p.get("functions") or p.get("mode") not in (None, "input_floating"):
        print(p["number"], p["name"], p.get("mode"), p.get("level"), [f["name"] for f in p.get("functions", [])])
