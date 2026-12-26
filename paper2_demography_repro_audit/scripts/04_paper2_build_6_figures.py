#!/usr/bin/env python3
"""
Paper 2 Step 3: Build 6 Publication-Ready 300-DPI Figures from Harmonised Data
and R::lme4 / Bimodal Seasonality Model Outputs.
"""
import pathlib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

OUT_DIR = pathlib.Path(
    "./results/paper2_demography_repro_audit"
)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9.5,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 8.5,
    "figure.dpi": 300,
    "savefig.dpi": 300,
})

BREED_ORDER = [
    "Non Descriptive Cattle", "Graded Sahiwal", "Graded Gir", "Jersey X", "Holstein-Friesian X"
]
BREED_SHORT = {
    "Non Descriptive Cattle": "Non-Desc.",
    "Graded Sahiwal": "Graded\nSahiwal",
    "Graded Gir": "Graded\nGir",
    "Jersey X": "Jersey X",
    "Holstein-Friesian X": "HF X",
}
BREED_COL = {
    "Non Descriptive Cattle": "#7E57C2",
    "Graded Sahiwal": "#D62728",
    "Graded Gir": "#2CA02C",
    "Jersey X": "#FF7F0E",
    "Holstein-Friesian X": "#1F77B4",
}
NAVY = "#1B365D"
TEAL = "#0D9488"
AMBER = "#D97706"
CORAL = "#DC2626"
SLATE = "#64748B"


def wilson_ci(k, n, z=1.96):
    if n == 0:
        return 0.0, 0.0, 0.0
    p = k / n
    denom = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denom
    half = z * np.sqrt((p * (1 - p) + z**2 / (4 * n)) / n) / denom
    return p * 100, max(0, (centre - half) * 100), min(100, (centre + half) * 100)


