import argparse, pathlib, shutil
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

parser = argparse.ArgumentParser(description="Generate Figs. 6-7 and Springer TAHP ESM Tables S1-S4")
parser.add_argument("--pheno-csv", default="data/pheno_td_with_nasa_power.csv")
parser.add_argument("--res-dir",   default="results")
parser.add_argument("--add-dir",   default="results/esm_additional_analyses")
parser.add_argument("--out-dir",   default="results/tahp_esm_package")
args = parser.parse_args()

PHENO_CSV = pathlib.Path(args.pheno_csv)
RES_DIR   = pathlib.Path(args.res_dir)
ADD_DIR   = pathlib.Path(args.add_dir)
SUB_DIR   = pathlib.Path(args.out_dir)
SUB_DIR.mkdir(parents=True, exist_ok=True)

def clean_label(val):
    s = str(val).strip()
    # Clean 1-tuple artefacts like "('Jersey_X',)" produced by pandas groupby
    if s.startswith("(") and s.endswith(")"):
        s = s.strip("()").rstrip(",").strip().strip("'\"")
    s = s.replace("_", " ")
    s = s.replace("Non Descriptive Cattle", "Non-Descriptive Cattle")
    s = s.replace("Holstein-Friesian X", "Holstein-Friesian X")
    return s

# ==============================================================================
# PART 1: AUDIT & FIX FIG. 7 (76 vs 78 VILLAGES RECONCILIATION)
# ==============================================================================
print("=== [Part 1] Auditing Village Counts & Rebuilding Fig. 7 (300 DPI) ===")
df = pd.read_csv(PHENO_CSV, low_memory=False)
df["district"]  = df["district"].astype(str).str.strip()
df["village"]   = df["village"].astype(str).str.strip()
df["villageid"] = df["villageid"].astype(str).str.strip()
df["yield_kg"]  = pd.to_numeric(df["yield_kg"], errors="coerce")

n_v_name = df["village"].nunique()
n_v_id   = df["villageid"].nunique()
n_v_dv   = df[["district", "village"]].drop_duplicates().shape[0]
n_v_dvid = df[["district", "villageid"]].drop_duplicates().shape[0]
print(f"  QC Phenotype Village Audit -> unique(village)={n_v_name}, unique(villageid)={n_v_id}, "
      f"unique(district,village)={n_v_dv}, unique(district,villageid)={n_v_dvid}")

# Build validated coordinate fallback chain: lat/lon -> household_lat/lon -> created_at_lat/lon
def valid_wb_coords(lat_s, lon_s):
    la = pd.to_numeric(lat_s, errors="coerce")
    lo = pd.to_numeric(lon_s, errors="coerce")
    ok = la.between(21.5, 26.5) & lo.between(86.0, 89.5)
    return la.where(ok), lo.where(ok)

lat_a, lon_a = valid_wb_coords(df.get("lat"), df.get("lon"))
lat_b, lon_b = valid_wb_coords(df.get("household_latitude"), df.get("household_longitude"))
lat_c, lon_c = valid_wb_coords(df.get("created_at_latitude"), df.get("created_at_longitude"))

df["plot_lat"] = lat_a.fillna(lat_b).fillna(lat_c)
df["plot_lon"] = lon_a.fillna(lon_b).fillna(lon_c)

# Group by (district, villageid, village) so same-name villages in different blocks are never merged
vil = df.groupby(["district", "villageid", "village"], as_index=False).agg(
    n_records=("yield_kg", "count"),
    mean_tdmy=("yield_kg", "mean"),
    lat=("plot_lat", "median"),
    lon=("plot_lon", "median"),
)

# Check if any village still lacks GPS or has duplicate village names
missing_gps = vil[vil["lat"].isna() | vil["lon"].isna()]
if not missing_gps.empty:
    print(f"  [Audit] {len(missing_gps)} village(s) lack valid West Bengal GPS coordinates:")
    print(missing_gps[["district", "village", "n_records"]].to_string(index=False))

dup_names = vil[vil.duplicated("village", keep=False)]
if not dup_names.empty:
    print("  [Audit] Duplicate village names across distinct villageid/district:")
    print(dup_names[["district", "village", "villageid", "n_records"]].to_string(index=False))

vil_plot = vil.dropna(subset=["lat", "lon"]).copy()
n_total_plotted = len(vil_plot)
n_pb = int((vil_plot["district"] == "Purba Bardhaman").sum())
n_hg = int((vil_plot["district"] == "Hooghly").sum())
print(f"  Plotted geo-referenced villages: total={n_total_plotted} (Purba Bardhaman={n_pb}, Hooghly={n_hg})")

# Render clean 300-DPI Fig. 7 matching manuscript visual style
fig, ax = plt.subplots(figsize=(7.6, 6.2))
vmin = max(1.5, np.floor(vil_plot["mean_tdmy"].min() * 2) / 2)
vmax = np.ceil(vil_plot["mean_tdmy"].max() * 2) / 2
cmap = plt.cm.viridis

