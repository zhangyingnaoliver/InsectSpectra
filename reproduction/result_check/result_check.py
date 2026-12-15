"""Read-only post-processing for V1.0 prediction tables. No learning or scoring."""
import argparse
import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

VERSION = "0.1.0"
SPLIT = ("scope", "repeat_id", "outer_fold")
KEY = SPLIT + ("object", "observation_id")
CONTEXT = ("time_kind", "time_unit", "time_origin")
LIMITS = ("minimum_training_time", "maximum_training_time")
ORIGINAL = "outside_training_target_range"
EXTRA = ("check_version", "check_object", "check_family", "check_config",
         "check_time_kind", "check_time_unit", "check_time_origin",
         "check_minimum", "check_maximum", "check_outside_range",
         "check_negative_elapsed", "check_alias_of", "check_note_zh", "check_note_en")
UNLABELLED = {"spectrum_id", "prediction", *CONTEXT, "model_organism",
              "organism_provided", ORIGINAL}
UNKNOWN = {"", "unknown", "unspecified", "n/a", "na", "none", "null", "pending",
           "unverified", "not specified", "undefined", "?", "未知", "未定义", "待核"}
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?")


class CheckError(ValueError):
    """Invalid input. Never impute, drop rows, or silently use global fold limits."""


def require(test, message):
    if not test:
        raise CheckError(message)


def number(value, where):
    s = str(value).strip()
    require(NUMBER.fullmatch(s), f"{where}: expected a finite decimal, got {s!r}")
    try:
        val = Decimal(s)
    except InvalidOperation as exc:
        raise CheckError(f"{where}: invalid decimal") from exc
    require(val.is_finite(), f"{where}: non-finite number")
    return val


def fields(row, names, where):
    vals = []
    for name in names:
        val = row.get(name)
        require(isinstance(val, str) and val.strip() and val == val.strip(),
                f"{where}: missing, blank or padded key {name}")
        vals.append(val)
    return tuple(vals)


def decode_json(buf):
    def unique(pairs):
        result = {}
        for key, val in pairs:
            require(key not in result, f"duplicate JSON key {key}")
            result[key] = val
        return result

    def reject(token):
        raise CheckError(f"invalid JSON constant {token}")

    doc = json.loads(buf.decode("utf-8-sig"), parse_float=Decimal,
                     parse_constant=reject, object_pairs_hook=unique)
    require(isinstance(doc, dict), "expected JSON object")
    return doc


def csv_data(buf, required, allowed=None):
    reader = csv.reader(io.StringIO(buf.decode("utf-8-sig"), newline=""), strict=True)
    names = next(reader, [])
    require(names and all(x and x == x.strip() for x in names), "invalid CSV header")
    require(len(set(names)) == len(names), "duplicate CSV header")
    missing = set(required) - set(names)
    require(not missing, f"missing columns: {sorted(missing)}")
    if allowed is not None:
        extra = set(names) - set(allowed)
        require(not extra, f"unexpected columns in strict input: {sorted(extra)}")
    require(not set(names).intersection(EXTRA), "already annotated input")
    records = []
    for values in reader:
        require(len(values) == len(names), f"line {reader.line_num}: malformed CSV row")
        records.append((reader.line_num, dict(zip(names, values))))
    require(records, "empty input")
    return names, records


def bounds(meta, where):
    lo, hi = [number(meta.get(k), f"{where}/{k}") for k in LIMITS]
    require(lo <= hi, f"{where}: reversed training range")
    return lo, hi


def semantic(meta, row, where):
    # V1.0 evaluation rows inherit the model context. An explicit unknown stays unknown.
    values = []
    uncertain = False
    for name in CONTEXT:
        model = meta.get(name, "")
        entry = row.get(name, model)
        model = "" if model is None else model
        entry = "" if entry is None else entry
        require(isinstance(entry, str) and isinstance(model, str),
                f"{where}: invalid {name}")
        model, entry = model.strip(), entry.strip()
        if model.casefold() in UNKNOWN or entry.casefold() in UNKNOWN:
            uncertain = True
        else:
            require(entry == model, f"{where}: {name} conflicts with metadata")
        values.append(model)
    kind, unit, origin = values
    approved_units = {"elapsed": {"d", "h"}, "relative_sampling_day": {"day_index"}}
    if kind in approved_units and unit.casefold() not in UNKNOWN:
        require(unit in approved_units[kind], f"{where}: incompatible time_kind/time_unit")
    if kind not in approved_units:
        uncertain = True
    return tuple(values), uncertain


