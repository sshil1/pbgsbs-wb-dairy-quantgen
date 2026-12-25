#!/usr/bin/env bash
set -euo pipefail
ulimit -s unlimited

# Scope MKL library path strictly to BLUPF90+ binaries
B90_ENV="LD_LIBRARY_PATH=${CONDA_PREFIX}/lib:${LD_LIBRARY_PATH:-}"

WORK="$HOME/pbgsbs_gs/231226"
CLEAN="$WORK/02_clean_inputs"
B90_DIR="$WORK/03_blupf90"
rm -rf "$B90_DIR"
mkdir -p "$B90_DIR"
cd "$B90_DIR"

python3 - <<'PY'
import json, pathlib

work = pathlib.Path.home() / "pbgsbs_gs" / "231226"
clean = work / "02_clean_inputs"
spec = json.loads((clean / "model_spec.json").read_text())

b90_cols = ["animalid", "householdid", "breed_clean", "parity_grp", "cg_ldc_ym"]
if spec["use_suckling"]: b90_cols.append("suckling")
if spec["use_mastitis"]: b90_cols.append("mastitis")
b90_cols += ["leg1", "leg2", "leg3", "yield_kg"]

trait_pos = len(b90_cols)
eff_lines = []
eff_idx = 0
for col_i, cname in enumerate(b90_cols[:-1], start=1):
    if cname in ("animalid", "householdid"):
        continue
    eff_idx += 1
    etype = "cov" if cname.startswith("leg") else "cross alpha"
    eff_lines.append(f"EFFECT\n{col_i} {etype}")

cow_eff = eff_idx + 1
hh_eff  = eff_idx + 2
spec["b90_cow_eff"] = cow_eff
spec["b90_hh_eff"]  = hh_eff
(clean / "model_spec.json").write_text(json.dumps(spec, indent=2))

par_text = f"""DATAFILE
{clean / 'pheno_td_b90.txt'}
TRAITS
{trait_pos}
FIELDS_PASSED TO OUTPUT

WEIGHT(S)

RESIDUAL_VARIANCE
3.50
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
(CO)VARIANCES
2.50
EFFECT
2 cross alpha
RANDOM
diagonal
(CO)VARIANCES
1.50
OPTION alpha_size 40
OPTION method VCE
OPTION sol se
OPTION se_covar_function REP_COW G_{cow_eff}_{cow_eff}_1_1/(G_{cow_eff}_{cow_eff}_1_1+G_{hh_eff}_{hh_eff}_1_1+R_1_1)
OPTION se_covar_function ICC_HH G_{hh_eff}_{hh_eff}_1_1/(G_{cow_eff}_{cow_eff}_1_1+G_{hh_eff}_{hh_eff}_1_1+R_1_1)
OPTION se_covar_function REP_WITHIN_HH G_{cow_eff}_{cow_eff}_1_1/(G_{cow_eff}_{cow_eff}_1_1+R_1_1)
"""
(work / "03_blupf90" / "renum_td.par").write_text(par_text)
print(f"Wrote renum_td.par with alpha_size 40 (cow_eff={cow_eff}, hh_eff={hh_eff}, trait_col={trait_pos})")
PY

echo ">>> Running RENUMF90..."
echo "renum_td.par" | env $B90_ENV renumf90 > renum_td.log 2>&1
if [ ! -f renf90.par ]; then
    echo "ERROR: renumf90 failed:"
    cat renum_td.log
    exit 1
fi
ls -lh renf90.par renadd*.ped

echo ">>> Running BLUPF90+ (AI-REML VCE + Cow Producing Ability BLUPs)..."
env $B90_ENV blupf90+ renf90.par > blupf90_td.log 2>&1
grep -A 25 "Final Estimates" blupf90_td.log || tail -n 35 blupf90_td.log

if command -v gibbsf90+ >/dev/null 2>&1; then
    echo ">>> Running GIBBSF90+ (20,000 samples, 5,000 burn-in, thin 10)..."
    mkdir -p "$B90_DIR/gibbs"
    cd "$B90_DIR/gibbs"
    cp "$B90_DIR"/renf90.* "$B90_DIR"/renadd*.ped ./
    grep -Ev "OPTION (method VCE|se_covar_function|sol se)" renf90.par > renf90_gibbs.par
    echo "OPTION solution mean" >> renf90_gibbs.par
    printf "renf90_gibbs.par\n20000 5000\n10\n" | env $B90_ENV gibbsf90+ > gibbs_td.log 2>&1 || true
    ls -lh gibbs_samples final_solutions 2>/dev/null || tail -n 15 gibbs_td.log
fi
echo ">>> BLUPF90+ suite complete."
