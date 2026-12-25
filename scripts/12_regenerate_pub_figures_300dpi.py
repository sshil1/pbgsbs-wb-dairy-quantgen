import pathlib, warnings
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.labelsize": 10,
    "legend.fontsize": 8.8,
})

WORK  = pathlib.Path.home() / "pbgsbs_gs" / "231226"
CLEAN = WORK / "02_clean_inputs"
B90   = WORK / "03_blupf90"
RDIR  = WORK / "06_R_models"
ENV   = WORK / "09_nasa_power_env"
COMP  = WORK / "08_comparison"
PUB   = WORK / "11_pub_figures_300dpi"
PUB.mkdir(parents=True, exist_ok=True)

BREED_LABELS = {
    "Holstein-Friesian_X": "Holstein-Friesian X",
    "Jersey_X": "Jersey X",
    "Graded_Gir": "Graded Gir",
    "Graded_Sahiwal": "Graded Sahiwal",
    "Non_Descriptive_Cattle": "Non-Descriptive",
}
ENGINE_LABELS = {
    "BLUPF90+_AIREML": "BLUPF90+\n(AI-REML)",
    "R_lme4_REML": "R::lme4\n(REML)",
    "R_nlme_REML": "R::nlme\n(REML)",
    "R_sommer_REML": "R::sommer\n(REML)",
    "Python_statsmodels_REML": "Python\nstatsmodels",
    "R_MCMCglmm_Bayesian": "R::MCMCglmm\n(Bayesian)",
}
PALETTE = {
    "Holstein-Friesian_X": "#1f77b4",
    "Jersey_X": "#ff7f0e",
    "Graded_Gir": "#2ca02c",
    "Graded_Sahiwal": "#d62728",
    "Non_Descriptive_Cattle": "#9467bd",
}

# --- 0. VERIFY ALL 2,540 COWS IN MCMCglmm CONCORDANCE (FIX BLANK animal_tag DROP) ---
renadd = pd.read_csv(B90 / "renadd09.ped", sep=r"\s+", header=None)
id_map = renadd[[0, 9]].rename(columns={0: "level", 9: "animalid"})
id_map["animalid"] = id_map["animalid"].astype(str)
sol_b90 = pd.read_csv(B90 / "solutions", sep=r"\s+", skiprows=1,
                      names=["trait", "effect", "level", "blup_blupf90", "se_blupf90"])
ebv_b90 = sol_b90[sol_b90["effect"] == 9].merge(id_map, on="level")[["animalid", "blup_blupf90", "se_blupf90"]]
ebv_lme4 = pd.read_csv(RDIR / "lme4_cow_blups.csv")
ebv_nlme = pd.read_csv(RDIR / "nlme_cow_blups.csv")
ebv_som  = pd.read_csv(RDIR / "sommer_cow_blups.csv")
ebv_mc   = pd.read_csv(RDIR / "mcmcglmm_cow_blups.csv")

m_all = (ebv_b90.merge(ebv_lme4, on="animalid")
                .merge(ebv_nlme, on="animalid")
                .merge(ebv_som,  on="animalid")
                .merge(ebv_mc,   on="animalid"))
k10 = int(np.ceil(len(m_all) * 0.10))
ov10_mc = 100.0 * len(set(m_all.nlargest(k10, "blup_blupf90")["animalid"]) &
                      set(m_all.nlargest(k10, "blup_mcmcglmm")["animalid"])) / k10
print(f"=== FULL 2,540-COW BLUPF90+ vs MCMCglmm CHECK ===")
print(f"n={len(m_all)} | Pearson r={m_all['blup_blupf90'].corr(m_all['blup_mcmcglmm']):.5f} | "
      f"Spearman rho={m_all['blup_blupf90'].corr(m_all['blup_mcmcglmm'], method='spearman'):.5f} | "
      f"RMSE={np.sqrt(((m_all['blup_blupf90']-m_all['blup_mcmcglmm'])**2).mean()):.4f} | Top-10% overlap={ov10_mc:.2f}%")

