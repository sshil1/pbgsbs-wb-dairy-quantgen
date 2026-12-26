#!/usr/bin/env Rscript
suppressPackageStartupMessages({
  library(lme4)
})

args <- commandArgs(trailingOnly = TRUE)
OUT_DIR <- if (length(args) >= 1) args[1] else "./results/paper2_demography_repro_audit"
DATA_DIR <- file.path(OUT_DIR, "HARMONISED_DATA")
MOD_DIR  <- file.path(OUT_DIR, "MODEL_RESULTS")
dir.create(MOD_DIR, recursive = TRUE, showWarnings = FALSE)

ctrl_glmer <- glmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 2e5))
ctrl_lmer  <- lmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 2e5))

extract_glmer_or <- function(fit, model_label) {
  sm <- summary(fit)$coefficients
  df <- data.frame(
    model      = model_label,
    term       = rownames(sm),
    log_or     = sm[, "Estimate"],
    se         = sm[, "Std. Error"],
    z_value    = sm[, "z value"],
    p_value    = sm[, "Pr(>|z|)"],
    stringsAsFactors = FALSE
  )
  df$aOR    <- exp(df$log_or)
  df$ci_low <- exp(df$log_or - 1.96 * df$se)
  df$ci_hi  <- exp(df$log_or + 1.96 * df$se)
  df$singular <- isSingular(fit, tol = 1e-4)
  df$n_obs    <- nobs(fit)
  vc <- as.data.frame(VarCorr(fit))
  tot_re_var <- sum(vc$vcov)
  df$re_icc <- tot_re_var / (tot_re_var + (pi^2 / 3))
  df
}

extract_lmer_fe <- function(fit, model_label) {
  sm <- summary(fit)$coefficients
  df <- data.frame(
    model    = model_label,
    term     = rownames(sm),
    estimate = sm[, "Estimate"],
    se       = sm[, "Std. Error"],
    t_value  = sm[, "t value"],
    stringsAsFactors = FALSE
  )
  df$p_wald   <- 2 * pnorm(-abs(df$t_value))
  df$ci_low   <- df$estimate - 1.96 * df$se
  df$ci_hi    <- df$estimate + 1.96 * df$se
  df$singular <- isSingular(fit, tol = 1e-4)
  df$n_obs    <- nobs(fit)
  df
}


calc_lrt <- function(m_null, m_full) {
  stopifnot(nobs(m_null) == nobs(m_full))
  ll0 <- logLik(m_null); ll1 <- logLik(m_full)
  chi <- max(0, 2 * (as.numeric(ll1) - as.numeric(ll0)))
  df  <- attr(ll1, "df") - attr(ll0, "df")
  pv  <- pchisq(chi, df = df, lower.tail = FALSE)
  data.frame(Chisq = c(NA, chi), Df = c(NA, df), `Pr(>Chisq)` = c(NA, pv), check.names = FALSE)
}

fit_glmer_safe <- function(formula_full, formula_fallback, data) {
  fit <- suppressMessages(glmer(formula_full, data = data, family = binomial, control = ctrl_glmer))
  if (isSingular(fit, tol = 1e-4)) {
    message("  [Note] Full RE singular; checking fallback RE...")
    fit_fb <- suppressMessages(glmer(formula_fallback, data = data, family = binomial, control = ctrl_glmer))
    if (!isSingular(fit_fb, tol = 1e-4)) {
      return(list(fit = fit_fb, used_fallback = TRUE))
    }
  }
  list(fit = fit, used_fallback = FALSE)
}

hh     <- read.csv(file.path(DATA_DIR, "hh_harmonised.csv"), stringsAsFactors = FALSE, na.strings = c("", "NA"))
cows   <- read.csv(file.path(DATA_DIR, "cows_harmonised.csv"), stringsAsFactors = FALSE, na.strings = c("", "NA"))
ici    <- read.csv(file.path(DATA_DIR, "ici_clean.csv"), stringsAsFactors = FALSE, na.strings = c("", "NA"))
afc    <- read.csv(file.path(DATA_DIR, "afc_clean.csv"), stringsAsFactors = FALSE, na.strings = c("", "NA"))
cycles <- read.csv(file.path(DATA_DIR, "cycles_harmonised.csv"), stringsAsFactors = FALSE, na.strings = c("", "NA"))
mcalv  <- read.csv(file.path(DATA_DIR, "calvings_monthly.csv"), stringsAsFactors = FALSE, na.strings = c("", "NA"))

