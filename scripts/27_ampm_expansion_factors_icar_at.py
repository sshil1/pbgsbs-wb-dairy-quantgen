import argparse, pathlib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.model_selection import GroupKFold

parser = argparse.ArgumentParser(description="Derive & Cross-Validate West Bengal AM/PM-to-24h Expansion Factors (ICAR Method AT)")
parser.add_argument("--input-csv", default="data/pheno_td_with_nasa_power.csv", help="Harmonised test-day CSV with am_l and pm_l")
parser.add_argument("--out-dir", default="results/esm_additional_analyses", help="Output directory")
parser.add_argument("--am-col", default="", help="Optional explicit morning yield column name")
parser.add_argument("--pm-col", default="", help="Optional explicit evening yield column name")
args = parser.parse_args()

OUT_DIR = pathlib.Path(args.out_dir)
OUT_DIR.mkdir(parents=True, exist_ok=True)

in_path = pathlib.Path(args.input_csv)
df = pd.read_csv(in_path) if in_path.suffix.lower() == ".csv" else pd.read_excel(in_path)
cols_map = {c.lower(): c for c in df.columns}

def find_col(explicit, candidates):
    if explicit and explicit in df.columns:
        return explicit
    for cand in candidates:
        if cand in cols_map:
            return cols_map[cand]
    for c in df.columns:
        cl = c.lower()
        if any(cand in cl for cand in candidates):
            return c
    return None

am_col  = find_col(args.am_col, ["morning_yield", "am_yield", "morning_milk", "yield_am", "am_l", "morning"])
pm_col  = find_col(args.pm_col, ["evening_yield", "pm_yield", "evening_milk", "yield_pm", "pm_l", "evening"])
aid_col = find_col("", ["animalid", "animal_id", "cow_id"])
brd_col = find_col("", ["breed_clean", "breed", "breed_name"])
dim_col = find_col("", ["dim", "days_in_milk"])

if not am_col or not pm_col:
    raise ValueError(
        f"Could not auto-detect AM/PM columns in {in_path.name}.\n"
        f"Available columns: {list(df.columns)}\n"
        f"Re-run with: --input-csv <milk_records_file> --am-col <COL> --pm-col <COL>"
    )

print(f"Detected columns -> AM: '{am_col}', PM: '{pm_col}', Animal: '{aid_col}', Breed: '{brd_col}', DIM: '{dim_col}'")

# Standard ICAR paired-milking QC matching manuscript Section 2.2 (0.1–25.0 L each)
df[am_col] = pd.to_numeric(df[am_col], errors="coerce")
df[pm_col] = pd.to_numeric(df[pm_col], errors="coerce")
sub = df[(df[am_col].between(0.1, 25.0)) & (df[pm_col].between(0.1, 25.0))].copy()

if aid_col:
    sub["animalid"] = sub[aid_col].astype(str).str.strip()
else:
    sub["animalid"] = np.arange(len(sub)).astype(str)

sub["breed_grp"] = sub[brd_col].astype(str).str.strip() if brd_col else "All_Cattle"
sub["y_am"] = sub[am_col]
sub["y_pm"] = sub[pm_col]
sub["y_24"] = sub["y_am"] + sub["y_pm"]

if dim_col and pd.to_numeric(sub[dim_col], errors="coerce").notna().mean() > 0.5:
    sub["dim_num"] = pd.to_numeric(sub[dim_col], errors="coerce")
    sub = sub[sub["dim_num"].between(5, 365)].copy()
    sub["dim_stage"] = pd.cut(sub["dim_num"], bins=[0, 100, 200, 400], labels=["Early (5-100d)", "Mid (101-200d)", "Late (201-365d)"])
else:
    sub["dim_stage"] = "All_DIM"

print(f"QC-passed paired records: n = {len(sub):,} on {sub['animalid'].nunique():,} cows | Mean AM={sub['y_am'].mean():.3f} L, PM={sub['y_pm'].mean():.3f} L, 24h={sub['y_24'].mean():.3f} L")

# 1. Full-sample operational factor tables (Overall, By Breed, By Breed x DIM Stage)
def fit_factors(frame, group_cols):
    rows = []
    groups = [("All_Pooled", frame)] if not group_cols else list(frame.groupby(group_cols, observed=True))
    for keys, g in groups:
        if len(g) < 10:
            continue
        kdict = {"Stratum": "All_Pooled"} if not group_cols else (
            {group_cols[0]: keys} if len(group_cols) == 1 else dict(zip(group_cols, keys))
        )
        am, pm, y24 = g["y_am"].to_numpy(), g["y_pm"].to_numpy(), g["y_24"].to_numpy()
        # Multiplicative ratio factor F = sum(Y24)/sum(Y_single)
        f_am = y24.sum() / am.sum()
        f_pm = y24.sum() / pm.sum()
        # OLS regression Y24 = alpha + beta * Y_single
        b_am, a_am = np.polyfit(am, y24, 1)
        b_pm, a_pm = np.polyfit(pm, y24, 1)
        r_am = np.corrcoef(am, y24)[0, 1]
        r_pm = np.corrcoef(pm, y24)[0, 1]
        rows.append({
            **kdict,
            "n_records": len(g),
            "mean_AM_L": round(am.mean(), 3),
            "mean_PM_L": round(pm.mean(), 3),
            "AM_share_pct": round(100.0 * am.sum() / y24.sum(), 2),
            "Ratio_F_AM": round(f_am, 4),
            "Ratio_F_PM": round(f_pm, 4),
            "Reg_Alpha_AM": round(a_am, 4),
            "Reg_Beta_AM": round(b_am, 4),
            "Reg_Alpha_PM": round(a_pm, 4),
            "Reg_Beta_PM": round(b_pm, 4),
            "r_AM_24h": round(r_am, 4),
            "r_PM_24h": round(r_pm, 4),
        })
    return pd.DataFrame(rows)

