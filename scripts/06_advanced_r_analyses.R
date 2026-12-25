suppressPackageStartupMessages({
  library(data.table)
  library(lme4)
  library(sommer)
})

work <- file.path(Sys.getenv("HOME"), "pbgsbs_gs", "231226")
out_dir <- file.path(work, "06_R_models")
td <- fread(file.path(work, "02_clean_inputs", "pheno_td.csv"))

td[, `:=`(
  animalid    = as.factor(animalid),
  householdid = as.factor(householdid),
  breed_clean = as.factor(breed_clean),
  parity_grp  = as.factor(parity_grp),
  cg_ldc_ym   = as.factor(cg_ldc_ym),
  suckling    = as.factor(suckling),
  mastitis    = as.factor(mastitis),
  district    = as.factor(district)
)]

fixed_terms <- c("breed_clean", "parity_grp", "cg_ldc_ym")
if (uniqueN(td$suckling) >= 2) fixed_terms <- c(fixed_terms, "suckling")
if (uniqueN(td$mastitis) >= 2) fixed_terms <- c(fixed_terms, "mastitis")
fixed_terms <- c(fixed_terms, "leg1", "leg2", "leg3")
f_fixed <- paste("yield_kg ~", paste(fixed_terms, collapse = " + "))

# 1. Exact sommer v4.4+ variance component extraction via fit_som$theta
cat(">>> Extracting exact R::sommer variance components...\n")
som_args <- list(fixed = as.formula(f_fixed), random = ~ animalid + householdid, rcov = ~ units, data = td)
if ("dateWarning" %in% names(formals(mmes))) som_args$dateWarning <- FALSE
fit_som <- do.call(mmes, som_args)

theta_vals <- sapply(fit_som$theta, function(m) as.numeric(m)[1])
names(theta_vals) <- names(fit_som$theta)
v_cow_som <- theta_vals[grep("animalid", names(theta_vals))[1]]
v_hh_som  <- theta_vals[grep("householdid", names(theta_vals))[1]]
v_res_som <- theta_vals[grep("units", names(theta_vals))[1]]

r_vc <- fread(file.path(out_dir, "r_variance_components.csv"))
r_vc[software == "R_sommer_REML", `:=`(
  var_cow = v_cow_som, var_hh = v_hh_som, var_res = v_res_som,
  var_total = v_cow_som + v_hh_som + v_res_som,
  rep_cow = v_cow_som / (v_cow_som + v_hh_som + v_res_som),
  icc_hh  = v_hh_som / (v_cow_som + v_hh_som + v_res_som),
  rep_within_hh = v_cow_som / (v_cow_som + v_res_som)
)]
fwrite(r_vc, file.path(out_dir, "r_variance_components.csv"))
print(r_vc)

# 2. Random Regression Model (RRM: Intercept + Linear Legendre Persistency) in R::lme4
cat("\n>>> Fitting Random Regression Model (Intercept + Linear DIM Persistency) in R::lme4...\n")
fit_rrm <- lmer(as.formula(paste(f_fixed, "+ (1 + leg1 | animalid) + (1 | householdid)")),
                data = td, REML = TRUE,
                control = lmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 1e5)))

vc_rrm <- as.data.frame(VarCorr(fit_rrm))
print(vc_rrm[, c("grp", "var1", "var2", "vcov", "sdcor")])
fwrite(vc_rrm[, c("grp", "var1", "var2", "vcov", "sdcor")],
       file.path(out_dir, "lme4_rrm_varcomp.csv"))

re_rrm <- ranef(fit_rrm)$animalid
fwrite(data.table(animalid = rownames(re_rrm),
                  rrm_int_lme4 = re_rrm[, "(Intercept)"],
                  rrm_slope_lme4 = re_rrm[, "leg1"]),
       file.path(out_dir, "lme4_rrm_cow_blups.csv"))

