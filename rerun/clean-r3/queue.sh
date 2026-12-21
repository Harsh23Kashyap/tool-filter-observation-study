#!/bin/sh
# Queue the clean rerun through prt heavy (PRT_HEAVY_GB=2), then compare; venv deleted after the comparison.
P=.
cd ../../toolkit || exit 2
PRT_HEAVY_GB=2 python3 -m prt heavy -- /bin/sh "$P/rerun/clean-r3/run_clean.sh" > "$P/rerun/clean-r3/run_clean.log" 2>&1
echo "prt heavy exit $?" >> "$P/rerun/clean-r3/queue.log"
python3 "$P/validate/compare_rerun_r3.py" "$P" >> "$P/rerun/clean-r3/queue.log" 2>&1
echo "compare exit $?" >> "$P/rerun/clean-r3/queue.log"
rm -rf "$P/rerun/clean-r3/env/.venv"
echo "venv deleted" >> "$P/rerun/clean-r3/queue.log"
