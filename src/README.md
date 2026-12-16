# InsectSpectra user and reproducibility guide
**InsectSpectra V1.0 · Windows x64**  
昆虫发育光谱分析与时间预测软件 V1.0 · Independent result_check 0.1.0  
[中文说明](README.zh-CN.md) · [Attribution](CITATION.md) · [Use and scope](NOTICE.md) · [MIT](../LICENSE.txt)

This bundle reproduces the worked example up to input preparation, split reconstruction and saved-model prediction. The small synthetic example includes training. The study model is never refitted by the replay command. See sources.csv for the four other studies assessed with RC1.

The primary command is v1/insect_spectra.py. The earlier name v1/insect_time.py forwards calls to the same implementation. See v1/使用说明.txt for standalone use in a separate working copy.

Our regression analysis compared 81 configurations in three folds defined by rearing cohort (1,522 development records). Pooled out-of-fold RMSE was 14.613 days for the selected SNV and ridge regression model (ENET_008, α = 0, λ = 0.01). This was a selection criterion. The later batch comprises 194 records, with 174 scored and 20 predicted only. All 13 negative estimates among the 174 were scored without clipping. RMSE was 12.975 days for ridge regression and 18.975 days for the development mean. This single batch and same-computer replay do not establish accuracy in new populations.

Of the other four RC1 studies, one reached prediction without improving on the mean baseline. Three stopped before fitting because the grouping evidence did not support validation. DPT and MZZ conversion took place outside the application.

## Working with your own data

1. Run doctor to check dependencies. Use prepare with a CSV absorbance matrix, an axis and metadata. A bounded OMNIC SPA reader is also available. Technical replicates are combined by observation. Elapsed time in hours or days can be checked against timestamps. A relative sampling day has a separate definition and does not establish age since emergence. If group provenance is unclear, review quality and time coverage before drawing conclusions across sources.
2. Use train for grouped nested cross-validation or reserve groups in advance and select within the development groups. Keep observations from the same source together. Options include raw spectra, standard normal variate (SNV) and Savitzky–Golay second derivatives with 11- or 21-point windows followed by SNV. Compare PLSR, ENET, SVR, RF, XGB and shallow ANN under a finite grid with a training-mean reference. The 81 candidates are specific to the worked example. Each example exercises a subset of the available options.
3. Inspect fit logs, out-of-fold predictions, selections, evaluation tables and the saved model and axis. For unlabelled inputs, predict checks the axis and units, retains signed values and flags estimates outside the training target range. The independent result_check tool provides additional checks. Training and validation evidence must suit the new cohort.

## 1. Check the files and the evaluation table

Obtain a trusted copy of the exact version. If a separate archive checksum is supplied, verify it before using the code and model. Unpack it to a short path, open PowerShell in src and keep this directory intact. Run all examples from that folder. Each path beginning with ..\..\ leads outside the whole repository. Use a new directory for each output. Use normal Python without optimization. Do not rely on the internal file list to authenticate a download.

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

The demo uses v1/demo/train.json. The summary field `fits` counts 165 successful log entries. Of these, 162 are model fitting tasks and three are mean baseline calculations. The 27 ANN tasks use 81 initialisations in total. Eight output labels for each of 96 observations give 768 evaluation rows, including the baseline and SELECTOR. A separate call predicts three unlabelled spectra. Inspect v1/demo-trained/fit and v1/demo-predictions under the output directory. The diagnostic plot may differ in colour rendering. Use the numeric results to compare runs. Simulated spectra test the interface only.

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

### Optional independent training

After the replay above, run the following command separately from the same src directory in the same environment. It reads the reconstructed configuration and trains all six families in a fresh output directory. The bundled model stays intact. Compare the splits and candidates in frozen and the fit logs and selections in fit. The original design evaluated 81 configurations in three folds, giving 243 configuration–fold pairs. This count excludes final refits and counts each ANN task once regardless of initialisations. Report a new training run separately from replay.

```powershell
& $py -B -X utf8 ..\..\replay\v1\insect_spectra.py train --config ..\..\replay\public\route_A.rebound.json --out ..\..\fresh_fit
```

### Ridge solver sensitivity and interpretation

The selected ENET_008 recipe applies SNV to each spectrum over 449 points. Each fit centres the feature columns and response on its training subset and scales them by their centred root mean squares. Gaussian coordinate descent in glmnet 5.0 (naive) uses an intercept with internal standardisation disabled. For α = 0 the λ path runs through 100, 10, 1, 0.1 and 0.01, taking the last value. The original stopping threshold is 1e-7. The pass budget of maxit = 100000 applies to the full λ path. The program checks the return code and availability of the target λ. These checks impose no bound on per-record differences from a direct solution.

A separate post hoc analysis kept the 1,522 development records and three folds fixed. It recomputed six pure ridge candidates, reused checked out-of-fold results for 75 others and reapplied the original selection rule. All four settings selected ENET_008. At thresholds of 1e-7, 1e-9 and 1e-11 and with a direct singular value decomposition (SVD) solution to the same objective, the respective pooled out-of-fold RMSEs for ENET_008 were 14.613, 14.799, 14.817 and 14.813 days. The numbers of eligible candidates were 81, 81, 80 and 81. In fold R3, ENET_007 overtook ENET_008 at 1e-9 and with SVD. At 1e-11, ENET_007 failed to converge at the target λ of 0.01 in all three folds. Each fit reported jerr = −5 and npasses = 100001. We excluded that configuration at this threshold without substituting another λ.

After locking the development selection, we compared archived and SVD estimates on the 174 later records. The median absolute difference was 0.661 days and the maximum was 4.182 days. Differences exceeded one day in 54 records and two days in 12. Three estimates changed sign. The two solutions yielded 13 and 12 negative estimates, respectively. Negative values count in scoring but cannot represent valid ages. The archived model had lower RMSE than the mean reference in five of nine reference-age groups. The original scores stand. The comparison describes numerical sensitivity only and did not guide tuning. Replay does not run this analysis. V1.0 has no SVD solver option for ridge regression.

## 4. Rebuild the archived V1.0 displays

The commands below reproduce a fixed set of earlier examples. The archived captions, citation numbers, labels and selection of tables belong to that set. The revised paper uses separate artwork and table layouts.

- The workflow drawing summarises the same application. The paper separates outer-fold evaluation from selection and refitting on all development groups.
- The age plot uses display/Fig2_scored174.csv and display/Fig2_days.csv. The paper uses the same signed predictions and biases for nine reconstructed ages. Point offsets, colours, labels and layout may differ. Neither plot includes the 20 prediction-only records.
- The archived Table 2 and Table S3 report model errors and errors by age. The archived Table S4 lists the 13 negative predictions individually. The paper groups them by age. Use observation IDs or the family and metric names to compare values.
- The table scripts combine stored summaries and explanatory text. They do not run the separate coefficient and solver checks described in the revised supplement. The ridge comparison above is a summary of that independent analysis.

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