# --- FIGURE 1: 4-Panel BLUP Concordance (REML engines + Bayesian MCMCglmm) ---
fig, axes = plt.subplots(1, 4, figsize=(15.5, 3.9))
panels = [
    ("blup_lme4",     "R::lme4 (REML)"),
    ("blup_nlme",     "R::nlme (REML)"),
    ("blup_sommer",   "R::sommer (REML)"),
    ("blup_mcmcglmm", "R::MCMCglmm (Bayesian)"),
]
for ax, (col, lbl) in zip(axes, panels):
    ax.scatter(m_all["blup_blupf90"], m_all[col], alpha=0.30, s=10, color="#1f5a8c", edgecolors="none")
    lims = [min(m_all["blup_blupf90"].min(), m_all[col].min()) - 0.3,
            max(m_all["blup_blupf90"].max(), m_all[col].max()) + 0.3]
    ax.plot(lims, lims, color="#c0392b", ls="--", lw=1.2)
    r_val = m_all["blup_blupf90"].corr(m_all[col])
    ax.set_xlim(lims); ax.set_ylim(lims)
    ax.set_title(f"BLUPF90+ vs {lbl}\nr = {r_val:.5f} (n = {len(m_all):,})", fontsize=10)
    ax.set_xlabel("BLUPF90+ Cow BLUP (kg/day)")
    ax.set_ylabel(f"{lbl} BLUP (kg/day)")
    ax.grid(alpha=0.22)
plt.tight_layout()
plt.savefig(PUB / "fig1_software_blup_concordance.png", dpi=300)
plt.close()

# --- FIGURE 2: 6-Engine Variance Partitioning (Legend Outside Top, Clean Labels) ---
vc6 = pd.read_csv(COMP / "01_variance_components_comparison_6engines.csv")
order_sw = ["BLUPF90+_AIREML", "R_lme4_REML", "R_nlme_REML", "R_sommer_REML",
            "Python_statsmodels_REML", "R_MCMCglmm_Bayesian"]
vc6["software"] = pd.Categorical(vc6["software"], categories=order_sw, ordered=True)
vc6 = vc6.sort_values("software")

fig, ax = plt.subplots(figsize=(9.5, 4.8))
xp = np.arange(len(vc6)); w = 0.25
ax.bar(xp - w, vc6["var_cow"], width=w, color="#1b4f72", label="Cow (Additive + PE)")
ax.bar(xp,     vc6["var_hh"],  width=w, color="#e67e22", label="Household")
ax.bar(xp + w, vc6["var_res"], width=w, color="#2e8b57", label="Residual")
ax.set_xticks(xp)
ax.set_xticklabels([ENGINE_LABELS[s] for s in vc6["software"]], fontsize=9)
ax.set_ylim(0, 2.55)
ax.set_ylabel("Variance Component (kg²)")
ax.set_title("Test-Day Milk Yield Variance Partitioning Across Six Software Engines", pad=26)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.11), ncol=3, frameon=False)
ax.grid(axis="y", alpha=0.25)
plt.tight_layout()
plt.savefig(PUB / "fig2_variance_partitioning_6engines.png", dpi=300)
plt.close()

# --- FIGURE 3: Empirical Binned & Legendre Lactation Curves (DIM 30–305, No Wood's Spike) ---
td = pd.read_csv(ENV / "pheno_td_with_nasa_power.csv", low_memory=False)
td_30 = td[(td["dim"] >= 30) & (td["dim"] <= 305)].copy()
fig, ax = plt.subplots(figsize=(8.8, 5.0))
dim_grid = np.linspace(30, 305, 200)
for brd in ["Holstein-Friesian_X", "Jersey_X", "Graded_Gir", "Graded_Sahiwal", "Non_Descriptive_Cattle"]:
    sub = td_30[td_30["breed_clean"] == brd]
    # Fit smooth 2nd-order polynomial over observed DIM 30–305 + plot binned means (30-day bins, n>=8)
    coefs = np.polyfit(sub["dim"], sub["yield_kg"], 2)
    y_smooth = np.polyval(coefs, dim_grid)
    ax.plot(dim_grid, y_smooth, lw=2.2, color=PALETTE[brd],
            label=f"{BREED_LABELS[brd]} (n = {len(sub):,})")
    bins = pd.cut(sub["dim"], bins=np.arange(30, 331, 30))
    agg = sub.groupby(bins, observed=True)["yield_kg"].agg(["mean", "sem", "count"]).reset_index()
    agg = agg[agg["count"] >= 8]
    mids = [iv.mid for iv in agg["dim"]]
    ax.errorbar(mids, agg["mean"], yerr=agg["sem"], fmt="o", ms=4.5, lw=1.0,
                capsize=2.5, alpha=0.75, color=PALETTE[brd])