pb_df = vil_plot[vil_plot["district"] == "Purba Bardhaman"]
hg_df = vil_plot[vil_plot["district"] == "Hooghly"]

sc_pb = ax.scatter(
    pb_df["lon"], pb_df["lat"],
    s=np.clip(pb_df["n_records"] * 3.8, 22, 420),
    c=pb_df["mean_tdmy"], cmap=cmap, vmin=vmin, vmax=vmax,
    marker="o", edgecolors="#1E293B", linewidths=0.7, alpha=0.92, zorder=3
)
sc_hg = ax.scatter(
    hg_df["lon"], hg_df["lat"],
    s=np.clip(hg_df["n_records"] * 3.8, 22, 420),
    c=hg_df["mean_tdmy"], cmap=cmap, vmin=vmin, vmax=vmax,
    marker="^", edgecolors="#1E293B", linewidths=0.7, alpha=0.92, zorder=4
)

cbar = plt.colorbar(sc_pb, ax=ax, pad=0.025, fraction=0.045)
cbar.set_label("Village Mean Test-Day Milk Yield (kg/day)", fontsize=10)

# Custom legend matching exact plotted counts
h_pb = ax.scatter([], [], s=110, marker="o", facecolor="#FDE725", edgecolor="#1E293B", lw=0.7,
                  label=f"Purba Bardhaman (n={n_pb} villages)")
h_hg = ax.scatter([], [], s=110, marker="^", facecolor="#440154", edgecolor="#1E293B", lw=0.7,
                  label=f"Hooghly (n={n_hg} villages)")
h_s1 = ax.scatter([], [], s=10 * 3.8,  marker="o", facecolor="#94A3B8", edgecolor="#1E293B", lw=0.6, label="10 records")
h_s2 = ax.scatter([], [], s=50 * 3.8,  marker="o", facecolor="#94A3B8", edgecolor="#1E293B", lw=0.6, label="50 records")
h_s3 = ax.scatter([], [], s=100 * 3.8, marker="o", facecolor="#94A3B8", edgecolor="#1E293B", lw=0.6, label="100 records")

ax.legend(handles=[h_pb, h_hg, h_s1, h_s2, h_s3], title="District & Sample Size",
          loc="lower right", frameon=True, framealpha=0.95, edgecolor="#CBD5E1",
          fontsize=8.5, title_fontsize=9, labelspacing=0.7)

title_suffix = f" ({n_total_plotted} Geo-Referenced Villages)" if n_total_plotted != n_v_id else ""
ax.set_title(f"Spatial Distribution of {n_total_plotted} PBGSBS Study Villages (Purba Bardhaman & Hooghly)",
             fontsize=11, fontweight="bold", pad=10)
ax.set_xlabel("Longitude (°E)", fontsize=10)
ax.set_ylabel("Latitude (°N)", fontsize=10)
ax.grid(alpha=0.30)
plt.tight_layout()

fig7_out = SUB_DIR / "Fig7_Spatial_Villages_FIXED_300dpi.png"
plt.savefig(fig7_out, dpi=300)
plt.close()
print(f"  [Saved] {fig7_out.name}")

# ==============================================================================
# PART 2: FIX FIG. 6 (ZERO LEGEND OVERLAP IN PANEL B)
# ==============================================================================
print("\n=== [Part 2] Rebuilding Fig. 6 with Clean Non-Overlapping Legend (300 DPI) ===")
wx_csv = RES_DIR / "nasa_power_daily_weather.csv"
if wx_csv.is_file():
    wx = pd.read_csv(wx_csv)
    wcols = {c.lower(): c for c in wx.columns}
    d_col = wcols.get("date", next((c for c in wx.columns if "date" in c.lower()), None))
    wx["dt_plot"] = pd.to_datetime(wx[d_col])
    if "thi_mean" not in wcols and "t2m" in wcols and "rh2m" in wcols:
        t = pd.to_numeric(wx[wcols["t2m"]], errors="coerce")
        rh = pd.to_numeric(wx[wcols["rh2m"]], errors="coerce")
        wx["THI_mean"] = (1.8 * t + 32) - (0.55 - 0.0055 * rh) * (1.8 * t - 26)
    elif "thi_mean" in wcols:
        wx["THI_mean"] = pd.to_numeric(wx[wcols["thi_mean"]], errors="coerce")
    if "thi_max" not in wcols and "t2m_max" in wcols and "rh2m" in wcols:
        tm = pd.to_numeric(wx[wcols["t2m_max"]], errors="coerce")
        rh = pd.to_numeric(wx[wcols["rh2m"]], errors="coerce")
        wx["THI_max"] = (1.8 * tm + 32) - (0.55 - 0.0055 * rh) * (1.8 * tm - 26)
    elif "thi_max" in wcols:
        wx["THI_max"] = pd.to_numeric(wx[wcols["thi_max"]], errors="coerce")
    daily_wx = wx.groupby("dt_plot", as_index=False).agg(THI_mean=("THI_mean", "mean"), THI_max=("THI_max", "mean"))
