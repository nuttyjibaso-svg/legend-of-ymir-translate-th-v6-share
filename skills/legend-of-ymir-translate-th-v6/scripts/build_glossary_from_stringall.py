#!/usr/bin/env python3

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook


ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\ufeff]")
TOKEN_RE = re.compile(r"[A-Za-z0-9#<>][A-Za-z0-9#<>'._-]*")

GLOSSARY_COLUMNS = {
    "english": "Target_EN",
    "thai": "Target_TH",
}


def parse_args():
    parser = argparse.ArgumentParser(
        description="Build a Legend of YMIR glossary JSON bundle from a StringALL workbook.",
    )
    parser.add_argument("input", help="Path to the source .xlsx workbook.")
    parser.add_argument(
        "--output",
        required=True,
        help="Path to the output legend_of_ymir_glossary_ai_ready.json file.",
    )
    parser.add_argument(
        "--sheet",
        help="Worksheet name. Defaults to the workbook's first sheet.",
    )
    return parser.parse_args()


def normalize_text(value):
    if value is None:
        return None
    text = str(value)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\\r\\n", "\n").replace("\\n", "\n")
    text = ZERO_WIDTH_RE.sub("", text)
    return text.strip()


def normalize_lookup(text):
    if not text:
        return ""
    return re.sub(r"\s+", " ", text.strip())


def classify_entry_kind(english):
    text = normalize_lookup(english)
    if not text:
        return "empty"
    tokens = TOKEN_RE.findall(text)
    if "\n" in english or re.search(r"[.!?…:;]", text):
        return "phrase"
    if len(tokens) > 6 or len(text) > 48:
        return "phrase"
    return "term"


def build_search_text(entry):
    parts = []
    for label in ("table", "key", "category", "note", "status", "english", "thai"):
        value = entry.get(label)
        if value:
            parts.append(f"{label}: {value}")
    return " | ".join(parts)


def main():
    args = parse_args()
    input_path = Path(args.input).expanduser().resolve()
    if not input_path.is_file():
        raise SystemExit(f"Input workbook not found: {input_path}")

    output_path = Path(args.output).expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    workbook = load_workbook(input_path, read_only=True, data_only=True)
    worksheet = workbook[args.sheet] if args.sheet else workbook[workbook.sheetnames[0]]

    rows = worksheet.iter_rows(values_only=True)
    headers = [normalize_text(value) for value in next(rows)]
    header_index = {header: index for index, header in enumerate(headers) if header}

    required = {"Table", "KEY", "Target_EN", "Target_TH", "Status", "NOTE", "Date", "분류"}
    missing = sorted(required - set(header_index))
    if missing:
        raise SystemExit(f"Workbook is missing required columns: {', '.join(missing)}")

    entries = []
    stats = Counter()
    english_to_thai = {}
    categories = Counter()

    for row_number, row in enumerate(rows, start=2):
        entry = {
            "id": row_number - 1,
            "table": normalize_text(row[header_index["Table"]]),
            "key": normalize_text(row[header_index["KEY"]]),
            "status": normalize_text(row[header_index["Status"]]),
            "note": normalize_text(row[header_index["NOTE"]]),
            "date": normalize_text(row[header_index["Date"]]),
            "category": normalize_text(row[header_index["분류"]]),
        }

        for field_name, column_name in GLOSSARY_COLUMNS.items():
            entry[field_name] = normalize_text(row[header_index[column_name]])

        entry["entry_kind"] = classify_entry_kind(entry.get("english") or "")
        entry["search_text"] = build_search_text(entry)
        entries.append(entry)

        if not entry.get("english"):
            stats["missing_english"] += 1
        if not entry.get("thai"):
            stats["missing_thai"] += 1
        if (
            entry.get("english")
            and entry.get("thai")
            and not any(
                entry.get(field)
                for field in ("table", "key", "status", "note", "date", "category")
            )
        ):
            stats["bare_en_th_rows"] += 1

        english = entry.get("english")
        thai = entry.get("thai")
        if english and thai:
            normalized_english = normalize_lookup(english)
            english_to_thai.setdefault(normalized_english, set()).add(thai)

        if entry.get("category"):
            categories[entry["category"]] += 1

    stats["unique_english"] = len(english_to_thai)
    stats["english_with_multiple_thai"] = sum(
        1 for variants in english_to_thai.values() if len(variants) > 1
    )
    stats["phrase_entries"] = sum(1 for entry in entries if entry["entry_kind"] == "phrase")
    stats["term_entries"] = sum(1 for entry in entries if entry["entry_kind"] == "term")

    payload = {
        "dataset": "Legend of YMIR Glossary",
        "source_file": input_path.name,
        "sheet_name": worksheet.title,
        "format_version": "6.0",
        "source_columns": dict(GLOSSARY_COLUMNS),
        "row_count": len(entries),
        "languages": ["en", "th"],
        "stats": dict(stats),
        "top_categories": [
            {"category": category, "count": count}
            for category, count in categories.most_common(20)
        ],
        "entries": entries,
    }

    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(f"INPUT {input_path}")
    print(f"OUTPUT {output_path}")
    print(f"ROWS {payload['row_count']}")
    print(f"UNIQUE_ENGLISH {stats['unique_english']}")
    print(f"MULTIPLE_THAI {stats['english_with_multiple_thai']}")


if __name__ == "__main__":
    main()