set_factors <- function(d) {
  if ("breed" %in% names(d)) {
    d$breed <- factor(d$breed, levels = c(
      "Non Descriptive Cattle", "Graded Sahiwal", "Graded Gir", "Jersey X", "Holstein-Friesian X"
    ))
  }
  if ("district" %in% names(d)) {
    d$district <- factor(d$district, levels = c("Hooghly", "Purba Bardhaman"))
  }
  if ("gender_mf" %in% names(d)) {
    d$gender_mf <- factor(d$gender_mf, levels = c("Male", "Female"))
  }
  if ("parity_cat" %in% names(d)) {
    d$parity_cat <- factor(d$parity_cat, levels = c("P1", "P2", "P3", "P4+"))
  }
  if ("herd_size_cat" %in% names(d)) {
    d$herd_size_cat <- factor(d$herd_size_cat, levels = c("1_Single", "2_Two", "3plus_Multi", "0_NoCow"))
  }
  if ("conc_binary" %in% names(d)) {
    d$conc_binary <- factor(d$conc_binary, levels = c("Natural Insemination", "Artificial Insemination"))
  }
  if ("tentative_dob" %in% names(d)) {
    d$tentative_dob <- factor(d$tentative_dob, levels = c("False", "True"))
  }
  d
}

hh     <- set_factors(hh)
cows   <- set_factors(cows)
ici    <- set_factors(ici)
afc    <- set_factors(afc)
cycles <- set_factors(cycles)

all_or_tables <- list()
lrt_rows <- list()

cat("========================================================================\n")
cat("1. HOUSEHOLD SELECTION-BIAS MODELS (glmer: Milk-Recording Conversion)\n")
cat("========================================================================\n")

run_hh_glmer <- function(df_sub, label) {
  d <- subset(df_sub, is_active == 1 & !is.na(gender_mf) & !is.na(age_10yr) & n_cows_enrolled >= 1)
  d$herd_size_cat <- droplevels(d$herd_size_cat)
  f_full <- is_recorded ~ herd_size_cat + has_crossbred + gender_mf + age_10yr + district + (1 | ldc_code) + (1 | village_id)
  f_fb   <- is_recorded ~ herd_size_cat + has_crossbred + gender_mf + age_10yr + district + (1 | ldc_code)
  res <- fit_glmer_safe(f_full, f_fb, d)
  fit <- res$fit
  tbl <- extract_glmer_or(fit, label)
  cat(sprintf("\n[%s] n = %d active HHs (recorded = %d, %.1f%%) | fallback=%s | RE ICC=%.3f\n",
              label, nrow(d), sum(d$is_recorded), 100 * mean(d$is_recorded), res$used_fallback, tbl$re_icc[1]))
  print(tbl[, c("term", "aOR", "ci_low", "ci_hi", "p_value")], row.names = FALSE, digits = 3)
  f_lin <- update(formula(fit), . ~ . - herd_size_cat + n_cows_enrolled)
  fit_lin <- suppressMessages(glmer(f_lin, data = d, family = binomial, control = ctrl_glmer))
  tbl_lin <- extract_glmer_or(fit_lin, paste0(label, "_LinearHerd"))
  list(cat = tbl, lin = tbl_lin, fit = fit, data = d)
}

hh_op12  <- run_hh_glmer(subset(hh, in_op12 == 1),  "HH_Op12_Operational")
hh_any13 <- run_hh_glmer(subset(hh, in_any13 == 1), "HH_Any13_InclCDC18")
hh_all17 <- run_hh_glmer(hh,                         "HH_All17_RealLDCs")

all_or_tables[["hh_op12"]]      <- hh_op12$cat
all_or_tables[["hh_op12_lin"]]  <- hh_op12$lin
all_or_tables[["hh_any13"]]     <- hh_any13$cat
all_or_tables[["hh_all17"]]     <- hh_all17$cat

d_attr <- subset(hh, !is.na(gender_mf) & !is.na(age_10yr))
res_attr <- fit_glmer_safe(
  is_active ~ gender_mf + age_10yr + district + (1 | ldc_code) + (1 | village_id),
  is_active ~ gender_mf + age_10yr + district + (1 | ldc_code),
  d_attr
)
tbl_attr <- extract_glmer_or(res_attr$fit, "HH_Enrolment_Active_All17")
all_or_tables[["hh_attr"]] <- tbl_attr
cat("\n[HH_Enrolment_Active_All17] n =", nrow(d_attr), "\n")
print(tbl_attr[, c("term", "aOR", "ci_low", "ci_hi", "p_value")], row.names = FALSE, digits = 3)

cat("\n========================================================================\n")
cat("2. COW-LEVEL GENOMIC REFERENCE SELECTION-BIAS MODELS (glmer)\n")
cat("========================================================================\n")

