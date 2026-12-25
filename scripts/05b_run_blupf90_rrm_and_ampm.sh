#!/usr/bin/env bash
set -euo pipefail
ulimit -s unlimited

B90_ENV="LD_LIBRARY_PATH=${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"
WORK="$HOME/pbgsbs_gs/231226"
CLEAN="$WORK/02_clean_inputs"
B90="$WORK/03_blupf90"

# --- A. BLUPF90+ RRM on Identifiable Longitudinal Cohort ---
echo ">>> Running BLUPF90+ Random Regression Model (RRM: 810 repeated cows)..."
mkdir -p "$B90/rrm"
cd "$B90/rrm"

python3 - <<'PY'
import json, pathlib

work = pathlib.Path.home() / "pbgsbs_gs" / "231226"
clean = work / "02_clean_inputs"
rrm_dir = work / "03_blupf90" / "rrm"
spec = json.loads((clean / "model_spec.json").read_text())

cols = spec["rrm_cols"]
leg0_col = cols.index("leg0") + 1
leg1_col = cols.index("leg1") + 1
trait_col = len(cols)

eff_lines = []
eff_idx = 0
for idx, c in enumerate(cols[:-1], start=1):
    if c in ("animalid", "householdid", "leg0"):
        continue
    eff_idx += 1
    etype = "cov" if c.startswith("leg") else "cross alpha"
    eff_lines.append(f"EFFECT\n{idx} {etype}")

rrm_eff1 = eff_idx + 1
rrm_eff2 = eff_idx + 2
hh_eff   = eff_idx + 3
spec["rrm_cow_eff1"] = rrm_eff1
spec["rrm_cow_eff2"] = rrm_eff2
spec["rrm_hh_eff"]   = hh_eff
(clean / "model_spec.json").write_text(json.dumps(spec, indent=2))

par = f"""DATAFILE
{clean / 'pheno_rrm_b90.txt'}
TRAITS
{trait_col}
FIELDS_PASSED TO OUTPUT

WEIGHT(S)

RESIDUAL_VARIANCE
0.80
{chr(10).join(eff_lines)}
EFFECT
1 cross alpha
RANDOM
animal
FILE
{clean / 'ped_rrm.txt'}
FILE_POS
1 2 3 0 0
PED_DEPTH
0
RANDOM_REGRESSION
data
RR_POSITION
{leg0_col} {leg1_col}
(CO)VARIANCES
1.80 0.00
0.00 0.20
EFFECT
2 cross alpha
RANDOM
diagonal
(CO)VARIANCES
2.00
OPTION alpha_size 40
OPTION method VCE
OPTION sol se
"""
(rrm_dir / "renum_rrm.par").write_text(par)
PY

echo "renum_rrm.par" | env $B90_ENV renumf90 > renum_rrm.log 2>&1
env $B90_ENV blupf90+ renf90.par > blupf90_rrm.log 2>&1
grep -A 22 "Final Estimates" blupf90_rrm.log || tail -n 25 blupf90_rrm.log

# --- B. BLUPF90+ Bivariate Morning vs Evening Milk Yield ---
echo -e "\n>>> Running BLUPF90+ Bivariate Model (Morning vs Evening Milk Yield)..."
mkdir -p "$B90/ampm"
cd "$B90/ampm"

cat <<PAR > renum_ampm.par
DATAFILE
${CLEAN}/pheno_ampm_b90.txt
TRAITS
9 10
FIELDS_PASSED TO OUTPUT

WEIGHT(S)

RESIDUAL_VARIANCE
0.35 0.15
0.15 0.25
EFFECT
3 3 cross alpha
EFFECT
4 4 cross alpha
EFFECT
5 5 cross alpha
EFFECT
6 6 cov
EFFECT
7 7 cov
EFFECT
8 8 cov
EFFECT
1 1 cross alpha
RANDOM
animal
FILE
${CLEAN}/ped_ampm.txt
FILE_POS
1 2 3 0 0
PED_DEPTH
0
(CO)VARIANCES
0.80 0.50
0.50 0.50
EFFECT
2 2 cross alpha
RANDOM
diagonal
(CO)VARIANCES
0.80 0.50
0.50 0.50
OPTION alpha_size 40
OPTION method VCE
PAR

echo "renum_ampm.par" | env $B90_ENV renumf90 > renum_ampm.log 2>&1
env $B90_ENV blupf90+ renf90.par > blupf90_ampm.log 2>&1
grep -A 28 "Final Estimates" blupf90_ampm.log || tail -n 30 blupf90_ampm.log
