# Prediction checks · 0.1.0

[中文说明](README.zh-CN.md)

This standalone companion reads existing V1.0 outputs. It adds two flags to a **new** CSV. It does not fit, select, load or run a model, change predictions, remove records or calculate scores. It works offline using the Python standard library. Tested locally on Windows 11 with Python 3.12.16.

## Try the synthetic examples

For the bundled copy, open a terminal in this directory. The examples write outside the repository. For a standalone copy, choose an accessible output location. Use a fresh output path for each invocation, including reruns. All examples are fabricated for testing.

~~~sh
python -B test_result_check.py
python -B result_check.py unlabelled --input examples/elapsed.csv --metadata examples/metadata.json --out ../../../out_elapsed
python -B result_check.py unlabelled --input examples/relative.csv --metadata examples/relative.json --out ../../../out_relative
python -B result_check.py evaluation --input examples/holdout.csv --metadata examples/metadata.json --out ../../../out_holdout
python -B result_check.py evaluation --input examples/nested.csv --metadata examples/metadata.json --fold-ranges examples/fold_ranges.csv --out ../../../out_nested
~~~

| Example | Expected result |
| --- | --- |
| elapsed | Six rows. Three below 1 day and one above 79 days. Only −0.125 is a negative duration. The endpoints 1 and 79 are inside. |
| relative | Two of three outside the range. All three negative-duration flags are NA. |
| holdout | The two rows describe one prediction under the family and its SELECTOR alias. Each has both flags. |
| nested | The same value 1.5 is inside the first split and outside the next two. Each split includes the family and its alias. |

## Use your own outputs

Use UTF-8 CSV and JSON, optionally with a byte order mark. Supply the matching saved model's `metadata.json`. It must identify `selected_family`, `selected_config`, `minimum_training_time` and `maximum_training_time`. Check `time_kind`, `time_unit` and `time_origin` against the study records. No units are converted. The software cannot verify a plausible but incorrect origin.

* **evaluation** reads the original evaluation table. The unique key is `scope,repeat_id,outer_fold,object,observation_id`. Supply `family_id,config_id,predicted,status,scheme`. Successful rows must have `status=ok`. Include SELECTOR and the corresponding family rows, with matching estimates, configurations and ID coverage by split. Observations such as `observed` are preserved if present and never used for either flag. Confirm the full expected roster independently.
* For `group_holdout`, use the actual development range and the V1.0 split `HOLDOUT,1,holdout`. For `group_nested`, supply one row per split in `--fold-ranges` as in [the example](examples/fold_ranges.csv). Calculate both limits **only from the corresponding outer training targets**. The checker requires exact split coverage. It does not derive or certify those limits.
* **unlabelled** expects `spectrum_id,prediction,time_kind,time_unit,time_origin,outside_training_target_range`, with optional `model_organism,organism_provided`. Only these columns are accepted. Never supply labels. A spectrum ID must be unique within the file. The original range flag is retained and compared whenever assessable.

## Read a completed run

Require both files. In `checks.csv`, original field strings and row order are preserved. CSV quoting or line endings can differ. Import ID columns as text. Added fields start with `check_` and include the model, time context, limits, alias and bilingual notes.

* `check_outside_range` compares the unrounded prediction text as a decimal with the inclusive training target interval. It does not measure spectral similarity or uncertainty.
* `check_negative_elapsed` is TRUE only below zero for confirmed `elapsed` in days (`d`) or hours (`h`). A negative duration cannot be interpreted as a valid individual age. A value of 0.5 days is outside a 1–79 day interval but is nonnegative. For `relative_sampling_day` in `day_index`, this flag is NA. Unresolved time semantics, origin or units can yield REVIEW for both flags. Never treat REVIEW as FALSE. Passing either check gives no assurance of individual accuracy.
* `summary.json` records Python and tool versions, SHA-256 digests, the input association and counts by object. Never add SELECTOR to its selected family. Repeated splits can include the same observation. Verify the original roster separately.

If adjacent files exist, `SHA256.json` checks the metadata against its recorded digest. With that manifest, `final_lock.json` links the evaluation lock to the recorded model digest and selected configuration. It does not authenticate the whole evaluation table. An adjacent unlabelled `receipt.json` requires a matching manifest, prediction digest and row count. With `caller_supplied_pair`, confirm provenance yourself. Digests do not establish who issued the inputs.

Validation failures such as duplicate keys, nonfinite predictions, contradictory units, mismatched flags or missing fold limits stop the command with exit code 2. Inspect the reported key or line, verify the inputs and choose a fresh output path. Do not treat incomplete reports as valid. Keep individual-level results and study files separate from the distributable examples.

## Test scope

The companion passed 27 local automated tests, including malformed inputs and reordering. The examples test behavior only. This check does not establish predictive validity or reproduction in a second environment.
