import io, pathlib, zipfile
import numpy as np
import pandas as pd
from scipy import stats

ZIP_PATH = pathlib.Path("./data/pbgsbs_archive_23dec2026.zip")
OUT_DIR  = pathlib.Path("./results/paper2_demography_repro_audit")
OUT_DIR.mkdir(parents=True, exist_ok=True)

def read_nested(zf, substr):
    for n in zf.namelist():
        if substr in n and n.endswith(".csv.zip"):
            with zipfile.ZipFile(io.BytesIO(zf.read(n))) as izf:
                c = next(x for x in izf.namelist() if x.endswith(".csv"))
                return pd.read_csv(io.BytesIO(izf.read(c)), low_memory=False)
    raise FileNotFoundError(substr)

def rayleigh_test(dates_series):
    doy = dates_series.dropna().dt.dayofyear.to_numpy()
    n = len(doy)
    theta = 2.0 * np.pi * (doy - 1.0) / 365.25
    C, S = np.mean(np.cos(theta)), np.mean(np.sin(theta))
    R = float(np.hypot(C, S))
    Z = n * (R ** 2)
    p = float(np.exp(-Z) * (1 + (2*Z - Z**2)/(4*n) - (24*Z - 132*Z**2 + 76*Z**3 - 9*Z**4)/(288*n**2)))
    ang_deg = (np.degrees(np.arctan2(S, C)) + 360.0) % 360.0
    peak_doy = (ang_deg / 360.0) * 365.25 + 1.0
    peak_month = pd.Timestamp("2026-01-01") + pd.Timedelta(days=int(round(peak_doy)) - 1)
    return {"n": n, "R_bar": round(R, 4), "Rayleigh_Z": round(Z, 2), "p_value": p,
            "peak_doy": round(peak_doy, 1), "peak_date_approx": peak_month.strftime("%d-%b")}

def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = np.radians(lat2 - lat1), np.radians(lon2 - lon1)
    a = np.sin(dp / 2)**2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2)**2
    return 2 * r * np.arcsin(np.sqrt(np.clip(a, 0, 1)))

with zipfile.ZipFile(ZIP_PATH) as zf:
    lac = read_nested(zf, "Animal Lactation Cycles")
    mr  = read_nested(zf, "Milk Records")
    hh  = read_nested(zf, "Households")

lac["calv_dt"] = pd.to_datetime(lac["calving_date"], format="mixed", dayfirst=True, errors="coerce")
lac["dob_dt"]  = pd.to_datetime(lac["date_of_birth"], format="mixed", dayfirst=True, errors="coerce")
hh["head_dob"] = pd.to_datetime(hh["household_head's_date_of_birth"], format="mixed", dayfirst=True, errors="coerce")
hh["head_age"] = (pd.Timestamp("2026-12-23") - hh["head_dob"]).dt.days / 365.25

rec_cows = set(mr["animalid"].dropna())
rec_hhs  = set(mr["householdid"].dropna())

# ==============================================================================
# 1. INTER-CALVING INTERVAL (ICI) BY BREED & CONCEPTION TYPE
# ==============================================================================
lac_s = lac.sort_values(["animalid", "calv_dt"]).copy()
lac_s["ici_days"] = lac_s.groupby("animalid")["calv_dt"].diff().dt.days
lac_s["lac_diff"] = lac_s.groupby("animalid")["lactation_no"].diff()
ici_df = lac_s[(lac_s["lac_diff"] == 1) & (lac_s["ici_days"].between(280, 900))].copy()

ici_breed = ici_df.groupby("breed")["ici_days"].agg(["count", "mean", "std", "median",
    lambda s: s.quantile(0.25), lambda s: s.quantile(0.75)]).rename(columns={"<lambda_0>": "q25", "<lambda_1>": "q75"})
kw_ici = stats.kruskal(*[g["ici_days"].values for _, g in ici_df.groupby("breed")])
print("=== 1. INTER-CALVING INTERVAL (ICI, DAYS) BY BREED ===")
print(ici_breed.round(1).to_string())
print(f"Kruskal-Wallis across breeds: H = {kw_ici.statistic:.2f}, p = {kw_ici.pvalue:.4g}")

ici_conc = ici_df[ici_df["conception_type"].isin(["Artificial Insemination", "Natural Insemination"])]
print("\n-- ICI by Conception Type --")
print(ici_conc.groupby("conception_type")["ici_days"].agg(["count", "mean", "std", "median"]).round(1).to_string())
mw_conc = stats.mannwhitneyu(
    ici_conc.loc[ici_conc["conception_type"] == "Artificial Insemination", "ici_days"],
    ici_conc.loc[ici_conc["conception_type"] == "Natural Insemination", "ici_days"],
)
print(f"Mann-Whitney AI vs Natural ICI: U = {mw_conc.statistic:.1f}, p = {mw_conc.pvalue:.4g}")

