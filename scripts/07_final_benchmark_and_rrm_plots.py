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

# 1. Re-run 04 script? No, update VC table with fixed sommer + GIBBSF90+ posterior + 95% CrI
vc_df = pd.read_csv(COMP / "01_variance_components_comparison.csv")
r_vc  = pd.read_csv(RDIR / "r_variance_components.csv")
som_row = r_vc[r_vc["software"] == "R_sommer_REML"].iloc[0]
vc_df.loc[vc_df["software"] == "R_sommer_REML",
          ["var_cow", "var_hh", "var_res", "var_total", "repeatability_cow", "icc_household", "repeatability_within_hh"]] = [
    som_row["var_cow"], som_row["var_hh"], som_row["var_res"], som_row["var_total"],
    som_row["rep_cow"], som_row["icc_hh"], som_row["rep_within_hh"]
]

# Parse GIBBSF90+ posterior samples & solutions
gs_file = B90 / "gibbs" / "gibbs_samples"
gsol_file = B90 / "gibbs" / "final_solutions"
cow_eff = spec["b90_cow_eff"]
renadd = pd.read_csv(B90 / f"renadd{cow_eff:02d}.ped", sep=r"\s+", header=None)
id_map = renadd[[0, 9]].rename(columns={0: "level", 9: "animalid"})
id_map["animalid"] = id_map["animalid"].astype(str)

