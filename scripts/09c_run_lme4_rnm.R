suppressPackageStartupMessages({
  library(data.table)
  library(lme4)
})

rnm_dir <- file.path(Sys.getenv("HOME"), "pbgsbs_gs", "231226", "10_heat_tolerance_rnm")
df <- fread(file.path(rnm_dir, "pheno_rnm_longitudinal.csv"))

# Read fixed_cat list directly from rnm_spec.json via lightweight regex (avoids extra jsonlite dependency)
spec_txt <- paste(readLines(file.path(rnm_dir, "rnm_spec.json"), warn = FALSE), collapse = "\n")
cat_block <- sub('.*"fixed_cat"\\s*:\\s*\\[([^]]+)\\].*', '\\1', spec_txt)
fixed_cat <- gsub('["[:space:]]', '', strsplit(cat_block, ",")[[1]])
fixed_cat <- fixed_cat[nzchar(fixed_cat)]

for (cc in c("animalid", "householdid", fixed_cat)) {
  df[[cc]] <- as.factor(df[[cc]])
}

run_one_rnm <- function(tag, env_col) {
  if (!dir.exists(file.path(rnm_dir, paste0("b90_", tag)))) return(NULL)
  cat(sprintf("\n>>> Fitting R::lme4 Heat-Tolerance RNM [%s] (env=%s)...\n", tag, env_col))

  f_fix  <- paste("yield_kg ~", paste(c(fixed_cat, "leg1", "leg2", "leg3", env_col), collapse = " + "))
  f_rep  <- as.formula(paste(f_fix, "+ (1 | animalid) + (1 | householdid)"))
  f_rnm  <- as.formula(paste(f_fix, sprintf("+ (1 + %s | animalid) + (1 | householdid)", env_col)))

  ctrl <- lmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 1e5), check.nobs.vs.nRE = "warning")
  fit_rnm <- lmer(f_rnm, data = df, REML = TRUE, control = ctrl)
  cat(sprintf("Singular fit check [%s]: %s\n", tag, isSingular(fit_rnm)))

  vc <- as.data.frame(VarCorr(fit_rnm))
  print(vc[, c("grp", "var1", "var2", "vcov", "sdcor")])
  fwrite(vc[, c("grp", "var1", "var2", "vcov", "sdcor")],
         file.path(rnm_dir, sprintf("lme4_rnm_%s_varcomp.csv", tag)))

  # Fixed slope estimate for environmental gradient
  fe <- as.data.table(summary(fit_rnm)$coefficients, keep.rownames = "effect")
  fwrite(fe, file.path(rnm_dir, sprintf("lme4_rnm_%s_fixed.csv", tag)))

  # Cow Intercept & Thermal-Sensitivity Slope BLUPs
  re <- ranef(fit_rnm)$animalid
  fwrite(data.table(
    animalid = rownames(re),
    int_lme4 = re[, "(Intercept)"],
    slope_lme4 = re[, env_col]
  ), file.path(rnm_dir, sprintf("lme4_rnm_%s_blups.csv", tag)))

  # Likelihood Ratio Test: Constant Repeatability vs Heat-Tolerance RNM (ML refit)
  m0 <- lmer(f_rep, data = df, REML = FALSE, control = ctrl)
  m1 <- lmer(f_rnm, data = df, REML = FALSE, control = ctrl)
  lrt <- as.data.table(anova(m0, m1), keep.rownames = "model")
  cat(sprintf("=== LRT [%s]: Constant Environment vs Heat-Tolerance RNM ===\n", tag))
  print(lrt)
  fwrite(lrt, file.path(rnm_dir, sprintf("lrt_rnm_%s.csv", tag)))
}

run_one_rnm("thi_z", "thi_z")
run_one_rnm("heat_load", "heat_load")