def describe(value, endpoints, kind, unknown):
    low, high = endpoints
    if unknown:
        return ("REVIEW", "REVIEW", "时间定义、起点或单位待核，不判定两类标记。",
                "Check the time definition, origin or unit before interpreting either flag.")
    require(kind != "elapsed" or low >= 0, "elapsed training range has a negative lower limit")
    outside = not low <= value <= high
    zh, en = [], []
    if outside:
        zh.append("超出训练目标范围。")
        en.append("Outside the training target range.")
    if kind == "relative_sampling_day":
        flag = "NA"
        zh.append("相对采样日序不作负历时判断。")
        en.append("Negative elapsed time does not apply to a relative sampling index.")
    elif value < 0:
        flag = "TRUE"
        zh.append("负历时，不可作为有效个体日龄。")
        en.append("Negative elapsed time. Do not interpret as a valid individual age.")
    else:
        flag = "FALSE"
    if flag != "TRUE":
        zh.append("标记不能证明个体预测准确。")
        en.append("These checks do not establish individual accuracy.")
    return str(outside).upper(), flag, "".join(zh), " ".join(en)


def check_table(blob, meta, mode, fold_blob=None):
    """Preserve every original field. Match keys before emitting any report."""
    require(mode in {"evaluation", "unlabelled"}, "invalid mode")
    is_eval = mode == "evaluation"
    family, config = fields(meta, ["selected_family", "selected_config"], "metadata")
    context, meta_unknown = semantic(meta, {}, "metadata")
    endpoints = bounds(meta, "metadata")
    if not meta_unknown and context[0] == "elapsed":
        require(endpoints[0] >= 0, "elapsed training range has a negative lower limit")
    required = (KEY + ("predicted", "scheme", "family_id", "config_id", "status")
                if is_eval else ("spectrum_id", "prediction", *CONTEXT, ORIGINAL))
    names, recs = csv_data(blob, required, None if is_eval else UNLABELLED)
    split_bounds = {}
    if fold_blob is not None:
        require(is_eval, "fold limits are for evaluation tables only")
        fold_fields = SPLIT + CONTEXT + LIMITS
        for ln, row in csv_data(fold_blob, fold_fields, fold_fields)[1]:
            where = f"fold limits line {ln}"
            key = fields(row, SPLIT, where)
            require(key not in split_bounds, f"{where}: duplicate fold key {key}")
            _, unclear = semantic(meta, row, where)
            split_bounds[key] = (bounds(row, where), unclear)
    used = set()
    seen = {}
    groups = {}
    selections = {}
    schemes = set()
    output = []
    counts = {}
    for ln, row in recs:
        info = f"line {ln}"
        key = fields(row, KEY if is_eval else ("spectrum_id",), info)
        info += f" {key}"
        require(key not in seen, f"{info}: duplicate key")
        identity, review = semantic(meta, row, info)
        local = endpoints
        if is_eval:
            split = key[:3]
            label = key[3]
            fam, cfg, scheme = fields(row, ["family_id", "config_id", "scheme"], info)
            require(row["status"] == "ok", f"{info}: failed prediction {row.get('reason', '')}")
            require(label == "SELECTOR" or label == fam, f"{info}: inconsistent family")
            schemes.add(scheme)
            require(len(schemes) == 1, f"{info}: mixed evaluation schemes")
            previous = selections.setdefault((split, label), (fam, cfg))
            require(previous == (fam, cfg), f"{info}: mixed configuration for one object")
            groups.setdefault(split, {}).setdefault(label, set()).add(key[4])
            if scheme == "group_nested":
                require(split in split_bounds, f"{info}: missing fold-specific training range")
                local, unclear = split_bounds[split]
                review |= unclear
                used.add(split)
            else:
                require(scheme == "group_holdout" and split == ("HOLDOUT", "1", "holdout"),
                        f"{info}: unexpected holdout or scheme")
                if label == "SELECTOR":
                    require((fam, cfg) == (family, config), f"{info}: selected model mismatch")
            value = number(row["predicted"], info)
        else:
            fam, cfg, label = family, config, "SELECTOR"
            if "model_organism" in row and meta.get("organism"):
                require(row["model_organism"] == meta["organism"], f"{info}: organism conflict")
            value = number(row["prediction"], info)
        outside, negative, zh, en = describe(value, local, identity[0], review)
        if ORIGINAL in row:
            old = row[ORIGINAL].strip().upper()
            require(old in ("TRUE", "FALSE"), f"{info}: invalid original range flag")
            if outside != "REVIEW":
                require(old == outside, f"{info}: original range flag disagrees")
        alias = fam if is_eval and label == "SELECTOR" else ""
        extra = (VERSION, label, fam, cfg, *identity, *(str(x) for x in local),
                 outside, negative, alias, zh, en)
        annotated = {**row, **dict(zip(EXTRA, extra, strict=True))}
        output.append(annotated)
        seen[key] = (value, annotated)
        counter = counts.setdefault(label, Counter(rows=0, outside=0, negative=0,
                                                   not_applicable=0, review=0))
        counter.update(rows=1, outside=int(outside == "TRUE"), negative=int(negative == "TRUE"),
                       not_applicable=int(negative == "NA"), review=int(negative == "REVIEW"))
    require(used == set(split_bounds), "unused or mismatched fold ranges")
    # Keep the SELECTOR rows visible but never sum their counts with the named winners.
    if is_eval:
        for split, members in groups.items():
            require("SELECTOR" in members, f"{split}: SELECTOR missing")
            for name, ids in members.items():
                require(ids == members["SELECTOR"], f"{split}: ID coverage differs for {name}")
        for key, (value, record) in seen.items():
            if key[3] != "SELECTOR":
                continue
            other = (*key[:3], record["family_id"], key[4])
            require(other != key and other in seen, f"{key}: missing selected family row")
            copy_val, sibling = seen[other]
            require(value == copy_val and all(record.get(k) == sibling.get(k) for k in
                    ("scheme", "config_id", "group_id", "check_negative_elapsed", "check_outside_range")),
                    f"{key}: inconsistent SELECTOR alias")
    return names + list(EXTRA), output, counts