if gs_file.exists() and gs_file.stat().st_size > 0:
    gs = pd.read_csv(gs_file, sep=r"\s+", header=None)
    v_cow_g = gs.iloc[:, -3]
    v_hh_g  = gs.iloc[:, -2]
    v_res_g = gs.iloc[:, -1]
    v_tot_g = v_cow_g + v_hh_g + v_res_g
    rep_g   = v_cow_g / v_tot_g
    icc_g   = v_hh_g  / v_tot_g
    wrep_g  = v_cow_g / (v_cow_g + v_res_g)

    gibbs_summary = pd.DataFrame([
        {"parameter": "var_cow",  "post_mean": v_cow_g.mean(), "post_sd": v_cow_g.std(),
         "CrI_2.5": v_cow_g.quantile(0.025), "CrI_97.5": v_cow_g.quantile(0.975)},
        {"parameter": "var_hh",   "post_mean": v_hh_g.mean(),  "post_sd": v_hh_g.std(),
         "CrI_2.5": v_hh_g.quantile(0.025),  "CrI_97.5": v_hh_g.quantile(0.975)},
        {"parameter": "var_res",  "post_mean": v_res_g.mean(), "post_sd": v_res_g.std(),
         "CrI_2.5": v_res_g.quantile(0.025), "CrI_97.5": v_res_g.quantile(0.975)},
        {"parameter": "repeatability_cow", "post_mean": rep_g.mean(), "post_sd": rep_g.std(),
         "CrI_2.5": rep_g.quantile(0.025), "CrI_97.5": rep_g.quantile(0.975)},
        {"parameter": "icc_household", "post_mean": icc_g.mean(), "post_sd": icc_g.std(),
         "CrI_2.5": icc_g.quantile(0.025), "CrI_97.5": icc_g.quantile(0.975)},
        {"parameter": "repeatability_within_hh", "post_mean": wrep_g.mean(), "post_sd": wrep_g.std(),
         "CrI_2.5": wrep_g.quantile(0.025), "CrI_97.5": wrep_g.quantile(0.975)},
    ])
    gibbs_summary.to_csv(COMP / "04_gibbs_bayesian_posterior_summary.csv", index=False)
    print("\n=== GIBBSF90+ BAYESIAN MCMC POSTERIOR SUMMARY (95% CREDIBLE INTERVALS) ===")
    print(gibbs_summary.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

    vc_df = vc_df[vc_df["software"] != "GIBBSF90+_MCMC"]
    vc_df = pd.concat([vc_df, pd.DataFrame([{
        "software": "GIBBSF90+_MCMC",
        "var_cow": v_cow_g.mean(), "var_hh": v_hh_g.mean(), "var_res": v_res_g.mean(),
        "var_total": v_tot_g.mean(), "repeatability_cow": rep_g.mean(),
        "icc_household": icc_g.mean(), "repeatability_within_hh": wrep_g.mean()
    }])], ignore_index=True)

vc_df.to_csv(COMP / "01_variance_components_comparison_6engines.csv", index=False)
print("\n=== COMPLETE 6-ENGINE VARIANCE COMPONENTS BENCHMARK ===")
print(vc_df.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

if gsol_file.exists() and gsol_file.stat().st_size > 0:
    gsol = pd.read_csv(gsol_file, sep=r"\s+", skiprows=1,
                       names=["trait", "effect", "level", "blup_gibbs", "sd_gibbs"])
    ebv_g = gsol[gsol["effect"] == cow_eff].merge(id_map, on="level")[["animalid", "blup_gibbs", "sd_gibbs"]]
    elite = pd.read_csv(COMP / "03_elite_cows_for_genotyping.csv")
    mg = elite.merge(ebv_g, on="animalid", how="inner")
    r_p = mg["blup_blupf90"].corr(mg["blup_gibbs"])
    r_s = mg["blup_blupf90"].corr(mg["blup_gibbs"], method="spearman")
    rmse = float(np.sqrt(((mg["blup_blupf90"] - mg["blup_gibbs"])**2).mean()))
    print(f"\n=== BLUPF90+ (AI-REML) vs GIBBSF90+ (MCMC) COW BLUP CONCORDANCE ===")
    print(f"n={len(mg)} | Pearson r={r_p:.5f} | Spearman rho={r_s:.5f} | RMSE={rmse:.4f} kg/day")

# 2. Compare RRM (Intercept + Linear Persistency) between BLUPF90+ and R::lme4
rrm_log = (B90 / "rrm" / "blupf90_rrm.log").read_text(errors="ignore")
rrm_lme4_vc = pd.read_csv(RDIR / "lme4_rrm_varcomp.csv")
rrm_lme4_blup = pd.read_csv(RDIR / "lme4_rrm_cow_blups.csv")

# Parse 2x2 G matrix for RRM from BLUPF90+ log
m_g = re.search(r"Genetic variance\(s\) for effect\s+\d+\s*\n\s*([0-9.eE+-]+)\s+([0-9.eE+-]+)\s*\n\s*([0-9.eE+-]+)\s+([0-9.eE+-]+)", rrm_log)
m_hh = re.findall(r"Genetic variance\(s\) for effect\s+\d+\s*\n\s*([0-9.eE+-]+)\s*\n", rrm_log)
m_r  = re.findall(r"Residual variance\(s\)\s*\n\s*([0-9.eE+-]+)", rrm_log)

if m_g:
    G_b90 = np.array([[float(m_g.group(1)), float(m_g.group(2))],
                      [float(m_g.group(3)), float(m_g.group(4))]])
    vhh_b90_rrm = float(m_hh[-1]) if m_hh else np.nan
    vres_b90_rrm = float(m_r[-1]) if m_r else np.nan

    # Extract lme4 2x2 G matrix
    v0 = float(rrm_lme4_vc[(rrm_lme4_vc["grp"]=="animalid") & (rrm_lme4_vc["var1"]=="(Intercept)") & (rrm_lme4_vc["var2"].isna())]["vcov"].iloc[0])
    v1 = float(rrm_lme4_vc[(rrm_lme4_vc["grp"]=="animalid") & (rrm_lme4_vc["var1"]=="leg1") & (rrm_lme4_vc["var2"].isna())]["vcov"].iloc[0])
    c01 = float(rrm_lme4_vc[(rrm_lme4_vc["grp"]=="animalid") & (rrm_lme4_vc["var2"]=="leg1")]["vcov"].iloc[0])
    vhh_lme4_rrm = float(rrm_lme4_vc[rrm_lme4_vc["grp"]=="householdid"]["vcov"].iloc[0])
    vres_lme4_rrm = float(rrm_lme4_vc[rrm_lme4_vc["grp"]=="Residual"]["vcov"].iloc[0])

    rrm_comp = pd.DataFrame([
        {"software": "BLUPF90+_RRM", "var_int": G_b90[0,0], "var_slope": G_b90[1,1], "cov_int_slope": G_b90[0,1],
         "corr_int_slope": G_b90[0,1]/np.sqrt(G_b90[0,0]*G_b90[1,1]), "var_hh": vhh_b90_rrm, "var_res": vres_b90_rrm},
        {"software": "R_lme4_RRM",   "var_int": v0, "var_slope": v1, "cov_int_slope": c01,
         "corr_int_slope": c01/np.sqrt(v0*v1), "var_hh": vhh_lme4_rrm, "var_res": vres_lme4_rrm},
    ])
    rrm_comp.to_csv(COMP / "05_rrm_variance_comparison.csv", index=False)
    print("\n=== RANDOM REGRESSION MODEL (RRM: LEVEL + PERSISTENCY) COMPARISON ===")
    print(rrm_comp.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

    # Compare RRM Intercept & Persistency BLUPs between BLUPF90+ and R::lme4
    e1, e2 = spec["rrm_cow_eff1"], spec["rrm_cow_eff2"]
    rrm_renadd = pd.read_csv(B90 / "rrm" / f"renadd{e1:02d}.ped", sep=r"\s+", header=None)
    rrm_id_map = rrm_renadd[[0, 9]].rename(columns={0: "level", 9: "animalid"})
    rrm_id_map["animalid"] = rrm_id_map["animalid"].astype(str)
    rrm_sol = pd.read_csv(B90 / "rrm" / "solutions", sep=r"\s+", skiprows=1,
                          names=["trait", "effect", "level", "sol", "se"])
    s_int = rrm_sol[rrm_sol["effect"] == e1].merge(rrm_id_map, on="level")[["animalid", "sol"]].rename(columns={"sol": "rrm_int_b90"})
    s_slp = rrm_sol[rrm_sol["effect"] == e2].merge(rrm_id_map, on="level")[["animalid", "sol"]].rename(columns={"sol": "rrm_slope_b90"})
    mrrm = s_int.merge(s_slp, on="animalid").merge(rrm_lme4_blup, on="animalid")
    mrrm.to_csv(COMP / "06_rrm_persistency_cow_blups.csv", index=False)
    print(f"RRM Intercept BLUP concordance (BLUPF90+ vs lme4): r = {mrrm['rrm_int_b90'].corr(mrrm['rrm_int_lme4']):.5f}")
    print(f"RRM Persistency Slope BLUP concordance (BLUPF90+ vs lme4): r = {mrrm['rrm_slope_b90'].corr(mrrm['rrm_slope_lme4']):.5f}")

    # Plot Daily Repeatability Trajectory t(DIM) across DIM 5..305
    dims = np.arange(5, 306, 5)
    x_grid = 2.0 * (dims - 5.0) / (365.0 - 5.0) - 1.0
    phi = np.column_stack([np.ones_like(x_grid), np.sqrt(3.0) * x_grid])
    var_cow_t = np.einsum("ij,jk,ik->i", phi, G_b90, phi)
    rep_t = var_cow_t / (var_cow_t + vhh_b90_rrm + vres_b90_rrm)
    wrep_t = var_cow_t / (var_cow_t + vres_b90_rrm)

    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    ax.plot(dims, rep_t, lw=2.2, label="Overall Repeatability t(DIM)")
    ax.plot(dims, wrep_t, lw=2.2, ls="--", label="Within-Household Repeatability t_w(DIM)")
    ax.set_xlabel("Days in Milk (DIM)")
    ax.set_ylabel("Repeatability")
    ax.set_ylim(0, 1.0)
    ax.set_title("PBGSBS West Bengal Cattle — Daily Repeatability Curve across Lactation (RRM)")
    ax.legend()
    ax.grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(COMP / "fig4_rrm_daily_repeatability_curve.png", dpi=200)
    plt.close()

# Update Figure 2 with all 6 engines cleanly populated
fig, ax = plt.subplots(figsize=(9.5, 4.8))
x_pos = np.arange(len(vc_df))
w = 0.25
ax.bar(x_pos - w, vc_df["var_cow"], width=w, label="Cow (Additive + PE)")
ax.bar(x_pos,     vc_df["var_hh"],  width=w, label="Household")
ax.bar(x_pos + w, vc_df["var_res"], width=w, label="Residual")
ax.set_xticks(x_pos)
ax.set_xticklabels(vc_df["software"], rotation=18, ha="right")
ax.set_ylabel("Variance Component (kg²)")
ax.set_title("PBGSBS Test-Day Milk Yield Variance Partitioning — 6-Software Benchmark")
ax.legend()
ax.grid(axis="y", alpha=0.25)
plt.tight_layout()
plt.savefig(COMP / "fig2_variance_partitioning_6engines.png", dpi=200)
plt.close()
print("\nUpdated all 6-engine & RRM comparison outputs.")
