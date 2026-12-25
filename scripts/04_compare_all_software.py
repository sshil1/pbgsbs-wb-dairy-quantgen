import json, re, pathlib, warnings
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore")

WORK  = pathlib.Path.home() / "pbgsbs_gs" / "231226"
CLEAN = WORK / "02_clean_inputs"
B90   = WORK / "03_blupf90"
RDIR  = WORK / "06_R_models"
COMP  = WORK / "08_comparison"
COMP.mkdir(parents=True, exist_ok=True)

spec = json.loads((CLEAN / "model_spec.json").read_text())
td = pd.read_csv(CLEAN / "pheno_td.csv")

# ---------------- 1. PYTHON statsmodels MixedLM (REML) ----------------
print(">>> Fitting Python statsmodels MixedLM (REML)...")
fixed_terms = ["C(breed_clean)", "C(parity_grp)", "C(cg_ldc_ym)"]
if spec["use_suckling"]: fixed_terms.append("C(suckling)")
if spec["use_mastitis"]: fixed_terms.append("C(mastitis)")
fixed_terms += ["leg1", "leg2", "leg3"]
formula_py = "yield_kg ~ " + " + ".join(fixed_terms)

md = smf.mixedlm(
    formula_py, data=td,
    groups=td["householdid"],
    re_formula="1",
    vc_formula={"cow": "0 + C(animalid)"}
)
res_py = md.fit(reml=True, method="lbfgs")

v_hh_py  = float(res_py.cov_re.iloc[0, 0])
v_cow_py = float(res_py.vcomp[0])
v_res_py = float(res_py.scale)

py_cow_rows = []
for hh, re_series in res_py.random_effects.items():
    for k, val in re_series.items():
        if k.startswith("cow[C(animalid)[") and k.endswith("]]"):
            aid = k[len("cow[C(animalid)["):-2]
            py_cow_rows.append({"animalid": aid, "blup_statsmodels": float(val)})
ebv_py = pd.DataFrame(py_cow_rows).groupby("animalid", as_index=False)["blup_statsmodels"].mean()

# Pre-adjusted cow phenotypes (for future GBLUP / BayesR once SNP genotypes arrive)
td["adj_tdmy_kg"] = td["yield_kg"] - res_py.predict(td)
pre_adj = td.groupby(["animalid", "animal_tag", "breed_clean", "village", "district", "household_head"], as_index=False).agg(
    n_test_days=("yield_kg", "size"),
    raw_mean_tdmy_kg=("yield_kg", "mean"),
    adj_mean_tdmy_kg=("adj_tdmy_kg", "mean"),
    mean_dim=("dim", "mean")
)

# ---------------- 2. PARSE BLUPF90+ (AI-REML) & GIBBSF90+ (MCMC) ----------------
b90_log = (B90 / "blupf90_td.log").read_text(errors="ignore")
cow_eff = spec["b90_cow_eff"]
hh_eff  = spec["b90_hh_eff"]

blocks = re.findall(r"(?:Genetic|Random) variance\(s\) for effect\s+(\d+)\s*\n\s*([0-9.eE+-]+)", b90_log)
res_blocks = re.findall(r"Residual variance\(s\)\s*\n\s*([0-9.eE+-]+)", b90_log)
vmap = {int(e): float(v) for e, v in blocks}
v_cow_b90 = vmap.get(cow_eff, np.nan)
v_hh_b90  = vmap.get(hh_eff, np.nan)
v_res_b90 = float(res_blocks[-1]) if res_blocks else np.nan

renadd_file = B90 / f"renadd{cow_eff:02d}.ped"
renadd = pd.read_csv(renadd_file, sep=r"\s+", header=None)
id_map = renadd[[0, 9]].rename(columns={0: "level", 9: "animalid"})
id_map["animalid"] = id_map["animalid"].astype(str)

sol = pd.read_csv(B90 / "solutions", sep=r"\s+", skiprows=1,
                  names=["trait", "effect", "level", "blup_blupf90", "se_blupf90"])
ebv_b90 = sol[sol["effect"] == cow_eff].merge(id_map, on="level")[["animalid", "blup_blupf90", "se_blupf90"]]