else:
    df["dt_plot"] = pd.to_datetime(df["date"])
    daily_wx = df.groupby("dt_plot", as_index=False).agg(THI_mean=("THI_mean", "mean"), THI_max=("THI_max", "mean"))

daily_wx = daily_wx.sort_values("dt_plot")

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.2))

# Panel A: NASA POWER Daily THI Trajectory
ax1.plot(daily_wx["dt_plot"], daily_wx["THI_mean"], color="#114B6E", lw=2.0, label="Daily Mean THI (NRC)")
ax1.plot(daily_wx["dt_plot"], daily_wx["THI_max"],  color="#F59E0B", lw=1.6, alpha=0.9, label="Daily Max THI")
ax1.axhline(72, color="#D97706", ls="--", lw=1.2, label="Mild Stress Threshold (THI = 72)")
ax1.axhline(78, color="#DC2626", ls="--", lw=1.2, label="Moderate–Severe Threshold (THI = 78)")
ax1.set_title("A. NASA POWER Daily THI Trajectory (Oct–Dec 2026)", fontsize=10.8, fontweight="bold", pad=34)
ax1.set_ylabel("Temperature–Humidity Index (THI)", fontsize=10)
ax1.set_ylim(58, 86.5)
ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
ax1.xaxis.set_major_locator(mdates.DayLocator(interval=15))
plt.setp(ax1.get_xticklabels(), rotation=28, ha="right", fontsize=8.8)
ax1.grid(alpha=0.25)
ax1.legend(loc="lower left", frameon=True, framealpha=0.95, edgecolor="#CBD5E1", fontsize=8.5)

# Panel B: Breed TDMY across 2.5-unit THI_lag1 bins (n >= 15), legend cleanly ABOVE plot area
df["THI_lag1"] = pd.to_numeric(df["THI_lag1"], errors="coerce")
bins = np.arange(58.0, 80.5, 2.5)
df["thi_bin"] = pd.cut(df["THI_lag1"], bins=bins)
df["thi_mid"] = df["thi_bin"].apply(lambda iv: iv.mid if pd.notna(iv) else np.nan).astype(float)

breed_order = [
    ("Holstein-Friesian_X",    "Holstein-Friesian X", "#1F77B4"),
    ("Jersey_X",               "Jersey X",            "#FF7F0E"),
    ("Graded_Gir",             "Graded Gir",          "#2CA02C"),
    ("Graded_Sahiwal",         "Graded Sahiwal",      "#D62728"),
    ("Non_Descriptive_Cattle", "Non-Descriptive",     "#9467BD"),
]

for b_raw, b_lbl, b_col in breed_order:
    sub_b = df[df["breed_clean"] == b_raw].dropna(subset=["thi_mid", "yield_kg"])
    grp = sub_b.groupby("thi_mid", as_index=False).agg(
        n=("yield_kg", "count"),
        mean=("yield_kg", "mean"),
        sd=("yield_kg", "std"),
    )
    grp = grp[grp["n"] >= 15].copy()
    grp["se"] = grp["sd"] / np.sqrt(grp["n"])
    if not grp.empty:
        ax2.errorbar(grp["thi_mid"], grp["mean"], yerr=grp["se"],
                     fmt="-o", color=b_col, lw=1.8, markersize=4.8, capsize=3.0, label=b_lbl)

ax2.set_title("B. Breed Test-Day Yield Across THI_lag1 (Bins n ≥ 15; Mean ± SE)", fontsize=10.8, fontweight="bold", pad=34)
ax2.set_xlabel("1-Day Lagged Temperature–Humidity Index (THI_lag1)", fontsize=10)
ax2.set_ylabel("Mean Test-Day Milk Yield (kg/day)", fontsize=10)
ax2.set_ylim(2.0, 10.4)
ax2.grid(alpha=0.25)

# Key fix: horizontal 3-column legend positioned cleanly ABOVE the plot frame (zero overlap with data points)
ax2.legend(loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=3,
           frameon=True, framealpha=0.95, edgecolor="#CBD5E1", fontsize=8.3, columnspacing=1.0)

plt.tight_layout()
fig6_out = SUB_DIR / "Fig6_NASA_POWER_THI_FIXED_300dpi.png"
plt.savefig(fig6_out, dpi=300, bbox_inches="tight")
plt.close()
print(f"  [Saved] {fig6_out.name}")

# Copy Fig. S1 (AM/PM validation chart) into submission fixes folder if present
ampm_png = ADD_DIR / "Fig_AMPM_ICAR_Method_AT_Validation_300dpi.png"
if ampm_png.is_file():
    shutil.copy2(ampm_png, SUB_DIR / "Fig_S1_AMPM_ICAR_Method_AT_Validation_300dpi.png")
    print("  [Copied] Fig_S1_AMPM_ICAR_Method_AT_Validation_300dpi.png")