ax.set_xlim(25, 310)
ax.set_xlabel("Days in Milk (DIM)")
ax.set_ylabel("Test-Day Milk Yield (kg/day; Mean ± SE)")
ax.set_title("Breed-Specific Lactation Trajectories Across Recorded Window (DIM 30–305)")
ax.legend(loc="upper right", frameon=True, framealpha=0.92)
ax.grid(alpha=0.25)
plt.tight_layout()
plt.savefig(PUB / "fig3_lactation_curves_by_breed_legendre.png", dpi=300)
plt.close()

# --- FIGURE 4: RRM Daily Repeatability Curve t(DIM) ---
rrm_vc = pd.read_csv(COMP / "05_rrm_variance_comparison.csv")
row_b = rrm_vc[rrm_vc["software"] == "BLUPF90+_RRM"].iloc[0]
G_rrm = np.array([[row_b["var_int"], row_b["cov_int_slope"]],
                  [row_b["cov_int_slope"], row_b["var_slope"]]])
dims = np.arange(5, 306, 5)
xg = 2.0 * (dims - 5.0) / (365.0 - 5.0) - 1.0
phi = np.column_stack([np.ones_like(xg), np.sqrt(3.0) * xg])
vc_t = np.einsum("ij,jk,ik->i", phi, G_rrm, phi)
rep_t  = vc_t / (vc_t + row_b["var_hh"] + row_b["var_res"])
wrep_t = vc_t / (vc_t + row_b["var_res"])

fig, ax = plt.subplots(figsize=(8.5, 4.6))
ax.plot(dims, rep_t, lw=2.4, color="#1b4f72", label="Overall Repeatability t(DIM)")
ax.plot(dims, wrep_t, lw=2.4, ls="--", color="#e67e22", label="Within-Household Repeatability t_w(DIM)")
ax.set_xlabel("Days in Milk (DIM)"); ax.set_ylabel("Repeatability")
ax.set_ylim(0, 1.0); ax.set_xlim(0, 310)
ax.set_title("Daily Repeatability Trajectories Across Lactation (Longitudinal RRM; n = 810 Cows)")
ax.legend(loc="lower left", frameon=True)
ax.grid(alpha=0.25)
plt.tight_layout()
plt.savefig(PUB / "fig4_rrm_daily_repeatability_curve.png", dpi=300)
plt.close()

# --- FIGURE 5: Breed-Stratified Repeatability & Household ICC (Clean Labels + Gir Annotation) ---
brd = pd.read_csv(RDIR / "breed_stratified_varcomp.csv")
brd_order = ["Non_Descriptive_Cattle", "Graded_Sahiwal", "Graded_Gir", "Jersey_X", "Holstein-Friesian_X"]
brd["breed"] = pd.Categorical(brd["breed"], categories=brd_order, ordered=True)
brd = brd.sort_values("breed")

fig, ax = plt.subplots(figsize=(9.0, 4.8))
xb = np.arange(len(brd)); wb = 0.26
ax.bar(xb - wb, brd["rep_cow"], width=wb, color="#1b4f72", label="Cow Repeatability (t)")
ax.bar(xb,      brd["icc_hh"],  width=wb, color="#e67e22", label="Household ICC")
ax.bar(xb + wb, brd["rep_within_hh"], width=wb, color="#2e8b57", label="Within-HH Repeatability (t_w)")
ax.set_xticks(xb)
ax.set_xticklabels([f"{BREED_LABELS[b]}\n(n={int(n)})" for b, n in zip(brd["breed"], brd["n_rec"])], fontsize=9)
ax.set_ylim(0, 1.05)
ax.set_ylabel("Proportion of Adjusted Variance")
ax.set_title("Breed-Stratified Repeatability and Household Intra-Class Correlation", pad=26)
ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.11), ncol=3, frameon=False)
# Annotate Graded Gir boundary estimate clearly
gir_x = 2
ax.annotate("Boundary fit\n(36 rep. cows)", xy=(gir_x - wb, 0.02), xytext=(gir_x - 0.35, 0.22),
            fontsize=8, ha="center", color="#7f1d1d",
            arrowprops=dict(arrowstyle="->", color="#7f1d1d", lw=0.9))
