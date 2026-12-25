import json, pathlib, warnings
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

warnings.filterwarnings("ignore")

WORK  = pathlib.Path.home() / "pbgsbs_gs" / "231226"
ENV   = WORK / "09_nasa_power_env"
COMP  = WORK / "08_comparison"
RNM   = WORK / "10_heat_tolerance_rnm"
RNM.mkdir(parents=True, exist_ok=True)

td = pd.read_csv(ENV / "pheno_td_with_nasa_power.csv", low_memory=False)

# Pick the best-fitting NASA POWER THI metric from Step 08 (fallback: THI_roll3 -> THI_mean)
thi_col = "THI_roll3"
lag_file = COMP / "08_nasa_power_thi_lag_comparison.csv"
if lag_file.exists():
    lag_df = pd.read_csv(lag_file)
    cand = lag_df[lag_df["metric"] != "No_Weather_Baseline"]
    if len(cand) > 0 and cand.iloc[0]["metric"] in td.columns:
        thi_col = str(cand.iloc[0]["metric"])
if thi_col not in td.columns or td[thi_col].isna().all():
    thi_col = "THI_mean"

td = td.dropna(subset=[thi_col, "yield_kg", "animalid", "householdid", "leg1", "leg2", "leg3"]).copy()

# Restrict to identifiable longitudinal cohort (>= 2 test-days per cow)
counts = td.groupby("animalid").size()
rep_ids = counts[counts >= 2].index
rnm_df = td[td["animalid"].isin(rep_ids)].copy()

# Audit within-cow thermal exposure span
cow_thi_span = rnm_df.groupby("animalid")[thi_col].agg(lambda s: s.max() - s.min())
n_varying = int((cow_thi_span > 0.5).sum())

# 1. Standardized THI (mean 0, SD 1 across longitudinal cohort)
thi_mean_val = float(rnm_df[thi_col].mean())
thi_sd_val   = float(rnm_df[thi_col].std())
rnm_df["leg0"]  = 1.0
rnm_df["thi_z"] = (rnm_df[thi_col] - thi_mean_val) / max(thi_sd_val, 1e-6)

# 2. Pooled Broken-Stick Heat-Load Threshold Search (grid 68..78 on full weather dataset)
best_thr = 72.0
best_aic = np.inf
for thr in np.arange(68.0, 78.5, 0.5):
    if (td[thi_col] > thr).sum() < 50:
        continue
    tmp = td[["yield_kg", "breed_clean", "parity_grp", "ldc_clean", "is_3x_milking",
              "leg1", "leg2", "leg3", "householdid", thi_col]].copy()
    tmp["hl"] = np.maximum(0.0, tmp[thi_col] - thr)
    try:
        m = smf.mixedlm(
            "yield_kg ~ C(breed_clean) + C(parity_grp) + C(ldc_clean) + C(is_3x_milking) + leg1 + leg2 + leg3 + hl",
            data=tmp, groups=tmp["householdid"]
        ).fit(reml=False, method="lbfgs")
        if m.aic < best_aic:
            best_aic = m.aic
            best_thr = float(thr)
    except Exception:
        continue

rnm_df["heat_load"] = np.maximum(0.0, rnm_df[thi_col] - best_thr)
pct_hl_pos = float((rnm_df["heat_load"] > 0).mean() * 100.0)
n_cows_hl_var = int((rnm_df.groupby("animalid")["heat_load"].nunique() >= 2).sum())
run_hl_rnm = (pct_hl_pos >= 15.0) and (n_cows_hl_var >= 50)

print("=== HEAT-TOLERANCE REACTION NORM COHORT AUDIT ===")
print(f"Selected NASA POWER index : {thi_col}")
print(f"Longitudinal cohort       : {len(rnm_df):,} records on {rnm_df['animalid'].nunique():,} repeated cows")
print(f"THI range in cohort       : {rnm_df[thi_col].min():.2f} to {rnm_df[thi_col].max():.2f} (mean={thi_mean_val:.2f}, SD={thi_sd_val:.2f})")
print(f"Cows with >0.5 THI span   : {n_varying:,} / {rnm_df['animalid'].nunique():,} (median within-cow span={cow_thi_span.median():.2f} THI)")
print(f"Pooled THI threshold      : {best_thr:.1f} | Records above threshold={pct_hl_pos:.1f}% | Cows varying in heat_load={n_cows_hl_var}")
print(f"Models scheduled          : Standardized THI RNM (YES) | Broken-Stick Heat-Load RNM ({'YES' if run_hl_rnm else 'SKIPPED - low heat-load contrast'})")