def build_all_figures(out_dir: pathlib.Path = OUT_DIR):
    data_dir = out_dir / "HARMONISED_DATA"
    mod_dir  = out_dir / "MODEL_RESULTS"
    fig_dir  = out_dir / "FIGURES_300DPI"
    fig_dir.mkdir(parents=True, exist_ok=True)

    hh     = pd.read_csv(data_dir / "hh_harmonised.csv")
    ldc    = pd.read_csv(data_dir / "ldc_funnel_17real.csv")
    cows   = pd.read_csv(data_dir / "cows_harmonised.csv")
    ici    = pd.read_csv(data_dir / "ici_clean.csv")
    afc    = pd.read_csv(data_dir / "afc_clean.csv")
    cycles = pd.read_csv(data_dir / "cycles_harmonised.csv")
    mcalv  = pd.read_csv(data_dir / "calvings_monthly.csv")
    val_bg = pd.read_csv(data_dir / "audit_valuation_bug.csv")
    isdry  = pd.read_csv(data_dir / "audit_isdry_crosstab.csv", index_col=0)

    or_df   = pd.read_csv(mod_dir / "Table_GLMER_Adjusted_ORs.csv")
    seas_df = pd.read_csv(mod_dir / "Table_Bimodal_Seasonality_Harmonic.csv")
    scurves = pd.read_csv(mod_dir / "Seasonality_Fitted_Curves.csv")

    # FIG 1: Breed-Stratified ICI & AFC Distributions
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 5.0))
    pos = np.arange(len(BREED_ORDER))
    ici_groups = [ici.loc[ici["breed"] == b, "ici_days"].dropna().values for b in BREED_ORDER]
    vp = ax1.violinplot(ici_groups, positions=pos, widths=0.72, showmeans=False, showmedians=False, showextrema=False)
    for body, b in zip(vp["bodies"], BREED_ORDER):
        body.set_facecolor(BREED_COL[b])
        body.set_alpha(0.30)
        body.set_edgecolor(BREED_COL[b])
    ax1.boxplot(
        ici_groups, positions=pos, widths=0.24, patch_artist=True, showfliers=False,
        medianprops=dict(color="black", lw=1.6),
        boxprops=dict(facecolor="white", edgecolor="#1E293B", lw=1.0),
        whiskerprops=dict(color="#1E293B", lw=1.0),
        capprops=dict(color="#1E293B", lw=1.0),
    )
    for idx, (arr, b) in enumerate(zip(ici_groups, BREED_ORDER)):
        if len(arr):
            m = np.mean(arr)
            ax1.scatter(idx, m, color=BREED_COL[b], edgecolor="black", s=42, zorder=5)
            ax1.text(idx, np.percentile(arr, 97) + 18, f"{m:.0f} d\n(n={len(arr)})",
                     ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#1E293B")
    ax1.axhline(400, color=CORAL, ls="--", lw=1.2, label="Target ICI benchmark (400 d)")
    ax1.set_xticks(pos)
    ax1.set_xticklabels([BREED_SHORT[b] for b in BREED_ORDER])
    ax1.set_ylabel("Inter-Calving Interval (days)")
    ax1.set_title(f"A. Inter-Calving Interval by Breed (n = {len(ici):,})")
    ax1.set_ylim(250, 960)
    ax1.grid(axis="y", alpha=0.25)
    ax1.legend(loc="upper right", frameon=True)

    w = 0.34
    exact_means, exact_se, tent_means, tent_se = [], [], [], []
    for b in BREED_ORDER:
        g_ex = afc.loc[(afc["breed"] == b) & (afc["tentative_dob"].astype(str) == "False"), "afc_mo"]
        g_tn = afc.loc[(afc["breed"] == b) & (afc["tentative_dob"].astype(str) == "True"), "afc_mo"]
        exact_means.append(g_ex.mean() if len(g_ex) else np.nan)
        exact_se.append(g_ex.std() / np.sqrt(len(g_ex)) if len(g_ex) > 1 else 0)
        tent_means.append(g_tn.mean() if len(g_tn) else np.nan)
        tent_se.append(g_tn.std() / np.sqrt(len(g_tn)) if len(g_tn) > 1 else 0)

    ax2.bar(pos - w / 2, exact_means, w, yerr=exact_se, capsize=3, color=NAVY, alpha=0.88, label="Exact DOB (mean ± SE)")
    ax2.bar(pos + w / 2, tent_means, w, yerr=tent_se, capsize=3, color=AMBER, alpha=0.85, label="Tentative / Recalled DOB (mean ± SE)")
    ax2.axhline(30, color=TEAL, ls="--", lw=1.2, label="Optimal heifer AFC target (30 mo)")
    for idx in pos:
        if not np.isnan(exact_means[idx]):
            ax2.text(idx - w / 2, exact_means[idx] + exact_se[idx] + 0.6, f"{exact_means[idx]:.1f}", ha="center", fontsize=7.6)
        if not np.isnan(tent_means[idx]):
            ax2.text(idx + w / 2, tent_means[idx] + tent_se[idx] + 0.6, f"{tent_means[idx]:.1f}", ha="center", fontsize=7.6)
    ax2.set_xticks(pos)
    ax2.set_xticklabels([BREED_SHORT[b] for b in BREED_ORDER])
    ax2.set_ylabel("Age at First Calving (months)")
    ax2.set_title(f"B. Age at First Calving: Exact vs Recalled DOB (n = {len(afc):,})")
    ax2.set_ylim(24, 52)
    ax2.grid(axis="y", alpha=0.25)
    ax2.legend(loc="upper right", frameon=True)

    fig.tight_layout()
    fig.savefig(fig_dir / "Fig1_ICI_AFC_Breed_Distributions_300dpi.png", bbox_inches="tight")
    plt.close(fig)

    # FIG 2: Bimodal Calving & Back-Projected Conception Seasonality
    fig = plt.figure(figsize=(12.4, 5.2))
    ax1 = fig.add_subplot(1, 2, 1)
    ax2 = fig.add_subplot(1, 2, 2, projection="polar")

    months = np.arange(1, 13)
    m_lbls = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    ov_obs = mcalv[(mcalv["group_type"] == "Overall") & (mcalv["group_name"] == "All")].sort_values("calv_month")
    ov_crv = scurves[(scurves["group_type"] == "Overall") & (scurves["group_name"] == "All")]
    ov_stat = seas_df[(seas_df["group_type"] == "Overall") & (seas_df["group_name"] == "All")].iloc[0]

    bar_cols = [AMBER if m in (4, 10) else (CORAL if m in (5, 6, 7) else NAVY) for m in months]
    ax1.bar(months, ov_obs["n_calvings"], color=bar_cols, alpha=0.72, edgecolor="white", width=0.72, label="Observed calvings")
    ax1.plot(ov_crv["calv_month"], ov_crv["pred_h1"], color=SLATE, ls="--", lw=1.5, label=f"1-harmonic fit ({ov_stat['dev_exp_h1_pct']:.0f}% dev.)")
    ax1.plot(ov_crv["calv_month"], ov_crv["pred_h2"], color="#0F172A", lw=2.3, label=f"2-harmonic bimodal fit ({ov_stat['dev_exp_h2_pct']:.0f}% dev.)")
    for m, val in zip(months, ov_obs["n_calvings"]):
        if m in (4, 5, 6, 7, 10):
            ax1.text(m, val + 18, f"{int(val)}", ha="center", fontsize=8, fontweight="bold")
    ax1.set_xticks(months)
    ax1.set_xticklabels(m_lbls)
    ax1.set_xlim(0.3, 12.7)
    ax1.set_ylim(0, max(ov_obs["n_calvings"]) * 1.22)
    ax1.set_ylabel("Monthly Calvings (count)")
    ax1.set_title(f"A. Bimodal Calving Seasonality (n = {int(ov_stat['n_total']):,}; 52-wk NB p = 0.030, QP p = 0.049)")
    ax1.grid(axis="y", alpha=0.25)
    ax1.legend(loc="upper right", frameon=True)

    theta = np.linspace(0, 2 * np.pi, 12, endpoint=False)
    theta_closed = np.append(theta, theta[0])
    ax2.set_theta_zero_location("N")
    ax2.set_theta_direction(-1)
    ax2.set_xticks(theta)
    ax2.set_xticklabels(m_lbls, fontsize=9, fontweight="bold")
    for b in BREED_ORDER:
        sub = mcalv[(mcalv["group_type"] == "Breed") & (mcalv["group_name"] == b)].sort_values("calv_month")
        pct = sub["n_calvings"].values / max(sub["n_calvings"].sum(), 1) * 100.0
        pct_closed = np.append(pct, pct[0])
        ax2.plot(theta_closed, pct_closed, lw=2.0, color=BREED_COL[b], label=b.replace(" Cattle", ""))
    ax2.plot(np.linspace(0, 2 * np.pi, 120), np.full(120, 100 / 12), color="black", ls=":", lw=1.0, label="Uniform (8.3%)")
    ax2.set_title("B. Breed-Stratified Calving Calendar (% Share)", pad=18)
    ax2.legend(loc="upper left", bbox_to_anchor=(1.06, 1.05), frameon=True, fontsize=8)

    fig.tight_layout()
    fig.savefig(fig_dir / "Fig2_Bimodal_Calving_Conception_Seasonality_300dpi.png", bbox_inches="tight")
    plt.close(fig)

    # FIG 3: AI Uptake by Breed & Tehsil (95% Wilson CIs)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.8))
    b_rows = []
    for b in BREED_ORDER:
        sub = cycles[cycles["breed"] == b]
        p, lo, hi = wilson_ci(int(sub["is_ai"].sum()), len(sub))
        b_rows.append((b, len(sub), p, lo, hi))
    b_df = pd.DataFrame(b_rows, columns=["breed", "n", "pct", "lo", "hi"]).sort_values("pct")
    y1 = np.arange(len(b_df))
    ax1.hlines(y1, 60, b_df["pct"], color=[BREED_COL[b] for b in b_df["breed"]], lw=3.0, alpha=0.8)
    ax1.errorbar(b_df["pct"], y1, xerr=[b_df["pct"] - b_df["lo"], b_df["hi"] - b_df["pct"]],
                 fmt="o", color="#0F172A", ecolor="#475569", elinewidth=1.4, capsize=3, ms=6.5, zorder=5)
    for yi, r in zip(y1, b_df.itertuples()):
        ax1.text(r.hi + 0.8, yi, f"{r.pct:.1f}% (n={r.n:,})", va="center", fontsize=8.3, fontweight="bold")
    ax1.set_yticks(y1)
    ax1.set_yticklabels(b_df["breed"].str.replace(" Cattle", ""))
    ax1.set_xlim(60, 108)
    ax1.set_xlabel("Artificial Insemination Uptake (% ± 95% Wilson CI)")
    ax1.set_title("A. AI Uptake Across Genetic Groups")
    ax1.grid(axis="x", alpha=0.25)

    t_rows = []
    for (dist, teh), g in cycles.groupby(["district", "tehsil"]):
        p, lo, hi = wilson_ci(int(g["is_ai"].sum()), len(g))
        t_rows.append((dist, teh, len(g), p, lo, hi))
    t_df = pd.DataFrame(t_rows, columns=["district", "tehsil", "n", "pct", "lo", "hi"]).sort_values("pct")
    y2 = np.arange(len(t_df))
    dcols = [NAVY if d == "Purba Bardhaman" else TEAL for d in t_df["district"]]
    ax2.hlines(y2, 50, t_df["pct"], color=dcols, lw=3.0, alpha=0.85)
    ax2.errorbar(t_df["pct"], y2, xerr=[t_df["pct"] - t_df["lo"], t_df["hi"] - t_df["pct"]],
                 fmt="o", color="#0F172A", ecolor="#475569", elinewidth=1.4, capsize=3, ms=6, zorder=5)
    for yi, r in zip(y2, t_df.itertuples()):
        ax2.text(min(r.hi + 0.8, 101.2), yi, f"{r.pct:.1f}% (n={r.n:,})", va="center", fontsize=8.1)
    ax2.set_yticks(y2)
    ax2.set_yticklabels(t_df["tehsil"])
    ax2.set_xlim(50, 112)
    ax2.set_xlabel("Artificial Insemination Uptake (% ± 95% Wilson CI)")
    ax2.set_title("B. Spatial AI Gradient Across 8 Study Tehsils")
    ax2.grid(axis="x", alpha=0.25)
    ax2.legend(handles=[Patch(color=NAVY, label="Purba Bardhaman"), Patch(color=TEAL, label="Hooghly")],
               loc="lower right", frameon=True)

    fig.tight_layout()
    fig.savefig(fig_dir / "Fig3_AI_Uptake_Breed_Tehsil_300dpi.png", bbox_inches="tight")
    plt.close(fig)

    # FIG 4: 17-LDC Conversion Funnel + GLMER Adjusted Odds Ratio Forest Plot
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.8), gridspec_kw={"width_ratios": [1.05, 1.15]})
    ldc_s = ldc.sort_values("recorded_pct_all").reset_index(drop=True)
    y_l = np.arange(len(ldc_s))
    tier_col = {"Zero_Recording_4": CORAL, "Nascent_CDC18": AMBER, "Operational_12": NAVY}
    ax1.barh(y_l, ldc_s["active_pct"], color="#CBD5E1", height=0.72, label="Active enrolled (%)")
    ax1.barh(y_l, ldc_s["recorded_pct_all"], color=[tier_col[t] for t in ldc_s["ldc_tier"]], height=0.52, label="Milk-recorded (%)")
    for yi, r in zip(y_l, ldc_s.itertuples()):
        ax1.text(max(r.active_pct, r.recorded_pct_all) + 1.5, yi, f"{r.recorded_pct_all:.1f}% (n={r.n_hh})", va="center", fontsize=7.6)
    n_stalled = int((ldc_s["ldc_tier"] != "Operational_12").sum())
    n_op12 = len(ldc_s) - n_stalled
    ax1.axhline(n_stalled - 0.5, color="#334155", ls="--", lw=1.1)
    ax1.text(50, n_stalled - 0.35, f"↑ {n_op12} Operational Recording LDCs (≥39.8%)", fontsize=8, fontweight="bold", color=NAVY)
    ax1.text(26, n_stalled - 1.15, f"↓ {n_stalled} Rollout-Stalled LDCs (0–0.7%)", fontsize=8, fontweight="bold", color=CORAL)
    ax1.set_yticks(y_l)
    ax1.set_yticklabels([f"{r.livestock_development_centre_code} ({'PB' if r.district=='Purba Bardhaman' else 'HG'})" for r in ldc_s.itertuples()], fontsize=8.3)
    ax1.set_xlim(0, 122)
    ax1.set_xlabel("Share of Registered Households (%)")
    ax1.set_title("A. Enrolment-to-Recording Funnel (17 Real LDCs)")
    ax1.legend(loc="lower right", frameon=True, fontsize=8)
    ax1.grid(axis="x", alpha=0.25)

    cow_or = or_df[(or_df["model"] == "Cow_Op12_Operational") & (or_df["term"] != "(Intercept)")].copy()
    label_map = {
        "breedJersey X": "Cow: Jersey X (vs Non-Desc.)",
        "breedHolstein-Friesian X": "Cow: HF X (vs Non-Desc.)",
        "breedGraded Gir": "Cow: Graded Gir (vs Non-Desc.)",
        "breedGraded Sahiwal": "Cow: Graded Sahiwal (vs Non-Desc.)",
        "herd_size_cat2_Two": "Herd size: 2 cows (vs 1 cow)",
        "herd_size_cat3plus_Multi": "Herd size: ≥3 cows (vs 1 cow)",
        "parity_catP2": "Parity 2 (vs Parity 1)",
        "parity_catP3": "Parity 3 (vs Parity 1)",
        "parity_catP4+": "Parity 4+ (vs Parity 1)",
        "gender_mfFemale": "Female HH head (vs Male)",
        "age_10yr": "Farmer age (+10 years)",
        "districtPurba Bardhaman": "Purba Bardhaman (vs Hooghly)",
    }
    cow_or = cow_or[cow_or["term"].isin(label_map)].copy()
    cow_or["nice"] = cow_or["term"].map(label_map)
    cow_or = cow_or.iloc[::-1].reset_index(drop=True)

    yf = np.arange(len(cow_or))
    ax2.axvline(1.0, color="black", ls="--", lw=1.2)
    cols_f = [CORAL if (r.p_value < 0.05 and r.aOR < 1) else (TEAL if (r.p_value < 0.05 and r.aOR > 1) else SLATE)
              for r in cow_or.itertuples()]
    for yi, r, col in zip(yf, cow_or.itertuples(), cols_f):
        ax2.plot([r.ci_low, r.ci_hi], [yi, yi], color=col, lw=2.0)
        ax2.scatter(r.aOR, yi, color=col, edgecolor="black", s=46, zorder=5)
        sig = "*" if r.p_value < 0.05 else ""
        ax2.text(r.ci_hi * 1.04, yi, f"{r.aOR:.2f} [{r.ci_low:.2f}–{r.ci_hi:.2f}]{sig}", va="center", fontsize=7.6)

    ax2.set_xscale("log")
    ax2.set_yticks(yf)
    ax2.set_yticklabels(cow_or["nice"], fontsize=8.4)
    xmin = max(0.25, cow_or["ci_low"].min() * 0.78)
    xmax = cow_or["ci_hi"].max() * 2.15
    ax2.set_xlim(xmin, xmax)
    ax2.set_xlabel("Adjusted Odds Ratio (aOR, log scale; 95% CI)")
    ax2.set_title("B. Cow Selection-Bias aORs Inside 12 Operational LDCs")
    ax2.grid(axis="x", alpha=0.25)

    fig.tight_layout()
    fig.savefig(fig_dir / "Fig4_LDC_Funnel_and_Selection_Bias_aOR_300dpi.png", bbox_inches="tight")
    plt.close(fig)

    # FIG 5: Gender & Farmer-Age Equity Profile
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.0, 4.8))
    g_hh = hh[hh["gender_mf"].isin(["Female", "Male"])].copy()
    g_cyc = cycles[cycles["gender_mf"].isin(["Female", "Male"])].copy()
    g_op12 = g_hh[(g_hh["in_op12"] == 1) & (g_hh["is_active"] == 1)]

    f_age = g_hh.loc[g_hh["gender_mf"] == "Female", "head_age"].dropna()
    m_age = g_hh.loc[g_hh["gender_mf"] == "Male", "head_age"].dropna()
    bins = np.arange(20, 85, 5)
    ax1.hist(m_age, bins=bins, density=True, alpha=0.45, color=NAVY, edgecolor="white",
             label=f"Male heads (n={len(m_age):,}; mean {m_age.mean():.1f} yr)")
    ax1.hist(f_age, bins=bins, density=True, alpha=0.55, color=TEAL, edgecolor="white",
             label=f"Female heads (n={len(f_age):,}; mean {f_age.mean():.1f} yr)")
    ax1.axvline(m_age.mean(), color=NAVY, ls="--", lw=1.6)
    ax1.axvline(f_age.mean(), color=TEAL, ls="--", lw=1.6)
    ax1.set_xlabel("Household Head Age (years)")
    ax1.set_ylabel("Density")
    ax1.set_title("A. Age Distribution of Dairy Household Heads by Gender")
    ax1.legend(loc="upper right", frameon=True)
    ax1.grid(axis="y", alpha=0.25)

    kpis = []
    for lbl, sub_f, sub_m in [
        ("Active\nEnrolment", g_hh[g_hh["gender_mf"] == "Female"]["is_active"], g_hh[g_hh["gender_mf"] == "Male"]["is_active"]),
        ("Milk Recorded\n(All 17 LDCs)", g_hh[g_hh["gender_mf"] == "Female"]["is_recorded"], g_hh[g_hh["gender_mf"] == "Male"]["is_recorded"]),
        ("Milk Recorded\n(Op-12 Active)", g_op12[g_op12["gender_mf"] == "Female"]["is_recorded"], g_op12[g_op12["gender_mf"] == "Male"]["is_recorded"]),
        ("Crossbred\nShare", g_cyc[g_cyc["gender_mf"] == "Female"]["breed"].isin(["Jersey X", "Holstein-Friesian X"]),
         g_cyc[g_cyc["gender_mf"] == "Male"]["breed"].isin(["Jersey X", "Holstein-Friesian X"])),
        ("AI Uptake\n(Cycles)", g_cyc[g_cyc["gender_mf"] == "Female"]["is_ai"], g_cyc[g_cyc["gender_mf"] == "Male"]["is_ai"]),
    ]:
        pf, lof, hif = wilson_ci(int(sub_f.sum()), len(sub_f))
        pm, lom, him = wilson_ci(int(sub_m.sum()), len(sub_m))
        kpis.append((lbl, pf, pf - lof, hif - pf, pm, pm - lom, him - pm))
    x = np.arange(len(kpis))
    w = 0.35
    ax2.bar(x - w / 2, [k[1] for k in kpis], w, yerr=[[k[2] for k in kpis], [k[3] for k in kpis]],
            capsize=3, color=TEAL, alpha=0.88, label="Female-headed HH")
    ax2.bar(x + w / 2, [k[4] for k in kpis], w, yerr=[[k[5] for k in kpis], [k[6] for k in kpis]],
            capsize=3, color=NAVY, alpha=0.88, label="Male-headed HH")
    for xi, k in zip(x, kpis):
        ax2.text(xi - w / 2, k[1] + k[3] + 1.5, f"{k[1]:.1f}%", ha="center", fontsize=7.6, fontweight="bold", color=TEAL)
        ax2.text(xi + w / 2, k[4] + k[6] + 1.5, f"{k[4]:.1f}%", ha="center", fontsize=7.6, color=NAVY)
    ax2.set_xticks(x)
    ax2.set_xticklabels([k[0] for k in kpis], fontsize=8.3)
    ax2.set_ylim(0, 112)
    ax2.set_ylabel("Percentage (% ± 95% Wilson CI)")
    ax2.set_title("B. Gender Parity in Adoption, AI & Recording Conversion")
    ax2.legend(loc="lower right", frameon=True)
    ax2.grid(axis="y", alpha=0.25)

    fig.tight_layout()
    fig.savefig(fig_dir / "Fig5_Gender_Age_Equity_Profile_300dpi.png", bbox_inches="tight")
    plt.close(fig)

    # FIG 6: Four-Panel Digital Field-Platform Data-Quality Audit
    fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(12.2, 9.0))
    ex_d = afc.loc[afc["tentative_dob"].astype(str) == "False", "dob_day"].value_counts(normalize=True).reindex(range(1, 32), fill_value=0) * 100
    tn_d = afc.loc[afc["tentative_dob"].astype(str) == "True", "dob_day"].value_counts(normalize=True).reindex(range(1, 32), fill_value=0) * 100
    days = np.arange(1, 32)
    ax1.plot(days, tn_d.values, marker="o", ms=3.8, color=CORAL, lw=1.8, label="Tentative / Recalled DOB")
    ax1.plot(days, ex_d.values, marker="s", ms=3.5, color=NAVY, lw=1.6, label="Exact DOB")
    ax1.axhline(100 / 30.44, color=SLATE, ls="--", lw=1.0, label="Uniform expectation (3.3%)")
    ax1.set_xlabel("Recorded Birth Day of Month (1–31)")
    ax1.set_ylabel("Share of Parity-1 Heifers (%)")
    ax1.set_title("A. Farmer Recall Heaping on Day-1 Birth Dates")
    ax1.legend(loc="upper right", frameon=True)
    ax1.grid(alpha=0.25)

    vb_grp = val_bg[val_bg["milk_records"].between(1, 5)].groupby("milk_records")["implied_rs_per_kg"].agg(["count", "median",
        lambda s: s.quantile(0.25), lambda s: s.quantile(0.75)]).rename(columns={"<lambda_0>": "q25", "<lambda_1>": "q75"}).reset_index()
    ax2.bar(vb_grp["milk_records"], vb_grp["median"], color=AMBER, edgecolor="#1E293B", width=0.58,
            label="Median implied price (₹/kg)")
    ax2.errorbar(vb_grp["milk_records"], vb_grp["median"],
                 yerr=[np.maximum(0, vb_grp["median"] - vb_grp["q25"]), np.maximum(0, vb_grp["q75"] - vb_grp["median"])],
                 fmt="none", ecolor="black", capsize=4, lw=1.4)
    ax2.axhline(40.0, color=TEAL, ls="--", lw=1.4, label="Indicative WB farm-gate price (~₹40/kg)")
    for r in vb_grp.itertuples():
        ax2.text(r.milk_records, r.q75 + 1.2, f"₹{r.median:.2f}/kg\n(n={int(r.count)})", ha="center", fontsize=8, fontweight="bold")
    ax2.set_xticks(vb_grp["milk_records"])
    ax2.set_xlabel("Number of Test-Day Milk Visits Recorded")
    ax2.set_ylabel("Implied 305-Day Milk Value / Yield (₹/kg)")
    ax2.set_title("B. Software Bug: 305-Day Value Scales with Visit Count")
    ax2.set_ylim(0, 46)
    ax2.legend(loc="upper left", frameon=True)
    ax2.grid(axis="y", alpha=0.25)

    st_cols = [c for c in ["Milking", "Milking Crossed 350 Days", "Sold", "Dry", "Dead"] if c in isdry.columns]
    x_c = np.arange(len(st_cols))
    f_vals = [int(isdry.loc[False, c]) if False in isdry.index else 0 for c in st_cols]
    t_vals = [int(isdry.loc[True, c]) if True in isdry.index else 0 for c in st_cols]
    ax3.bar(x_c, f_vals, color=NAVY, label="is_dry = False")
    ax3.bar(x_c, t_vals, bottom=f_vals, color=CORAL, label="is_dry = True (Conflict on Milking!)")
    for xi, fv, tv in zip(x_c, f_vals, t_vals):
        if tv > 0:
            ax3.text(xi, fv + tv + 80, f"is_dry=T:\n{tv:,}", ha="center", fontsize=7.8, fontweight="bold", color=CORAL)
        elif fv > 0:
            ax3.text(xi, fv + 80, f"{fv:,}", ha="center", fontsize=7.8, color=NAVY)
    ax3.set_xticks(x_c)
    ax3.set_xticklabels([c.replace("Milking Crossed 350 Days", "Milking\n>350 d") for c in st_cols], fontsize=8.4)
    ax3.set_ylabel("Lactation Cycles (count)")
    ax3.set_ylim(0, max(np.array(f_vals) + np.array(t_vals)) * 1.18)
    ax3.set_title("C. Mobile-App State Conflict (is_dry vs Milking Status)")
    ax3.legend(loc="upper right", frameon=True)
    ax3.grid(axis="y", alpha=0.25)

    gdist = np.sort(hh["gps_offset_km"].dropna().values)
    cdf = np.arange(1, len(gdist) + 1) / len(gdist) * 100.0
    ax4.plot(np.clip(gdist, 1e-3, None), cdf, color=TEAL, lw=2.2)
    ax4.axvline(0.1, color=SLATE, ls=":", lw=1.1, label="100 m threshold")
    ax4.axvline(1.0, color=AMBER, ls="--", lw=1.3, label=f"1 km ({(gdist > 1).mean()*100:.1f}% exceed)")
    ax4.axvline(5.0, color=CORAL, ls="--", lw=1.3, label=f"5 km ({(gdist > 5).mean()*100:.1f}% exceed)")
    ax4.set_xscale("log")
    ax4.set_xlabel("Household vs Registration GPS Offset (km, log scale)")
    ax4.set_ylabel("Cumulative Households (%)")
    ax4.set_title(f"D. GPS Capture Fidelity (n = {len(gdist):,}; median = {np.median(gdist)*1000:.0f} m)")
    ax4.legend(loc="lower right", frameon=True)
    ax4.grid(alpha=0.25)

    fig.tight_layout()
    fig.savefig(fig_dir / "Fig6_Digital_Platform_Data_Quality_Audit_300dpi.png", bbox_inches="tight")
    plt.close(fig)

    print(f"[SAVED] 6 publication figures (300 DPI) -> {fig_dir}")
    for p in sorted(fig_dir.glob("Fig*.png")):
        print(f"  {p.name} ({p.stat().st_size/1024:.1f} KB)")


if __name__ == "__main__":
    build_all_figures()