# Likelihood Ratio Test: RRM vs Repeatability Model (ML refit)
fit_rep_ml <- lmer(as.formula(paste(f_fixed, "+ (1 | animalid) + (1 | householdid)")), data = td, REML = FALSE)
fit_rrm_ml <- lmer(as.formula(paste(f_fixed, "+ (1 + leg1 | animalid) + (1 | householdid)")), data = td, REML = FALSE)
lrt_rrm <- as.data.table(anova(fit_rep_ml, fit_rrm_ml), keep.rownames = "model")
cat("\n=== LIKELIHOOD RATIO TEST: REPEATABILITY vs RANDOM REGRESSION (PERSISTENCY) ===\n")
print(lrt_rrm)
fwrite(lrt_rrm, file.path(out_dir, "lrt_repeatability_vs_rrm.csv"))

# 3. Breed-Stratified Variance Partitioning (Heteroskedasticity across genetic groups)
cat("\n=== BREED-STRATIFIED VARIANCE COMPONENTS & REPEATABILITY ===\n")
brd_rows <- list()
for (b in levels(td$breed_clean)) {
  sub <- droplevels(td[breed_clean == b])
  if (nrow(sub) < 80 || uniqueN(sub$animalid) < 40) next
  # Simpler fixed set when subset is small
  f_b <- "yield_kg ~ parity_grp + leg1 + leg2 + leg3 + (1 | animalid) + (1 | householdid)"
  if (uniqueN(sub$cg_ldc_ym) >= 2 && nrow(sub) >= 150) {
    f_b <- "yield_kg ~ parity_grp + cg_ldc_ym + leg1 + leg2 + leg3 + (1 | animalid) + (1 | householdid)"
  }
  m_b <- tryCatch(lmer(as.formula(f_b), data = sub, REML = TRUE), error = function(e) NULL)
  if (is.null(m_b)) next
  vc_b <- as.data.frame(VarCorr(m_b))
  vcow <- vc_b$vcov[vc_b$grp == "animalid"]
  vhh  <- vc_b$vcov[vc_b$grp == "householdid"]
  vres <- vc_b$vcov[vc_b$grp == "Residual"]
  vtot <- vcow + vhh + vres
  brd_rows[[b]] <- data.table(
    breed = b, n_rec = nrow(sub), n_cows = uniqueN(sub$animalid),
    n_rep_cows = sum(table(sub$animalid) >= 2),
    var_cow = vcow, var_hh = vhh, var_res = vres, var_total = vtot,
    rep_cow = vcow / vtot, icc_hh = vhh / vtot, rep_within_hh = vcow / (vcow + vres)
  )
}
brd_vc <- rbindlist(brd_rows)
print(brd_vc)
fwrite(brd_vc, file.path(out_dir, "breed_stratified_varcomp.csv"))

# 4. District x Breed (G x E) Interaction Test (Purba Bardhaman vs Hooghly)
cat("\n=== DISTRICT x BREED (G x E) INTERACTION TEST ===\n")
m_add <- lmer(yield_kg ~ breed_clean + district + parity_grp + leg1 + leg2 + leg3 + (1 | animalid) + (1 | householdid),
              data = td, REML = FALSE)
m_gxe <- lmer(yield_kg ~ breed_clean * district + parity_grp + leg1 + leg2 + leg3 + (1 | animalid) + (1 | householdid),
              data = td, REML = FALSE)
gxe_lrt <- as.data.table(anova(m_add, m_gxe), keep.rownames = "model")
print(gxe_lrt)
fwrite(gxe_lrt, file.path(out_dir, "district_x_breed_gxe_lrt.csv"))

# 5. Clean Summary of Key Fixed-Effect BLUEs (Breed, Parity, Suckling, Mastitis)
fix_td <- fread(file.path(out_dir, "lme4_tdmy_fixed_effects.csv"))
key_fix <- fix_td[grepl("^(Intercept)|breed_clean|parity_grp|suckling|mastitis|leg[1-3]", effect)]
cat("\n=== KEY FIXED-EFFECT BLUEs FOR TDMY (kg/day, R::lme4 REML) ===\n")
print(key_fix)
fwrite(key_fix, file.path(out_dir, "key_fixed_effects_blues.csv"))