# Parse GIBBSF90+ if present
vc_extra = []
ebv_gibbs = None
gibbs_samples_file = B90 / "gibbs" / "gibbs_samples"
gibbs_sol_file     = B90 / "gibbs" / "final_solutions"
if gibbs_samples_file.exists() and gibbs_samples_file.stat().st_size > 0:
    gs = pd.read_csv(gibbs_samples_file, sep=r"\s+", header=None)
    # Last 3 numeric columns correspond to var_cow, var_hh, var_res
    v_cow_g, v_hh_g, v_res_g = gs.iloc[:, -3].mean(), gs.iloc[:, -2].mean(), gs.iloc[:, -1].mean()
    vc_extra.append({"software": "GIBBSF90+_MCMC", "var_cow": v_cow_g, "var_hh": v_hh_g, "var_res": v_res_g})
    # Also compute 95% Bayesian Credible Interval for Repeatability
    rep_draws = gs.iloc[:, -3] / (gs.iloc[:, -3] + gs.iloc[:, -2] + gs.iloc[:, -1])
    print(f">>> GIBBSF90+ Posterior Repeatability: mean={rep_draws.mean():.4f}, "
          f"95% CrI=[{rep_draws.quantile(0.025):.4f}, {rep_draws.quantile(0.975):.4f}]")
if gibbs_sol_file.exists() and gibbs_sol_file.stat().st_size > 0:
    gsol = pd.read_csv(gibbs_sol_file, sep=r"\s+", skiprows=1,
                       names=["trait", "effect", "level", "blup_gibbs", "sd_gibbs"])
    ebv_gibbs = gsol[gsol["effect"] == cow_eff].merge(id_map, on="level")[["animalid", "blup_gibbs", "sd_gibbs"]]

# ---------------- 3. MERGE ALL ENGINES ----------------
r_vc = pd.read_csv(RDIR / "r_variance_components.csv")
ebv_lme4 = pd.read_csv(RDIR / "lme4_cow_blups.csv")
ebv_nlme = pd.read_csv(RDIR / "nlme_cow_blups.csv")
ebv_som  = pd.read_csv(RDIR / "sommer_cow_blups.csv")

vc_all = pd.concat([
    pd.DataFrame([
        {"software": "BLUPF90+_AIREML", "var_cow": v_cow_b90, "var_hh": v_hh_b90, "var_res": v_res_b90},
        *vc_extra,
        {"software": "Python_statsmodels_REML", "var_cow": v_cow_py, "var_hh": v_hh_py, "var_res": v_res_py},
    ]),
    r_vc[["software", "var_cow", "var_hh", "var_res"]]
], ignore_index=True)

vc_all["var_total"] = vc_all["var_cow"] + vc_all["var_hh"] + vc_all["var_res"]
vc_all["repeatability_cow"] = vc_all["var_cow"] / vc_all["var_total"]
vc_all["icc_household"] = vc_all["var_hh"] / vc_all["var_total"]
vc_all["repeatability_within_hh"] = vc_all["var_cow"] / (vc_all["var_cow"] + vc_all["var_res"])
vc_all.to_csv(COMP / "01_variance_components_comparison.csv", index=False)

