suppressPackageStartupMessages({
  library(data.table)
  library(lme4)
  library(MCMCglmm)
})

set.seed(2026)
work <- file.path(Sys.getenv("HOME"), "pbgsbs_gs", "231226")
out_dir <- file.path(work, "06_R_models")
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)

td <- fread(file.path(work, "02_clean_inputs", "pheno_td.csv"))
td[, `:=`(
  animalid    = as.factor(animalid),
  householdid = as.factor(householdid),
  village     = as.factor(village),
  district    = as.factor(district),
  breed_clean = relevel(as.factor(breed_clean), ref = "Non_Descriptive_Cattle"),
  parity_grp  = as.factor(parity_grp),
  cg_ldc_ym   = as.factor(cg_ldc_ym),
  suckling    = as.factor(suckling),
  mastitis    = as.factor(mastitis)
)]

fixed_terms <- c("breed_clean", "parity_grp", "cg_ldc_ym")
if (uniqueN(td$suckling) >= 2) fixed_terms <- c(fixed_terms, "suckling")
if (uniqueN(td$mastitis) >= 2) fixed_terms <- c(fixed_terms, "mastitis")
fixed_terms <- c(fixed_terms, "leg1", "leg2", "leg3")
f_fixed <- paste("yield_kg ~", paste(fixed_terms, collapse = " + "))

# 1. KEY FIXED-EFFECT BLUEs (Reference = Non_Descriptive_Cattle, Parity 1)
fit_base <- lmer(as.formula(paste(f_fixed, "+ (1 | animalid) + (1 | householdid)")), data = td, REML = TRUE)
fix_all  <- as.data.table(summary(fit_base)$coefficients, keep.rownames = "effect")
key_fix  <- fix_all[grepl("^\\(Intercept\\)|breed_clean|parity_grp|suckling|mastitis|leg[1-3]", effect)]
cat("\n=== 1. KEY FIXED-EFFECT BLUEs (TDMY kg/day, Ref = Non_Descriptive_Cattle, P1) ===\n")
print(key_fix)
fwrite(key_fix, file.path(out_dir, "key_fixed_effects_blues.csv"))

# 2. 4-LEVEL HIERARCHICAL SPATIAL-GENETIC VARIANCE DECOMPOSITION (Village + Household + Cow + Residual)
cat("\n=== 2. 4-LEVEL SPATIAL-GENETIC VARIANCE PARTITIONING (Village / Household / Cow / Residual) ===\n")
fit_spat <- lmer(as.formula(paste(f_fixed, "+ (1 | village) + (1 | householdid) + (1 | animalid)")),
                 data = td, REML = TRUE)
vc_sp <- as.data.table(as.data.frame(VarCorr(fit_spat))[, c("grp", "vcov", "sdcor")])
vc_sp[, prop_total := vcov / sum(vcov)]
print(vc_sp)
fwrite(vc_sp, file.path(out_dir, "spatial_4level_varcomp.csv"))

