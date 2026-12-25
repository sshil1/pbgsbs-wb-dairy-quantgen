suppressPackageStartupMessages({
  library(data.table)
  library(lme4)
  library(nlme)
})

work <- file.path(Sys.getenv("HOME"), "pbgsbs_gs", "231226")
env_file <- file.path(work, "09_nasa_power_env", "pheno_td_with_nasa_power.csv")
out_dir  <- file.path(work, "08_comparison")
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)

td <- fread(env_file)
td[, rec_dt := as.Date(rec_dt)]
td[, `:=`(
  animalid    = as.factor(animalid),
  householdid = as.factor(householdid),
  breed_clean = as.factor(breed_clean),
  parity_grp  = as.factor(parity_grp),
  cg_ldc_ym   = as.factor(cg_ldc_ym),
  suckling    = as.factor(suckling),
  mastitis    = as.factor(mastitis)
)]

fixed_terms <- c("breed_clean", "parity_grp", "cg_ldc_ym")
if (uniqueN(td$suckling) >= 2) fixed_terms <- c(fixed_terms, "suckling")
if (uniqueN(td$mastitis) >= 2) fixed_terms <- c(fixed_terms, "mastitis")
fixed_terms <- c(fixed_terms, "leg1", "leg2", "leg3")
f_fixed <- as.formula(paste("yield_kg ~", paste(fixed_terms, collapse = " + ")))

# ==============================================================================
# 1. HETEROGENEOUS BREED RESIDUAL VARIANCE MODEL (nlme::varIdent vs Homoscedastic)
# ==============================================================================
cat("=== 1. HETEROGENEOUS BREED RESIDUAL VARIANCE MODEL (R::nlme::varIdent) ===\n")
ctrl <- lmeControl(opt = "optim", maxIter = 200, msMaxIter = 200)

fit_hom <- lme(f_fixed, random = ~ 1 | householdid/animalid,
               data = td, method = "REML", control = ctrl)
fit_het <- lme(f_fixed, random = ~ 1 | householdid/animalid,
               weights = varIdent(form = ~ 1 | breed_clean),
               data = td, method = "REML", control = ctrl)

lrt_het <- as.data.table(anova(fit_hom, fit_het))
print(lrt_het[, .(Model, df, AIC, BIC, logLik, L.Ratio, `p-value`)])
fwrite(lrt_het, file.path(out_dir, "15_heterogeneous_breed_variance_lrt.csv"))

# Extract breed-specific residual variances
sigma_base <- fit_het$sigma
w_mult <- c(1.0, coef(fit_het$modelStruct$varStruct, unconstrained = FALSE))
names(w_mult)[1] <- setdiff(levels(td$breed_clean), names(w_mult)[-1])[1]
het_sd_tab <- data.table(
  breed = names(w_mult),
  sd_multiplier = as.numeric(w_mult),
  residual_sd_kg = as.numeric(w_mult) * sigma_base,
  residual_var_kg2 = (as.numeric(w_mult) * sigma_base)^2
)[order(residual_var_kg2)]
cat("\nBreed-Specific Residual Variances (Heterogeneous Model):\n")
print(het_sd_tab)
fwrite(het_sd_tab, file.path(out_dir, "16_breed_specific_residual_variances.csv"))

# Check Cow BLUP rank concordance (Homoscedastic vs Heterogeneous)
re_hom <- ranef(fit_hom)$animalid
re_het <- ranef(fit_het)$animalid
bl_comp <- merge(
  data.table(animalid = sub("^[^/]+/", "", rownames(re_hom)), blup_hom = re_hom[, 1]),
  data.table(animalid = sub("^[^/]+/", "", rownames(re_het)), blup_het = re_het[, 1]),
  by = "animalid"
)
k10 <- ceiling(nrow(bl_comp) * 0.10)
ov10 <- 100 * length(intersect(bl_comp[order(-blup_hom)][1:k10, animalid],
                               bl_comp[order(-blup_het)][1:k10, animalid])) / k10
cat(sprintf("\nHomoscedastic vs Heterogeneous Cow BLUP Concordance (n=%d): Pearson r=%.5f | Spearman rho=%.5f | Top 10%% overlap=%.2f%%\n",
            nrow(bl_comp), cor(bl_comp$blup_hom, bl_comp$blup_het),
            cor(bl_comp$blup_hom, bl_comp$blup_het, method = "spearman"), ov10))

# ==============================================================================
# 2. GLOBAL MORAN'S I SPATIAL AUTOCORRELATION (HAVERSINE INVERSE-DISTANCE WEIGHTS)
# ==============================================================================
cat("\n=== 2. GLOBAL MORAN'S I SPATIAL AUTOCORRELATION (78 STUDY VILLAGES) ===\n")
td[, resid_adj := resid(fit_hom, level = 0)]   # Residuals after fixed effects (LDC x YM, breed, DIM)
td[, resid_full := resid(fit_hom, level = 2)]  # Residuals after Household + Cow random effects

v_geo <- td[!is.na(lat) & !is.na(lon) & lat >= 21 & lat <= 27 & lon >= 85 & lon <= 90,
            .(lat = median(lat), lon = median(lon),
              n_rec = .N,
              raw_tdmy = mean(yield_kg),
              adj_resid_fe = mean(resid_adj),
              adj_resid_full = mean(resid_full)),
            by = village]

# Haversine distance matrix (km)
haversine_km <- function(lat1, lon1, lat2, lon2) {
  r <- 6371.0
  dlat <- (lat2 - lat1) * pi / 180
  dlon <- (lon2 - lon1) * pi / 180
  a <- sin(dlat/2)^2 + cos(lat1*pi/180) * cos(lat2*pi/180) * sin(dlon/2)^2
  2 * r * asin(pmin(1, sqrt(a)))
}

