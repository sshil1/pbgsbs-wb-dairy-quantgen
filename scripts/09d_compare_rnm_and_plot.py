import json, re, pathlib, warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")

WORK = pathlib.Path.home() / "pbgsbs_gs" / "231226"
RNM  = WORK / "10_heat_tolerance_rnm"
COMP = WORK / "08_comparison"

spec = json.loads((RNM / "rnm_spec.json").read_text())
df   = pd.read_csv(RNM / "pheno_rnm_longitudinal.csv")
thi_col  = spec["thi_col"]
thi_mean = spec["thi_mean"]
thi_sd   = spec["thi_sd"]
thi_thr  = spec["thi_threshold"]

cow_meta = df.groupby("animalid", as_index=False).agg(
    animal_tag=("animal_tag", "first"),
    breed_clean=("breed_clean", "first"),
    village=("village", "first"),
    district=("district", "first"),
    n_test_days=("yield_kg", "size"),
    mean_tdmy_kg=("yield_kg", "mean"),
    min_thi=(thi_col, "min"),
    max_thi=(thi_col, "max"),
)

all_vc_rows = []
all_conc_rows = []
plot_data = {}

for m_info in spec["models"]:
    tag = m_info["tag"]
    env_col = m_info["env_col"]
    e1, e2, hhe = m_info["rnm_eff1"], m_info["rnm_eff2"], m_info["hh_eff"]
    bdir = RNM / f"b90_{tag}"

    log_txt = (bdir / f"blupf90_{tag}.log").read_text(errors="ignore")
    m_g  = re.search(rf"Genetic variance\(s\) for effect\s+{e1}\s*\n\s*([0-9.eE+-]+)\s+([0-9.eE+-]+)\s*\n\s*([0-9.eE+-]+)\s+([0-9.eE+-]+)", log_txt)
    m_hh = re.search(rf"Genetic variance\(s\) for effect\s+{hhe}\s*\n\s*([0-9.eE+-]+)", log_txt)
    m_r  = re.findall(r"Residual variance\(s\)\s*\n\s*([0-9.eE+-]+)", log_txt)

    if not m_g:
        print(f"WARNING: Could not parse BLUPF90+ G matrix for [{tag}]")
        continue

    G_b90 = np.array([[float(m_g.group(1)), float(m_g.group(2))],
                      [float(m_g.group(3)), float(m_g.group(4))]])
    vhh_b90  = float(m_hh.group(1)) if m_hh else np.nan
    vres_b90 = float(m_r[-1]) if m_r else np.nan
    r01_b90  = G_b90[0, 1] / np.sqrt(max(1e-12, G_b90[0, 0] * G_b90[1, 1]))

    # Parse R::lme4 variance components
    lvc = pd.read_csv(RNM / f"lme4_rnm_{tag}_varcomp.csv")
    v0_l  = float(lvc[(lvc["grp"] == "animalid") & (lvc["var1"] == "(Intercept)") & (lvc["var2"].isna())]["vcov"].iloc[0])
    v1_l  = float(lvc[(lvc["grp"] == "animalid") & (lvc["var1"] == env_col) & (lvc["var2"].isna())]["vcov"].iloc[0])
    c01_l = float(lvc[(lvc["grp"] == "animalid") & (lvc["var2"] == env_col)]["vcov"].iloc[0])
    vhh_l = float(lvc[lvc["grp"] == "householdid"]["vcov"].iloc[0])
    vr_l  = float(lvc[lvc["grp"] == "Residual"]["vcov"].iloc[0])
    r01_l = c01_l / np.sqrt(max(1e-12, v0_l * v1_l))

    all_vc_rows.extend([
        {"model": tag, "software": "BLUPF90+_AIREML", "var_int": G_b90[0,0], "var_slope": G_b90[1,1],
         "cov_int_slope": G_b90[0,1], "corr_int_slope": r01_b90, "var_hh": vhh_b90, "var_res": vres_b90},
        {"model": tag, "software": "R_lme4_REML",     "var_int": v0_l, "var_slope": v1_l,
         "cov_int_slope": c01_l, "corr_int_slope": r01_l, "var_hh": vhh_l, "var_res": vr_l},
    ])

    # Extract BLUPF90+ solutions & merge with R::lme4 BLUPs
    renadd = pd.read_csv(bdir / f"renadd{e1:02d}.ped", sep=r"\s+", header=None)
    id_map = renadd[[0, 9]].rename(columns={0: "level", 9: "animalid"})
    id_map["animalid"] = id_map["animalid"].astype(str)

    sol = pd.read_csv(bdir / "solutions", sep=r"\s+", skiprows=1,
                      names=["trait", "effect", "level", "sol", "se"])
    s0 = sol[sol["effect"] == e1].merge(id_map, on="level")[["animalid", "sol", "se"]].rename(
        columns={"sol": "int_b90", "se": "se_int_b90"})
    s1 = sol[sol["effect"] == e2].merge(id_map, on="level")[["animalid", "sol", "se"]].rename(
        columns={"sol": "slope_b90", "se": "se_slope_b90"})
    lme_b = pd.read_csv(RNM / f"lme4_rnm_{tag}_blups.csv")

    m = cow_meta.merge(s0, on="animalid").merge(s1, on="animalid").merge(lme_b, on="animalid")
    # Composite Heat-Resilience Index (standardized intercept + standardized thermotolerance slope)
    m["z_int"]   = (m["int_b90"] - m["int_b90"].mean()) / max(m["int_b90"].std(), 1e-8)
    m["z_slope"] = (m["slope_b90"] - m["slope_b90"].mean()) / max(m["slope_b90"].std(), 1e-8)
    m["heat_resilience_index"] = 0.70 * m["z_int"] + 0.30 * m["z_slope"]
    m = m.sort_values("heat_resilience_index", ascending=False)
    m.to_csv(COMP / f"12_rnm_{tag}_cow_blups.csv", index=False)

    r_int   = m["int_b90"].corr(m["int_lme4"])
    rho_int = m["int_b90"].corr(m["int_lme4"], method="spearman")
    r_slp   = m["slope_b90"].corr(m["slope_lme4"])
    rho_slp = m["slope_b90"].corr(m["slope_lme4"], method="spearman")
    k10 = max(1, int(np.ceil(len(m) * 0.10)))
    ov10_slp = 100.0 * len(set(m.nlargest(k10, "slope_b90")["animalid"]) &
                           set(m.nlargest(k10, "slope_lme4")["animalid"])) / k10

    all_conc_rows.append({
        "model": tag, "n_cows": len(m),
        "intercept_pearson_r": r_int, "intercept_spearman_rho": rho_int,
        "slope_pearson_r": r_slp, "slope_spearman_rho": rho_slp,
        "top10_heat_tolerant_overlap_pct": ov10_slp,
    })

    plot_data[tag] = {"G_b90": G_b90, "vhh_b90": vhh_b90, "vres_b90": vres_b90,
                      "G_lme4": np.array([[v0_l, c01_l], [c01_l, v1_l]]),
                      "vhh_lme4": vhh_l, "vres_lme4": vr_l, "blups": m}