# 3. BREED-STRATIFIED VARIANCE PARTITIONING
cat("\n=== 3. BREED-STRATIFIED VARIANCE COMPONENTS & REPEATABILITY ===\n")
brd_rows <- list()
for (b in levels(td$breed_clean)) {
  sub <- droplevels(td[breed_clean == b])
  if (nrow(sub) < 80 || uniqueN(sub$animalid) < 40) next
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

# 4. DISTRICT x BREED (G x E) INTERACTION TEST (Purba Bardhaman vs Hooghly)
cat("\n=== 4. DISTRICT x BREED (G x E) INTERACTION TEST ===\n")
m_add <- lmer(yield_kg ~ breed_clean + district + parity_grp + leg1 + leg2 + leg3 + (1 | animalid) + (1 | householdid),
              data = td, REML = FALSE)
m_gxe <- lmer(yield_kg ~ breed_clean * district + parity_grp + leg1 + leg2 + leg3 + (1 | animalid) + (1 | householdid),
              data = td, REML = FALSE)
gxe_lrt <- as.data.table(anova(m_add, m_gxe), keep.rownames = "model")
print(gxe_lrt)
fwrite(gxe_lrt, file.path(out_dir, "district_x_breed_gxe_lrt.csv"))

gxe_means <- td[, .(n_rec = .N, n_cows = uniqueN(animalid), mean_tdmy = mean(yield_kg), sd_tdmy = sd(yield_kg)),
                by = .(district, breed_clean)][order(breed_clean, district)]
print(gxe_means)
fwrite(gxe_means, file.path(out_dir, "district_x_breed_means.csv"))

# 5. ENGINE #6: BAYESIAN GIBBS MCMC (R::MCMCglmm) ON IDENTICAL 3,376-RECORD MODEL
cat("\n>>> 5. Running Engine #6: Bayesian MCMC (R::MCMCglmm, 15,000 iter, 3,000 burn-in, thin 10)...\n")
prior_td <- list(
  R = list(V = 1, nu = 0.002),
  G = list(G1 = list(V = 1, nu = 0.002), G2 = list(V = 1, nu = 0.002))
)
fit_mcmc <- MCMCglmm(
  fixed = as.formula(f_fixed),
  random = ~ animalid + householdid,
  family = "gaussian",
  prior = prior_td,
  data = as.data.frame(td),
  nitt = 15000, burnin = 3000, thin = 10,
  pr = TRUE, verbose = FALSE
)

vcv <- fit_mcmc$VCV
v_cow_m <- vcv[, "animalid"]
v_hh_m  <- vcv[, "householdid"]
v_res_m <- vcv[, "units"]
v_tot_m <- v_cow_m + v_hh_m + v_res_m
rep_m   <- v_cow_m / v_tot_m
icc_m   <- v_hh_m  / v_tot_m
wrep_m  <- v_cow_m / (v_cow_m + v_res_m)

summ_chain <- function(x, nm) {
  h <- HPDinterval(as.mcmc(x), prob = 0.95)
  data.table(parameter = nm, post_mean = mean(x), post_sd = sd(x),
             HPD_low95 = as.numeric(h[1]), HPD_high95 = as.numeric(h[2]))
}
mcmc_summary <- rbindlist(list(
  summ_chain(v_cow_m, "var_cow"),
  summ_chain(v_hh_m,  "var_hh"),
  summ_chain(v_res_m, "var_res"),
  summ_chain(rep_m,   "repeatability_cow"),
  summ_chain(icc_m,   "icc_household"),
  summ_chain(wrep_m,  "repeatability_within_hh")
))
cat("\n=== BAYESIAN MCMCglmm POSTERIOR SUMMARY & 95% HPD CREDIBLE INTERVALS ===\n")
print(mcmc_summary)
fwrite(mcmc_summary, file.path(out_dir, "mcmcglmm_posterior_summary.csv"))

# Extract posterior mean Cow BLUPs from MCMCglmm
sol_cols <- grep("^animalid\\.", colnames(fit_mcmc$Sol), value = TRUE)
mcmc_blups <- data.table(
  animalid = sub("^animalid\\.", "", sol_cols),
  blup_mcmcglmm = colMeans(fit_mcmc$Sol[, sol_cols, drop = FALSE]),
  sd_mcmcglmm   = apply(fit_mcmc$Sol[, sol_cols, drop = FALSE], 2, sd)
)
fwrite(mcmc_blups, file.path(out_dir, "mcmcglmm_cow_blups.csv"))

# 6. IDENTIFIABLE LONGITUDINAL RANDOM REGRESSION MODEL (RRM: 810 REPEATED COWS, 1,646 RECORDS)
cat("\n>>> 6. Fitting Identifiable Longitudinal RRM in R::lme4 (n=1,646 records, 810 repeated cows)...\n")
td_rrm <- fread(file.path(work, "02_clean_inputs", "pheno_td_rrm_longitudinal.csv"))
td_rrm[, `:=`(
  animalid = as.factor(animalid), householdid = as.factor(householdid),
  breed_clean = as.factor(breed_clean), parity_grp = as.factor(parity_grp),
  cg_ldc_ym = as.factor(cg_ldc_ym), suckling = as.factor(suckling), mastitis = as.factor(mastitis)
)]
rrm_fix <- c("breed_clean", "parity_grp", "cg_ldc_ym")
if (uniqueN(td_rrm$suckling) >= 2) rrm_fix <- c(rrm_fix, "suckling")
if (uniqueN(td_rrm$mastitis) >= 2) rrm_fix <- c(rrm_fix, "mastitis")
rrm_fix <- c(rrm_fix, "leg1", "leg2", "leg3")
f_rrm_fix <- paste("yield_kg ~", paste(rrm_fix, collapse = " + "))

fit_rrm <- lmer(
  as.formula(paste(f_rrm_fix, "+ (1 + leg1 | animalid) + (1 | householdid)")),
  data = td_rrm, REML = TRUE,
  control = lmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 1e5), check.nobs.vs.nRE = "warning")
)
vc_rrm <- as.data.frame(VarCorr(fit_rrm))
print(vc_rrm[, c("grp", "var1", "var2", "vcov", "sdcor")])
fwrite(vc_rrm[, c("grp", "var1", "var2", "vcov", "sdcor")], file.path(out_dir, "lme4_rrm_varcomp.csv"))