n_v <- nrow(v_geo)
W <- matrix(0, n_v, n_v)
for (i in seq_len(n_v)) {
  for (j in seq_len(n_v)) {
    if (i != j) {
      d <- haversine_km(v_geo$lat[i], v_geo$lon[i], v_geo$lat[j], v_geo$lon[j])
      if (d <= 25.0) W[i, j] <- 1.0 / max(d, 0.5)  # Inverse distance within 25 km radius
    }
  }
}
# Row-standardize weights
rs <- rowSums(W)
W[rs > 0, ] <- W[rs > 0, ] / rs[rs > 0]

moran_test <- function(x, W, n_perm = 1999) {
  set.seed(2026)
  n <- length(x)
  xc <- x - mean(x)
  S0 <- sum(W)
  I_obs <- (n / S0) * as.numeric(crossprod(xc, W %*% xc)) / sum(xc^2)
  I_exp <- -1 / (n - 1)
  I_perm <- replicate(n_perm, {
    xp <- sample(xc)
    (n / S0) * as.numeric(crossprod(xp, W %*% xp)) / sum(xp^2)
  })
  z_val <- (I_obs - mean(I_perm)) / sd(I_perm)
  p_val <- (sum(abs(I_perm - I_exp) >= abs(I_obs - I_exp)) + 1) / (n_perm + 1)
  list(Moran_I = I_obs, Expected_I = I_exp, Z_perm = z_val, p_perm = p_val)
}

m_raw  <- moran_test(v_geo$raw_tdmy, W)
m_fe   <- moran_test(v_geo$adj_resid_fe, W)
m_full <- moran_test(v_geo$adj_resid_full, W)

moran_tab <- rbindlist(list(
  c(stage = "Raw Village Mean TDMY", m_raw),
  c(stage = "After Fixed Effects (LDCxYM + Breed + Parity + DIM)", m_fe),
  c(stage = "After Full Mixed Model (Fixed + Household + Cow)", m_full)
))
print(moran_tab)
fwrite(moran_tab, file.path(out_dir, "17_spatial_morans_i_test.csv"))

# ==============================================================================
# 3. FORWARD TEMPORAL PREDICTIVE BENCHMARK (REPEATABILITY vs RRM vs HETEROSCEDASTIC)
# ==============================================================================
cat("\n=== 3. FORWARD TEMPORAL CROSS-VALIDATION (REPEATABILITY vs RRM vs HETEROSCEDASTIC) ===\n")
setorder(td, animalid, rec_dt)
td[, rec_n := .N, by = animalid]
td[, rec_seq := seq_len(.N), by = animalid]

test_idx <- td$rec_n >= 2 & td$rec_seq == td$rec_n
train_dt <- droplevels(td[!test_idx])
test_dt  <- td[test_idx]

# Keep test rows whose fixed-factor levels appear in train
keep_test <- test_dt$breed_clean %in% levels(train_dt$breed_clean) &
             test_dt$parity_grp  %in% levels(train_dt$parity_grp) &
             test_dt$cg_ldc_ym   %in% levels(train_dt$cg_ldc_ym)
test_dt <- test_dt[keep_test]

eval_pred <- function(name, y_obs, y_hat) {
  data.table(
    model = name,
    n_train = nrow(train_dt),
    n_test  = length(y_obs),
    pred_r  = cor(y_obs, y_hat),
    RMSE_kg = sqrt(mean((y_obs - y_hat)^2)),
    MAE_kg  = mean(abs(y_obs - y_hat)),
    bias_kg = mean(y_hat - y_obs),
    dispersion_slope = as.numeric(coef(lm(y_obs ~ y_hat))[2])
  )
}

# Model A: Repeatability Model (lme4)
m_rep_tr <- lmer(update(f_fixed, . ~ . + (1 | animalid) + (1 | householdid)),
                 data = train_dt, REML = TRUE)
p_rep <- predict(m_rep_tr, newdata = test_dt, allow.new.levels = TRUE)

# Model B: Heterogeneous-Variance Repeatability Model (nlme)
m_het_tr <- lme(f_fixed, random = ~ 1 | householdid/animalid,
                weights = varIdent(form = ~ 1 | breed_clean),
                data = train_dt, method = "REML", control = ctrl)
p_het <- as.numeric(predict(m_het_tr, newdata = test_dt, level = 2))
# Fallback to level 0 if any level-2 NA occurs
na_i <- is.na(p_het)
if (any(na_i)) p_het[na_i] <- as.numeric(predict(m_het_tr, newdata = test_dt[na_i], level = 0))

# Model C: Random Regression Model (Intercept + Linear DIM Persistency) trained on train_dt
# Note: Only cows with >=2 records in train can identify slopes cleanly; test on all matched cows
m_rrm_tr <- lmer(update(f_fixed, . ~ . + (1 + leg1 | animalid) + (1 | householdid)),
                 data = train_dt, REML = TRUE,
                 control = lmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 1e5),
                                       check.nobs.vs.nRE = "ignore"))
p_rrm <- predict(m_rrm_tr, newdata = test_dt, allow.new.levels = TRUE)

cv_all <- rbindlist(list(
  eval_pred("R_lme4_Repeatability", test_dt$yield_kg, p_rep),
  eval_pred("R_nlme_HeteroBreedVar", test_dt$yield_kg, p_het),
  eval_pred("R_lme4_RRM_Persistency", test_dt$yield_kg, p_rrm)
))
print(cv_all)
fwrite(cv_all, file.path(out_dir, "18_forward_cv_model_comparison.csv"))
