#!/usr/bin/env python3
"""
Paper 2 Step 1: Harmonise PBGSBS 23-Dec-2026 Archive for Multi-Level R::lme4,
Bimodal Seasonality, Selection-Bias Audit, and 6-Figure Publication Suite.
Excludes sandbox 'Test-CDC' record and stratifies 12 operational LDCs (>=10% rec),
13 any-recording LDCs (>=1 rec, incl. CDC18), and all 17 real LDCs.
"""
import io
import pathlib
import zipfile
import numpy as np
import pandas as pd

ZIP_PATH = pathlib.Path(
    "./data/pbgsbs_archive_23dec2026.zip"
)
OUT_DIR = pathlib.Path(
    "./results/paper2_demography_repro_audit"
)
DATA_DIR = OUT_DIR / "HARMONISED_DATA"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def read_nested_csv(zf: zipfile.ZipFile, substr: str) -> pd.DataFrame:
    for name in zf.namelist():
        if substr in name and name.endswith(".csv.zip"):
            if "Calving Follow-ups" in name:
                continue
            with zipfile.ZipFile(io.BytesIO(zf.read(name))) as izf:
                csv_name = next(n for n in izf.namelist() if n.endswith(".csv"))
                return pd.read_csv(io.BytesIO(izf.read(csv_name)), low_memory=False)
    raise FileNotFoundError(f"Could not locate nested CSV matching: {substr}")


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp, dl = np.radians(lat2 - lat1), np.radians(lon2 - lon1)
    a = np.sin(dp / 2.0) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2.0) ** 2
    return 2.0 * r * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def main(zip_path: pathlib.Path = ZIP_PATH, out_dir: pathlib.Path = OUT_DIR):
    data_dir = out_dir / "HARMONISED_DATA"
    data_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path) as zf:
        hh_raw = read_nested_csv(zf, "Households")
        lac_raw = read_nested_csv(zf, "Animal Lactation Cycles")
        mr_raw = read_nested_csv(zf, "Milk Records")

    n_test_hh = int((hh_raw["livestock_development_centre_code"] == "Test-CDC").sum())
    n_test_lac = int((lac_raw["livestock_development_centre_code"] == "Test-CDC").sum())
    n_test_mr = int((mr_raw["livestock_development_centre_code"] == "Test-CDC").sum())
    print(f"[SANDBOX AUDIT] Test-CDC rows dropped -> Households: {n_test_hh}, Lactations: {n_test_lac}, Milk Records: {n_test_mr}")

    hh = hh_raw[hh_raw["livestock_development_centre_code"] != "Test-CDC"].copy()
    lac = lac_raw[lac_raw["livestock_development_centre_code"] != "Test-CDC"].copy()
    mr = mr_raw[mr_raw["livestock_development_centre_code"] != "Test-CDC"].copy()

    rec_hhs = set(mr["householdid"].dropna())
    rec_cows = set(mr["animalid"].dropna())
    mr_counts_cow = mr.groupby("animalid").size().rename("n_mr_rows")

    hh["is_recorded"] = hh["householdid"].isin(rec_hhs).astype(int)
    hh["is_active"] = (hh["project_participation_status"] == "Active").astype(int)
    hh["head_dob"] = pd.to_datetime(hh["household_head's_date_of_birth"], format="mixed", dayfirst=True, errors="coerce")
    hh["head_age"] = (pd.Timestamp("2026-12-23") - hh["head_dob"]).dt.days / 365.25
    hh.loc[~hh["head_age"].between(15, 95), "head_age"] = np.nan
    hh["age_10yr"] = (hh["head_age"] - 50.0) / 10.0
    hh["gender_raw"] = hh["household_head's_gender"].astype(str).str.strip()
    hh["gender_mf"] = np.where(hh["gender_raw"].isin(["Male", "Female"]), hh["gender_raw"], np.nan)

    valid_gps = (
        hh["household_latitude"].between(21, 27)
        & hh["household_longitude"].between(85, 90)
        & hh["created_at_latitude"].between(21, 27)
        & hh["created_at_longitude"].between(85, 90)
    )
    hh["gps_offset_km"] = np.nan
    hh.loc[valid_gps, "gps_offset_km"] = haversine_km(
        hh.loc[valid_gps, "household_latitude"],
        hh.loc[valid_gps, "household_longitude"],
        hh.loc[valid_gps, "created_at_latitude"],
        hh.loc[valid_gps, "created_at_longitude"],
    )
    hh["gps_gt1km"] = np.where(hh["gps_offset_km"].notna(), (hh["gps_offset_km"] > 1.0).astype(float), np.nan)

    lac["is_crossbred"] = lac["breed"].isin(["Jersey X", "Holstein-Friesian X"]).astype(int)
    lac["is_ai"] = (lac["conception_type"] == "Artificial Insemination").astype(int)
    lac["is_gt350"] = (lac["animal_milking_status"] == "Milking Crossed 350 Days").astype(int)

    hh_herd = lac.groupby("householdid").agg(
        n_cows_enrolled=("animalid", "nunique"),
        n_cycles=("lactationcycleid", "nunique"),
        has_crossbred=("is_crossbred", "max"),
        prop_crossbred=("is_crossbred", "mean"),
        has_jersey=("breed", lambda s: int((s == "Jersey X").any())),
        has_hf=("breed", lambda s: int((s == "Holstein-Friesian X").any())),
        has_nd=("breed", lambda s: int((s == "Non Descriptive Cattle").any())),
        prop_ai=("is_ai", "mean"),
    ).reset_index()

    hh = hh.merge(hh_herd, on="householdid", how="left")
    hh["n_cows_enrolled"] = hh["n_cows_enrolled"].fillna(0).astype(int)
    hh["n_cycles"] = hh["n_cycles"].fillna(0).astype(int)
    hh["has_crossbred"] = hh["has_crossbred"].fillna(0).astype(int)
    hh["herd_size_cat"] = pd.cut(
        hh["n_cows_enrolled"],
        bins=[-1, 0, 1, 2, 1000],
        labels=["0_NoCow", "1_Single", "2_Two", "3plus_Multi"],
    ).astype(str)

    ldc_summary = (
        hh.groupby(["district", "livestock_development_centre_code"])
        .agg(
            n_hh=("householdid", "size"),
            n_active=("is_active", "sum"),
            n_recorded=("is_recorded", "sum"),
            active_pct=("is_active", lambda s: s.mean() * 100.0),
            recorded_pct_all=("is_recorded", lambda s: s.mean() * 100.0),
            mean_herd=("n_cows_enrolled", "mean"),
        )
        .reset_index()
    )
    ldc_summary["recorded_pct_active"] = np.where(
        ldc_summary["n_active"] > 0, ldc_summary["n_recorded"] / ldc_summary["n_active"] * 100.0, 0.0
    )
    ldc_summary["ldc_tier"] = np.where(
        ldc_summary["recorded_pct_all"] >= 10.0,
        "Operational_12",
        np.where(ldc_summary["n_recorded"] > 0, "Nascent_CDC18", "Zero_Recording_4"),
    )
    ldc_summary = ldc_summary.sort_values("recorded_pct_all").reset_index(drop=True)

    op12_codes = set(ldc_summary.loc[ldc_summary["ldc_tier"] == "Operational_12", "livestock_development_centre_code"])
    any13_codes = set(ldc_summary.loc[ldc_summary["n_recorded"] > 0, "livestock_development_centre_code"])

    print(f"\n[LDC TIER AUDIT] Real LDCs = {len(ldc_summary)} (excl. Test-CDC)")
    print(f"  Operational (>=10% recorded): {len(op12_codes)} LDCs -> {sorted(op12_codes)}")
    print(f"  Any-recording (>=1 recorded): {len(any13_codes)} LDCs (adds CDC18 with 1/147 recorded HH)")
    print(f"  Zero-recording (0%)         : {(ldc_summary['n_recorded'] == 0).sum()} LDCs")

    hh["ldc_code"] = hh["livestock_development_centre_code"]
    hh["village_id"] = hh["villageid"]
    hh["in_op12"] = hh["ldc_code"].isin(op12_codes).astype(int)
    hh["in_any13"] = hh["ldc_code"].isin(any13_codes).astype(int)

    hh_out_cols = [
        "householdid", "district", "tehsil", "ldc_code", "village_id", "ldc_tier",
        "in_op12", "in_any13", "project_participation_status", "is_active", "is_recorded",
        "gender_raw", "gender_mf", "head_age", "age_10yr", "n_cows_enrolled", "herd_size_cat",
        "has_crossbred", "prop_crossbred", "has_jersey", "has_hf", "has_nd", "prop_ai",
        "gps_offset_km", "gps_gt1km",
    ]
    hh = hh.merge(ldc_summary[["livestock_development_centre_code", "ldc_tier"]],
                  left_on="ldc_code", right_on="livestock_development_centre_code", how="left")
    hh[hh_out_cols].to_csv(data_dir / "hh_harmonised.csv", index=False)
    ldc_summary.to_csv(data_dir / "ldc_funnel_17real.csv", index=False)

    lac["calv_dt"] = pd.to_datetime(lac["calving_date"], format="mixed", dayfirst=True, errors="coerce")
    lac["dob_dt"] = pd.to_datetime(lac["date_of_birth"], format="mixed", dayfirst=True, errors="coerce")
    lac["ldc_code"] = lac["livestock_development_centre_code"]
    lac["village_id"] = lac["villageid"]
    lac["in_op12"] = lac["ldc_code"].isin(op12_codes).astype(int)
    lac["in_any13"] = lac["ldc_code"].isin(any13_codes).astype(int)
    lac["parity_cat"] = np.where(lac["lactation_no"] >= 4, "P4+", "P" + lac["lactation_no"].astype(int).astype(str))
    lac["gender_raw"] = lac["household_head's_gender"].astype(str).str.strip()
    lac["gender_mf"] = np.where(lac["gender_raw"].isin(["Male", "Female"]), lac["gender_raw"], np.nan)
    lac["head_dob"] = pd.to_datetime(lac["household_head's_date_of_birth"], format="mixed", dayfirst=True, errors="coerce")
    lac["head_age"] = (pd.Timestamp("2026-12-23") - lac["head_dob"]).dt.days / 365.25
    lac.loc[~lac["head_age"].between(15, 95), "head_age"] = np.nan
    lac["age_10yr"] = (lac["head_age"] - 50.0) / 10.0

    cows = (
        lac.sort_values(["animalid", "calv_dt", "lactation_no"])
        .drop_duplicates("animalid", keep="last")
        .copy()
    )
    cows["is_recorded"] = cows["animalid"].isin(rec_cows).astype(int)
    cows = cows.merge(mr_counts_cow, on="animalid", how="left")
    cows["n_mr_rows"] = cows["n_mr_rows"].fillna(0).astype(int)
    cows = cows.merge(hh[["householdid", "n_cows_enrolled", "herd_size_cat", "is_active"]], on="householdid", how="left")
    cows["hh_is_recorded"] = cows["householdid"].isin(rec_hhs).astype(int)

    cow_cols = [
        "animalid", "householdid", "district", "tehsil", "ldc_code", "village_id",
        "in_op12", "in_any13", "breed", "parity_cat", "lactation_no", "conception_type", "is_ai",
        "animal_current_stage", "animal_milking_status", "is_gt350", "is_dry",
        "tentative_date_of_birth", "gender_raw", "gender_mf", "head_age", "age_10yr",
        "n_cows_enrolled", "herd_size_cat", "is_active", "hh_is_recorded", "is_recorded", "n_mr_rows",
    ]
    cows[cow_cols].to_csv(data_dir / "cows_harmonised.csv", index=False)

    lac_s = lac.sort_values(["animalid", "calv_dt", "lactation_no"]).copy()
    lac_s["ici_days"] = lac_s.groupby("animalid")["calv_dt"].diff().dt.days
    lac_s["lac_diff"] = lac_s.groupby("animalid")["lactation_no"].diff()
    ici = lac_s[(lac_s["lac_diff"] == 1) & (lac_s["ici_days"].between(280, 900))].copy()
    ici["conc_binary"] = np.where(
        ici["conception_type"].isin(["Artificial Insemination", "Natural Insemination"]),
        ici["conception_type"],
        np.nan,
    )
    ici_cols = [
        "animalid", "householdid", "district", "tehsil", "ldc_code", "village_id",
        "breed", "lactation_no", "parity_cat", "conc_binary", "ici_days", "gender_mf", "age_10yr",
    ]
    ici[ici_cols].to_csv(data_dir / "ici_clean.csv", index=False)

    p1 = lac[lac["lactation_no"] == 1].copy()
    p1["afc_mo"] = (p1["calv_dt"] - p1["dob_dt"]).dt.days / 30.4375
    afc = p1[p1["afc_mo"].between(18, 72)].copy()
    afc["conc_binary"] = np.where(
        afc["conception_type"].isin(["Artificial Insemination", "Natural Insemination"]),
        afc["conception_type"],
        np.nan,
    )
    afc["dob_day"] = afc["dob_dt"].dt.day
    afc["dob_month"] = afc["dob_dt"].dt.month
    afc["tentative_dob"] = afc["tentative_date_of_birth"].astype(str)
    afc_cols = [
        "animalid", "householdid", "district", "tehsil", "ldc_code", "village_id",
        "breed", "conc_binary", "tentative_dob", "afc_mo", "dob_day", "dob_month", "gender_mf", "age_10yr",
    ]
    afc[afc_cols].to_csv(data_dir / "afc_clean.csv", index=False)

    lac["calv_month"] = lac["calv_dt"].dt.month
    lac["calv_doy"] = lac["calv_dt"].dt.dayofyear
    lac["conc_binary"] = np.where(
        lac["conception_type"].isin(["Artificial Insemination", "Natural Insemination"]),
        lac["conception_type"],
        np.nan,
    )
    lac["est_conc_dt"] = lac["calv_dt"] - pd.to_timedelta(280, unit="D")
    lac["est_conc_month"] = lac["est_conc_dt"].dt.month
    cyc_cols = [
        "lactationcycleid", "animalid", "householdid", "district", "tehsil", "ldc_code", "village_id",
        "breed", "lactation_no", "parity_cat", "conception_type", "conc_binary", "is_ai",
        "animal_milking_status", "is_gt350", "is_dry", "tentative_date_of_birth",
        "calv_month", "calv_doy", "est_conc_month", "gender_raw", "gender_mf", "age_10yr",
        "305_days_milk_yield_(approx)_(kg)", "305_days_milk_value_(approx)_(rs.)", "milk_records",
    ]
    lac[cyc_cols].to_csv(data_dir / "cycles_harmonised.csv", index=False)

    m_all = lac.groupby("calv_month").size().reindex(range(1, 13), fill_value=0).reset_index(name="n_calvings")
    m_all["group_type"] = "Overall"
    m_all["group_name"] = "All"

    m_dist = (
        lac.groupby(["district", "calv_month"]).size()
        .unstack(fill_value=0).reindex(columns=range(1, 13), fill_value=0)
        .stack().reset_index(name="n_calvings")
        .rename(columns={"district": "group_name"})
    )
    m_dist["group_type"] = "District"

    m_breed = (
        lac.groupby(["breed", "calv_month"]).size()
        .unstack(fill_value=0).reindex(columns=range(1, 13), fill_value=0)
        .stack().reset_index(name="n_calvings")
        .rename(columns={"breed": "group_name"})
    )
    m_breed["group_type"] = "Breed"

    pd.concat([m_all, m_dist, m_breed], ignore_index=True).to_csv(data_dir / "calvings_monthly.csv", index=False)

    val_df = lac[["305_days_milk_yield_(approx)_(kg)", "305_days_milk_value_(approx)_(rs.)", "milk_records"]].dropna().copy()
    val_df.columns = ["dmy_305_kg", "val_305_rs", "milk_records"]
    val_df["implied_rs_per_kg"] = val_df["val_305_rs"] / val_df["dmy_305_kg"].replace(0, np.nan)
    val_df.to_csv(data_dir / "audit_valuation_bug.csv", index=False)

    pd.crosstab(lac["is_dry"], lac["animal_milking_status"]).to_csv(data_dir / "audit_isdry_crosstab.csv")

    print(f"[SAVED] Harmonised datasets -> {data_dir}")
    print(f"  Households : {len(hh):,} (Op12={hh['in_op12'].sum():,}; Any13={hh['in_any13'].sum():,})")
    print(f"  Cows       : {len(cows):,} (Op12={cows['in_op12'].sum():,}; Any13={cows['in_any13'].sum():,})")
    print(f"  ICI clean  : {len(ici):,} | AFC clean: {len(afc):,} | Cycles: {len(lac):,}")


if __name__ == "__main__":
    main()