run_cow_glmer <- function(df_sub, label) {
  d <- subset(df_sub, !is.na(gender_mf) & !is.na(age_10yr) & !is.na(breed) & n_cows_enrolled >= 1)
  d$herd_size_cat <- droplevels(d$herd_size_cat)
  f_full <- is_recorded ~ breed + parity_cat + herd_size_cat + gender_mf + age_10yr + district + (1 | ldc_code) + (1 | village_id)
  f_fb   <- is_recorded ~ breed + parity_cat + herd_size_cat + gender_mf + age_10yr + district + (1 | ldc_code)
  res <- fit_glmer_safe(f_full, f_fb, d)
  fit <- res$fit
  tbl <- extract_glmer_or(fit, label)
  fit_nob <- suppressMessages(glmer(update(formula(fit), . ~ . - breed), data = d, family = binomial, control = ctrl_glmer))
  an_b <- calc_lrt(fit_nob, fit)
  cat(sprintf("\n[%s] n = %d cows (recorded = %d, %.1f%%) | Breed LRT Chi2=%.2f (df=%d, p=%.3g)\n",
              label, nrow(d), sum(d$is_recorded), 100 * mean(d$is_recorded),
              an_b$Chisq[2], an_b$Df[2], an_b$`Pr(>Chisq)`[2]))
  print(tbl[, c("term", "aOR", "ci_low", "ci_hi", "p_value")], row.names = FALSE, digits = 3)
  list(tbl = tbl, lrt = data.frame(model = label, test = "Breed_LRT", chisq = an_b$Chisq[2], df = an_b$Df[2], p_value = an_b$`Pr(>Chisq)`[2]))
}

cow_op12  <- run_cow_glmer(subset(cows, in_op12 == 1),  "Cow_Op12_Operational")
cow_any13 <- run_cow_glmer(subset(cows, in_any13 == 1), "Cow_Any13_InclCDC18")
cow_all17 <- run_cow_glmer(cows,                         "Cow_All17_RealLDCs")

d_whh <- subset(cows, in_op12 == 1 & hh_is_recorded == 1 & !is.na(gender_mf) & !is.na(age_10yr))
res_whh <- fit_glmer_safe(
  is_recorded ~ breed + parity_cat + gender_mf + district + (1 | ldc_code) + (1 | householdid),
  is_recorded ~ breed + parity_cat + gender_mf + district + (1 | ldc_code),
  d_whh
)
tbl_whh <- extract_glmer_or(res_whh$fit, "Cow_WithinRecordedHH_Op12")

all_or_tables[["cow_op12"]]  <- cow_op12$tbl
all_or_tables[["cow_any13"]] <- cow_any13$tbl
all_or_tables[["cow_all17"]] <- cow_all17$tbl
all_or_tables[["cow_whh"]]   <- tbl_whh
lrt_rows[["cow_op12_b"]]  <- cow_op12$lrt
lrt_rows[["cow_any13_b"]] <- cow_any13$lrt
lrt_rows[["cow_all17_b"]] <- cow_all17$lrt

cat("\n========================================================================\n")
cat("3. AI UPTAKE MULTI-LEVEL MODEL (glmer, n ~ 6,440 cycles)\n")
cat("========================================================================\n")
d_ai <- subset(cycles, !is.na(conc_binary) & !is.na(gender_mf) & !is.na(age_10yr))
d_ai$ai_bin <- as.integer(d_ai$conc_binary == "Artificial Insemination")
res_ai <- fit_glmer_safe(
  ai_bin ~ breed + parity_cat + gender_mf + age_10yr + district + (1 | tehsil) + (1 | ldc_code) + (1 | householdid),
  ai_bin ~ breed + parity_cat + gender_mf + age_10yr + district + (1 | ldc_code) + (1 | householdid),
  d_ai
)
tbl_ai <- extract_glmer_or(res_ai$fit, "AI_Uptake_AllCycles")
all_or_tables[["ai_uptake"]] <- tbl_ai
fit_ai_nob <- suppressMessages(glmer(update(formula(res_ai$fit), . ~ . - breed), data = d_ai, family = binomial, control = ctrl_glmer))
an_ai_b <- calc_lrt(fit_ai_nob, res_ai$fit)
lrt_rows[["ai_breed"]] <- data.frame(model = "AI_Uptake_AllCycles", test = "Breed_LRT",
                                     chisq = an_ai_b$Chisq[2], df = an_ai_b$Df[2], p_value = an_ai_b$`Pr(>Chisq)`[2])