# ==============================================================================
# PART 3: BUILD SPRINGER ESM WORKBOOK (PBGSBS_TAHP_ESM_Tables_S1_to_S4.xlsx)
# ==============================================================================
print("\n=== [Part 3] Building PBGSBS_TAHP_ESM_Tables_S1_to_S4.xlsx ===")

# Load component tables
t_s1 = pd.read_csv(ADD_DIR / "28_part2_single_vs_multicow_hh_sensitivity.csv")
t_s2_rrm = pd.read_csv(ADD_DIR / "28_part3_joint_rrm_varident_variances.csv")
t_s3 = pd.read_csv(ADD_DIR / "28_part4_forward_cv_random_cg_and_joint_rrm.csv")

ampm_xlsx = ADD_DIR / "PBGSBS_AMPM_ICAR_Method_AT_Expansion_Factors.xlsx"
t_s4_cv     = pd.read_excel(ampm_xlsx, sheet_name="10Fold_CV_Accuracy")
t_s4_pool   = pd.read_excel(ampm_xlsx, sheet_name="Factors_Pooled")
t_s4_breed  = pd.read_excel(ampm_xlsx, sheet_name="Factors_By_Breed")
t_s4_stage  = pd.read_excel(ampm_xlsx, sheet_name="Factors_Breed_x_DIM")

# Clean S1 columns
s1_keep = ["Model", "n_obs", "n_cows", "n_hh", "var_cow", "var_hh", "var_res", "t_overall", "ICC_hh", "t_within"]
t_s1 = t_s1[[c for c in s1_keep if c in t_s1.columns]].rename(columns={
    "Model": "Cohort Subset", "n_obs": "n Records", "n_cows": "n Cows", "n_hh": "n Households",
    "var_cow": "Cow Var (kg²)", "var_hh": "Household Var (kg²)", "var_res": "Residual Var (kg²)",
    "t_overall": "Repeatability (t)", "ICC_hh": "Household ICC", "t_within": "Within-HH (t_w)"
})

# Enrich S2: Merge Constant-Repeatability varIdent (Table 3) side-by-side with Joint RRM + varIdent
t_s2_rrm["Breed_Clean"] = t_s2_rrm["Breed"].apply(clean_label)
bv_csv = RES_DIR / "16_breed_specific_residual_variances.csv"
if bv_csv.is_file():
    bv = pd.read_csv(bv_csv)
    b_col = "breed" if "breed" in bv.columns else ("breed_clean" if "breed_clean" in bv.columns else bv.columns[0])
    v_col = "residual_var_kg2" if "residual_var_kg2" in bv.columns else [c for c in bv.columns if "var" in c.lower()][0]
    m_col = next((c for c in bv.columns if "mult" in c.lower() or "sd" in c.lower()), None)
    bv["Breed_Clean"] = bv[b_col].apply(clean_label)
    bv_sub = bv[["Breed_Clean", v_col] + ([m_col] if m_col else [])].rename(columns={
        v_col: "Const_Rep_ResVar_kg2", **({m_col: "Const_Rep_SD_Mult"} if m_col else {})
    })
    t_s2 = t_s2_rrm.merge(bv_sub, on="Breed_Clean", how="left")
    t_s2["Var_Change_Pct"] = ((t_s2["Residual_Var_kg2"] - t_s2["Const_Rep_ResVar_kg2"]) / t_s2["Const_Rep_ResVar_kg2"] * 100.0).round(1)
    t_s2 = t_s2[["Breed_Clean", "Const_Rep_ResVar_kg2", "SD_Multiplier", "Residual_Var_kg2", "Var_Change_Pct"]].rename(columns={
        "Breed_Clean": "Genetic Group",
        "Const_Rep_ResVar_kg2": "Constant Repeatability σ²_e (kg²)",
        "SD_Multiplier": "Joint RRM + varIdent SD Mult.",
        "Residual_Var_kg2": "Joint RRM + varIdent σ²_e (kg²)",
        "Var_Change_Pct": "Change vs Repeatability (%)"
    })
else:
    t_s2 = t_s2_rrm[["Breed_Clean", "SD_Multiplier", "Residual_Var_kg2"]].rename(columns={
        "Breed_Clean": "Genetic Group", "SD_Multiplier": "Joint RRM + varIdent SD Mult.",
        "Residual_Var_kg2": "Joint RRM + varIdent σ²_e (kg²)"
    })

# Clean S3 columns
t_s3 = t_s3.rename(columns={
    "Model": "Forward CV Model Specification", "Pred_r": "Pred. r", "Spearman_rho": "Spearman ρ",
    "RMSE_kg": "RMSE (kg/day)", "MAE_kg": "MAE (kg/day)", "Mean_Bias": "Mean Bias (kg/day)",
    "Dispersion_b": "Dispersion Slope (b)"
})

