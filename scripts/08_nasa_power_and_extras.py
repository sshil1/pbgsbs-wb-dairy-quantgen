import json, time, pathlib, warnings
import urllib.request
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")

WORK  = pathlib.Path.home() / "pbgsbs_gs" / "231226"
CSV   = WORK / "01_csvs"
CLEAN = WORK / "02_clean_inputs"
ENV   = WORK / "09_nasa_power_env"
COMP  = WORK / "08_comparison"
ENV.mkdir(parents=True, exist_ok=True)

def clean_token(s):
    return (s.astype(str).str.strip()
             .str.replace(r"\s+", "_", regex=True)
             .str.replace(r"[^A-Za-z0-9_\-]", "", regex=True))

# ---------------- 1. LOAD MILK RECORDS WITH GPS, DATES & 3x MILKING ----------------
milk = pd.read_csv(next(CSV.glob("Milk Records*.csv")), low_memory=False)
milk["rec_dt"]  = pd.to_datetime(milk["milk_record_date"], format="%d-%b-%Y", errors="coerce")
milk["dim"]     = pd.to_numeric(milk["milk_record_day"], errors="coerce")
milk["yield_kg"] = pd.to_numeric(milk["total_yield_in_kg"], errors="coerce")
milk["parity"]  = pd.to_numeric(milk["lactation_no"], errors="coerce").fillna(1).astype(int)
milk["am_l"]    = pd.to_numeric(milk["morning_in_litre"], errors="coerce").fillna(0.0)
milk["aft_l"]   = pd.to_numeric(milk["after_noon_in_litre"], errors="coerce").fillna(0.0)
milk["pm_l"]    = pd.to_numeric(milk["evening_in_litre"], errors="coerce").fillna(0.0)
milk["lat"]     = pd.to_numeric(milk["household_latitude"], errors="coerce").fillna(
                  pd.to_numeric(milk["created_at_latitude"], errors="coerce"))
milk["lon"]     = pd.to_numeric(milk["household_longitude"], errors="coerce").fillna(
                  pd.to_numeric(milk["created_at_longitude"], errors="coerce"))

td = milk[
    (milk["status"].astype(str).str.strip().str.lower() == "accepted") &
    (milk["yield_kg"] > 0.2) & (milk["yield_kg"] <= 45.0) &
    (milk["dim"] >= 5) & (milk["dim"] <= 365) &
    (milk["animalid"].notna()) & (milk["householdid"].notna())
].copy()

td["parity_grp"]  = np.where(td["parity"] >= 4, "P4plus", "P" + td["parity"].astype(str))
td["breed_clean"] = clean_token(td["breed"])
td["ldc_clean"]   = clean_token(td["livestock_development_centre_code"])
td["ym"]          = td["rec_dt"].dt.strftime("%Y%m").fillna("UNK")
td["cg_ldc_ym"]   = td["ldc_clean"] + "_" + td["ym"]
td["suckling"]    = clean_token(td["calf_suckling_observed"].astype(str))
td["mastitis"]    = clean_token(td["mastatis_observed"].astype(str))
td["milking_freq"] = (td["am_l"] > 0.05).astype(int) + (td["aft_l"] > 0.05).astype(int) + (td["pm_l"] > 0.05).astype(int)
td["is_3x_milking"] = np.where(td["aft_l"] > 0.05, "3x", "1x_or_2x")

cg_counts = td["cg_ldc_ym"].value_counts()
td = td[td["cg_ldc_ym"].isin(cg_counts[cg_counts >= 3].index)].copy()

x = 2.0 * (td["dim"] - 5.0) / (365.0 - 5.0) - 1.0
td["leg1"] = np.sqrt(3.0) * x
td["leg2"] = np.sqrt(5.0 / 4.0) * (3.0 * x**2 - 1.0)
td["leg3"] = np.sqrt(7.0 / 4.0) * (5.0 * x**3 - 3.0 * x)

print("=== 1. MILKING FREQUENCY AUDIT (AFTERNOON MILKING EFFECT) ===")
print(td.groupby("milking_freq")["yield_kg"].agg(["count", "mean", "std"]).to_string())

