import json, re, pathlib, warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")

WORK  = pathlib.Path.home() / "pbgsbs_gs" / "231226"
CLEAN = WORK / "02_clean_inputs"
B90   = WORK / "03_blupf90"
RDIR  = WORK / "06_R_models"
COMP  = WORK / "08_comparison"

spec = json.loads((CLEAN / "model_spec.json").read_text())

# --- 1. 6-ENGINE VARIANCE COMPONENTS BENCHMARK (5 REML + 1 BAYESIAN MCMC) ---
vc_df = pd.read_csv(COMP / "01_variance_components_comparison.csv")
r_vc  = pd.read_csv(RDIR / "r_variance_components.csv")
som_row = r_vc[r_vc["software"] == "R_sommer_REML"].iloc[0]
vc_df.loc[vc_df["software"] == "R_sommer_REML",
          ["var_cow", "var_hh", "var_res", "var_total", "repeatability_cow", "icc_household", "repeatability_within_hh"]] = [
    som_row["var_cow"], som_row["var_hh"], som_row["var_res"], som_row["var_total"],
    som_row["rep_cow"], som_row["icc_hh"], som_row["rep_within_hh"]
]

mc = pd.read_csv(RDIR / "mcmcglmm_posterior_summary.csv").set_index("parameter")["post_mean"]
vc_df = vc_df[vc_df["software"] != "R_MCMCglmm_Bayesian"]
vc_df = pd.concat([vc_df, pd.DataFrame([{
    "software": "R_MCMCglmm_Bayesian",
    "var_cow": mc["var_cow"], "var_hh": mc["var_hh"], "var_res": mc["var_res"],
    "var_total": mc["var_cow"] + mc["var_hh"] + mc["var_res"],
    "repeatability_cow": mc["repeatability_cow"],
    "icc_household": mc["icc_household"],
    "repeatability_within_hh": mc["repeatability_within_hh"],
}])], ignore_index=True)
vc_df.to_csv(COMP / "01_variance_components_comparison_6engines.csv", index=False)