tab_overall = fit_factors(sub, [])
tab_breed   = fit_factors(sub, ["breed_grp"])
tab_stage   = fit_factors(sub, ["breed_grp", "dim_stage"])

# 2. 10-Fold Cow-Grouped Cross-Validation (No cow leaks between train & test)
gkf = GroupKFold(n_splits=10)
rng = np.random.default_rng(20261226)
alt_use_am = rng.random(len(sub)) < 0.5  # Simulate 50/50 alternating ICAR Method AT

preds = pd.DataFrame(index=sub.index)
for col in ["naive_2xAM", "naive_2xPM", "ratio_AM", "ratio_PM", "reg_AM", "reg_PM", "alt_AT_ratio", "alt_AT_reg"]:
    preds[col] = np.nan

for tr_idx, te_idx in gkf.split(sub, groups=sub["animalid"]):
    tr = sub.iloc[tr_idx]
    te = sub.iloc[te_idx]

    # Pooled fallback parameters
    f_am_g = tr["y_24"].sum() / tr["y_am"].sum()
    f_pm_g = tr["y_24"].sum() / tr["y_pm"].sum()
    b_am_g, a_am_g = np.polyfit(tr["y_am"], tr["y_24"], 1)
    b_pm_g, a_pm_g = np.polyfit(tr["y_pm"], tr["y_24"], 1)

    # Breed x DIM stage lookup (fallback to Breed, then Pooled if n < 15)
    f_am_bd, f_pm_bd, reg_am_bd, reg_pm_bd = {}, {}, {}, {}
    f_am_b, f_pm_b, reg_am_b, reg_pm_b = {}, {}, {}, {}

    for b, g in tr.groupby("breed_grp", observed=True):
        if len(g) >= 15:
            f_am_b[b] = g["y_24"].sum() / g["y_am"].sum()
            f_pm_b[b] = g["y_24"].sum() / g["y_pm"].sum()
            reg_am_b[b] = tuple(np.polyfit(g["y_am"], g["y_24"], 1))
            reg_pm_b[b] = tuple(np.polyfit(g["y_pm"], g["y_24"], 1))

    for (b, s), g in tr.groupby(["breed_grp", "dim_stage"], observed=True):
        if len(g) >= 15:
            f_am_bd[(b, s)] = g["y_24"].sum() / g["y_am"].sum()
            f_pm_bd[(b, s)] = g["y_24"].sum() / g["y_pm"].sum()
            reg_am_bd[(b, s)] = tuple(np.polyfit(g["y_am"], g["y_24"], 1))
            reg_pm_bd[(b, s)] = tuple(np.polyfit(g["y_pm"], g["y_24"], 1))

    p_r_am, p_r_pm, p_l_am, p_l_pm = [], [], [], []
    for _, row in te.iterrows():
        key = (row["breed_grp"], row["dim_stage"])
        b = row["breed_grp"]
        fam = f_am_bd.get(key, f_am_b.get(b, f_am_g))
        fpm = f_pm_bd.get(key, f_pm_b.get(b, f_pm_g))
        bam, aam = reg_am_bd.get(key, reg_am_b.get(b, (b_am_g, a_am_g)))
        bpm, apm = reg_pm_bd.get(key, reg_pm_b.get(b, (b_pm_g, a_pm_g)))
        p_r_am.append(fam * row["y_am"])
        p_r_pm.append(fpm * row["y_pm"])
        p_l_am.append(aam + bam * row["y_am"])
        p_l_pm.append(apm + bpm * row["y_pm"])

    idx = te.index
    preds.loc[idx, "naive_2xAM"] = 2.0 * te["y_am"]
    preds.loc[idx, "naive_2xPM"] = 2.0 * te["y_pm"]
    preds.loc[idx, "ratio_AM"]   = p_r_am
    preds.loc[idx, "ratio_PM"]   = p_r_pm
    preds.loc[idx, "reg_AM"]     = p_l_am
    preds.loc[idx, "reg_PM"]     = p_l_pm

preds["alt_AT_ratio"] = np.where(alt_use_am, preds["ratio_AM"], preds["ratio_PM"])
preds["alt_AT_reg"]   = np.where(alt_use_am, preds["reg_AM"], preds["reg_PM"])

