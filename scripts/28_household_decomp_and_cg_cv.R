suppressPackageStartupMessages({
  library(data.table)
  library(lme4)
  library(nlme)
})

args      <- commandArgs(trailingOnly = TRUE)
PHENO_CSV <- if (length(args) >= 1) args[1] else "data/pheno_td_with_nasa_power.csv"
OUT_DIR   <- if (length(args) >= 2) args[2] else "results/esm_additional_analyses"
dir.create(OUT_DIR, recursive = TRUE, showWarnings = FALSE)

dt <- fread(PHENO_CSV)

# Harmonise standard model columns
dt[, animalid    := factor(trimws(as.character(animalid)))]
dt[, householdid := factor(trimws(as.character(householdid)))]
dt[, village     := factor(trimws(as.character(village)))]
dt[, tehsil      := factor(trimws(as.character(tehsil)))]
dt[, recorder    := factor(trimws(as.character(field_performance_recorder)))]
dt[, breed_clean := factor(trimws(as.character(breed_clean)))]
dt[, parity_grp  := factor(trimws(as.character(parity_grp)))]
dt[, cg_ldc_ym   := factor(trimws(as.character(cg_ldc_ym)))]
dt[, ldc_clean   := factor(trimws(as.character(ldc_clean)))]
dt[, suckling    := factor(trimws(as.character(suckling)))]
dt[, mastitis    := factor(trimws(as.character(mastitis)))]
dt[, yield_kg    := as.numeric(yield_kg)]
dt[, leg1        := as.numeric(leg1)]
dt[, leg2        := as.numeric(leg2)]
dt[, leg3        := as.numeric(leg3)]
dt[, rec_date    := as.Date(rec_dt)]

# Construct household structural & farmer demographic predictors from existing columns
hh_stats <- dt[, .(
  hh_cows = uniqueN(animalid),
  hh_recs = .N
), by = householdid]
dt <- merge(dt, hh_stats, by = "householdid", all.x = TRUE)

dt[, herd_size_cat := factor(
  fifelse(hh_cows == 1L, "1_Cow",
  fifelse(hh_cows == 2L, "2_Cows",
  fifelse(hh_cows <= 4L, "3_to_4_Cows", "5plus_Cows"))),
  levels = c("1_Cow", "2_Cows", "3_to_4_Cows", "5plus_Cows")
)]
dt[, log_herd_size := log(hh_cows)]

# Farmer gender & age (safe bracket indexing for column names with apostrophes)
g_raw <- trimws(as.character(dt[["household_head's_gender"]]))
dt[, farmer_gender := factor(fifelse(g_raw %in% c("Male", "Female"), g_raw, "Other_Unknown"))]

dob_raw <- as.Date(trimws(as.character(dt[["household_head's_date_of_birth"]])), format = "%d-%b-%Y")
age_yrs <- as.numeric(difftime(as.Date("2026-12-23"), dob_raw, units = "days")) / 365.25
age_yrs[is.na(age_yrs) | age_yrs < 18 | age_yrs > 95] <- NA_real_
med_age <- median(age_yrs, na.rm = TRUE)
dt[, farmer_age_yr := fifelse(is.na(age_yrs), med_age, age_yrs)]
dt[, farmer_age_10 := (farmer_age_yr - 45.0) / 10.0]

# Helper to extract lme4 variance components cleanly
extract_vc <- function(fit, label) {
  vc <- as.data.table(VarCorr(fit))
  get_v <- function(grp) {
    val <- vc[grp == group_name, vcov]
    if (length(val) == 0) 0 else sum(val)
  }
  v_cow <- sum(vc[grp == "animalid", vcov])
  v_hh  <- sum(vc[grp == "householdid", vcov])
  v_vil <- sum(vc[grp == "village", vcov])
  v_rec <- sum(vc[grp == "recorder", vcov])
  v_res <- sum(vc[grp == "Residual", vcov])
  v_tot <- v_cow + v_hh + v_vil + v_rec + v_res
  data.table(
    Model = label,
    n_obs = nobs(fit),
    n_cows = uniqueN(fit@frame$animalid),
    n_hh = uniqueN(fit@frame$householdid),
    var_cow = round(v_cow, 4),
    var_hh  = round(v_hh, 4),
    var_vil = round(v_vil, 4),
    var_rec = round(v_rec, 4),
    var_res = round(v_res, 4),
    t_overall = round(v_cow / v_tot, 4),
    ICC_hh    = round(v_hh / v_tot, 4),
    t_within  = round(v_cow / (v_cow + v_res), 4)
  )
}