def digest(buf):
    return hashlib.sha256(buf).hexdigest()


def run(mode, source, metadata, out, folds=None):
    # This tool never opens a fitted model or a reference-label file.
    hashes = {}

    def load(path, name):
        buf = path.read_bytes()
        hashes[name] = digest(buf)
        return buf

    require(not out.exists(), "output directory exists, choose a new destination")
    meta = decode_json(load(metadata, "metadata"))
    mf = metadata.with_name("SHA256.json")
    if mf.is_file():
        manifest = decode_json(load(mf, "model_manifest"))
        require(manifest.get(metadata.name) == hashes["metadata"], "model metadata hash mismatch")
    binding = "caller_supplied_pair"
    lock_file = source.with_name("final_lock.json")
    if mode == "evaluation" and lock_file.is_file() and mf.is_file():
        lock = decode_json(load(lock_file, "evaluation_lock"))
        require(lock.get("model_sha256") and lock["model_sha256"] == manifest.get("model.rds"),
                "evaluation lock and model manifest differ")
        require(all(lock.get(k) == meta.get(k) for k in ("selected_config", "selected_family")),
                "evaluation lock and metadata selection differ")
        binding = "lock_and_manifest"
    data = load(source, "input")
    verify_rows = None
    receipt = source.with_name("receipt.json")
    if mode == "unlabelled" and receipt.is_file():
        prior = decode_json(load(receipt, "prediction_receipt"))
        require("model_manifest" in hashes and
                prior.get("model_manifest_sha256") == hashes["model_manifest"],
                "prediction receipt does not match the model manifest")
        require(prior.get("prediction_sha256") == hashes["input"], "prediction hash mismatch")
        verify_rows = prior["rows"]
        require(type(verify_rows) is int and verify_rows > 0, "invalid receipt row count")
        binding = "receipt_and_manifest"
    fold_blob = load(folds, "fold_ranges") if folds else None
    header, annotated, counts = check_table(data, meta, mode, fold_blob)
    if verify_rows is not None:
        require(verify_rows == len(annotated), "receipt row count mismatch")
    summary = {
        "tool": "result_check", "tool_version": VERSION, "python": sys.version.split()[0],
        "mode": mode, "input_sha256": hashes, "input_rows": len(annotated),
        "metadata_binding": binding,
        "counts_by_object": counts,
        "interpretation": ("Each object is counted separately. SELECTOR mirrors a family "
                           "in an evaluation table. Row counts are not independent sample sizes.")
    }
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=header, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(annotated)
    csv_bytes = buf.getvalue().encode("utf-8-sig")
    summary["checks_sha256"] = digest(csv_bytes)
    out.mkdir(parents=True, exist_ok=False)
    (out / "checks.csv").write_bytes(csv_bytes)
    # The manifest is the completion marker. Both files are required.
    (out / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version=VERSION)
    p.add_argument("mode", choices=["evaluation", "unlabelled"])
    p.add_argument("--input", required=True, type=Path, help="V1.0 predictions.csv")
    p.add_argument("--metadata", required=True, type=Path, help="Saved model metadata.json")
    p.add_argument("--out", required=True, type=Path, help="New directory for checks.csv and summary.json")
    p.add_argument("--fold-ranges", type=Path, help="Per-training-fold limits for group_nested")
    args = p.parse_args()
    try:
        summary = run(args.mode, args.input, args.metadata, args.out, args.fold_ranges)
    except (OSError, ValueError, csv.Error, KeyError, OverflowError) as error:
        p.exit(2, f"result_check: {error}\n")
    print(f"Checked {summary['input_rows']} rows. Inspect checks.csv and summary.json.")


if __name__ == "__main__":
    main()