y_true = sub["y_24"].to_numpy()
cv_rows = []
for method in ["naive_2xAM", "naive_2xPM", "ratio_AM", "ratio_PM", "reg_AM", "reg_PM", "alt_AT_ratio", "alt_AT_reg"]:
    yp = preds[method].to_numpy()
    err = yp - y_true
    rmse = float(np.sqrt(np.mean(err ** 2)))
    mae  = float(np.mean(np.abs(err)))
    bias = float(np.mean(err))
    r2   = float(1.0 - np.sum(err ** 2) / np.sum((y_true - y_true.mean()) ** 2))
    r_p  = float(np.corrcoef(y_true, yp)[0, 1])
    rho  = float(pd.Series(y_true).corr(pd.Series(yp), method="spearman"))
    cv_rows.append({
        "Method": method, "CV_R2": round(r2, 4), "Pearson_r": round(r_p, 4),
        "Spearman_rho": round(rho, 4), "RMSE_L": round(rmse, 4),
        "MAE_L": round(mae, 4), "Mean_Bias_L": round(bias, 4)
    })

cv_df = pd.DataFrame(cv_rows)
print("\n=== Operational Breed-Specific AM/PM Expansion Factors ===")
print(tab_breed.to_string(index=False))
print("\n=== 10-Fold Cow-Grouped CV Accuracy (Predicting True 24h Yield) ===")
print(cv_df.to_string(index=False))

# Export Excel workbook
out_xlsx = OUT_DIR / "PBGSBS_AMPM_ICAR_Method_AT_Expansion_Factors.xlsx"
with pd.ExcelWriter(out_xlsx, engine="openpyxl") as xw:
    cv_df.to_excel(xw, sheet_name="10Fold_CV_Accuracy", index=False)
    tab_overall.to_excel(xw, sheet_name="Factors_Pooled", index=False)
    tab_breed.to_excel(xw, sheet_name="Factors_By_Breed", index=False)
    tab_stage.to_excel(xw, sheet_name="Factors_Breed_x_DIM", index=False)

# Export 300-DPI Diagnostic Figure
fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.6))

# Panel A: Observed vs Predicted 24h Yield under Alternating ICAR Method AT (Regression)
yp_at = preds["alt_AT_reg"].to_numpy()
r2_at = cv_df.loc[cv_df["Method"] == "alt_AT_reg", "CV_R2"].iloc[0]
rmse_at = cv_df.loc[cv_df["Method"] == "alt_AT_reg", "RMSE_L"].iloc[0]
axes[0].scatter(y_true, yp_at, s=10, alpha=0.35, color="#0F766E")
lim = max(y_true.max(), yp_at.max()) * 1.03
axes[0].plot([0, lim], [0, lim], ls="--", color="#B91C1C", lw=1.2, label="1:1 Identity")
axes[0].set_xlabel("Observed 24h Milk Yield (AM + PM, L/day)")
axes[0].set_ylabel("CV-Predicted 24h Yield (Alternating AT Reg, L/day)")
axes[0].set_title(f"A. Alternating ICAR Method AT (10-Fold CV: R²={r2_at:.3f}, RMSE={rmse_at:.2f} L)", fontweight="bold", fontsize=9.8)
axes[0].legend(frameon=False)
axes[0].grid(alpha=0.25)

# Panel B: Bias & RMSE comparison across methods
m_labels = ["2×AM\n(Naive)", "2×PM\n(Naive)", "AM\nRatio", "PM\nRatio", "AM\nReg", "PM\nReg", "Alt AT\nRatio", "Alt AT\nReg"]
x = np.arange(len(m_labels))
bars = axes[1].bar(x, cv_df["RMSE_L"], color=["#94A3B8", "#94A3B8", "#2563EB", "#2563EB", "#0F766E", "#0F766E", "#D97706", "#0D9488"])
for bx, rmse_v, bias_v in zip(x, cv_df["RMSE_L"], cv_df["Mean_Bias_L"]):
    axes[1].text(bx, rmse_v + 0.03, f"{rmse_v:.2f}\n({bias_v:+.2f})", ha="center", va="bottom", fontsize=7.5)
axes[1].set_xticks(x)
axes[1].set_xticklabels(m_labels, fontsize=8.5)
axes[1].set_ylabel("10-Fold CV RMSE (L/day) [Bias in parentheses]")
axes[1].set_title("B. Single-Milking Prediction Error & Bias by Protocol", fontweight="bold", fontsize=9.8)
axes[1].set_ylim(0, cv_df["RMSE_L"].max() * 1.22)
axes[1].grid(axis="y", alpha=0.25)

plt.suptitle("PBGSBS West Bengal Dairy Cattle: ICAR Method AT Alternating AM/PM Validation", fontsize=11, fontweight="bold")
plt.tight_layout()
out_png = OUT_DIR / "Fig_AMPM_ICAR_Method_AT_Validation_300dpi.png"
plt.savefig(out_png, dpi=300)
plt.close()

print(f"\nSaved AM/PM Excel -> {out_xlsx}")
print(f"Saved 300-DPI Fig -> {out_png}")