# Clean S4 breed labels (fix tuple formatting) and combine Pooled + Breed rows
t_s4_pool_clean = t_s4_pool.rename(columns={"Stratum": "Genetic Group"})
t_s4_pool_clean["Genetic Group"] = "All Breeds Pooled"
t_s4_breed["Genetic Group"] = t_s4_breed["breed_grp"].apply(clean_label)
t_s4_breed = t_s4_breed.drop(columns=["breed_grp"])
t_s4_factors = pd.concat([t_s4_breed, t_s4_pool_clean], ignore_index=True)
cols_s4f = ["Genetic Group", "n_records", "mean_AM_L", "mean_PM_L", "AM_share_pct",
            "Ratio_F_AM", "Ratio_F_PM", "Reg_Alpha_AM", "Reg_Beta_AM", "Reg_Alpha_PM", "Reg_Beta_PM",
            "r_AM_24h", "r_PM_24h"]
t_s4_factors = t_s4_factors[[c for c in cols_s4f if c in t_s4_factors.columns]].rename(columns={
    "n_records": "n Pairs", "mean_AM_L": "Mean AM (L)", "mean_PM_L": "Mean PM (L)",
    "AM_share_pct": "AM Share (%)", "Ratio_F_AM": "Ratio F_AM", "Ratio_F_PM": "Ratio F_PM",
    "Reg_Alpha_AM": "Reg α_AM", "Reg_Beta_AM": "Reg β_AM", "Reg_Alpha_PM": "Reg α_PM",
    "Reg_Beta_PM": "Reg β_PM", "r_AM_24h": "r (AM, 24h)", "r_PM_24h": "r (PM, 24h)"
})

t_s4_stage["Genetic Group"] = t_s4_stage["breed_grp"].apply(clean_label)
t_s4_stage = t_s4_stage.drop(columns=["breed_grp"]).rename(columns={
    "dim_stage": "Lactation Stage", "n_records": "n Pairs", "mean_AM_L": "Mean AM (L)",
    "mean_PM_L": "Mean PM (L)", "AM_share_pct": "AM Share (%)", "Ratio_F_AM": "Ratio F_AM",
    "Ratio_F_PM": "Ratio F_PM", "Reg_Alpha_AM": "Reg α_AM", "Reg_Beta_AM": "Reg β_AM",
    "Reg_Alpha_PM": "Reg α_PM", "Reg_Beta_PM": "Reg β_PM", "r_AM_24h": "r (AM, 24h)", "r_PM_24h": "r (PM, 24h)"
})
stage_order = ["Genetic Group", "Lactation Stage", "n Pairs", "Mean AM (L)", "Mean PM (L)", "AM Share (%)",
               "Ratio F_AM", "Ratio F_PM", "Reg α_AM", "Reg β_AM", "Reg α_PM", "Reg β_PM", "r (AM, 24h)", "r (PM, 24h)"]
t_s4_stage = t_s4_stage[[c for c in stage_order if c in t_s4_stage.columns]]

method_labels = {
    "naive_2xAM": "Naive Doubling: 2 × AM",
    "naive_2xPM": "Naive Doubling: 2 × PM",
    "ratio_AM":   "AM-Only Multiplicative Ratio (Breed × DIM)",
    "ratio_PM":   "PM-Only Multiplicative Ratio (Breed × DIM)",
    "reg_AM":     "AM-Only Linear Regression (Breed × DIM)",
    "reg_PM":     "PM-Only Linear Regression (Breed × DIM)",
    "alt_AT_ratio": "Alternating ICAR Method AT (Ratio)",
    "alt_AT_reg":   "Alternating ICAR Method AT (Linear Regression)",
}
t_s4_cv["Method"] = t_s4_cv["Method"].map(lambda x: method_labels.get(x, x))
t_s4_cv = t_s4_cv.rename(columns={
    "Method": "Single-Milking Estimation Protocol", "CV_R2": "10-Fold CV R²",
    "Pearson_r": "Pearson r", "Spearman_rho": "Spearman ρ",
    "RMSE_L": "RMSE (L/day)", "MAE_L": "MAE (L/day)", "Mean_Bias_L": "Mean Bias (L/day)"
})

# Styling definitions (Springer / Academic muted navy & slate palette)
NAVY_FILL  = PatternFill("solid", fgColor="1B365D")
SLATE_FILL = PatternFill("solid", fgColor="E2E8F0")
ZEBRA_FILL = PatternFill("solid", fgColor="F8FAFC")
HL_FILL    = PatternFill("solid", fgColor="ECFDF5")

FONT_TITLE = Font(name="Calibri", size=11.5, bold=True, color="FFFFFF")
FONT_CAP   = Font(name="Calibri", size=9.5, italic=True, color="1E293B")
FONT_HDR   = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
FONT_DATA  = Font(name="Calibri", size=10, color="0F172A")
FONT_BOLD  = Font(name="Calibri", size=10, bold=True, color="0F172A")
FONT_NOTE  = Font(name="Calibri", size=9, italic=True, color="475569")

