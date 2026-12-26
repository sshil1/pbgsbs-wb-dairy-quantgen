#!/usr/bin/env Rscript
args <- commandArgs(trailingOnly = TRUE)
OUT_DIR <- if (length(args) >= 1) args[1] else "./results/paper2_demography_repro_audit"
MOD_DIR  <- file.path(OUT_DIR, "MODEL_RESULTS")
DATA_DIR <- file.path(OUT_DIR, "HARMONISED_DATA")

or_df  <- read.csv(file.path(MOD_DIR, "Table_GLMER_Adjusted_ORs.csv"), stringsAsFactors = FALSE)
cycles <- read.csv(file.path(DATA_DIR, "cycles_harmonised.csv"), stringsAsFactors = FALSE)

# ==============================================================================
# 1. INSPECT SAVED GLMER SENSITIVITY MODELS
# ==============================================================================
print_saved_model <- function(label) {
  sub <- or_df[or_df$model == label, ]
  if (nrow(sub) == 0) {
    cat(sprintf("\n[WARN] Model '%s' not found in Table_GLMER_Adjusted_ORs.csv\n", label))
    return(invisible(NULL))
  }
  cat(sprintf("\n=== [%s] n = %d | singular = %s | RE ICC = %.3f ===\n",
              label, sub$n_obs[1], sub$singular[1], sub$re_icc[1]))
  print(sub[, c("term", "aOR", "ci_low", "ci_hi", "p_value")], row.names = FALSE, digits = 3)
}

cat("========================================================================\n")
cat("1. SAVED GLMER SENSITIVITY MODELS\n")
cat("========================================================================\n")
print_saved_model("HH_Op12_Operational_LinearHerd")
print_saved_model("Cow_WithinRecordedHH_Op12")

# ==============================================================================
# 2. 52-WEEK OVERDISPERSION-ADJUSTED BIMODAL SEASONALITY CHECK (47 RES. DF)
# ==============================================================================
cat("\n========================================================================\n")
cat("2. 52-WEEK OVERDISPERSION-ADJUSTED SEASONALITY (QUASI-POISSON F + NB LRT)\n")
cat("========================================================================\n")

cycles <- cycles[!is.na(cycles$calv_doy), ]
# Equal-width 52-week binning (avoids artificial 8-day spike in week 52)
cycles$calv_week <- pmin(52L, as.integer(floor((cycles$calv_doy - 1) * 52 / 365.25)) + 1L)

has_mass <- requireNamespace("MASS", quietly = TRUE)

run_52w <- function(vec_week, gtype, gname) {
  wdf <- data.frame(week = 1:52, n = tabulate(vec_week, nbins = 52L))
  wdf$ang <- 2 * pi * (wdf$week - 0.5) / 52
  wdf$c1  <- cos(wdf$ang);     wdf$s1 <- sin(wdf$ang)
  wdf$c2  <- cos(2 * wdf$ang); wdf$s2 <- sin(2 * wdf$ang)

  m0 <- glm(n ~ 1, family = quasipoisson, data = wdf)
  m1 <- glm(n ~ c1 + s1, family = quasipoisson, data = wdf)
  m2 <- glm(n ~ c1 + s1 + c2 + s2, family = quasipoisson, data = wdf)

  a1  <- anova(m0, m1, test = "F")
  a2  <- anova(m1, m2, test = "F")
  a02 <- anova(m0, m2, test = "F")
  phi <- summary(m2)$dispersion

  dev_h1 <- 100 * (1 - deviance(m1) / deviance(m0))
  dev_h2 <- 100 * (1 - deviance(m2) / deviance(m0))

  nb_p_h2 <- NA_real_
  if (has_mass) {
    nb_p_h2 <- tryCatch({
      nb1 <- suppressWarnings(MASS::glm.nb(n ~ c1 + s1, data = wdf))
      nb2 <- suppressWarnings(MASS::glm.nb(n ~ c1 + s1 + c2 + s2, data = wdf))
      chi <- max(0, 2 * (as.numeric(logLik(nb2)) - as.numeric(logLik(nb1))))
      pchisq(chi, df = 2, lower.tail = FALSE)
    }, error = function(e) NA_real_)
  }

  # Fitted peak weeks from 2-harmonic curve
  pred2 <- predict(m2, type = "response")
  pk1_w <- which.max(pred2)
  # Secondary local peak at least 15 weeks away on circle
  dist_circ <- pmin(abs((1:52) - pk1_w), 52 - abs((1:52) - pk1_w))
  pk2_w <- which.max(ifelse(dist_circ >= 15, pred2, -Inf))

  data.frame(
    group_type   = gtype,
    group_name   = gname,
    n_total      = sum(wdf$n),
    phi_disp     = round(phi, 2),
    dev_h1_pct   = round(dev_h1, 1),
    dev_h2_pct   = round(dev_h2, 1),
    qp_F_h1      = round(a1$F[2], 2),
    qp_p_h1      = a1$`Pr(>F)`[2],
    qp_F_h2vs1   = round(a2$F[2], 2),
    qp_p_h2vs1   = a2$`Pr(>F)`[2],
    nb_p_h2vs1   = nb_p_h2,
    qp_p_overall = a02$`Pr(>F)`[2],
    peak1_wk     = pk1_w,
    peak2_wk     = pk2_w,
    stringsAsFactors = FALSE
  )
}

res_list <- list()
res_list[[1]] <- run_52w(cycles$calv_week, "Overall", "All")
for (d in sort(unique(cycles$district))) {
  res_list[[length(res_list) + 1]] <- run_52w(cycles$calv_week[cycles$district == d], "District", d)
}
for (b in sort(unique(cycles$breed))) {
  res_list[[length(res_list) + 1]] <- run_52w(cycles$calv_week[cycles$breed == b], "Breed", b)
}

w52_df <- do.call(rbind, res_list)
write.csv(w52_df, file.path(MOD_DIR, "Table_Bimodal_Seasonality_52Week_Overdisp.csv"), row.names = FALSE)

print(w52_df[, c("group_type", "group_name", "n_total", "phi_disp", "dev_h1_pct", "dev_h2_pct",
                 "qp_F_h2vs1", "qp_p_h2vs1", "nb_p_h2vs1", "peak1_wk", "peak2_wk")],
      row.names = FALSE, digits = 3)
cat("\n[SAVED] ->", file.path(MOD_DIR, "Table_Bimodal_Seasonality_52Week_Overdisp.csv"), "\n")