cat(sprintf("[AI_Uptake] n = %d cycles | Breed LRT Chi2=%.2f (p=%.3g)\n", nrow(d_ai), an_ai_b$Chisq[2], an_ai_b$`Pr(>Chisq)`[2]))
print(tbl_ai[, c("term", "aOR", "ci_low", "ci_hi", "p_value")], row.names = FALSE, digits = 3)

or_df <- do.call(rbind, all_or_tables)
write.csv(or_df, file.path(MOD_DIR, "Table_GLMER_Adjusted_ORs.csv"), row.names = FALSE)

cat("\n========================================================================\n")
cat("4. ADJUSTED REPRODUCTIVE MIXED MODELS (lmer: ICI & AFC)\n")
cat("========================================================================\n")

d_ici <- subset(ici, !is.na(conc_binary) & !is.na(gender_mf))
d_ici$breed <- relevel(d_ici$breed, ref = "Jersey X")
d_ici$parity_cat <- droplevels(d_ici$parity_cat)
m_ici_reml <- suppressMessages(lmer(
  ici_days ~ breed + conc_binary + parity_cat + district + gender_mf + (1 | ldc_code) + (1 | householdid),
  data = d_ici, REML = TRUE, control = ctrl_lmer
))
m_ici_ml <- suppressMessages(update(m_ici_reml, REML = FALSE))
an_ici_b <- anova(suppressMessages(update(m_ici_ml, . ~ . - breed)), m_ici_ml)
an_ici_c <- anova(suppressMessages(update(m_ici_ml, . ~ . - conc_binary)), m_ici_ml)
tbl_ici  <- extract_lmer_fe(m_ici_reml, "LMER_ICI_Days")
lrt_rows[["ici_breed"]] <- data.frame(model = "LMER_ICI_Days", test = "Breed_LRT", chisq = an_ici_b$Chisq[2], df = an_ici_b$Df[2], p_value = an_ici_b$`Pr(>Chisq)`[2])
lrt_rows[["ici_conc"]]  <- data.frame(model = "LMER_ICI_Days", test = "Conception_LRT", chisq = an_ici_c$Chisq[2], df = an_ici_c$Df[2], p_value = an_ici_c$`Pr(>Chisq)`[2])
cat(sprintf("\n[LMER_ICI_Days] n = %d | Breed LRT Chi2=%.2f (p=%.3g) | AI vs Nat LRT Chi2=%.2f (p=%.3g)\n",
            nrow(d_ici), an_ici_b$Chisq[2], an_ici_b$`Pr(>Chisq)`[2], an_ici_c$Chisq[2], an_ici_c$`Pr(>Chisq)`[2]))
print(tbl_ici[, c("term", "estimate", "se", "t_value", "p_wald")], row.names = FALSE, digits = 3)

d_afc <- subset(afc, !is.na(conc_binary) & !is.na(gender_mf))
d_afc$breed <- relevel(d_afc$breed, ref = "Jersey X")
m_afc_reml <- suppressMessages(lmer(
  afc_mo ~ breed + tentative_dob + conc_binary + district + gender_mf + (1 | ldc_code) + (1 | householdid),
  data = d_afc, REML = TRUE, control = ctrl_lmer
))
m_afc_ml <- suppressMessages(update(m_afc_reml, REML = FALSE))
an_afc_b <- anova(suppressMessages(update(m_afc_ml, . ~ . - breed)), m_afc_ml)
an_afc_t <- anova(suppressMessages(update(m_afc_ml, . ~ . - tentative_dob)), m_afc_ml)
tbl_afc  <- extract_lmer_fe(m_afc_reml, "LMER_AFC_Months")
lrt_rows[["afc_breed"]] <- data.frame(model = "LMER_AFC_Months", test = "Breed_LRT", chisq = an_afc_b$Chisq[2], df = an_afc_b$Df[2], p_value = an_afc_b$`Pr(>Chisq)`[2])
lrt_rows[["afc_tent"]]  <- data.frame(model = "LMER_AFC_Months", test = "TentativeDOB_LRT", chisq = an_afc_t$Chisq[2], df = an_afc_t$Df[2], p_value = an_afc_t$`Pr(>Chisq)`[2])
cat(sprintf("\n[LMER_AFC_Months] n = %d | Breed LRT Chi2=%.2f (p=%.3g) | Tentative DOB LRT Chi2=%.2f (p=%.3g)\n",
            nrow(d_afc), an_afc_b$Chisq[2], an_afc_b$`Pr(>Chisq)`[2], an_afc_t$Chisq[2], an_afc_t$`Pr(>Chisq)`[2]))