THIN_SIDE  = Side(style="thin", color="CBD5E1")
MED_NAVY   = Side(style="medium", color="1B365D")
BORDER_DAT = Border(left=THIN_SIDE, right=THIN_SIDE, top=THIN_SIDE, bottom=THIN_SIDE)
BORDER_HDR = Border(left=THIN_SIDE, right=THIN_SIDE, top=MED_NAVY, bottom=MED_NAVY)

def write_styled_sheet(wb, sheet_name, title, caption, df_tab, footnote, highlight_rows=None):
    ws = wb.create_sheet(title=sheet_name[:31])
    ncols = df_tab.shape[1]
    last_col = get_column_letter(ncols)
    highlight_rows = set(highlight_rows or [])

    # Row 1: Banner
    ws.merge_cells(f"A1:{last_col}1")
    ws["A1"] = title
    ws["A1"].font = FONT_TITLE
    ws["A1"].fill = NAVY_FILL
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[1].height = 24

    # Row 2: Caption
    ws.merge_cells(f"A2:{last_col}2")
    ws["A2"] = caption
    ws["A2"].font = FONT_CAP
    ws["A2"].fill = SLATE_FILL
    ws["A2"].alignment = Alignment(horizontal="left", vertical="center", indent=1, wrap_text=True)
    ws.row_dimensions[2].height = 28

    # Row 3: Column Headers
    ws.row_dimensions[3].height = 26
    for c_idx, col_name in enumerate(df_tab.columns, start=1):
        cell = ws.cell(row=3, column=c_idx, value=col_name)
        cell.font = FONT_HDR
        cell.fill = NAVY_FILL
        cell.border = BORDER_HDR
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # Data Rows (Row 4+)
    for r_i, (_, row) in enumerate(df_tab.iterrows()):
        ex_r = r_i + 4
        ws.row_dimensions[ex_r].height = 20
        is_hl = r_i in highlight_rows
        for c_idx, col_name in enumerate(df_tab.columns, start=1):
            val = row[col_name]
            if pd.isna(val):
                val = "—"
            cell = ws.cell(row=ex_r, column=c_idx, value=val)
            cell.border = BORDER_DAT
            cell.font = FONT_BOLD if (is_hl or c_idx == 1) else FONT_DATA
            if is_hl:
                cell.fill = HL_FILL
            elif r_i % 2 == 1:
                cell.fill = ZEBRA_FILL

            if isinstance(val, (int, np.integer)):
                cell.alignment = Alignment(horizontal="right", vertical="center")
                cell.number_format = "#,##0"
            elif isinstance(val, (float, np.floating)):
                cell.alignment = Alignment(horizontal="right", vertical="center")
                if any(k in col_name for k in ("%", "Share", "Change")):
                    cell.number_format = "0.0"
                elif any(k in col_name for k in ("Mean AM", "Mean PM")):
                    cell.number_format = "0.000"
                else:
                    cell.number_format = "0.0000"
            else:
                cell.alignment = Alignment(horizontal="left" if c_idx <= 2 else "center", vertical="center")

    # Footnote row
    fn_row = len(df_tab) + 5
    ws.merge_cells(f"A{fn_row}:{last_col}{fn_row}")
    ws[f"A{fn_row}"] = footnote
    ws[f"A{fn_row}"].font = FONT_NOTE
    ws[f"A{fn_row}"].alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
    ws.row_dimensions[fn_row].height = 30

    # Auto-fit column widths
    for c_idx, col_name in enumerate(df_tab.columns, start=1):
        max_len = max([len(str(col_name))] + [len(str(v)) for v in df_tab[col_name].tolist()])
        ws.column_dimensions[get_column_letter(c_idx)].width = min(max(max_len + 4, 12), 46)

    ws.freeze_panes = "A4"
    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

wb = Workbook()
wb.remove(wb.active)