print("\n=== COMPLETE 6-ENGINE BENCHMARK (5 REML + 1 BAYESIAN MCMC) ===")
print(vc_df.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

# Concordance: BLUPF90+ (AI-REML) vs MCMCglmm (Bayesian)
elite = pd.read_csv(COMP / "03_elite_cows_for_genotyping.csv")
mc_blup = pd.read_csv(RDIR / "mcmcglmm_cow_blups.csv")
mg = elite.merge(mc_blup, on="animalid", how="inner")
r_p = mg["blup_blupf90"].corr(mg["blup_mcmcglmm"])
r_s = mg["blup_blupf90"].corr(mg["blup_mcmcglmm"], method="spearman")
rmse = float(np.sqrt(((mg["blup_blupf90"] - mg["blup_mcmcglmm"])**2).mean()))
top10_k = max(1, int(np.ceil(len(mg) * 0.10)))
ov10 = 100.0 * len(set(mg.nlargest(top10_k, "blup_blupf90")["animalid"]) &
                   set(mg.nlargest(top10_k, "blup_mcmcglmm")["animalid"])) / top10_k
print(f"\n=== FREQUENTIST (BLUPF90+) vs BAYESIAN (MCMCglmm) COW BLUP CONCORDANCE ===")
print(f"n={len(mg)} | Pearson r={r_p:.5f} | Spearman rho={r_s:.5f} | RMSE={rmse:.4f} kg/day | Top 10% overlap={ov10:.2f}%")
mg.to_csv(COMP / "03_elite_cows_for_genotyping_6engines.csv", index=False)

# --- 2. RRM CROSS-SOFTWARE COMPARISON (BLUPF90+ vs R::lme4 on 810 longitudinal cows) ---
rrm_log = (B90 / "rrm" / "blupf90_rrm.log").read_text(errors="ignore")
m_g  = re.search(r"Genetic variance\(s\) for effect\s+\d+\s*\n\s*([0-9.eE+-]+)\s+([0-9.eE+-]+)\s*\n\s*([0-9.eE+-]+)\s+([0-9.eE+-]+)", rrm_log)
m_hh = re.findall(r"Genetic variance\(s\) for effect\s+\d+\s*\n\s*([0-9.eE+-]+)\s*\n", rrm_log)
m_r  = re.findall(r"Residual variance\(s\)\s*\n\s*([0-9.eE+-]+)", rrm_log)

rrm_lme4_vc = pd.read_csv(RDIR / "lme4_rrm_varcomp.csv")
rrm_lme4_bl = pd.read_csv(RDIR / "lme4_rrm_cow_blups.csv")

if m_g:
    G_b90 = np.array([[float(m_g.group(1)), float(m_g.group(2))],
                      [float(m_g.group(3)), float(m_g.group(4))]])
    vhh_b90 = float(m_hh[-1]) if m_hh else np.nan
    vres_b90 = float(m_r[-1]) if m_r else np.nan

    v0  = float(rrm_lme4_vc[(rrm_lme4_vc["grp"]=="animalid") & (rrm_lme4_vc["var1"]=="(Intercept)") & (rrm_lme4_vc["var2"].isna())]["vcov"].iloc[0])
    v1  = float(rrm_lme4_vc[(rrm_lme4_vc["grp"]=="animalid") & (rrm_lme4_vc["var1"]=="leg1") & (rrm_lme4_vc["var2"].isna())]["vcov"].iloc[0])
    c01 = float(rrm_lme4_vc[(rrm_lme4_vc["grp"]=="animalid") & (rrm_lme4_vc["var2"]=="leg1")]["vcov"].iloc[0])
    vhh_l = float(rrm_lme4_vc[rrm_lme4_vc["grp"]=="householdid"]["vcov"].iloc[0])
    vres_l = float(rrm_lme4_vc[rrm_lme4_vc["grp"]=="Residual"]["vcov"].iloc[0])

    rrm_comp = pd.DataFrame([
        {"software": "BLUPF90+_RRM", "var_int": G_b90[0,0], "var_slope": G_b90[1,1], "cov_int_slope": G_b90[0,1],
         "corr_int_slope": G_b90[0,1]/np.sqrt(max(1e-12, G_b90[0,0]*G_b90[1,1])), "var_hh": vhh_b90, "var_res": vres_b90},
        {"software": "R_lme4_RRM",   "var_int": v0, "var_slope": v1, "cov_int_slope": c01,
         "corr_int_slope": c01/np.sqrt(max(1e-12, v0*v1)), "var_hh": vhh_l, "var_res": vres_l},
    ])
    rrm_comp.to_csv(COMP / "05_rrm_variance_comparison.csv", index=False)
    print("\n=== LONGITUDINAL RRM COMPARISON (BLUPF90+ vs R::lme4, 810 REPEATED COWS) ===")
    print(rrm_comp.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

    e1, e2 = spec["rrm_cow_eff1"], spec["rrm_cow_eff2"]
    rrm_renadd = pd.read_csv(B90 / "rrm" / f"renadd{e1:02d}.ped", sep=r"\s+", header=None)
    rrm_map = rrm_renadd[[0, 9]].rename(columns={0: "level", 9: "animalid"})
    rrm_map["animalid"] = rrm_map["animalid"].astype(str)
    rrm_sol = pd.read_csv(B90 / "rrm" / "solutions", sep=r"\s+", skiprows=1,
                          names=["trait", "effect", "level", "sol", "se"])
    s_int = rrm_sol[rrm_sol["effect"] == e1].merge(rrm_map, on="level")[["animalid", "sol"]].rename(columns={"sol": "rrm_int_b90"})
    s_slp = rrm_sol[rrm_sol["effect"] == e2].merge(rrm_map, on="level")[["animalid", "sol"]].rename(columns={"sol": "rrm_slope_b90"})
    mrrm = s_int.merge(s_slp, on="animalid").merge(rrm_lme4_bl, on="animalid")
    mrrm.to_csv(COMP / "06_rrm_persistency_cow_blups.csv", index=False)
    print(f"RRM Intercept BLUP concordance (BLUPF90+ vs lme4): r = {mrrm['rrm_int_b90'].corr(mrrm['rrm_int_lme4']):.5f}")
    print(f"RRM Persistency Slope concordance (BLUPF90+ vs lme4): r = {mrrm['rrm_slope_b90'].corr(mrrm['rrm_slope_lme4']):.5f}")

    # Plot Daily Repeatability Curve t(DIM)
    dims = np.arange(5, 306, 5)
    xg = 2.0 * (dims - 5.0) / (365.0 - 5.0) - 1.0
    phi = np.column_stack([np.ones_like(xg), np.sqrt(3.0) * xg])
    vc_t = np.einsum("ij,jk,ik->i", phi, G_b90, phi)
    rep_t = vc_t / (vc_t + vhh_b90 + vres_b90)
    wrep_t = vc_t / (vc_t + vres_b90)
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    ax.plot(dims, rep_t, lw=2.2, label="Overall Repeatability t(DIM)")
    ax.plot(dims, wrep_t, lw=2.2, ls="--", label="Within-Household Repeatability t_w(DIM)")
    ax.set_xlabel("Days in Milk (DIM)"); ax.set_ylabel("Repeatability"); ax.set_ylim(0, 1)
    ax.set_title("PBGSBS West Bengal Cattle — Daily Repeatability Across Lactation (RRM)")
    ax.legend(); ax.grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(COMP / "fig4_rrm_daily_repeatability_curve.png", dpi=200)
    plt.close()

# --- 3. BIVARIATE AM/PM CROSS-SOFTWARE COMPARISON (BLUPF90+ vs R::MCMCglmm) ---
ampm_log = (B90 / "ampm" / "blupf90_ampm.log").read_text(errors="ignore")
mats = re.findall(r"(?:Genetic|Residual) variance\(s\)[^\n]*\n\s*([0-9.eE+-]+)\s+([0-9.eE+-]+)\s*\n\s*([0-9.eE+-]+)\s+([0-9.eE+-]+)", ampm_log)
if len(mats) >= 3:
    def to_corr(tup):
        v11, v12, _, v22 = map(float, tup)
        return v11, v22, v12, v12 / np.sqrt(max(1e-12, v11 * v22))
    c_cow = to_corr(mats[-3])
    c_hh  = to_corr(mats[-2])
    c_res = to_corr(mats[-1])
    bi_mc = pd.read_csv(RDIR / "mcmcglmm_bivariate_ampm.csv").set_index("parameter")
    bi_comp = pd.DataFrame([
        {"component": "Cow (Additive+PE)", "b90_corr_AM_PM": c_cow[3],
         "mcmc_corr_AM_PM": bi_mc.loc["corr_cow_AM_PM", "post_mean"],
         "mcmc_HPD_low95": bi_mc.loc["corr_cow_AM_PM", "HPD_low95"],
         "mcmc_HPD_high95": bi_mc.loc["corr_cow_AM_PM", "HPD_high95"]},
        {"component": "Household", "b90_corr_AM_PM": c_hh[3],
         "mcmc_corr_AM_PM": bi_mc.loc["corr_hh_AM_PM", "post_mean"],
         "mcmc_HPD_low95": bi_mc.loc["corr_hh_AM_PM", "HPD_low95"],
         "mcmc_HPD_high95": bi_mc.loc["corr_hh_AM_PM", "HPD_high95"]},
        {"component": "Residual", "b90_corr_AM_PM": c_res[3],
         "mcmc_corr_AM_PM": bi_mc.loc["corr_res_AM_PM", "post_mean"],
         "mcmc_HPD_low95": bi_mc.loc["corr_res_AM_PM", "HPD_low95"],
         "mcmc_HPD_high95": bi_mc.loc["corr_res_AM_PM", "HPD_high95"]},
    ])
    bi_comp.to_csv(COMP / "07_bivariate_ampm_comparison.csv", index=False)
    print("\n=== BIVARIATE AM vs PM MILK YIELD COMPARISON (BLUPF90+ vs R::MCMCglmm) ===")
    print(bi_comp.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

# --- 4. UPDATED 6-ENGINE BAR CHART & BREED-STRATIFIED CHART ---
fig, ax = plt.subplots(figsize=(9.5, 4.8))
xp = np.arange(len(vc_df)); w = 0.25
ax.bar(xp - w, vc_df["var_cow"], width=w, label="Cow (Additive + PE)")
ax.bar(xp,     vc_df["var_hh"],  width=w, label="Household")
ax.bar(xp + w, vc_df["var_res"], width=w, label="Residual")
ax.set_xticks(xp); ax.set_xticklabels(vc_df["software"], rotation=18, ha="right")
ax.set_ylabel("Variance Component (kg²)")
ax.set_title("PBGSBS Test-Day Milk Yield Variance Partitioning — 6-Software Benchmark")
ax.legend(); ax.grid(axis="y", alpha=0.25)
plt.tight_layout()
plt.savefig(COMP / "fig2_variance_partitioning_6engines.png", dpi=200)
plt.close()

brd = pd.read_csv(RDIR / "breed_stratified_varcomp.csv")
if len(brd) > 0:
    fig, ax = plt.subplots(figsize=(8.5, 4.6))
    xb = np.arange(len(brd)); wb = 0.26
    ax.bar(xb - wb, brd["rep_cow"], width=wb, label="Cow Repeatability (t)")
    ax.bar(xb,      brd["icc_hh"],  width=wb, label="Household ICC")
    ax.bar(xb + wb, brd["rep_within_hh"], width=wb, label="Within-HH Repeatability")
    ax.set_xticks(xb); ax.set_xticklabels(brd["breed"], rotation=15, ha="right")
    ax.set_ylim(0, 1.0); ax.set_ylabel("Proportion of Variance")
    ax.set_title("PBGSBS West Bengal Dairy Cattle — Breed-Stratified Repeatability & Household ICC")
    ax.legend(); ax.grid(axis="y", alpha=0.25)
    plt.tight_layout()
    plt.savefig(COMP / "fig5_breed_stratified_repeatability.png", dpi=200)
    plt.close()