print("\n=== CROSS-SOFTWARE VARIANCE COMPONENTS & REPEATABILITY BENCHMARK ===")
print(vc_all.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

m = (
    ebv_b90
    .merge(ebv_lme4, on="animalid", how="inner")
    .merge(ebv_nlme, on="animalid", how="inner")
    .merge(ebv_som,  on="animalid", how="inner")
    .merge(ebv_py,   on="animalid", how="inner")
)
blup_cols = ["blup_blupf90", "blup_lme4", "blup_nlme", "blup_sommer", "blup_statsmodels"]
if ebv_gibbs is not None:
    m = m.merge(ebv_gibbs, on="animalid", how="inner")
    blup_cols.insert(1, "blup_gibbs")

pair_rows = []
for i in range(len(blup_cols)):
    for j in range(i + 1, len(blup_cols)):
        c1, c2 = blup_cols[i], blup_cols[j]
        r_p = m[c1].corr(m[c2], method="pearson")
        r_s = m[c1].corr(m[c2], method="spearman")
        bias = float((m[c1] - m[c2]).mean())
        rmse = float(np.sqrt(((m[c1] - m[c2])**2).mean()))
        slope = float(np.polyfit(m[c2], m[c1], 1)[0])
        overlaps = {}
        for pct in (0.01, 0.05, 0.10, 0.20):
            k = max(1, int(np.ceil(len(m) * pct)))
            t1 = set(m.nlargest(k, c1)["animalid"])
            t2 = set(m.nlargest(k, c2)["animalid"])
            overlaps[f"top{int(pct*100)}_overlap_pct"] = 100.0 * len(t1 & t2) / k
        pair_rows.append({
            "software_A": c1.replace("blup_", ""),
            "software_B": c2.replace("blup_", ""),
            "n_cows": len(m),
            "pearson_r": r_p,
            "spearman_rho": r_s,
            "mean_bias": bias,
            "rmse_kg": rmse,
            "slope_b": slope,
            **overlaps
        })

pair_df = pd.DataFrame(pair_rows)
pair_df.to_csv(COMP / "02_software_concordance_metrics.csv", index=False)
print("\n=== CROSS-SOFTWARE COW BLUP CONCORDANCE ===")
print(pair_df.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

# ---------------- 4. ELITE COW RANKING FOR GENOTYPING / BULL-MOTHER SELECTION ----------------
m["reliability_cpa"] = (1.0 - (m["se_blupf90"]**2) / v_cow_b90).clip(0.0, 1.0)
elite = pre_adj.merge(m, on="animalid", how="inner").sort_values("blup_blupf90", ascending=False)
elite.to_csv(COMP / "03_elite_cows_for_genotyping.csv", index=False)

print("\n=== TOP 10 ELITE COWS (HIGHEST PRODUCING ABILITY BLUP) ===")
print(elite[["animal_tag", "breed_clean", "village", "n_test_days", "raw_mean_tdmy_kg",
             "blup_blupf90", "blup_lme4", "reliability_cpa"]].head(10).to_string(index=False))

# ---------------- 5. PUBLICATION-READY PLOTS ----------------
compare_cols = [c for c in blup_cols if c != "blup_blupf90"]
n_pan = len(compare_cols)
fig, axes = plt.subplots(1, n_pan, figsize=(4.3 * n_pan, 4.3))
if n_pan == 1: axes = [axes]
for ax, col in zip(axes, compare_cols):
    lbl = col.replace("blup_", "").upper()
    ax.scatter(m["blup_blupf90"], m[col], alpha=0.35, s=10)
    lims = [min(m["blup_blupf90"].min(), m[col].min()), max(m["blup_blupf90"].max(), m[col].max())]
    ax.plot(lims, lims, "r--", lw=1.2)
    r_val = m["blup_blupf90"].corr(m[col])
    ax.set_title(f"BLUPF90+ vs {lbl}\nr = {r_val:.5f}")
    ax.set_xlabel("BLUPF90+ Cow BLUP (kg/day)")
    ax.set_ylabel(f"{lbl} Cow BLUP (kg/day)")
    ax.grid(alpha=0.25)
plt.tight_layout()
plt.savefig(COMP / "fig1_software_blup_concordance.png", dpi=200)
plt.close()

fig, ax = plt.subplots(figsize=(9, 4.8))
x_pos = np.arange(len(vc_all))
w = 0.25
ax.bar(x_pos - w, vc_all["var_cow"], width=w, label="Cow (Additive + PE)")
ax.bar(x_pos,     vc_all["var_hh"],  width=w, label="Household")
ax.bar(x_pos + w, vc_all["var_res"], width=w, label="Residual")
ax.set_xticks(x_pos)
ax.set_xticklabels(vc_all["software"], rotation=18, ha="right")
ax.set_ylabel("Variance Component (kg²)")
ax.set_title("PBGSBS Test-Day Milk Yield Variance Partitioning Across Software Suites")
ax.legend()
ax.grid(axis="y", alpha=0.25)
plt.tight_layout()
plt.savefig(COMP / "fig2_variance_partitioning.png", dpi=200)
plt.close()

wood_df = pd.read_csv(CLEAN / "woods_lactation_curves.csv")
if len(wood_df) > 0:
    fig, ax = plt.subplots(figsize=(8.5, 5))
    t_grid = np.linspace(5, 305, 301)
    for _, row in wood_df.iterrows():
        y_hat = row["a_scale"] * np.power(t_grid, row["b_incline"]) * np.exp(-row["c_decline"] * t_grid)
        ax.plot(t_grid, y_hat, lw=2, label=f"{row['breed']} (n={int(row['n_records'])})")
    ax.set_xlabel("Days in Milk (DIM)")
    ax.set_ylabel("Predicted Test-Day Milk Yield (kg/day)")
    ax.set_title("PBGSBS West Bengal Dairy Cattle — Lactation Curves by Breed")
    ax.legend()
    ax.grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(COMP / "fig3_woods_lactation_curves_by_breed.png", dpi=200)
    plt.close()

print(f"\nAll outputs written to: {COMP}")
