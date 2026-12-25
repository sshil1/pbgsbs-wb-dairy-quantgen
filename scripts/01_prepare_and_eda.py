import json, pathlib, warnings
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

warnings.filterwarnings("ignore")

WORK = pathlib.Path.home() / "pbgsbs_gs" / "231226"
CSV_DIR = WORK / "01_csvs"
CLEAN = WORK / "02_clean_inputs"
CLEAN.mkdir(parents=True, exist_ok=True)

milk_file = next(CSV_DIR.glob("Milk Records*.csv"))
lac_file  = next(CSV_DIR.glob("Animal Lactation Cycles*.csv"))
ins_file  = next(CSV_DIR.glob("Inseminations*.csv"))

milk = pd.read_csv(milk_file, low_memory=False)
lac  = pd.read_csv(lac_file, low_memory=False)
ins  = pd.read_csv(ins_file, low_memory=False)

def clean_token(s):
    return (
        s.astype(str)
         .str.strip()
         .str.replace(r"\s+", "_", regex=True)
         .str.replace(r"[^A-Za-z0-9_\-]", "", regex=True)
    )

# ---------------- 1. CLEAN TEST-DAY MILK RECORDS ----------------
td = milk.copy()
td["milk_record_date_dt"] = pd.to_datetime(td["milk_record_date"], format="%d-%b-%Y", errors="coerce")
td["calving_date_dt"]     = pd.to_datetime(td["calving_date"], format="%d-%b-%Y", errors="coerce")
td["dob_dt"]              = pd.to_datetime(td["date_of_birth"], format="%d-%b-%Y", errors="coerce")

td["dim"] = pd.to_numeric(td["milk_record_day"], errors="coerce")
td["yield_kg"] = pd.to_numeric(td["total_yield_in_kg"], errors="coerce")
td["parity"] = pd.to_numeric(td["lactation_no"], errors="coerce").fillna(1).astype(int)
td["age_calving_mo"] = (td["calving_date_dt"] - td["dob_dt"]).dt.days / 30.4375

# Quality control filters (ICAR dairy standard for smallholder TDMY)
n_raw = len(td)
td = td[
    (td["status"].astype(str).str.strip().str.lower() == "accepted") &
    (td["yield_kg"] > 0.2) & (td["yield_kg"] <= 45.0) &
    (td["dim"] >= 5) & (td["dim"] <= 365) &
    (td["animalid"].notna()) & (td["householdid"].notna())
].copy()

td["parity_grp"] = np.where(td["parity"] >= 4, "P4plus", "P" + td["parity"].astype(str))
td["breed_clean"] = clean_token(td["breed"])
td["ldc_clean"] = clean_token(td["livestock_development_centre_code"])
td["ym"] = td["milk_record_date_dt"].dt.strftime("%Y%m").fillna("UNK")
td["cg_ldc_ym"] = td["ldc_clean"] + "_" + td["ym"]
td["suckling"] = clean_token(td["calf_suckling_observed"].astype(str))
td["mastitis"] = clean_token(td["mastatis_observed"].astype(str))

# Standardized Legendre polynomials of DIM (range -1 to +1 over DIM 5..365)
x = 2.0 * (td["dim"] - 5.0) / (365.0 - 5.0) - 1.0
td["leg1"] = np.sqrt(3.0) * x
td["leg2"] = np.sqrt(5.0 / 4.0) * (3.0 * x**2 - 1.0)
td["leg3"] = np.sqrt(7.0 / 4.0) * (5.0 * x**3 - 3.0 * x)

# Check if any cow appears in multiple households (important for nested MixedLM check)
hh_per_cow = td.groupby("animalid")["householdid"].nunique()
multi_hh_cows = int((hh_per_cow > 1).sum())

# Filter contemporary groups with >= 3 records for numerical stability
cg_counts = td["cg_ldc_ym"].value_counts()
td = td[td["cg_ldc_ym"].isin(cg_counts[cg_counts >= 3].index)].copy()

# Summary stats for TDMY
cows_with_rep = int((td.groupby("animalid").size() >= 2).sum())
hh_sizes = td.groupby("householdid")["animalid"].nunique()