ax.grid(axis="y", alpha=0.25)
plt.tight_layout()
plt.savefig(PUB / "fig5_breed_stratified_repeatability.png", dpi=300)
plt.close()

# --- FIGURE 6: NASA POWER Daily THI Trajectory + Adjusted Breed Response (n >= 15 bins + SE) ---
w_all = pd.read_csv(ENV / "nasa_power_daily_weather.csv", parse_dates=["date"])
daily_m = w_all.groupby("date", as_index=False)[["THI_mean", "THI_max"]].mean()

fig, axes = plt.subplots(1, 2, figsize=(13.8, 4.9))
axes[0].plot(daily_m["date"], daily_m["THI_mean"], lw=2.0, color="#1b4f72", label="Daily Mean THI (NRC)")
axes[0].plot(daily_m["date"], daily_m["THI_max"],  lw=1.4, color="#e67e22", alpha=0.8, label="Daily Max THI")
axes[0].axhline(72, color="#d97706", ls="--", lw=1.1, label="Mild Stress Threshold (THI = 72)")
axes[0].axhline(78, color="#dc2626", ls="--", lw=1.1, label="Moderate-Severe Threshold (THI = 78)")
axes[0].set_title("A. NASA POWER Daily THI Trajectory (Oct–Dec 2026)")
axes[0].set_ylabel("Temperature–Humidity Index (THI)")
axes[0].tick_params(axis="x", rotation=30)
axes[0].legend(loc="lower left", fontsize=8.3)
axes[0].grid(alpha=0.25)

td["thi_bin"] = pd.cut(td["THI_lag1"], bins=np.arange(58, 80, 2.5))
for brd_k in ["Holstein-Friesian_X", "Jersey_X", "Graded_Gir", "Graded_Sahiwal", "Non_Descriptive_Cattle"]:
    sub = td[td["breed_clean"] == brd_k]
    agg = sub.groupby("thi_bin", observed=True)["yield_kg"].agg(["mean", "sem", "count"]).reset_index()
    agg = agg[agg["count"] >= 15]   # Drop noisy sparse edge bins
    if len(agg) >= 3:
        mids = [iv.mid for iv in agg["thi_bin"]]
        axes[1].errorbar(mids, agg["mean"], yerr=agg["sem"], marker="o", lw=1.8, ms=4.5,
                         capsize=2.5, color=PALETTE[brd_k], label=BREED_LABELS[brd_k])
axes[1].set_title("B. Breed Test-Day Yield Across THI_lag1 (Bins n ≥ 15; Mean ± SE)")
axes[1].set_xlabel("1-Day Lagged Temperature–Humidity Index (THI_lag1)")
axes[1].set_ylabel("Mean Test-Day Milk Yield (kg/day)")
axes[1].legend(loc="upper left", fontsize=8.3)
axes[1].grid(alpha=0.25)
plt.tight_layout()
plt.savefig(PUB / "fig6_nasa_power_thi_and_breed_response.png", dpi=300)
plt.close()

# --- FIGURE 7: Upgraded Spatial Map (District Markers + Bubble Size Legend) ---
v_ok = td[(td["lat"].between(21.0, 27.0)) & (td["lon"].between(85.0, 90.0))]
v_geo = v_ok.groupby(["village", "district"], as_index=False).agg(
    lat=("lat", "median"), lon=("lon", "median"),
    mean_tdmy=("yield_kg", "mean"), n_rec=("yield_kg", "size")
)
fig, ax = plt.subplots(figsize=(8.0, 6.2))
markers = {"Purba Bardhaman": "o", "Hooghly": "^"}
vmin, vmax = v_geo["mean_tdmy"].min(), v_geo["mean_tdmy"].max()
sc_ref = None
for dist, mk in markers.items():
    sub = v_geo[v_geo["district"] == dist]
    sc = ax.scatter(sub["lon"], sub["lat"], c=sub["mean_tdmy"], vmin=vmin, vmax=vmax,
                    s=np.clip(sub["n_rec"] * 3.0, 30, 320), marker=mk,
                    cmap="viridis", alpha=0.88, edgecolors="black", lw=0.6, label=f"{dist} (n={len(sub)} villages)")
    if sc_ref is None:
        sc_ref = sc
