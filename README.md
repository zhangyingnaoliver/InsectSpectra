# InsectSpectra

**V1.0 · Insect age regression from mid-infrared spectra · Windows x64**

[中文](README.zh-CN.md) · [Full guide](src/README.md) · [Cite the software and data](src/CITATION.md) · [MIT licence](LICENSE.txt) · [Scope and data terms](src/NOTICE.md)

InsectSpectra groups technical replicates into observations, checks spectra and time labels, and compares preprocessing and regression settings within the training partition. Documented source groups stay together during validation. The separate result_check tool (0.1.0) flags out-of-range predictions and, for elapsed time, negative predictions. It keeps the original values.

## Start with the saved predictions

Use a trusted copy of this version. Extract to a short path. In PowerShell, start at the repository root with Python 3.12.16. These two checks use only the standard library. If you have a matching Python executable, you can use it in place of py -3.12.

~~~powershell
Set-Location -LiteralPath .\src
py -3.12 -B -X utf8 reproduce.py verify
py -3.12 -B -X utf8 reproduce.py evaluation --out ..\..\InsectSpectra_audit
~~~

Expect 27 tests and an evaluation of 1,392 rows for 174 spectra. SELECTOR repeats the selected ENET predictions. Keep the src directory unchanged. Write to a fresh directory outside the repository on every run. The manifests check file integrity, not the identity of the source.

## Choose a workflow

| Task | Start here | What it does |
| --- | --- | --- |
| Prepare and model your data | [Application guide in Chinese](src/v1/使用说明.txt) · [Environment](src/dependencies.csv) | Work on a copy of v1. The main entry point is insect_spectra.py. The original command insect_time.py remains available. |
| Try the complete training workflow | [Synthetic example](src/README.md) | Prepare inputs, compare candidates, fit a model and predict three unlabelled examples. |
| Replay the mosquito case | [Case instructions](src/README.md) · [Data source](src/CITATION.md) | Obtain the original Glasgow 2318 archive separately. Reconstruct the split and apply the saved model without refitting. Load only trusted models. |
| Review and report results | [Prediction checks](src/result_check/README.md) · [Tables and figures](src/README.md) | Check saved values or rebuild the V1.0 reference displays. Rendering requires additional packages and locally licensed fonts. |

## Evidence and scope

In one later batch of female *Culex pipiens pipiens*, 174 observations were scored. The selected model had an RMSE of 12.975 days against 18.975 days for the development mean. All 13 negative predictions were scored as returned. Another 20 records lacked resolved reference ages and were predicted only. Performance in other populations is uncertain.

The [source register](src/sources.csv) lists all five studies. The other four studies are historical RC1 summaries. The repository excludes raw study archives, partner materials, third-party runtimes, packages and font files. [Version history](CHANGELOG.md).

Replaying the saved model checks the archived predictions. Solving the same ridge problem by a different numerical method preserved the pooled three-fold selection but changed some individual estimates by several days. See the [guide to features, solver sensitivity and interpretation](src/README.md).

## What the display commands reproduce

The V1.0 display scripts rebuild the archived software examples. The paper presents the same 174 scored predictions in a revised layout and adds a separate solver comparison. Its figures, captions, table numbering and references differ from the archived displays. See the [reproduction guide](src/README.md) for the correspondence and limits.