# ==============================================================================
# 2. AGE AT FIRST CALVING (AFC) & RECALL / AGE-HEAPING AUDIT
# ==============================================================================
p1 = lac[lac["lactation_no"] == 1].copy()
p1["afc_mo"] = (p1["calv_dt"] - p1["dob_dt"]).dt.days / 30.4375
p1_v = p1[p1["afc_mo"].between(18, 72)].copy()
afc_breed = p1_v.groupby("breed")["afc_mo"].agg(["count", "mean", "std", "median"])
kw_afc = stats.kruskal(*[g["afc_mo"].values for _, g in p1_v.groupby("breed")])
print("\n=== 2. AGE AT FIRST CALVING (AFC, MONTHS) BY BREED ===")
print(afc_breed.round(2).to_string())
print(f"Kruskal-Wallis across breeds: H = {kw_afc.statistic:.2f}, p = {kw_afc.pvalue:.4g}")

# Check DOB day-of-month heaping (e.g., 1st of month / Jan 1)
p1_v["dob_day1"] = p1_v["dob_dt"].dt.day == 1
p1_v["dob_jan1"] = (p1_v["dob_dt"].dt.month == 1) & (p1_v["dob_dt"].dt.day == 1)
p1_v["afc_int_mo"] = np.isclose(p1_v["afc_mo"] % 6, 0, atol=0.35) | np.isclose(p1_v["afc_mo"] % 6, 6, atol=0.35)
print("\n-- DOB Recall & Heaping Audit (Exact vs Tentative) --")
print((p1_v.groupby("tentative_date_of_birth")[["dob_day1", "dob_jan1", "afc_int_mo"]].mean() * 100).round(1).to_string())
mw_afc = stats.mannwhitneyu(
    p1_v.loc[~p1_v["tentative_date_of_birth"], "afc_mo"],
    p1_v.loc[p1_v["tentative_date_of_birth"], "afc_mo"],
)
print(f"Mann-Whitney Exact vs Tentative AFC: U = {mw_afc.statistic:.1f}, p = {mw_afc.pvalue:.4g}")

# ==============================================================================
# 3. CALVING SEASONALITY (CIRCULAR RAYLEIGH TEST)
# ==============================================================================
print("\n=== 3. CALVING SEASONALITY (CIRCULAR RAYLEIGH TEST, n = 6,445) ===")
print("Overall:", rayleigh_test(lac["calv_dt"]))
for d, g in lac.groupby("district"):
    print(f"  District {d:<16s}:", rayleigh_test(g["calv_dt"]))
for b, g in lac.groupby("breed"):
    print(f"  Breed    {b:<22s}:", rayleigh_test(g["calv_dt"]))

calv_mo = lac["calv_dt"].dt.month.value_counts().sort_index()
print("Monthly calving counts (Jan=1..Dec=12):", dict(calv_mo))

# ==============================================================================
# 4. AI UPTAKE & PROLONGED LACTATION (>350d) BY BREED & TEHSIL
# ==============================================================================
lac["is_ai"] = lac["conception_type"] == "Artificial Insemination"
lac["is_gt350"] = lac["animal_milking_status"] == "Milking Crossed 350 Days"
print("\n=== 4. AI UPTAKE (%) & EXTENDED LACTATION >350d (%) BY BREED ===")
b_rep = lac.groupby("breed").agg(n=("animalid", "size"), AI_pct=("is_ai", lambda s: s.mean()*100),
                                  GT350_pct=("is_gt350", lambda s: s.mean()*100))
print(b_rep.round(1).to_string())
print("Chi2 AI across breeds   : p =", f"{stats.chi2_contingency(pd.crosstab(lac['breed'], lac['is_ai']))[1]:.4g}")
print("Chi2 >350d across breeds: p =", f"{stats.chi2_contingency(pd.crosstab(lac['breed'], lac['is_gt350']))[1]:.4g}")

print("\n-- AI Uptake (%) by Tehsil --")
print(lac.groupby("tehsil").agg(n=("animalid", "size"), AI_pct=("is_ai", lambda s: s.mean()*100)).sort_values("AI_pct").round(1).to_string())

# ==============================================================================
# 5. SELECTION BIAS & ATTRITION (COWS, HERD SIZE, LDCs, GENDER)
# ==============================================================================
cows = lac.drop_duplicates("animalid").copy()
cows["is_recorded"] = cows["animalid"].isin(rec_cows)
chi_b = stats.chi2_contingency(pd.crosstab(cows["breed"], cows["is_recorded"]))
print(f"\n=== 5. SELECTION BIAS AUDIT (5,648 COWS; 2,646 HOUSEHOLDS) ===")
print(f"Breed x Milk-Recording Chi2 = {chi_b[0]:.2f}, df = {chi_b[2]}, p = {chi_b[1]:.4g}")