print("=== TEST-DAY MILK YIELD (TDMY) QC SUMMARY ===")
print(f"Raw records: {n_raw:,} -> QC-passed records: {len(td):,}")
print(f"Unique cows: {td['animalid'].nunique():,} | Cows with >=2 test-days: {cows_with_rep:,}")
print(f"Unique households: {td['householdid'].nunique():,} | Mean cows/HH: {hh_sizes.mean():.2f} (median={hh_sizes.median():.0f}, max={hh_sizes.max()})")
print(f"Cows appearing in >1 household: {multi_hh_cows}")
print(f"Contemporary groups (LDC x YM, n>=3): {td['cg_ldc_ym'].nunique()}")
print(f"Mean TDMY (kg): {td['yield_kg'].mean():.3f} ± {td['yield_kg'].std():.3f} | Mean DIM: {td['dim'].mean():.1f}")
print("\nBreed distribution (TDMY):")
print(td.groupby("breed_clean")["yield_kg"].agg(["count", "mean", "std"]).to_string())

# Determine which binary covariates have >= 2 levels (prevents factor contrast errors)
use_suckling = td["suckling"].nunique() >= 2
use_mastitis = td["mastitis"].nunique() >= 2
spec = {
    "use_suckling": bool(use_suckling),
    "use_mastitis": bool(use_mastitis),
    "n_td_records": int(len(td)),
    "n_td_cows": int(td["animalid"].nunique()),
    "n_td_hh": int(td["householdid"].nunique()),
    "multi_hh_cows": multi_hh_cows,
}
(CLEAN / "model_spec.json").write_text(json.dumps(spec, indent=2))

# Save harmonised TDMY files (CSV with header for R/Python + space-delimited no-header for BLUPF90+)
td_cols = [
    "animalid", "householdid", "breed_clean", "parity_grp", "cg_ldc_ym",
    "suckling", "mastitis", "leg1", "leg2", "leg3", "yield_kg",
    "dim", "animal_tag", "village", "district", "household_head"
]
td[td_cols].to_csv(CLEAN / "pheno_td.csv", index=False)

b90_cols = ["animalid", "householdid", "breed_clean", "parity_grp", "cg_ldc_ym"]
if use_suckling: b90_cols.append("suckling")
if use_mastitis: b90_cols.append("mastitis")
b90_cols += ["leg1", "leg2", "leg3", "yield_kg"]
td[b90_cols].to_csv(CLEAN / "pheno_td_b90.txt", sep=" ", header=False, index=False, float_format="%.6f")

# Dummy pedigree (A = I, sire=0, dam=0) so BLUPF90+ outputs renaddXX.ped with exact ID map
ped_td = pd.DataFrame({"id": td["animalid"].unique(), "sire": 0, "dam": 0})
ped_td.to_csv(CLEAN / "ped_td.txt", sep=" ", header=False, index=False)

# Write dynamically matched BLUPF90+ renum.par for TDMY
trait_pos = len(b90_cols)
eff_lines = []
eff_idx = 0
for col_i, cname in enumerate(b90_cols[:-1], start=1):
    if cname in ("animalid", "householdid"):
        continue
    eff_idx += 1
    etype = "cov" if cname.startswith("leg") else "cross alpha"
    eff_lines.append(f"EFFECT\n{col_i} {etype}  # {cname}")

cow_eff = eff_idx + 1
hh_eff  = eff_idx + 2

renum_td = f"""DATAFILE
{CLEAN / 'pheno_td_b90.txt'}
TRAITS
{trait_pos}
FIELDS_PASSED TO OUTPUT

WEIGHT(S)

RESIDUAL_VARIANCE
3.50
{chr(10).join(eff_lines)}
EFFECT
1 cross alpha  # animalid (Cow Producing Ability: A=I -> sigma_a^2 + sigma_pe^2)
RANDOM
animal
FILE
{CLEAN / 'ped_td.txt'}
FILE_POS
1 2 3 0 0
PED_DEPTH
0
(CO)VARIANCES
2.50
EFFECT
2 cross alpha  # householdid
RANDOM
diagonal
(CO)VARIANCES
1.50
OPTION method VCE
OPTION sol se
OPTION se_covar_function REP_COW G_{cow_eff}_{cow_eff}_1_1/(G_{cow_eff}_{cow_eff}_1_1+G_{hh_eff}_{hh_eff}_1_1+R_1_1)
OPTION se_covar_function ICC_HH G_{hh_eff}_{hh_eff}_1_1/(G_{cow_eff}_{cow_eff}_1_1+G_{hh_eff}_{hh_eff}_1_1+R_1_1)
OPTION se_covar_function REP_WITHIN_HH G_{cow_eff}_{cow_eff}_1_1/(G_{cow_eff}_{cow_eff}_1_1+R_1_1)
"""
(CLEAN / "renum_td.par").write_text(renum_td)
spec["b90_cow_eff"] = cow_eff
spec["b90_hh_eff"] = hh_eff
(CLEAN / "model_spec.json").write_text(json.dumps(spec, indent=2))

