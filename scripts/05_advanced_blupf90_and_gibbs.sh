#!/usr/bin/env bash
set -euo pipefail
ulimit -s unlimited

B90_ENV="LD_LIBRARY_PATH=${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"
WORK="$HOME/pbgsbs_gs/231226"
CLEAN="$WORK/02_clean_inputs"
B90="$WORK/03_blupf90"

# --- A. BAYESIAN MCMC (GIBBSF90+) ON IDENTICAL REPEATABILITY MODEL ---
echo ">>> Running GIBBSF90+ (25,000 samples, 5,000 burn-in, thin 10)..."
mkdir -p "$B90/gibbs"
cd "$B90/gibbs"
cp "$B90"/renf90.* "$B90"/renadd*.ped ./
grep -Ev "OPTION (method VCE|se_covar_function|sol se)" renf90.par > renf90_gibbs.par
echo "OPTION solution mean" >> renf90_gibbs.par
printf "renf90_gibbs.par\n25000 5000\n10\n" | env $B90_ENV gibbsf90+ > gibbs_td.log 2>&1
ls -lh gibbs_samples final_solutions

# --- B. RANDOM REGRESSION MODEL (RRM: Intercept + Linear Legendre Persistency) IN BLUPF90+ ---
echo ">>> Preparing Random Regression Model (RRM) in BLUPF90+..."
mkdir -p "$B90/rrm"
cd "$B90/rrm"

python3 - <<'PY'
import json, pathlib
import pandas as pd

work = pathlib.Path.home() / "pbgsbs_gs" / "231226"
clean = work / "02_clean_inputs"
rrm_dir = work / "03_blupf90" / "rrm"
spec = json.loads((clean / "model_spec.json").read_text())

td = pd.read_csv(clean / "pheno_td.csv")
td["leg0"] = 1.0

cols = ["animalid", "householdid", "breed_clean", "parity_grp", "cg_ldc_ym"]
if spec["use_suckling"]: cols.append("suckling")
if spec["use_mastitis"]: cols.append("mastitis")
cols += ["leg0", "leg1", "leg2", "leg3", "yield_kg"]
td[cols].to_csv(rrm_dir / "pheno_rrm.txt", sep=" ", header=False, index=False, float_format="%.6f")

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

# RRM adds 2 random regression effects (intercept + leg1 slope) for animal, then 1 for household
rrm_eff_start = eff_idx + 1
hh_eff = eff_idx + 3
spec["rrm_cow_eff1"] = rrm_eff_start
spec["rrm_cow_eff2"] = rrm_eff_start + 1
spec["rrm_hh_eff"]   = hh_eff
(clean / "model_spec.json").write_text(json.dumps(spec, indent=2))

par = f"""DATAFILE
{rrm_dir / 'pheno_rrm.txt'}
TRAITS
{trait_col}
FIELDS_PASSED TO OUTPUT

WEIGHT(S)

RESIDUAL_VARIANCE
0.85
{chr(10).join(eff_lines)}
EFFECT
1 cross alpha
RANDOM
animal
FILE
{clean / 'ped_td.txt'}
FILE_POS
1 2 3 0 0
PED_DEPTH
0
RANDOM_REGRESSION
data
RR_POSITION
{leg0_col} {leg1_col}
(CO)VARIANCES
2.00 0.00
0.00 0.25
EFFECT
2 cross alpha
RANDOM
diagonal
(CO)VARIANCES
2.15
OPTION alpha_size 40
OPTION method VCE
OPTION sol se
"""
(rrm_dir / "renum_rrm.par").write_text(par)
print(f"Wrote RRM parameter file (RR_POSITION={leg0_col} {leg1_col}, trait={trait_col}, rrm_effs={rrm_eff_start},{rrm_eff_start+1}, hh_eff={hh_eff})")
PY

echo "renum_rrm.par" | env $B90_ENV renumf90 > renum_rrm.log 2>&1
env $B90_ENV blupf90+ renf90.par > blupf90_rrm.log 2>&1
grep -A 25 "Final Estimates" blupf90_rrm.log || tail -n 30 blupf90_rrm.log