# ---------------- 2. FETCH NASA POWER API v2 DAILY WEATHER FOR CDC CENTROIDS ----------------
# Snap to CDC centroids (and filter plausible West Bengal coordinates 21..27N, 85..90E)
valid_gps = td[(td["lat"].between(21.0, 27.0)) & (td["lon"].between(85.0, 90.0))]
cdc_geo = valid_gps.groupby("ldc_clean", as_index=False).agg(
    cdc_lat=("lat", "median"),
    cdc_lon=("lon", "median"),
    n_rec=("yield_kg", "size")
)
# Deduplicate to 0.25-degree grid bins to minimize identical API calls
cdc_geo["grid_id"] = (
    (cdc_geo["cdc_lat"] * 4).round() / 4
).map("{:.2f}".format) + "_" + (
    (cdc_geo["cdc_lon"] * 4).round() / 4
).map("{:.2f}".format)

grids = cdc_geo.groupby("grid_id", as_index=False).agg(lat=("cdc_lat", "mean"), lon=("cdc_lon", "mean"))
start_date = (td["rec_dt"].min() - pd.Timedelta(days=10)).strftime("%Y%m%d")
end_date   = td["rec_dt"].max().strftime("%Y%m%d")

cache_file = ENV / "nasa_power_daily_weather.csv"
if cache_file.exists():
    print(f"\n>>> Loading cached NASA POWER daily weather from {cache_file}")
    weather_all = pd.read_csv(cache_file, parse_dates=["date"])
