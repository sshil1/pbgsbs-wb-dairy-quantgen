import json, pathlib, warnings
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

WORK  = pathlib.Path.home() / "pbgsbs_gs" / "231226"
CSV   = WORK / "01_csvs"
CLEAN = WORK / "02_clean_inputs"

spec = json.loads((CLEAN / "model_spec.json").read_text())
td   = pd.read_csv(CLEAN / "pheno_td.csv")

# --- A. Identifiable Longitudinal Subset for RRM (cows with >=2 test-day records) ---
counts = td.groupby("animalid").size()
rep_cows = counts[counts >= 2].index
td_rrm = td[td["animalid"].isin(rep_cows)].copy()
td_rrm["leg0"] = 1.0
td_rrm.to_csv(CLEAN / "pheno_td_rrm_longitudinal.csv", index=False)

rrm_cols = ["animalid", "householdid", "breed_clean", "parity_grp", "cg_ldc_ym"]
use_suck_rrm = td_rrm["suckling"].nunique() >= 2
use_mast_rrm = td_rrm["mastitis"].nunique() >= 2
if use_suck_rrm: rrm_cols.append("suckling")
if use_mast_rrm: rrm_cols.append("mastitis")
rrm_cols += ["leg0", "leg1", "leg2", "leg3", "yield_kg"]

td_rrm[rrm_cols].to_csv(CLEAN / "pheno_rrm_b90.txt", sep=" ", header=False, index=False, float_format="%.6f")
pd.DataFrame({"id": td_rrm["animalid"].unique(), "sire": 0, "dam": 0}).to_csv(
    CLEAN / "ped_rrm.txt", sep=" ", header=False, index=False
)

# --- B. Bivariate Morning vs Evening Yield Subset (twice-daily milking > 0 L) ---
milk = pd.read_csv(next(CSV.glob("Milk Records*.csv")), low_memory=False)
def clean_token(s):
    return (s.astype(str).str.strip()
             .str.replace(r"\s+", "_", regex=True)
             .str.replace(r"[^A-Za-z0-9_\-]", "", regex=True))

milk["milk_record_date_dt"] = pd.to_datetime(milk["milk_record_date"], format="%d-%b-%Y", errors="coerce")
milk["dim"]    = pd.to_numeric(milk["milk_record_day"], errors="coerce")
milk["am_l"]   = pd.to_numeric(milk["morning_in_litre"], errors="coerce")
milk["pm_l"]   = pd.to_numeric(milk["evening_in_litre"], errors="coerce")
milk["parity"] = pd.to_numeric(milk["lactation_no"], errors="coerce").fillna(1).astype(int)

ampm = milk[
    (milk["status"].astype(str).str.strip().str.lower() == "accepted") &
    (milk["am_l"] > 0.1) & (milk["am_l"] <= 25.0) &
    (milk["pm_l"] > 0.1) & (milk["pm_l"] <= 25.0) &
    (milk["dim"] >= 5) & (milk["dim"] <= 365) &
    (milk["animalid"].notna()) & (milk["householdid"].notna())
].copy()

ampm["parity_grp"]  = np.where(ampm["parity"] >= 4, "P4plus", "P" + ampm["parity"].astype(str))
ampm["breed_clean"] = clean_token(ampm["breed"])
ampm["cg_ldc_ym"]   = clean_token(ampm["livestock_development_centre_code"]) + "_" + ampm["milk_record_date_dt"].dt.strftime("%Y%m").fillna("UNK")
cg_ok = ampm["cg_ldc_ym"].value_counts()
ampm = ampm[ampm["cg_ldc_ym"].isin(cg_ok[cg_ok >= 3].index)].copy()

x = 2.0 * (ampm["dim"] - 5.0) / (365.0 - 5.0) - 1.0
ampm["leg1"] = np.sqrt(3.0) * x
ampm["leg2"] = np.sqrt(5.0 / 4.0) * (3.0 * x**2 - 1.0)
ampm["leg3"] = np.sqrt(7.0 / 4.0) * (5.0 * x**3 - 3.0 * x)

ampm_cols = ["animalid", "householdid", "breed_clean", "parity_grp", "cg_ldc_ym",
             "leg1", "leg2", "leg3", "am_l", "pm_l"]
ampm[ampm_cols].to_csv(CLEAN / "pheno_ampm.csv", index=False)
ampm[ampm_cols].to_csv(CLEAN / "pheno_ampm_b90.txt", sep=" ", header=False, index=False, float_format="%.6f")
pd.DataFrame({"id": ampm["animalid"].unique(), "sire": 0, "dam": 0}).to_csv(
    CLEAN / "ped_ampm.txt", sep=" ", header=False, index=False
)

spec.update({
    "rrm_n_records": int(len(td_rrm)),
    "rrm_n_cows": int(td_rrm["animalid"].nunique()),
    "rrm_use_suckling": bool(use_suck_rrm),
    "rrm_use_mastitis": bool(use_mast_rrm),
    "rrm_cols": rrm_cols,
    "ampm_n_records": int(len(ampm)),
    "ampm_n_cows": int(ampm["animalid"].nunique()),
})
(CLEAN / "model_spec.json").write_text(json.dumps(spec, indent=2))
print(f"RRM longitudinal cohort: {len(td_rrm):,} records on {td_rrm['animalid'].nunique():,} cows (mean {len(td_rrm)/td_rrm['animalid'].nunique():.2f} TD/cow)")
print(f"AM/PM bivariate cohort : {len(ampm):,} records on {ampm['animalid'].nunique():,} cows | Mean AM={ampm['am_l'].mean():.2f} L, Mean PM={ampm['pm_l'].mean():.2f} L")
