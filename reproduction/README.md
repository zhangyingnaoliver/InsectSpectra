# InsectSpectra (insect_spectra.py) for predicting insect age from mid-infrared spectra with source-grouped validation
**InsectSpectra V1.0 · Windows x64**  
昆虫发育光谱分析与时间预测软件 V1.0 · Independent result_check 0.1.0  
[中文说明](README.zh-CN.md) · [Attribution](CITATION.md) · [Use and scope](NOTICE.md) · [MIT](../Licence.txt)

This bundle reproduces the worked example up to input preparation, split reconstruction and saved-model prediction. The small synthetic example includes training. The study model is never refitted by the replay command. See sources.csv for the four other studies assessed with RC1.

The primary command is v1/insect_spectra.py. The earlier name v1/insect_time.py forwards calls to the same implementation. See v1/使用说明.txt for standalone use in a separate working copy.

Our regression analysis compared 81 configurations in three folds defined by rearing cohort (1,522 development records). Pooled out-of-fold RMSE was 14.613 days for the selected SNV and ridge regression model (ENET_008, α = 0, λ = 0.01). This was a selection criterion. The later batch comprises 194 records, with 174 scored and 20 predicted only. All 13 negative estimates among the 174 were scored without clipping. RMSE was 12.975 days for ridge regression and 18.975 days for the development mean. This single batch and same-computer replay do not establish accuracy in new populations.

Of the other four RC1 studies, one reached prediction without improving on the mean baseline. Three stopped before fitting because the grouping evidence did not support validation. DPT and MZZ conversion took place outside the application.

## 1. Check the files and the evaluation table

Obtain a trusted copy of the exact version. If a separate archive checksum is supplied, verify it before using the code and model. Unpack it to a short path, open PowerShell in reproduction and keep this directory intact. Run all examples from that folder. Each path beginning with ..\..\ leads outside the whole repository. Use a new directory for each output. Use normal Python without optimization. Do not rely on the internal file list to authenticate a download.

A tested installation used Python 3.12.16 and NumPy 2.3.5. Use an existing matching interpreter in place of the example virtual environment if preferred. The first two checks use only the Python standard library.

```powershell
py -3.12 -m venv ..\..\calc
$py = '..\..\calc\Scripts\python.exe'
& $py -m pip install -r v1\requirements.txt
& $py -B -X utf8 reproduce.py verify
& $py -B -X utf8 reproduce.py evaluation --out ..\..\audit
```

The verify command checks SHA256.json and runs 27 companion tests. The evaluation command checks evaluation/predictions.csv against final_lock.json and model metadata. The 1,392 rows include six families, a mean baseline and a SELECTOR alias for ENET on 174 observations. Count the 13 negative selected predictions only once. The original columns remain in evaluation_check/checks.csv. See [companion guide](result_check/README.md) for the nested example and fold-specific bounds.

## 2. Run preparation, training and prediction on simulated data