re_rrm <- ranef(fit_rrm)$animalid
fwrite(data.table(animalid = rownames(re_rrm),
                  rrm_int_lme4 = re_rrm[, "(Intercept)"],
                  rrm_slope_lme4 = re_rrm[, "leg1"]),
       file.path(out_dir, "lme4_rrm_cow_blups.csv"))

# LRT comparing Repeatability vs RRM on the identical 1,646-record longitudinal cohort
m_rep_ml <- lmer(as.formula(paste(f_rrm_fix, "+ (1 | animalid) + (1 | householdid)")), data = td_rrm, REML = FALSE)
m_rrm_ml <- lmer(as.formula(paste(f_rrm_fix, "+ (1 + leg1 | animalid) + (1 | householdid)")), data = td_rrm, REML = FALSE,
                 control = lmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 1e5), check.nobs.vs.nRE = "warning"))
lrt_rrm <- as.data.table(anova(m_rep_ml, m_rrm_ml), keep.rownames = "model")
cat("\n=== LRT: REPEATABILITY vs RRM ON LONGITUDINAL COHORT ===\n")
print(lrt_rrm)
fwrite(lrt_rrm, file.path(out_dir, "lrt_repeatability_vs_rrm.csv"))

# 7. BIVARIATE MORNING vs EVENING MILK YIELD (R::MCMCglmm) FOR AM/PM RECORDING EFFICIENCY
cat("\n>>> 7. Fitting Bivariate Morning vs Evening Milk Yield Model (R::MCMCglmm)...\n")
ampm <- fread(file.path(work, "02_clean_inputs", "pheno_ampm.csv"))
ampm[, `:=`(animalid = as.factor(animalid), householdid = as.factor(householdid),
            breed_clean = as.factor(breed_clean), parity_grp = as.factor(parity_grp),
            cg_ldc_ym = as.factor(cg_ldc_ym))]
prior_bi <- list(
  R = list(V = diag(2) * 0.3, nu = 1.002),
  G = list(G1 = list(V = diag(2) * 0.6, nu = 1.002),
           G2 = list(V = diag(2) * 0.6, nu = 1.002))
)
fit_bi <- MCMCglmm(
  fixed  = cbind(am_l, pm_l) ~ trait - 1 + trait:(breed_clean + parity_grp + cg_ldc_ym + leg1 + leg2 + leg3),
  random = ~ us(trait):animalid + us(trait):householdid,
  rcov   = ~ us(trait):units,
  family = c("gaussian", "gaussian"),
  prior  = prior_bi,
  data   = as.data.frame(ampm),
  nitt = 10000, burnin = 2500, thin = 10,
  verbose = FALSE
)
bv <- fit_bi$VCV
rcow <- bv[, "traitam_l:traitpm_l.animalid"] / sqrt(bv[, "traitam_l:traitam_l.animalid"] * bv[, "traitpm_l:traitpm_l.animalid"])
rhh  <- bv[, "traitam_l:traitpm_l.householdid"] / sqrt(bv[, "traitam_l:traitam_l.householdid"] * bv[, "traitpm_l:traitpm_l.householdid"])
rres <- bv[, "traitam_l:traitpm_l.units"] / sqrt(bv[, "traitam_l:traitam_l.units"] * bv[, "traitpm_l:traitpm_l.units"])

bi_summary <- rbindlist(list(
  summ_chain(rcow, "corr_cow_AM_PM"),
  summ_chain(rhh,  "corr_hh_AM_PM"),
  summ_chain(rres, "corr_res_AM_PM")
))
cat("\n=== BIVARIATE AM vs PM CORRELATIONS (R::MCMCglmm) ===\n")
print(bi_summary)
fwrite(bi_summary, file.path(out_dir, "mcmcglmm_bivariate_ampm.csv"))
