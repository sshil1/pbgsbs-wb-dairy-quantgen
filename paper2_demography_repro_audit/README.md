# Paper 2: Smallholder Dairy Demography, AI Dynamics, Gender Equity & Digital Recording Audit

Reproducible Python/R pipeline (`scripts/01` to `scripts/07`) and strictly de-identified aggregate
model tables (`aggregate_results/`) for the manuscript submitted to *Journal of Dairy Research*.

Place the restricted PBGSBS archive at `./data/pbgsbs_archive_23dec2026.zip` and run:
```bash
python3 scripts/02_prepare_paper2_datasets.py
Rscript scripts/03_paper2_lme4_and_seasonality.R ./results/paper2_demography_repro_audit
Rscript scripts/05_paper2_verification_checks.R
python3 scripts/04_paper2_build_6_figures.py
```