vc_out   = pd.DataFrame(all_vc_rows)
conc_out = pd.DataFrame(all_conc_rows)
vc_out.to_csv(COMP / "13_heat_tolerance_rnm_varcomp_comparison.csv", index=False)
conc_out.to_csv(COMP / "14_heat_tolerance_rnm_concordance.csv", index=False)

print("\n=== HEAT-TOLERANCE RNM VARIANCE COMPONENTS (BLUPF90+ vs R::lme4) ===")
print(vc_out.to_string(index=False, float_format=lambda v: f"{v:.4f}"))

print("\n=== HEAT-TOLERANCE RNM BLUP CONCORDANCE (BLUPF90+ vs R::lme4) ===")
print(conc_out.to_string(index=False, float_format=lambda v: f"{v:.4f}"))

# Print Top 10 Heat-Resilient Elite Cows from primary model (prefer heat_load if available, else thi_z)
primary_tag = "heat_load" if "heat_load" in plot_data else "thi_z"
top_cows = plot_data[primary_tag]["blups"]
print(f"\n=== TOP 10 HEAT-RESILIENT ELITE COWS (MODEL: {primary_tag}) ===")
print(top_cows[["animal_tag", "breed_clean", "village", "n_test_days", "mean_tdmy_kg",
                "int_b90", "slope_b90", "heat_resilience_index"]].head(10).to_string(index=False))