else:
    print(f"\n>>> Fetching NASA POWER API v2 daily data ({start_date} to {end_date}) for {len(grids)} spatial grid cells...")
    params = "T2M,T2M_MAX,T2M_MIN,RH2M,T2MDEW,WS2M,PRECTOTCORR,ALLSKY_SFC_SW_DWN"
    frames = []
    for _, g in grids.iterrows():
        url = (
            "https://power.larc.nasa.gov/api/temporal/daily/point"
            f"?parameters={params}&community=AG"
            f"&longitude={g['lon']:.4f}&latitude={g['lat']:.4f}"
            f"&start={start_date}&end={end_date}&format=JSON"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "PBGSBS-DairyGenomics/1.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        pdict = payload["properties"]["parameter"]
        df_g = pd.DataFrame(pdict)
        df_g.index = pd.to_datetime(df_g.index, format="%Y%m%d")
        df_g = df_g.replace([-999, -999.0, -99.0], np.nan).sort_index()
        # Handle recent 3-5 day NASA POWER latency via short forward-fill
        df_g = df_g.ffill(limit=7)
        df_g["date"] = df_g.index
        df_g["grid_id"] = g["grid_id"]

        # NRC (1971) THI_mean and THI_max
        df_g["THI_mean"] = (1.8 * df_g["T2M"] + 32.0) - (0.55 - 0.0055 * df_g["RH2M"]) * (1.8 * df_g["T2M"] - 26.0)
        df_g["THI_max"]  = (1.8 * df_g["T2M_MAX"] + 32.0) - (0.55 - 0.0055 * df_g["RH2M"]) * (1.8 * df_g["T2M_MAX"] - 26.0)
        # Mader et al. (2006) Solar & Wind Adjusted THI (convert MJ/m2/day -> W/m2 via * 11.574)
        rad_wm2 = df_g["ALLSKY_SFC_SW_DWN"] * 11.574
        df_g["THI_adj"] = 4.51 + df_g["THI_mean"] - (1.992 * df_g["WS2M"]) + (0.0068 * rad_wm2)

        # Physiological lag windows (1-3 day lag and 3-day / 7-day rolling thermal load)
        df_g["THI_lag1"]   = df_g["THI_mean"].shift(1)
        df_g["THI_lag2"]   = df_g["THI_mean"].shift(2)
        df_g["THI_lag3"]   = df_g["THI_mean"].shift(3)
        df_g["THI_roll3"]  = df_g["THI_mean"].rolling(3, min_periods=1).mean()
        df_g["THI_roll7"]  = df_g["THI_mean"].rolling(7, min_periods=1).mean()
        df_g["THIadj_roll3"] = df_g["THI_adj"].rolling(3, min_periods=1).mean()
        df_g["RAIN_roll7"] = df_g["PRECTOTCORR"].rolling(7, min_periods=1).sum()
        frames.append(df_g.reset_index(drop=True))
        time.sleep(0.5)

    weather_all = pd.concat(frames, ignore_index=True)
    weather_all.to_csv(cache_file, index=False)
    print(f"Saved NASA POWER dataset: {len(weather_all):,} grid-days -> {cache_file}")

# Merge NASA POWER weather onto every test-day milk record
td = td.merge(cdc_geo[["ldc_clean", "grid_id"]], on="ldc_clean", how="left")
td = td.merge(weather_all, left_on=["grid_id", "rec_dt"], right_on=["grid_id", "date"], how="left")

n_matched = int(td["THI_mean"].notna().sum())
print(f"\n=== 2. NASA POWER MERGE SUMMARY ===")
print(f"Matched records: {n_matched:,} / {len(td):,}")
print(f"T2M range: {td['T2M'].min():.1f} to {td['T2M'].max():.1f} °C | RH2M range: {td['RH2M'].min():.1f} to {td['RH2M'].max():.1f} %")
print(f"THI_mean range: {td['THI_mean'].min():.1f} to {td['THI_mean'].max():.1f} (mean={td['THI_mean'].mean():.1f})")
print(f"THI_adj  range: {td['THI_adj'].min():.1f} to {td['THI_adj'].max():.1f} (mean={td['THI_adj'].mean():.1f})")
td.to_csv(ENV / "pheno_td_with_nasa_power.csv", index=False)

# ---------------- 3. TEST THERMAL INDICES & LAGS (MIXED MODEL AIC/LOGLIK) ----------------
td_w = td.dropna(subset=["THI_mean", "THI_lag3", "THI_roll7", "THI_adj"]).copy()
base_f = "yield_kg ~ C(breed_clean) + C(parity_grp) + C(ldc_clean) + C(is_3x_milking) + C(suckling) + leg1 + leg2 + leg3"
m_base = smf.mixedlm(base_f, data=td_w, groups=td_w["householdid"], re_formula="1",
                     vc_formula={"cow": "0 + C(animalid)"}).fit(reml=False, method="lbfgs")

print("\n=== 3. THERMAL STRESS INDEX & LAG MODEL COMPARISON (ML AIC) ===")
lag_rows = [{"metric": "No_Weather_Baseline", "beta_per_unit": 0.0, "p_value": np.nan,
             "logLik": m_base.llf, "AIC": m_base.aic, "delta_AIC": 0.0}]
for col in ["THI_mean", "THI_max", "THI_adj", "THI_lag1", "THI_lag2", "THI_lag3", "THI_roll3", "THI_roll7", "THIadj_roll3"]:
    m_t = smf.mixedlm(f"{base_f} + {col}", data=td_w, groups=td_w["householdid"], re_formula="1",
                      vc_formula={"cow": "0 + C(animalid)"}).fit(reml=False, method="lbfgs")
    lag_rows.append({
        "metric": col,
        "beta_per_unit": float(m_t.fe_params[col]),
        "p_value": float(m_t.pvalues[col]),
        "logLik": float(m_t.llf),
        "AIC": float(m_t.aic),
        "delta_AIC": float(m_t.aic - m_base.aic)
    })
lag_df = pd.DataFrame(lag_rows).sort_values("AIC")
lag_df.to_csv(COMP / "08_nasa_power_thi_lag_comparison.csv", index=False)
print(lag_df.to_string(index=False, float_format=lambda v: f"{v:.4f}"))

# Also print 3x milking effect from baseline mixed model
print(f"\nAdjusted 3x vs 1x/2x Milking BLUE: {m_base.fe_params.get('C(is_3x_milking)[T.3x]', np.nan):+.3f} kg/day "
      f"(p={m_base.pvalues.get('C(is_3x_milking)[T.3x]', np.nan):.4g})")

# ---------------- 4. BREED-SPECIFIC BROKEN-STICK THI THRESHOLD SEARCH ----------------
best_thi_col = lag_df[lag_df["metric"] != "No_Weather_Baseline"].iloc[0]["metric"]
print(f"\n=== 4. BREED-SPECIFIC BROKEN-STICK THI THRESHOLDS (USING {best_thi_col}) ===")
# Profile-likelihood grid search for THI_crit across 65..82
bp_rows = []
thi_grid = np.arange(65.0, 82.5, 0.5)
for brd, sub in td_w.groupby("breed_clean"):
    if len(sub) < 100:
        continue
    best_aic = np.inf
    best_rec = None
    for thr in thi_grid:
        if (sub[best_thi_col] > thr).sum() < 15:
            continue
        sub_c = sub.copy()
        sub_c["hl"] = np.maximum(0.0, sub_c[best_thi_col] - thr)
        try:
            f_sub = "yield_kg ~ C(parity_grp) + C(is_3x_milking) + leg1 + leg2 + leg3 + hl"
            fit_s = smf.mixedlm(f_sub, data=sub_c, groups=sub_c["householdid"]).fit(reml=False, method="lbfgs")
            if fit_s.aic < best_aic:
                best_aic = fit_s.aic
                best_rec = {
                    "breed": brd, "n_rec": len(sub_c), "thi_metric": best_thi_col,
                    "THI_threshold": float(thr),
                    "loss_kg_per_THI": float(fit_s.fe_params["hl"]),
                    "se_loss": float(fit_s.bse["hl"]),
                    "p_value": float(fit_s.pvalues["hl"]),
                    "AIC": float(fit_s.aic)
                }
        except Exception:
            continue
    if best_rec:
        bp_rows.append(best_rec)

bp_df = pd.DataFrame(bp_rows)
bp_df.to_csv(COMP / "09_breed_thi_broken_stick_thresholds.csv", index=False)
print(bp_df.to_string(index=False, float_format=lambda v: f"{v:.4f}"))

# ---------------- 5. LACTATION DURATION SURVIVAL AUDIT (6,445 LACTATION CYCLES) ----------------
lac = pd.read_csv(next(CSV.glob("Animal Lactation Cycles*.csv")), low_memory=False)
lac["dur"] = pd.to_numeric(lac["lactation_duration_(in_days)"], errors="coerce")
lac["event_dry"] = lac["is_dry"].astype(str).str.strip().str.lower().isin(["true", "1", "yes"]).astype(int)
lac["breed_clean"] = clean_token(lac["breed"])
lac_ok = lac[(lac["dur"] >= 5) & (lac["dur"] <= 600)].copy()

surv_rows = []
for brd, g in lac_ok.groupby("breed_clean"):
    # Simple Kaplan-Meier estimator (no extra library needed)
    g_s = g.sort_values("dur")
    times = np.sort(g_s.loc[g_s["event_dry"] == 1, "dur"].unique())
    s_prob = 1.0
    med_dur = np.nan
    s_305 = 1.0
    for t in times:
        n_risk = int((g_s["dur"] >= t).sum())
        d_ev   = int(((g_s["dur"] == t) & (g_s["event_dry"] == 1)).sum())
        if n_risk > 0:
            s_prob *= (1.0 - d_ev / n_risk)
        if np.isnan(med_dur) and s_prob <= 0.5:
            med_dur = float(t)
        if t <= 305:
            s_305 = s_prob
    surv_rows.append({
        "breed": brd, "n_lactations": len(g), "n_dried_off": int(g["event_dry"].sum()),
        "pct_censored": 100.0 * (1.0 - g["event_dry"].mean()),
        "KM_prob_milking_at_305d": s_305, "KM_median_lactation_days": med_dur
    })
surv_df = pd.DataFrame(surv_rows)
surv_df.to_csv(COMP / "10_lactation_survival_km_by_breed.csv", index=False)
print("\n=== 5. KAPLAN-MEIER LACTATION PERSISTENCE / DRYING-OFF SURVIVAL (n=6,445) ===")
print(surv_df.to_string(index=False, float_format=lambda v: f"{v:.3f}"))

# ---------------- 6. FORWARD TEMPORAL PREDICTIVE VALIDATION (LAST TEST-DAY MASKED) ----------------
print("\n=== 6. FORWARD TEMPORAL CROSS-VALIDATION (PREDICTING LATEST TEST-DAY) ===")
td_s = td_w.sort_values(["animalid", "rec_dt"]).copy()
td_s["rec_rank_rev"] = td_s.groupby("animalid").cumcount(ascending=False)
rep_ids = td_s.groupby("animalid").size()
rep_ids = rep_ids[rep_ids >= 2].index

test_mask = (td_s["animalid"].isin(rep_ids)) & (td_s["rec_rank_rev"] == 0)
train_df = td_s[~test_mask].copy()
test_df  = td_s[test_mask].copy()

cv_rows = []
for name, form in [
    ("Base_NoWeather", f"{base_f}"),
    (f"Weather_{best_thi_col}", f"{base_f} + {best_thi_col}"),
]:
    m_tr = smf.mixedlm(form, data=train_df, groups=train_df["householdid"], re_formula="1",
                       vc_formula={"cow": "0 + C(animalid)"}).fit(reml=True, method="lbfgs")
    # Predict fixed + household + cow BLUPs for masked future test-days
    fe_pred = m_tr.predict(test_df)
    hh_map = {}
    cow_map = {}
    for hh, ser in m_tr.random_effects.items():
        hh_map[hh] = float(ser.get("Group", ser.iloc[0]))
        for k, val in ser.items():
            if k.startswith("cow[C(animalid)[") and k.endswith("]]"):
                cow_map[k[len("cow[C(animalid)["):-2]] = float(val)
    y_hat = fe_pred.values + test_df["householdid"].map(hh_map).fillna(0.0).values + test_df["animalid"].map(cow_map).fillna(0.0).values
    y_obs = test_df["yield_kg"].values
    r_val = float(np.corrcoef(y_obs, y_hat)[0, 1])
    rmse  = float(np.sqrt(np.mean((y_obs - y_hat)**2)))
    bias  = float(np.mean(y_hat - y_obs))
    slope = float(np.polyfit(y_hat, y_obs, 1)[0])
    cv_rows.append({"model": name, "n_train": len(train_df), "n_test_future": len(test_df),
                    "pred_r": r_val, "RMSE_kg": rmse, "bias_kg": bias, "dispersion_slope": slope})

cv_df = pd.DataFrame(cv_rows)
cv_df.to_csv(COMP / "11_forward_predictive_validation.csv", index=False)
print(cv_df.to_string(index=False, float_format=lambda v: f"{v:.4f}"))

# ---------------- 7. PUBLICATION PLOTS (THI SEASONALITY & BREED HEAT-STRESS CURVES) ----------------
fig, axes = plt.subplots(1, 2, figsize=(13.5, 4.8))

# Panel A: Monthly THI trajectory across West Bengal study window
daily_mean = weather_all.groupby("date", as_index=False)[["THI_mean", "THI_max", "THI_adj"]].mean()
axes[0].plot(daily_mean["date"], daily_mean["THI_mean"], lw=1.8, label="Mean THI (NRC)")
axes[0].plot(daily_mean["date"], daily_mean["THI_max"],  lw=1.3, alpha=0.7, label="Max THI")
axes[0].axhline(72, color="orange", ls="--", lw=1.1, label="Mild Stress (THI=72)")
axes[0].axhline(78, color="red",    ls="--", lw=1.1, label="Moderate-Severe (THI=78)")
axes[0].set_title("A. NASA POWER Daily THI Trajectory (Purba Bardhaman & Hooghly)")
axes[0].set_ylabel("Temperature-Humidity Index (THI)")
axes[0].tick_params(axis="x", rotation=30)
axes[0].legend(fontsize=8.5)
axes[0].grid(alpha=0.25)

# Panel B: Raw binned TDMY vs THI by major breeds
td_w["thi_bin"] = pd.cut(td_w[best_thi_col], bins=np.arange(60, 88, 2))
for brd in ["Holstein-Friesian_X", "Jersey_X", "Graded_Gir", "Graded_Sahiwal", "Non_Descriptive_Cattle"]:
    sub = td_w[td_w["breed_clean"] == brd]
    agg = sub.groupby("thi_bin", observed=True)["yield_kg"].agg(["mean", "count"]).reset_index()
    agg = agg[agg["count"] >= 5]
    if len(agg) >= 3:
        mids = [iv.mid for iv in agg["thi_bin"]]
        axes[1].plot(mids, agg["mean"], marker="o", lw=1.8, label=brd)
axes[1].set_title(f"B. Test-Day Milk Yield Response Across {best_thi_col}")
axes[1].set_xlabel(f"{best_thi_col}")
axes[1].set_ylabel("Mean Test-Day Milk Yield (kg/day)")
axes[1].legend(fontsize=8.5)
axes[1].grid(alpha=0.25)

plt.tight_layout()
plt.savefig(COMP / "fig6_nasa_power_thi_and_breed_response.png", dpi=200)
plt.close()

# Panel 2: Spatial GPS Map of Villages (Mean TDMY across Purba Bardhaman & Hooghly)
v_geo = valid_gps.groupby(["village", "district"], as_index=False).agg(
    lat=("lat", "median"), lon=("lon", "median"),
    mean_tdmy=("yield_kg", "mean"), n_rec=("yield_kg", "size")
)
fig, ax = plt.subplots(figsize=(7.5, 6))
sc = ax.scatter(v_geo["lon"], v_geo["lat"], c=v_geo["mean_tdmy"],
                s=np.clip(v_geo["n_rec"] * 2.5, 25, 280), cmap="viridis", alpha=0.85, edgecolors="k", lw=0.5)
cbar = plt.colorbar(sc, ax=ax)
cbar.set_label("Village Mean TDMY (kg/day)")
ax.set_xlabel("Longitude (°E)"); ax.set_ylabel("Latitude (°N)")
ax.set_title("Spatial Distribution of PBGSBS Study Villages (Purba Bardhaman & Hooghly)")
ax.grid(alpha=0.25)
plt.tight_layout()
plt.savefig(COMP / "fig7_spatial_village_tdmy_map.png", dpi=200)
plt.close()

print("\nAll NASA POWER, survival, 3x-milking, and CV outputs saved to:", COMP)