# ==============================================================================
# PART 1: Decompose Household Variance (PCV_hh) with Existing Structural/Demo Vars
# ==============================================================================
cat("\n=== PART 1: Household Variance Decomposition (Herd Size, Gender, Age, Village, Recorder) ===\n")
f_base <- yield_kg ~ breed_clean + parity_grp + cg_ldc_ym + suckling + mastitis + leg1 + leg2 + leg3 + (1 | householdid) + (1 | animalid)

m0 <- lmer(f_base, data = dt, REML = TRUE)
m1 <- update(m0, . ~ . + herd_size_cat)
m2 <- update(m0, . ~ . + farmer_gender + farmer_age_10)
m3 <- update(m0, . ~ . + herd_size_cat + farmer_gender + farmer_age_10)
m4 <- update(m3, . ~ . + (1 | village))
m5 <- update(m4, . ~ . + (1 | recorder))

part1_tab <- rbindlist(list(
  extract_vc(m0, "M0: Baseline (Manuscript Eq. 3)"),
  extract_vc(m1, "M1: + Herd Size Category"),
  extract_vc(m2, "M2: + Farmer Gender & Age"),
  extract_vc(m3, "M3: + Herd Size + Gender + Age"),
  extract_vc(m4, "M4: M3 + Village Random Effect"),
  extract_vc(m5, "M5: M4 + Field Recorder Effect")
))
v_hh0 <- part1_tab[1, var_hh]
part1_tab[, PCV_hh_pct := round((v_hh0 - var_hh) / v_hh0 * 100, 2)]
print(part1_tab)

# ML LRTs for fixed household covariates
m0_ml <- update(m0, REML = FALSE)
m1_ml <- update(m1, REML = FALSE)
m2_ml <- update(m2, REML = FALSE)
m3_ml <- update(m3, REML = FALSE)
cat("\n--- ML LRTs for Household-Level Fixed Predictors ---\n")
cat(sprintf("  Herd size category LRT    : chi2 = %.3f, df = %d, p = %.4g\n",
            anova(m0_ml, m1_ml)$Chisq[2], anova(m0_ml, m1_ml)$Df[2], anova(m0_ml, m1_ml)$`Pr(>Chisq)`[2]))
cat(sprintf("  Farmer gender + age LRT   : chi2 = %.3f, df = %d, p = %.4g\n",
            anova(m0_ml, m2_ml)$Chisq[2], anova(m0_ml, m2_ml)$Df[2], anova(m0_ml, m2_ml)$`Pr(>Chisq)`[2]))
cat(sprintf("  Combined M3 vs M0 LRT     : chi2 = %.3f, df = %d, p = %.4g\n",
            anova(m0_ml, m3_ml)$Chisq[2], anova(m0_ml, m3_ml)$Df[2], anova(m0_ml, m3_ml)$`Pr(>Chisq)`[2]))

fe_m3 <- as.data.table(summary(m3)$coefficients, keep.rownames = "Term")
fe_hh <- fe_m3[grepl("herd_size_cat|farmer_gender|farmer_age", Term)]
cat("\n--- Adjusted Fixed Effects (kg/day) of Household Covariates (M3) ---\n")
print(fe_hh)

# ==============================================================================
# PART 2: Single-Cow vs Multi-Cow Household Sensitivity Check
# ==============================================================================
cat("\n=== PART 2: Single-Cow vs Multi-Cow Household Sensitivity Check ===\n")
dt_multi <- droplevels(dt[hh_cows >= 2L])
dt_ge3   <- droplevels(dt[hh_cows >= 3L])
dt_1cow  <- droplevels(dt[hh_cows == 1L])

m_multi <- lmer(f_base, data = dt_multi, REML = TRUE)
m_ge3   <- lmer(f_base, data = dt_ge3, REML = TRUE)

# Note: In 1-cow households, householdid == animalid (1:1 confounded), so fit 1 random level (cow+hh)
m_1cow  <- lmer(yield_kg ~ breed_clean + parity_grp + cg_ldc_ym + suckling + mastitis + leg1 + leg2 + leg3 + (1 | animalid),
                data = dt_1cow, REML = TRUE)

part2_tab <- rbindlist(list(
  extract_vc(m0,      "All Households (n_hh=1,243)"),
  extract_vc(m_multi, "Multi-Cow HH Only (>=2 cows/HH)"),
  extract_vc(m_ge3,   "Larger HH Only (>=3 cows/HH)"),
  extract_vc(m_1cow,  "Single-Cow HH Only (Cow+HH pooled)")
))
print(part2_tab)

