suppressPackageStartupMessages({
  library(data.table)
  library(lme4)
  library(nlme)
  library(sommer)
})

work <- file.path(Sys.getenv("HOME"), "pbgsbs_gs", "231226")
out_dir <- file.path(work, "06_R_models")
dir.create(out_dir, showWarnings = FALSE, recursive = TRUE)

td <- fread(file.path(work, "02_clean_inputs", "pheno_td.csv"))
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
f_fixed <- paste("yield_kg ~", paste(fixed_terms, collapse = " + "))

# 1. R::lme4 (Sparse REML)
cat(">>> Fitting R::lme4 REML model...\n")
fit_lme4 <- lmer(as.formula(paste(f_fixed, "+ (1 | animalid) + (1 | householdid)")),
                 data = td, REML = TRUE)
vc_lme4 <- as.data.frame(VarCorr(fit_lme4))
v_cow_lme4 <- vc_lme4$vcov[vc_lme4$grp == "animalid"]
v_hh_lme4  <- vc_lme4$vcov[vc_lme4$grp == "householdid"]
v_res_lme4 <- vc_lme4$vcov[vc_lme4$grp == "Residual"]

re_lme4 <- ranef(fit_lme4, condVar = TRUE)$animalid
se_lme4 <- sqrt(as.numeric(attr(re_lme4, "postVar")))
fwrite(data.table(animalid = rownames(re_lme4), blup_lme4 = re_lme4[, 1], se_lme4 = se_lme4),
       file.path(out_dir, "lme4_cow_blups.csv"))
fwrite(as.data.table(summary(fit_lme4)$coefficients, keep.rownames = "effect"),
       file.path(out_dir, "lme4_tdmy_fixed_effects.csv"))

# 2. R::nlme (Nested REML)
cat(">>> Fitting R::nlme REML model...\n")
fit_nlme <- lme(as.formula(f_fixed), random = ~ 1 | householdid/animalid,
                data = td, method = "REML",
                control = lmeControl(opt = "optim", maxIter = 200, msMaxIter = 200))
vc_nlme <- VarCorr(fit_nlme)
v_hh_nlme  <- as.numeric(vc_nlme[2, "Variance"])
v_cow_nlme <- as.numeric(vc_nlme[4, "Variance"])
v_res_nlme <- as.numeric(vc_nlme[5, "Variance"])

re_nlme <- ranef(fit_nlme)$animalid
nlme_ids <- sub("^[^/]+/", "", rownames(re_nlme))
fwrite(data.table(animalid = nlme_ids, blup_nlme = re_nlme[, 1]),
       file.path(out_dir, "nlme_cow_blups.csv"))

# 3. R::sommer (MME REML — compatible with sommer v4.4+ mmes without verbose arg)
cat(">>> Fitting R::sommer REML model...\n")
f_som_fix <- as.formula(f_fixed)
som_args <- list(
  fixed = f_som_fix,
  random = ~ animalid + householdid,
  rcov = ~ units,
  data = td
)
if ("dateWarning" %in% names(formals(mmes))) som_args$dateWarning <- FALSE
fit_som <- do.call(mmes, som_args)

vc_som <- as.data.frame(summary(fit_som)$varcomp)
val_col <- intersect(c("VarComp", "Estimate", "Variance"), colnames(vc_som))[1]
if (is.na(val_col)) val_col <- colnames(vc_som)[1]
v_cow_som <- as.numeric(vc_som[grep("animalid", rownames(vc_som))[1], val_col])
v_hh_som  <- as.numeric(vc_som[grep("householdid", rownames(vc_som))[1], val_col])
v_res_som <- as.numeric(vc_som[grep("units", rownames(vc_som))[1], val_col])

# Extract animalid BLUPs and strip any factor prefix cleanly down to the 36-char UUID
u_list <- if (!is.null(fit_som$uList)) fit_som$uList else fit_som$U
u_idx <- grep("animalid", names(u_list))[1]
u_obj <- u_list[[u_idx]]
u_vec <- if (is.matrix(u_obj) || is.data.frame(u_obj)) as.numeric(u_obj[, 1]) else as.numeric(u_obj)
u_raw_names <- if (is.matrix(u_obj) || is.data.frame(u_obj)) rownames(u_obj) else names(u_obj)
uuid_match <- regexpr("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", u_raw_names)
som_ids <- ifelse(uuid_match > 0, regmatches(u_raw_names, uuid_match), sub("^.*animalid:?", "", u_raw_names))
fwrite(data.table(animalid = som_ids, blup_sommer = u_vec),
       file.path(out_dir, "sommer_cow_blups.csv"))

# Save R variance component summary
r_vc <- data.table(
  software = c("R_lme4_REML", "R_nlme_REML", "R_sommer_REML"),
  var_cow  = c(v_cow_lme4, v_cow_nlme, v_cow_som),
  var_hh   = c(v_hh_lme4,  v_hh_nlme,  v_hh_som),
  var_res  = c(v_res_lme4, v_res_nlme, v_res_som)
)
r_vc[, `:=`(
  var_total = var_cow + var_hh + var_res,
  rep_cow = var_cow / (var_cow + var_hh + var_res),
  icc_hh  = var_hh / (var_cow + var_hh + var_res),
  rep_within_hh = var_cow / (var_cow + var_res)
)]
fwrite(r_vc, file.path(out_dir, "r_variance_components.csv"))
print(r_vc)

# 4. 305-Day Milk Yield Model (1 lactation/cow -> Household random + Breed/Parity/CG fixed)
cat("\n>>> Fitting 305-Day Milk Yield Household Mixed Model (R::lme4)...\n")
p305 <- fread(file.path(work, "02_clean_inputs", "pheno_305.csv"))
p305[, `:=`(householdid = as.factor(householdid), breed_clean = as.factor(breed_clean),
            parity_grp = as.factor(parity_grp), cg_ldc_ys = as.factor(cg_ldc_ys))]
fit_305 <- lmer(y305 ~ breed_clean + parity_grp + cg_ldc_ys + (1 | householdid),
                data = p305, REML = TRUE)
vc_305 <- as.data.frame(VarCorr(fit_305))
v_hh305 <- vc_305$vcov[vc_305$grp == "householdid"]
v_re305 <- vc_305$vcov[vc_305$grp == "Residual"]
cat(sprintf("305-DMY Var(HH)=%.1f | Var(Cow+Res)=%.1f | ICC_HH=%.4f\n",
            v_hh305, v_re305, v_hh305 / (v_hh305 + v_re305)))
fwrite(vc_305[, c("grp", "vcov", "sdcor")], file.path(out_dir, "lme4_305dmy_varcomp.csv"))
fwrite(as.data.table(summary(fit_305)$coefficients, keep.rownames = "effect"),
       file.path(out_dir, "lme4_305dmy_fixed_effects.csv"))