# Herd size per household from lactation table
herd_sz = lac.groupby("householdid")["animalid"].nunique().rename("n_cows_enrolled")
hh = hh.merge(herd_sz, on="householdid", how="left")
hh["n_cows_enrolled"] = hh["n_cows_enrolled"].fillna(0)
hh["is_recorded"] = hh["householdid"].isin(rec_hhs)
act_hh = hh[hh["project_participation_status"] == "Active"].copy()
print("\n-- Enrolled Herd Size: Active Recorded vs Active Unrecorded Households --")
print(act_hh.groupby("is_recorded")["n_cows_enrolled"].agg(["count", "mean", "std", "median"]).round(2).to_string())
mw_hs = stats.mannwhitneyu(
    act_hh.loc[act_hh["is_recorded"], "n_cows_enrolled"],
    act_hh.loc[~act_hh["is_recorded"], "n_cows_enrolled"],
)
print(f"Mann-Whitney Herd Size (Recorded vs Unrecorded Active HH): p = {mw_hs.pvalue:.4g}")

print("\n-- LDC-Level Conversion Funnel (18 LDCs) --")
ldc_tbl = hh.groupby(["district", "livestock_development_centre_code"]).agg(
    n_hh=("householdid", "size"),
    active_pct=("project_participation_status", lambda s: (s == "Active").mean()*100),
    recorded_pct=("is_recorded", lambda s: s.mean()*100),
).sort_values("recorded_pct")
print(ldc_tbl.round(1).to_string())

print("\n-- Gender Equity Summary (Female vs Male Household Heads) --")
g_hh = hh[hh["household_head's_gender"].isin(["Female", "Male"])].copy()
g_sum = g_hh.groupby("household_head's_gender").agg(
    n_hh=("householdid", "size"),
    mean_age=("head_age", "mean"),
    active_pct=("project_participation_status", lambda s: (s == "Active").mean()*100),
    recorded_pct=("is_recorded", lambda s: s.mean()*100),
    mean_herd=("n_cows_enrolled", "mean"),
)
print(g_sum.round(2).to_string())
# Breed & AI by farmer gender
lac_g = lac[lac["household_head's_gender"].isin(["Female", "Male"])]
print("Crossbred (Jersey X + HF X) share by gender (%):",
      (lac_g.groupby("household_head's_gender")["breed"].apply(lambda s: s.isin(["Jersey X", "Holstein-Friesian X"]).mean()*100)).round(1).to_dict())
print("AI share by gender (%):",
      (lac_g.groupby("household_head's_gender")["is_ai"].mean()*100).round(1).to_dict())

# ==============================================================================
# 6. DIGITAL DATA QUALITY AUDIT (VALUATION BUG, IS_DRY MISMATCH, GPS)
# ==============================================================================
print("\n=== 6. DIGITAL PLATFORM DATA QUALITY AUDIT ===")
v = lac[["305_days_milk_yield_(approx)_(kg)", "305_days_milk_value_(approx)_(rs.)", "milk_records", "lactation_duration_(in_days)"]].dropna().copy()
v["implied_rs_per_kg"] = v["305_days_milk_value_(approx)_(rs.)"] / v["305_days_milk_yield_(approx)_(kg)"].replace(0, np.nan)
print("-- Implied Rs/kg grouped by number of milk_records --")
print(v.groupby("milk_records")[["305_days_milk_yield_(approx)_(kg)", "305_days_milk_value_(approx)_(rs.)", "implied_rs_per_kg"]].agg(["count", "median"]).round(2).to_string())

print("\n-- is_dry vs animal_milking_status cross-tab --")
print(pd.crosstab(lac["is_dry"], lac["animal_milking_status"]).to_string())

# GPS capture offset (household GPS vs registration capture GPS)
gps = hh[["household_latitude", "household_longitude", "created_at_latitude", "created_at_longitude"]].dropna()
gps = gps[gps["household_latitude"].between(21, 27) & gps["created_at_latitude"].between(21, 27)]
dist_km = haversine_km(gps["household_latitude"], gps["household_longitude"], gps["created_at_latitude"], gps["created_at_longitude"])
print(f"\n-- GPS Capture Fidelity (n = {len(dist_km):,} valid pairs) --")
print(f"Median offset = {np.median(dist_km):.3f} km | 75th = {np.percentile(dist_km,75):.3f} km | >1 km = {(dist_km>1).mean()*100:.1f}% | >5 km = {(dist_km>5).mean()*100:.1f}%")

# Export clean CSV summaries
ici_breed.to_csv(OUT_DIR / "Table_ICI_by_Breed.csv")
afc_breed.to_csv(OUT_DIR / "Table_AFC_by_Breed.csv")
ldc_tbl.to_csv(OUT_DIR / "Table_LDC_Conversion_Funnel.csv")
g_sum.to_csv(OUT_DIR / "Table_Gender_Equity.csv")
print(f"\n[SAVED] Summary CSVs exported to {OUT_DIR}")