For demo and replay use R 4.6.0 with its recommended packages and match all 28 R entries in v1/versions.json. Use dependencies.csv to identify the 14 additional R packages. Install the matching versions in a separate library via [CRAN](https://cran.r-project.org/) or a verified local snapshot. Source builds may require additional build dependencies and Rtools. This bundle has no interpreters, package binaries or fonts. Do not install into the bundle. The following example assumes Rscript.exe on PATH and the additional packages in a prepared rlib folder alongside the repository root. Point the two environment variables at the actual executable and library if different. The driver runs doctor before processing. Resolve any mismatch in doctor.json before continuing.

```powershell
$env:SPECTRA_RSCRIPT = (Get-Command Rscript.exe).Source
$env:SPECTRA_R_LIBS = (Resolve-Path ..\..\rlib).Path
$env:OPENBLAS_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
& $py -B -X utf8 test_entry.py
& $py -B -X utf8 reproduce.py demo --out ..\..\demo
```

The demo uses v1/demo/train.json. Expect 165 successful fits, 768 evaluation rows and three predictions on unlabelled spectra. Inspect v1/demo-trained/fit and v1/demo-predictions under the output directory. The diagnostic plot may differ in colour rendering. Use the numeric results to compare runs. Simulated spectra test the interface only.

## 3. Reconstruct the public case and replay the saved model

Use an existing, unmodified MIRS_Cx_pipiens_age.zip from [Glasgow 2318](https://doi.org/10.5525/gla.researchdata.2318) (CC BY 4.0). Place it alongside the repository root, outside the repository. The commands below use only the local archive. See CITATION.md.

Expected SHA-256 of the archive  
91d903a8d6d4cedf378b612639302337b5d2184acfc0f2a9d15d8b881bbe1164

```powershell
& $py -B -X utf8 reproduce.py replay --archive ..\..\MIRS_Cx_pipiens_age.zip --out ..\..\replay
```

The offline command verifies the ZIP and two CSV members, then runs case/convert_culex.py. Original descending wavenumbers and absorbances are reversed together on import. The mapping for R1–R3 uses the published age windows and source offsets. The later batch uses recorded days checked against those windows. BR2 rows 100–119 labelled 016D conflict with AC2. They have no reference in the inputs and do not enter selection or error calculations.

The script prepares two branches and runs case/refreeze_case.py. The template uses a portable relative input path. Only the preparation receipt digest is rebound at run time. Compare public/identity.csv and public/frozen with expected.json. Expect 1,716 rows, 1,800 input points, 449 retained points, 1,522 development rows in three groups and a later batch with 174 scored and 20 prediction-only rows. The candidate table has 81 nonbaseline configurations and one mean. The saved model uses SNV and ridge regression (ENET_008). The model digest is preserved. A machine-specific library list was cleared and its manifest entry updated.

Both prediction calls receive spectra, the axis and model information without reference ages. The driver checks IDs, signed outputs, range flags and the historical evaluation, then computes RMSE on 174 rows. See scored, separate, check_scored, check_separate and summary.json. The maximum allowed absolute prediction difference is 1e-10 days in this pinned replay. Expected RMSE is 12.975 days, compared with 18.975 for the development mean. Keep all 13 negative values. These are invalid as individual ages. The original outside_training_target_range uses the development interval 1–79 days. The companion check_negative_elapsed applies only to elapsed time. A prediction of 0.5 day is below that interval and nonnegative. Neither flag changes a prediction or its score.

## 4. Rebuild tables or both figures and tables

The first command needs only Python. The remaining commands use a separate graphics environment and licensed Arial regular and bold fonts. Set FIG_FONT_DIR if they are outside the Windows Fonts folder. Compare font_sha256.json for byte-level checks.

```powershell
& $py -B -X utf8 reproduce.py tables --out ..\..\tables
py -3.12 -m venv ..\..\art
$art = '..\..\art\Scripts\python.exe'
& $art -m pip install -r figure-requirements.txt
& $art -B -X utf8 reproduce.py display --out ..\..\paper
```

Open display/rebuilt_tables under the output directory. Expect 16 CSV tables in two languages, captions.csv (35 bilingual entries) and HTML previews. The full display command also creates two English figures as PDF, PNG and SVG in display/rebuilt. The driver compares the six principal files, 16 CSVs and captions with the reviewed hashes. Inspect platform or rendering differences before drawing conclusions. Historical table entries are rendered from approved summaries. These steps do not rerun historical studies.

## Limits and errors

Each completed task with an output directory writes summary.json. Inspect the task logs on failure and retry in a fresh directory. Never replace a checksum to hide a difference. Local logs may contain machine paths. Keep them outside the release files. The public case uses a matrix. No public SPA fixture is included. The bounded SPA reader is preserved. This replay provides no evidence of cross-machine portability or independent age accuracy. Do not load an untrusted model. See [usage terms](NOTICE.md).
