# PBGSBS West Bengal Smallholder Dairy Cattle — Multi-Software Quantitative Evaluation & Biometeorology Pipeline

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25631114.svg)](https://doi.org/10.5281/zenodo.25631114)

Reproducible Linux (Ubuntu) pipeline supporting the manuscript:
> *Multi-software quantitative evaluation, breed-specific heteroscedasticity, spatial structure, and satellite-assisted thermal baseline modelling of smallholder dairy cattle in West Bengal, India* (Genomics and Molecular Biology Laboratory, PBGSBS).

## Pipeline Overview
1. `01_prepare_and_eda.py` — ICAR-compliant QC editing, Legendre DIM polynomial generation, Wood's lactation curves, and harmonised BLUPF90+/R/Python inputs.
2. `02_run_blupf90.sh` — `RENUMF90` (`OPTION alpha_size 40`) and `BLUPF90+` AI-REML variance component & Cow Producing Ability estimation.
3. `03_run_r_models.R` & `04_compare_all_software.py` — Cross-software benchmarking across `BLUPF90+`, `R::lme4`, `R::nlme`, `R::sommer`, and `Python statsmodels`.
4. `05a_prep_rrm_and_ampm.py`, `05b_run_blupf90_rrm_and_ampm.sh`, `06_full_r_genetics.R`, `07_unified_comparison.py` — Longitudinal Random Regression Models (RRM), Bayesian MCMC (`R::MCMCglmm`), 4-level spatial decomposition, breed-stratified variance partitioning, District × Breed $G \times E$, and bivariate AM/PM correlations.
5. `08_nasa_power_and_extras.py` & `09a–09d` — Automated NASA POWER API v2 agro-climatology integration (NRC THI, solar/wind-adjusted THI, physiological lags), Kaplan–Meier lactation audit, and dual-engine Heat-Tolerance Reaction Norm Models (`BLUPF90+` vs `R::lme4`).
6. `10_final_manuscript_analyses.R` — Breed-specific heterogeneous residual variance (`nlme::varIdent`), Global Moran's $I$ permutation spatial audit, and forward temporal cross-validation.

## Data Governance & Privacy
Raw farm-level CSV exports contain personally identifiable farmer information (names, phone numbers, and exact household GPS coordinates) and are strictly excluded under PBGSBS institutional governance. Aggregate de-identified summary outputs are provided in `results_summary/`.

## Software Requirements
- `BLUPF90+` & `RENUMF90` (64-bit Linux + Intel MKL)
- `R >= 4.3` (`data.table`, `lme4`, `nlme`, `sommer`, `MCMCglmm`, `Matrix`)
- `Python >= 3.10` (`pandas`, `numpy`, `scipy`, `statsmodels`, `matplotlib`)