cbar = plt.colorbar(sc_ref, ax=ax, pad=0.02)
cbar.set_label("Village Mean Test-Day Milk Yield (kg/day)")
# Add bubble size legend
for sz_n in [10, 50, 100]:
    ax.scatter([], [], s=np.clip(sz_n * 3.0, 30, 320), c="gray", alpha=0.6, edgecolors="black",
               lw=0.6, label=f"{sz_n} records")
ax.legend(loc="lower right", frameon=True, fontsize=8.5, title="District & Sample Size", title_fontsize=8.8)
ax.set_xlabel("Longitude (°E)"); ax.set_ylabel("Latitude (°N)")
ax.set_title("Spatial Distribution of 78 PBGSBS Study Villages (Purba Bardhaman & Hooghly)")
ax.grid(alpha=0.25)
plt.tight_layout()
plt.savefig(PUB / "fig7_spatial_village_tdmy_map.png", dpi=300)
plt.close()

# --- NEW FIGURE 8: Breed Residual Heteroscedasticity (p=4.37e-24) & RRM Persistency Trajectories (p=3.24e-17) ---
het_var = pd.read_csv(COMP / "16_breed_specific_residual_variances.csv")
het_var["breed"] = pd.Categorical(het_var["breed"], categories=brd_order, ordered=True)
het_var = het_var.sort_values("breed")

rrm_bl = pd.read_csv(COMP / "06_rrm_persistency_cow_blups.csv")

fig, axes = plt.subplots(1, 2, figsize=(13.6, 4.9))

# Panel A: 11.7-fold Breed Residual Heteroscedasticity
colors_a = [PALETTE[b] for b in het_var["breed"]]
bars = axes[0].bar(np.arange(len(het_var)), het_var["residual_var_kg2"], color=colors_a, edgecolor="black", lw=0.6)
axes[0].set_xticks(np.arange(len(het_var)))
axes[0].set_xticklabels([BREED_LABELS[b] for b in het_var["breed"]], rotation=15, ha="right")
axes[0].set_ylabel("Breed-Specific Residual Variance σ²_e (kg²)")
axes[0].set_ylim(0, 5.7)
axes[0].set_title("A. 11.7-Fold Breed Residual Heteroscedasticity (p = 4.37 × 10⁻²⁴)")
for bar, val, mult in zip(bars, het_var["residual_var_kg2"], het_var["sd_multiplier"]):
    axes[0].text(bar.get_x() + bar.get_width()/2, val + 0.12, f"{val:.2f}\n({mult:.2f}×)",
                 ha="center", va="bottom", fontsize=8.3)
axes[0].grid(axis="y", alpha=0.25)

# Panel B: Divergent Cow Lactation Persistency Trajectories Across DIM (Top 10 Persistent vs Bottom 10 Steep-Decline)
dim_g = np.linspace(30, 305, 100)
x_g   = 2.0 * (dim_g - 5.0) / (365.0 - 5.0) - 1.0
l1_g  = np.sqrt(3.0) * x_g

top_pers = rrm_bl.nlargest(10, "rrm_slope_b90")
bot_pers = rrm_bl.nsmallest(10, "rrm_slope_b90")
for i, (_, r) in enumerate(top_pers.iterrows()):
    axes[1].plot(dim_g, r["rrm_int_b90"] + r["rrm_slope_b90"] * l1_g, color="#1b9e77", alpha=0.72, lw=1.5,
                 label="Top 10 Most Persistent Cows" if i == 0 else None)
for i, (_, r) in enumerate(bot_pers.iterrows()):
    axes[1].plot(dim_g, r["rrm_int_b90"] + r["rrm_slope_b90"] * l1_g, color="#d95f02", alpha=0.72, lw=1.5,
                 label="Bottom 10 Steepest-Decline Cows" if i == 0 else None)
axes[1].axhline(0, color="black", ls=":", lw=0.9)
axes[1].set_xlabel("Days in Milk (DIM)")
axes[1].set_ylabel("Cow RRM Trajectory Deviation (kg/day)")
axes[1].set_title("B. Cow Lactation Persistency Divergence (RRM; p = 3.24 × 10⁻¹⁷)")
axes[1].legend(loc="upper right", frameon=True)
axes[1].grid(alpha=0.25)

plt.tight_layout()
plt.savefig(PUB / "fig8_heteroscedasticity_and_rrm_persistency.png", dpi=300)
plt.close()

print(f"\nAll 8 upgraded 300-DPI publication figures saved to: {PUB}")