# Cover Sheet: ESM_Contents
ws_cov = wb.create_sheet(title="ESM_Contents")
ws_cov.merge_cells("A1:D1")
ws_cov["A1"] = "ELECTRONIC SUPPLEMENTARY MATERIAL — TROPICAL ANIMAL HEALTH AND PRODUCTION"
ws_cov["A1"].font = FONT_TITLE
ws_cov["A1"].fill = NAVY_FILL
ws_cov["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
ws_cov.row_dimensions[1].height = 26

cov_meta = [
    ("Manuscript Title", "Multi-software pre-genomic quantitative evaluation, breed-specific heteroscedasticity, spatial structure, and satellite-assisted thermal baseline modelling of smallholder dairy cattle in West Bengal, India"),
    ("Authors", "Sharadindu Shil*, Vinod V Potdar, Akshay Joshi, Yuvaraj Shashikant Gaundare, Gouri Shankar Koner, Biswajit Saha, Shraboni Sarkar, Utpal Kumar Karmakar, Santosh Kumar Jadhav, Velu Dhanikachalam, Sachin Joshi, Nikhil Punde, and Ajoy Mandal"),
    ("Corresponding Author", "Sharadindu Shil (dr.sharadindu@gmail.com) — GMBL, PBGSBS, Kalyani, West Bengal, India"),
    ("Supplementary Contents", "Tables S1–S4 supporting smallholder repeatability sensitivity, joint RRM + breed heteroscedasticity, random contemporary-group forward CV, and ICAR Method AT AM/PM expansion factors"),
]
for idx, (k, v) in enumerate(cov_meta, start=3):
    ws_cov.cell(row=idx, column=1, value=k).font = FONT_BOLD
    ws_cov.merge_cells(start_row=idx, start_column=2, end_row=idx, end_column=4)
    c = ws_cov.cell(row=idx, column=2, value=v)
    c.font = FONT_DATA
    c.alignment = Alignment(wrap_text=True, vertical="center")
    ws_cov.row_dimensions[idx].height = 26 if idx == 3 else 20

toc_rows = [
    ("Table S1", "Table_S1_HH_Sensitivity", "Single-cow vs multi-cow household sensitivity audit of repeatability (t), household ICC, and within-household repeatability (t_w)."),
    ("Table S2", "Table_S2_Joint_RRM_HetRes", "Joint longitudinal RRM + breed-specific residual variance (varIdent) on 810 repeated cows vs constant-repeatability estimates."),
    ("Table S3", "Table_S3_Forward_CV_RandomCG", "Extended forward temporal cross-validation (2,566 train -> 810 masked future test-days) benchmarking fixed vs random contemporary groups."),
    ("Table S4A", "Table_S4A_AMPM_Factors", "Operational West Bengal breed-specific and pooled AM/PM-to-24h expansion factors (multiplicative ratio and OLS regression; n = 3,154 paired milkings)."),
    ("Table S4B", "Table_S4B_AMPM_Breed_x_DIM", "Breed × Lactation-Stage stratified AM/PM-to-24h expansion factors across Early (5–100d), Mid (101–200d), and Late (201–365d) DIM."),
    ("Table S4C", "Table_S4C_AMPM_10Fold_CV", "10-fold cow-grouped cross-validation accuracy comparing naive 2× doubling against breed × DIM ratio, regression, and alternating ICAR Method AT protocols."),
]
ws_cov.row_dimensions[8].height = 24
for ci, hdr in enumerate(["Item", "Worksheet Tab", "Description", "Key Finding"], start=1):
    cell = ws_cov.cell(row=8, column=ci, value=hdr)
    cell.font = FONT_HDR
    cell.fill = NAVY_FILL
    cell.border = BORDER_HDR
    cell.alignment = Alignment(horizontal="center", vertical="center")

key_findings = [
    "Multi-cow HH (>=2 cows): t = 0.3821, t_w = 0.7157 — closely confirms full-cohort t = 0.4008 / t_w = 0.6979.",
    "L.Ratio = 48.28 (df = 4, p = 8.27e-10); HF X residual variance drops 52% (4.952 -> 2.380 kg²) after modelling persistency.",
    "Fixed LDC + Random (1|LDCxYM) + RRM achieves Pred r = 0.8703, RMSE = 1.3818 kg/day (-15.7% vs Table 6 baseline).",
    "Zebu groups show higher AM share (58.1%–59.2%) than crossbreds (56.8%–56.9%); F_AM = 1.689–1.760, F_PM = 2.316–2.452.",
    "Provides stage-resolved operational multipliers for PBGSBS field recorders across Early, Mid, and Late lactation.",
    "Alternating ICAR Method AT regression achieves CV R² = 0.9685, RMSE = 0.573 L/day (-43.2% vs naive doubling), ρ = 0.9821.",
]
for idx, ((item, tab, desc), kf) in enumerate(zip(toc_rows, key_findings), start=9):
    ws_cov.row_dimensions[idx].height = 28
    for ci, val in enumerate([item, tab, desc, kf], start=1):
        cell = ws_cov.cell(row=idx, column=ci, value=val)
        cell.border = BORDER_DAT
        cell.font = FONT_BOLD if ci == 1 else FONT_DATA
        if idx % 2 == 0:
            cell.fill = ZEBRA_FILL
        cell.alignment = Alignment(horizontal="center" if ci == 1 else "left", vertical="center", wrap_text=True)

for ci, w in enumerate([16, 28, 52, 50], start=1):
    ws_cov.column_dimensions[get_column_letter(ci)].width = w
ws_cov.page_setup.orientation = ws_cov.ORIENTATION_LANDSCAPE
ws_cov.page_setup.paperSize = ws_cov.PAPERSIZE_A4
ws_cov.sheet_properties.pageSetUpPr.fitToPage = True
ws_cov.page_setup.fitToWidth = 1

# Populate Tables S1–S4C
write_styled_sheet(
    wb, "Table_S1_HH_Sensitivity",
    "Table S1. Single-Cow vs Multi-Cow Household Sensitivity Analysis of TDMY Variance Components",
    "REML mixed-model sensitivity check (R::lme4) testing whether 1-cow households confound cow repeatability (t) and household intra-class correlation (ICC_hh).",
    t_s1,
    "Note: In 1-cow households (546 cows), household and cow random effects are 1:1 confounded and therefore estimated as a single pooled animal+household variance (t_within = 0.6982). Multi-cow households (>=2 cows/HH, n = 2,627) closely confirm full-cohort estimates.",
    highlight_rows=[0, 1]
)

write_styled_sheet(
    wb, "Table_S2_Joint_RRM_HetRes",
    "Table S2. Joint Longitudinal Random Regression + Breed-Specific Residual Heteroscedasticity (nlme::varIdent)",
    "Comparison of breed-specific residual variances (σ²_e) under constant repeatability (Table 3; n = 3,376) versus joint first-order Legendre RRM + varIdent on the longitudinal cohort (n = 1,646 records across 810 repeated cows).",
    t_s2,
    "REML Likelihood Ratio Test (Joint RRM + varIdent vs Homoscedastic RRM on longitudinal cohort): L.Ratio = 48.28, df = 4, p = 8.27 × 10⁻¹⁰ (AIC reduced from 6,216.9 to 6,176.6). Fitting cow persistency slopes reduced Holstein-Friesian X residual variance by ~52%, leaving a 5.5-fold day-to-day variance gradient.",
    highlight_rows=[len(t_s2) - 1]
)

write_styled_sheet(
    wb, "Table_S3_Forward_CV_RandomCG",
    "Table S3. Extended Forward Temporal Cross-Validation: Random Contemporary Groups & Joint RRM + varIdent",
    "Out-of-sample prediction of 810 masked final test-days from 2,566 prior training records comparing fixed vs random LDC × Year-Month contemporary groups, RRM persistency, and breed-heterogeneous residual weighting.",
    t_s3,
    "Note: Splitting spatial baseline differences (Fixed LDC) from monthly fluctuations via Random (1 | LDC × Year-Month) resolves the fine-vs-coarse CG trade-off in Table 6, reducing RMSE by up to 15.7% (Model 4). Model 4 reached a boundary singular fit on the masked training subset (as in Table 6); Model 6 (Joint RRM + varIdent) converged non-singularly.",
    highlight_rows=[3, 4, 5]
)

write_styled_sheet(
    wb, "Table_S4A_AMPM_Factors",
    "Table S4A. West Bengal Breed-Specific and Pooled AM/PM-to-24h Milk Yield Expansion Factors (ICAR Method AT)",
    "Multiplicative ratio multipliers (F = ΣY_24h / ΣY_single) and OLS regression parameters (Y_24h = α + β·Y_single) derived from 3,154 QC-passed paired morning/evening milkings across 2,425 cows (mean AM = 3.097 L, PM = 2.319 L, 24h = 5.417 L).",
    t_s4_factors,
    "Note: Indigenous and graded zebu groups exhibit higher morning yield shares (58.1%–59.2%) than exotic crossbreds (56.8%–56.9%). Positive evening regression intercepts (+0.42 to +0.74 L) explain why regression outperforms multiplicative ratios on PM visits.",
    highlight_rows=[len(t_s4_factors) - 1]
)

write_styled_sheet(
    wb, "Table_S4B_AMPM_Breed_x_DIM",
    "Table S4B. Breed × Lactation-Stage Stratified AM/PM-to-24h Expansion Factors (ICAR Method AT)",
    "Operational morning and evening expansion factors stratified by Genetic Group and DIM stage (Early: 5–100d; Mid: 101–200d; Late: 201–365d; strata with n >= 10 paired records).",
    t_s4_stage,
    "Note: Used inside the 10-fold cow-grouped cross-validation (Table S4C) with automatic fallback to Breed-level factors when a training stratum had n < 15 records."
)

write_styled_sheet(
    wb, "Table_S4C_AMPM_10Fold_CV",
    "Table S4C. 10-Fold Cow-Grouped Cross-Validation Accuracy of Single-Milking Daily Yield Protocols",
    "Out-of-sample predictive accuracy (n = 3,154 paired records; grouped by animalid so zero cows leak between folds) comparing naive 2× doubling against Breed × DIM ratio, linear regression, and 50/50 alternating ICAR Method AT.",
    t_s4_cv,
    "Note: Alternating ICAR Method AT with Breed × DIM linear regression cuts daily yield RMSE by 43.2% relative to naive 2× doubling (0.5732 vs 1.0096 L/day), eliminates ±0.78 L/day systematic bias, and preserves cow rank correlation at Spearman ρ = 0.9821.",
    highlight_rows=[6, 7]
)

esm_out = SUB_DIR / "PBGSBS_TAHP_ESM_Tables_S1_to_S4.xlsx"
wb.save(esm_out)
print(f"  [Saved] {esm_out.name} ({len(wb.sheetnames)} worksheets)")
print(f"\nAll fixed figures and Springer ESM deliverables saved in:\n  {SUB_DIR}")