# ==============================================================================
# PART 3: Joint Longitudinal RRM + varIdent (810 Repeated Cows, 1,646 Records)
# ==============================================================================
cat("\n=== PART 3: Joint RRM + Breed-Specific Residual Heteroscedasticity (Longitudinal Cohort) ===\n")
rep_cows <- dt[, .N, by = animalid][N >= 2L, animalid]
dt_rep   <- droplevels(dt[animalid %in% rep_cows])
dt_rep[, breed_clean := relevel(breed_clean, ref = "Jersey_X")]

ctrl <- lmeControl(maxIter = 200, msMaxIter = 200, opt = "optim", returnObject = TRUE)
f_fix_rep <- yield_kg ~ breed_clean + parity_grp + cg_ldc_ym + suckling + mastitis + leg1 + leg2 + leg3

nlme_rep_hom <- lme(f_fix_rep, random = ~1 | householdid/animalid, data = dt_rep, method = "REML", control = ctrl)
nlme_rrm_hom <- lme(f_fix_rep, random = list(householdid = ~1, animalid = ~1 + leg1), data = dt_rep, method = "REML", control = ctrl)
nlme_rrm_het <- tryCatch(
  lme(f_fix_rep,
      random  = list(householdid = ~1, animalid = ~1 + leg1),
      weights = varIdent(form = ~1 | breed_clean),
      data    = dt_rep, method = "REML", control = ctrl),
  error = function(e) { cat("  [Note] Joint RRM+varIdent error:", conditionMessage(e), "\n"); NULL }
)

if (!is.null(nlme_rrm_het)) {
  lrt_joint <- anova(nlme_rrm_hom, nlme_rrm_het)
  cat(sprintf("  Joint RRM+varIdent vs RRM-Homoscedastic (REML LRT): L.Ratio = %.2f, df = %d, p = %.3e | AIC: %.1f -> %.1f\n",
              lrt_joint$L.Ratio[2], lrt_joint$df[2] - lrt_joint$df[1], lrt_joint$`p-value`[2],
              lrt_joint$AIC[1], lrt_joint$AIC[2]))
  w_mult <- c(Jersey_X = 1.0, coef(nlme_rrm_het$modelStruct$varStruct, unconstrained = FALSE))
  sig_ref <- nlme_rrm_het$sigma
  het_rrm_tab <- data.table(
    Breed = names(w_mult),
    SD_Multiplier = round(as.numeric(w_mult), 3),
    Residual_Var_kg2 = round((as.numeric(w_mult) * sig_ref)^2, 4)
  )[order(Residual_Var_kg2)]
  print(het_rrm_tab)
}

# ==============================================================================
# PART 4: Forward Temporal CV — Random CG vs Fixed CG vs Joint RRM + varIdent
# ==============================================================================
cat("\n=== PART 4: Forward Temporal CV (810 Masked Future Test-Days from 2,566 Prior Records) ===\n")
setorder(dt, animalid, rec_date, milkrecordid)
dt[, rec_idx := seq_len(.N), by = animalid]
dt[, n_cow_recs := .N, by = animalid]

dt_te <- dt[n_cow_recs >= 2L & rec_idx == n_cow_recs]
dt_tr <- dt[!(n_cow_recs >= 2L & rec_idx == n_cow_recs)]
cat(sprintf("  Split verified: n_train = %d, n_test = %d (unseen cg_ldc_ym in test = %d)\n",
            nrow(dt_tr), nrow(dt_te), sum(!(dt_te$cg_ldc_ym %in% dt_tr$cg_ldc_ym))))

eval_pred <- function(obs, pred, label) {
  err <- pred - obs
  slope_b <- coef(lm(obs ~ pred))[2]
  data.table(
    Model = label,
    Pred_r = round(cor(obs, pred), 4),
    Spearman_rho = round(cor(obs, pred, method = "spearman"), 4),
    RMSE_kg = round(sqrt(mean(err^2)), 4),
    MAE_kg  = round(mean(abs(err)), 4),
    Mean_Bias = round(mean(err), 4),
    Dispersion_b = round(as.numeric(slope_b), 4)
  )
}

# 1. Fixed CG (36 LDC x YM) + Repeatability (Manuscript Table 6 Panel A baseline)
cv_m1 <- lmer(yield_kg ~ breed_clean + parity_grp + cg_ldc_ym + suckling + mastitis + leg1 + leg2 + leg3 +
                (1 | householdid) + (1 | animalid), data = dt_tr, REML = TRUE)
p_m1  <- predict(cv_m1, newdata = dt_te, allow.new.levels = TRUE)