# ---------------- 2. CLEAN 305-DAY LACTATION RECORDS ----------------
lc = lac.copy()
lc["y305"] = pd.to_numeric(lc["305_days_milk_yield_(approx)_(kg)"], errors="coerce")
lc["peak_l"] = pd.to_numeric(lc["peak_yield_(litres)"], errors="coerce")
lc["parity"] = pd.to_numeric(lc["lactation_no"], errors="coerce").fillna(1).astype(int)
lc["calving_dt"] = pd.to_datetime(lc["calving_date"], format="%d-%b-%Y", errors="coerce")
lc["dob_dt"] = pd.to_datetime(lc["date_of_birth"], format="%d-%b-%Y", errors="coerce")
lc["age_calv_mo"] = (lc["calving_dt"] - lc["dob_dt"]).dt.days / 30.4375

lc = lc[
    (lc["y305"] >= 200) & (lc["y305"] <= 12000) &
    (lc["animalid"].notna()) & (lc["householdid"].notna())
].copy()
lc["parity_grp"] = np.where(lc["parity"] >= 4, "P4plus", "P" + lc["parity"].astype(str))
lc["breed_clean"] = clean_token(lc["breed"])
lc["ldc_clean"] = clean_token(lc["livestock_development_centre_code"])
lc["calv_season"] = lc["calving_dt"].dt.month.map(
    lambda m: "Winter" if m in (11,12,1,2) else ("Summer" if m in (3,4,5,6) else ("Monsoon" if m in (7,8,9,10) else "UNK"))
)
lc["calv_yr"] = lc["calving_dt"].dt.year.fillna(0).astype(int).astype(str)
lc["cg_ldc_ys"] = lc["ldc_clean"] + "_" + lc["calv_yr"] + "_" + lc["calv_season"]
cg_l = lc["cg_ldc_ys"].value_counts()
lc = lc[lc["cg_ldc_ys"].isin(cg_l[cg_l >= 3].index)].copy()

lc[["animalid", "householdid", "breed_clean", "parity_grp", "cg_ldc_ys", "y305", "peak_l", "age_calv_mo"]].to_csv(
    CLEAN / "pheno_305.csv", index=False
)
print(f"\n=== 305-DAY MILK YIELD QC SUMMARY ===")
print(f"QC-passed 305-DMY records: {len(lc):,} | Unique cows: {lc['animalid'].nunique():,} | Cows with >=2 lactations: {int((lc.groupby('animalid').size() >= 2).sum())}")
print(f"Mean 305-DMY (kg): {lc['y305'].mean():.1f} ± {lc['y305'].std():.1f}")

# ---------------- 3. WOOD'S LACTATION CURVE BY BREED ----------------
def wood_curve(t, a, b, c):
    return a * np.power(t, b) * np.exp(-c * t)

wood_rows = []
for brd, grp in td.groupby("breed_clean"):
    if len(grp) < 30:
        continue
    try:
        popt, _ = curve_fit(wood_curve, grp["dim"].values, grp["yield_kg"].values,
                            p0=[5.0, 0.2, 0.003], bounds=([0.01, -0.5, 1e-5], [50.0, 2.0, 0.05]), maxfev=10000)
        a, b, c = popt
        peak_day = b / c if b > 0 else 5.0
        peak_yield = wood_curve(max(5.0, peak_day), a, b, c)
        pred = wood_curve(grp["dim"].values, a, b, c)
        r2 = 1.0 - np.sum((grp["yield_kg"].values - pred)**2) / np.sum((grp["yield_kg"].values - grp["yield_kg"].mean())**2)
        wood_rows.append({
            "breed": brd, "n_records": len(grp), "a_scale": a, "b_incline": b, "c_decline": c,
            "est_peak_day": peak_day, "est_peak_yield_kg": peak_yield, "R2": r2
        })
    except Exception:
        pass

wood_df = pd.DataFrame(wood_rows)
wood_df.to_csv(CLEAN / "woods_lactation_curves.csv", index=False)
print("\n=== WOOD'S LACTATION CURVE PARAMETERS BY BREED ===")
print(wood_df.to_string(index=False))

# ---------------- 4. REPRODUCTIVE SUMMARY (INSEMINATIONS) ----------------
if len(ins) > 0:
    print("\n=== PRELIMINARY REPRODUCTIVE AUDIT (INSEMINATIONS) ===")
    print("Insemination type counts:\n", ins["insemination_type"].value_counts(dropna=False).to_string())
    print("Follow-up observations:\n", ins["insemination_follow-up_observation"].value_counts(dropna=False).to_string())