print(tbl_afc[, c("term", "estimate", "se", "t_value", "p_wald")], row.names = FALSE, digits = 3)

write.csv(rbind(tbl_ici, tbl_afc), file.path(MOD_DIR, "Table_LMER_ICI_AFC.csv"), row.names = FALSE)

cat("\n========================================================================\n")
cat("5. BIMODAL 2-HARMONIC POISSON CALVING SEASONALITY MODELS\n")
cat("========================================================================\n")

seas_summary <- list()
seas_preds   <- list()

groups <- unique(mcalv[, c("group_type", "group_name")])
for (i in seq_len(nrow(groups))) {
  gt <- groups$group_type[i]
  gn <- groups$group_name[i]
  sub <- subset(mcalv, group_type == gt & group_name == gn)
  sub <- sub[order(sub$calv_month), ]
  sub$ang <- 2 * pi * (sub$calv_month - 1) / 12
  sub$c1 <- cos(sub$ang);     sub$s1 <- sin(sub$ang)
  sub$c2 <- cos(2 * sub$ang); sub$s2 <- sin(2 * sub$ang)

  m0 <- glm(n_calvings ~ 1, family = poisson, data = sub)
  m1 <- glm(n_calvings ~ c1 + s1, family = poisson, data = sub)
  m2 <- glm(n_calvings ~ c1 + s1 + c2 + s2, family = poisson, data = sub)

  a1 <- anova(m0, m1, test = "Chisq")
  a2 <- anova(m1, m2, test = "Chisq")
  a02 <- anova(m0, m2, test = "Chisq")
  m1q <- glm(n_calvings ~ c1 + s1, family = quasipoisson, data = sub)
  m2q <- glm(n_calvings ~ c1 + s1 + c2 + s2, family = quasipoisson, data = sub)
  aq2 <- anova(m1q, m2q, test = "F")

  dev_exp_h1 <- 100 * (1 - deviance(m1) / deviance(m0))
  dev_exp_h2 <- 100 * (1 - deviance(m2) / deviance(m0))

  grid_m <- seq(1, 12.9, by = 0.1)
  ang_g  <- 2 * pi * (grid_m - 1) / 12
  nd <- data.frame(calv_month = grid_m, c1 = cos(ang_g), s1 = sin(ang_g), c2 = cos(2 * ang_g), s2 = sin(2 * ang_g))
  nd$pred_h1 <- predict(m1, newdata = nd, type = "response")
  nd$pred_h2 <- predict(m2, newdata = nd, type = "response")
  nd$group_type <- gt
  nd$group_name <- gn
  seas_preds[[i]] <- nd[, c("group_type", "group_name", "calv_month", "pred_h1", "pred_h2")]

  obs_peak_m <- sub$calv_month[which.max(sub$n_calvings)]
  seas_summary[[i]] <- data.frame(
    group_type      = gt,
    group_name      = gn,
    n_total         = sum(sub$n_calvings),
    dev_exp_h1_pct  = round(dev_exp_h1, 1),
    dev_exp_h2_pct  = round(dev_exp_h2, 1),
    lrt_h1_vs_null  = round(a1$Deviance[2], 2),
    p_h1_vs_null    = a1$`Pr(>Chi)`[2],
    lrt_h2_vs_h1    = round(a2$Deviance[2], 2),
    p_h2_vs_h1      = a2$`Pr(>Chi)`[2],
    quasi_F_h2      = round(aq2$F[2], 2),
    quasi_p_h2      = aq2$`Pr(>F)`[2],
    p_h2_vs_null    = a02$`Pr(>Chi)`[2],
    obs_peak_month  = obs_peak_m,
    stringsAsFactors = FALSE
  )
}

seas_df <- do.call(rbind, seas_summary)
write.csv(seas_df, file.path(MOD_DIR, "Table_Bimodal_Seasonality_Harmonic.csv"), row.names = FALSE)
write.csv(do.call(rbind, seas_preds), file.path(MOD_DIR, "Seasonality_Fitted_Curves.csv"), row.names = FALSE)
write.csv(do.call(rbind, lrt_rows), file.path(MOD_DIR, "Table_Key_LRT_Tests.csv"), row.names = FALSE)

print(seas_df[, c("group_type", "group_name", "n_total", "dev_exp_h1_pct", "dev_exp_h2_pct", "lrt_h2_vs_h1", "p_h2_vs_h1", "quasi_p_h2")],
      row.names = FALSE, digits = 3)
cat("\n[DONE] All R::lme4 and bimodal seasonality results exported to:", MOD_DIR, "\n")