# 2. Random CG (1 | cg_ldc_ym) + Repeatability (shrinks small/new monthly cells cleanly)
cv_m2 <- lmer(yield_kg ~ breed_clean + parity_grp + suckling + mastitis + leg1 + leg2 + leg3 +
                (1 | cg_ldc_ym) + (1 | householdid) + (1 | animalid), data = dt_tr, REML = TRUE)
p_m2  <- predict(cv_m2, newdata = dt_te, allow.new.levels = TRUE)

# 3. Random CG (1 | cg_ldc_ym) + Fixed LDC + Repeatability
cv_m3 <- lmer(yield_kg ~ breed_clean + parity_grp + ldc_clean + suckling + mastitis + leg1 + leg2 + leg3 +
                (1 | cg_ldc_ym) + (1 | householdid) + (1 | animalid), data = dt_tr, REML = TRUE)
p_m3  <- predict(cv_m3, newdata = dt_te, allow.new.levels = TRUE)

# 4. Random CG (1 | cg_ldc_ym) + Fixed LDC + Longitudinal RRM (1 + leg1 | animalid)
cv_m4 <- lmer(yield_kg ~ breed_clean + parity_grp + ldc_clean + suckling + mastitis + leg1 + leg2 + leg3 +
                (1 | cg_ldc_ym) + (1 | householdid) + (1 + leg1 | animalid), data = dt_tr, REML = TRUE,
                control = lmerControl(check.nobs.vs.nRE = "ignore"))
p_m4  <- predict(cv_m4, newdata = dt_te, allow.new.levels = TRUE)

# 5. Coarse Fixed LDC + nlme::varIdent (Breed Heteroscedasticity)
dt_tr_nlme <- copy(dt_tr)[, breed_clean := relevel(breed_clean, ref = "Jersey_X")]
dt_te_nlme <- copy(dt_te)[, breed_clean := relevel(breed_clean, ref = "Jersey_X")]
cv_m5 <- lme(yield_kg ~ breed_clean + parity_grp + ldc_clean + suckling + mastitis + leg1 + leg2 + leg3,
             random = ~1 | householdid/animalid,
             weights = varIdent(form = ~1 | breed_clean),
             data = dt_tr_nlme, method = "REML", control = ctrl)
p_m5  <- as.numeric(predict(cv_m5, newdata = dt_te_nlme, level = 2))

# 6. Coarse Fixed LDC + Joint RRM + nlme::varIdent
cv_m6 <- tryCatch(
  lme(yield_kg ~ breed_clean + parity_grp + ldc_clean + suckling + mastitis + leg1 + leg2 + leg3,
      random = list(householdid = ~1, animalid = ~1 + leg1),
      weights = varIdent(form = ~1 | breed_clean),
      data = dt_tr_nlme, method = "REML", control = ctrl),
  error = function(e) NULL
)

cv_rows <- list(
  eval_pred(dt_te$yield_kg, p_m1, "1. Fixed LDCxYM (36) + Repeatability [Table 6 Ref]"),
  eval_pred(dt_te$yield_kg, p_m2, "2. Random (1|LDCxYM) + Repeatability"),
  eval_pred(dt_te$yield_kg, p_m3, "3. Fixed LDC + Random (1|LDCxYM) + Repeatability"),
  eval_pred(dt_te$yield_kg, p_m4, "4. Fixed LDC + Random (1|LDCxYM) + RRM Persistency"),
  eval_pred(dt_te$yield_kg, p_m5, "5. Fixed LDC + nlme::varIdent (Breed HetRes)")
)
if (!is.null(cv_m6)) {
  p_m6 <- as.numeric(predict(cv_m6, newdata = dt_te_nlme, level = 2))
  cv_rows[[length(cv_rows) + 1]] <- eval_pred(dt_te$yield_kg, p_m6, "6. Fixed LDC + Joint RRM + nlme::varIdent")
}
part4_tab <- rbindlist(cv_rows)
print(part4_tab)

# Save all four tables to CSV in ADDITIONAL_ANALYSES
fwrite(part1_tab, file.path(OUT_DIR, "28_part1_household_variance_decomposition.csv"))
fwrite(fe_hh,     file.path(OUT_DIR, "28_part1_household_covariate_BLUEs.csv"))
fwrite(part2_tab, file.path(OUT_DIR, "28_part2_single_vs_multicow_hh_sensitivity.csv"))
if (exists("het_rrm_tab")) fwrite(het_rrm_tab, file.path(OUT_DIR, "28_part3_joint_rrm_varident_variances.csv"))
fwrite(part4_tab, file.path(OUT_DIR, "28_part4_forward_cv_random_cg_and_joint_rrm.csv"))
cat("\nSaved all CSV summaries ->", OUT_DIR, "\n")
