#!/usr/bin/env bash
set -euo pipefail
ulimit -s unlimited

B90_ENV="LD_LIBRARY_PATH=${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"
RNM="$HOME/pbgsbs_gs/231226/10_heat_tolerance_rnm"

for tag in thi_z heat_load; do
    DIR="$RNM/b90_${tag}"
    if [ ! -f "$DIR/renum_${tag}.par" ]; then
        continue
    fi
    echo -e "\n>>> Running BLUPF90+ Heat-Tolerance RNM [${tag}]..."
    cd "$DIR"
    echo "renum_${tag}.par" | env $B90_ENV renumf90 > "renum_${tag}.log" 2>&1
    env $B90_ENV blupf90+ renf90.par > "blupf90_${tag}.log" 2>&1
    grep -A 22 "Final Estimates" "blupf90_${tag}.log" || tail -n 25 "blupf90_${tag}.log"
done