# Select valid fixed factors with >= 2 levels in the longitudinal cohort
fixed_cat = ["breed_clean", "parity_grp", "ldc_clean"]
for opt_c in ["is_3x_milking", "suckling", "mastitis"]:
    if opt_c in rnm_df.columns and rnm_df[opt_c].nunique() >= 2:
        fixed_cat.append(opt_c)

rnm_df.to_csv(RNM / "pheno_rnm_longitudinal.csv", index=False)
pd.DataFrame({"id": rnm_df["animalid"].unique(), "sire": 0, "dam": 0}).to_csv(
    RNM / "ped_rnm.txt", sep=" ", header=False, index=False
)

def build_b90_files(tag, env_col, start_v0, start_cov, start_v1):
    sub_dir = RNM / f"b90_{tag}"
    sub_dir.mkdir(parents=True, exist_ok=True)
    cols = ["animalid", "householdid"] + fixed_cat + ["leg0", "leg1", "leg2", "leg3", env_col, "yield_kg"]
    data_path = sub_dir / f"pheno_{tag}.txt"
    rnm_df[cols].to_csv(data_path, sep=" ", header=False, index=False, float_format="%.6f")

    leg0_pos  = cols.index("leg0") + 1
    env_pos   = cols.index(env_col) + 1
    trait_pos = len(cols)

    eff_lines = []
    eff_idx = 0
    for idx, c in enumerate(cols[:-1], start=1):
        if c in ("animalid", "householdid", "leg0"):
            continue
        eff_idx += 1
        etype = "cov" if (c.startswith("leg") or c == env_col) else "cross alpha"
        eff_lines.append(f"EFFECT\n{idx} {etype}")

    rnm_eff1 = eff_idx + 1
    rnm_eff2 = eff_idx + 2
    hh_eff   = eff_idx + 3

    # Strict comment-free BLUPF90+ parameter file with non-zero starting covariance
    par_text = f"""DATAFILE
{data_path}
TRAITS
{trait_pos}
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
{RNM / 'ped_rnm.txt'}
FILE_POS
1 2 3 0 0
PED_DEPTH
0
RANDOM_REGRESSION
data
RR_POSITION
{leg0_pos} {env_pos}
(CO)VARIANCES
{start_v0:.4f} {start_cov:.4f}
{start_cov:.4f} {start_v1:.4f}
EFFECT
2 cross alpha
RANDOM
diagonal
(CO)VARIANCES
1.80
OPTION alpha_size 40
OPTION method VCE
OPTION sol se
"""
    (sub_dir / f"renum_{tag}.par").write_text(par_text)
    return {"tag": tag, "env_col": env_col, "rnm_eff1": rnm_eff1, "rnm_eff2": rnm_eff2, "hh_eff": hh_eff}

models_meta = [build_b90_files("thi_z", "thi_z", 1.50, -0.10, 0.15)]
if run_hl_rnm:
    models_meta.append(build_b90_files("heat_load", "heat_load", 1.50, -0.02, 0.02))

spec = {
    "thi_col": thi_col,
    "thi_mean": thi_mean_val,
    "thi_sd": thi_sd_val,
    "thi_threshold": best_thr,
    "pct_hl_pos": pct_hl_pos,
    "fixed_cat": fixed_cat,
    "n_records": int(len(rnm_df)),
    "n_cows": int(rnm_df["animalid"].nunique()),
    "models": models_meta,
}
(RNM / "rnm_spec.json").write_text(json.dumps(spec, indent=2))
print(f"Prepared BLUPF90+ & R inputs cleanly in: {RNM}")