# ---------------- FIGURE 8: REACTION NORM REPEATABILITY & INDIVIDUAL TRAJECTORIES ----------------
if "thi_z" in plot_data:
    pd_z = plot_data["thi_z"]
    thi_grid = np.linspace(df[thi_col].min(), df[thi_col].max(), 100)
    z_grid   = (thi_grid - thi_mean) / max(thi_sd, 1e-6)
    phi      = np.column_stack([np.ones_like(z_grid), z_grid])

    vc_b90  = np.einsum("ij,jk,ik->i", phi, pd_z["G_b90"], phi)
    rep_b90 = vc_b90 / (vc_b90 + pd_z["vhh_b90"] + pd_z["vres_b90"])
    vc_lme  = np.einsum("ij,jk,ik->i", phi, pd_z["G_lme4"], phi)
    rep_lme = vc_lme / (vc_lme + pd_z["vhh_lme4"] + pd_z["vres_lme4"])

    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.0))

    # Panel A: Repeatability across the NASA POWER THI Gradient
    axes[0].plot(thi_grid, rep_b90, lw=2.5, label="BLUPF90+ (AI-REML) t(THI)")
    axes[0].plot(thi_grid, rep_lme, lw=2.0, ls="--", label="R::lme4 (REML) t(THI)")
    axes[0].axvline(thi_thr, color="red", ls=":", lw=1.3, label=f"Empirical THI_crit = {thi_thr:.1f}")
    axes[0].set_xlabel(f"NASA POWER {thi_col}")
    axes[0].set_ylabel("Cow Repeatability t(THI)")
    axes[0].set_ylim(0, 0.85)
    axes[0].set_title("A. Cow Repeatability Trajectory Across Thermal Gradient")
    axes[0].legend()
    axes[0].grid(alpha=0.25)

    # Panel B: Top 10 Heat-Tolerant vs Bottom 10 Heat-Sensitive Cows (Reaction Norms)
    b_df = pd_z["blups"]
    top_tol = b_df.nlargest(10, "slope_b90")
    bot_sen = b_df.nsmallest(10, "slope_b90")
    for idx_r, (_, row) in enumerate(top_tol.iterrows()):
        y_traj = row["int_b90"] + row["slope_b90"] * z_grid
        axes[1].plot(thi_grid, y_traj, color="#1b9e77", alpha=0.7, lw=1.5,
                     label="Top 10 Heat-Tolerant Cows" if idx_r == 0 else None)
    for idx_r, (_, row) in enumerate(bot_sen.iterrows()):
        y_traj = row["int_b90"] + row["slope_b90"] * z_grid
        axes[1].plot(thi_grid, y_traj, color="#d95f02", alpha=0.7, lw=1.5,
                     label="Bottom 10 Heat-Sensitive Cows" if idx_r == 0 else None)
    axes[1].axhline(0, color="black", lw=0.8, ls=":")
    axes[1].set_xlabel(f"NASA POWER {thi_col}")
    axes[1].set_ylabel("Cow Reaction-Norm BLUP Deviation (kg/day)")
    axes[1].set_title("B. Re-Ranking of Cow Producing Ability Across THI")
    axes[1].legend()
    axes[1].grid(alpha=0.25)

    plt.tight_layout()
    plt.savefig(COMP / "fig8_heat_tolerance_rnm_curves.png", dpi=200)
    plt.close()
    print(f"\nSaved Figure 8 to: {COMP / 'fig8_heat_tolerance_rnm_curves.png'}")
