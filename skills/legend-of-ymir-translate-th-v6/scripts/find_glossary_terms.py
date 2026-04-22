#!/usr/bin/env python3

import argparse
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path


DEFAULT_GLOSSARY_NAME = "legend_of_ymir_glossary_ai_ready.json"
DEFAULT_OVERRIDES_NAME = "legend_of_ymir_translation_overrides.json"
ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\ufeff]")
TAG_RE = re.compile(r":OaiMd\S*|\{attrs=\"[^\"]*\"\}")
SPACE_RE = re.compile(r"[ \t]{2,}")
ASCII_WORD_RE = re.compile(r"[A-Za-z0-9]")
TOKEN_RE = re.compile(r"[A-Za-z0-9#<>][A-Za-z0-9#<>'._-]*")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Find matching Legend of YMIR glossary terms in source text."
    )
    parser.add_argument("--file", help="Read source text from a file.")
    parser.add_argument("--text", help="Read source text from an inline argument.")
    parser.add_argument(
        "--glossary",
        help="Path to the glossary JSON. Defaults to workspace discovery, then bundled asset.",
    )
    parser.add_argument(
        "--overrides",
        help="Path to the optional overrides JSON. Defaults to bundled asset, then workspace discovery.",
    )
    parser.add_argument(
        "--term",
        help="Inspect one English glossary term and show every Thai variant defined for it.",
    )
    parser.add_argument(
        "--max-matches",
        type=int,
        default=200,
        help="Maximum number of automatic matches to print.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON instead of plain text.",
    )
    return parser.parse_args()


def discover_file(explicit_path, env_var, default_name, *, required):
    candidates = []
    if explicit_path:
        candidates.append(Path(explicit_path).expanduser())

    env_value = os.environ.get(env_var)
    if env_value:
        candidates.append(Path(env_value).expanduser())

    bundled = Path(__file__).resolve().parents[1] / "assets" / default_name
    candidates.append(bundled)

    for base in [Path.cwd(), *Path.cwd().parents]:
        candidates.append(base / default_name)

    seen = set()
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        if resolved.is_file():
            return resolved

    if not required:
        return None

    searched = "\n".join(str(path) for path in candidates)
    raise FileNotFoundError(f"Could not find {default_name}. Checked:\n{searched}")


def discover_glossary(explicit_path):
    return discover_file(explicit_path, "YMIR_GLOSSARY_PATH", DEFAULT_GLOSSARY_NAME, required=True)


def discover_overrides(explicit_path):
    return discover_file(
        explicit_path,
        "YMIR_OVERRIDES_PATH",
        DEFAULT_OVERRIDES_NAME,
        required=False,
    )


def load_entries(glossary_path):
    with glossary_path.open(encoding="utf-8") as handle:
        data = json.load(handle)

    entries = data.get("entries")
    if not isinstance(entries, list):
        raise ValueError("Glossary JSON does not contain an 'entries' list.")
    return entries


def load_overrides(overrides_path):
    if overrides_path is None:
        return []

    with overrides_path.open(encoding="utf-8") as handle:
        data = json.load(handle)

    entries = data.get("entries") if isinstance(data, dict) else data
    if not isinstance(entries, list):
        raise ValueError("Overrides JSON must contain an 'entries' list or be a list itself.")

    overrides = []
    seen = set()
    for row in entries:
        if not isinstance(row, dict):
            continue
        english = normalize_newlines(row.get("english") or "").strip()
        thai = normalize_newlines(row.get("thai") or "").strip()
        if not english or not thai:
            continue
        key = normalize_lookup(english).casefold()
        if key in seen:
            continue
        seen.add(key)
        overrides.append(
            {
                "english": english,
                "thai": thai,
                "note": normalize_newlines(row.get("note") or "").strip() or None,
            }
        )

    overrides.sort(key=lambda item: (-len(item["english"]), item["english"].lower()))
    return overrides


def clean_source(text):
    text = ZERO_WIDTH_RE.sub("", text)
    text = TAG_RE.sub("", text)
    text = SPACE_RE.sub(" ", text)
    return text


def normalize_newlines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\\r\\n", "\n").replace("\\n", "\n")


def normalize_space(text):
    return re.sub(r"\s+", " ", text.strip())


def normalize_lookup(text):
    return normalize_space(normalize_newlines(text))


def should_auto_match(term):
    if not term or not any(ch.isalnum() for ch in term):
        return False

    compressed = re.sub(r"[\s_-]+", "", term)
    if len(compressed) < 2:
        return False

    if re.search(r"\s", term):
        return True
    if term.isupper():
        return True
    if any(ch.isupper() for ch in term[1:]):
        return True
    if term[:1].isupper():
        return len(compressed) >= 3
    return len(compressed) >= 4


def build_pattern(term):
    chunks = [re.escape(part) for part in re.split(r"\s+", term.strip()) if part]
    pattern = r"\s+".join(chunks)

    if term and ASCII_WORD_RE.match(term[0]):
        pattern = rf"(?<![A-Za-z0-9]){pattern}"
    if term and ASCII_WORD_RE.match(term[-1]):
        pattern = rf"{pattern}(?![A-Za-z0-9])"
    return re.compile(pattern, re.IGNORECASE)


def classify_entry_kind(entry):
    explicit = (entry.get("entry_kind") or "").strip()
    if explicit:
        return explicit

    english = entry.get("english") or ""
    normalized = normalize_lookup(english)
    tokens = TOKEN_RE.findall(normalized)
    if "\n" in english or re.search(r"[.!?…:;]", normalized):
        return "phrase"
    if len(tokens) > 6 or len(normalized) > 48:
        return "phrase"
    return "term"


def normalize_variant_key(text):
    text = normalize_lookup(text)
    text = re.sub(r"[!?.,…]", "", text)
    return text


def extract_tokens(text):
    return {
        token.casefold()
        for token in TOKEN_RE.findall(normalize_newlines(text))
        if any(ch.isalpha() for ch in token)
    }


def build_variant_summary(rows):
    variant_buckets = {}
    for row in rows:
        thai = (row.get("thai") or "").strip()
        if not thai:
            continue
        bucket = variant_buckets.setdefault(
            thai,
            {
                "thai": thai,
                "count": 0,
                "statuses": Counter(),
                "categories": Counter(),
                "notes": Counter(),
                "sample_keys": [],
            },
        )
        bucket["count"] += 1
        if row.get("status"):
            bucket["statuses"][row["status"]] += 1
        if row.get("category"):
            bucket["categories"][row["category"]] += 1
        if row.get("note"):
            bucket["notes"][row["note"]] += 1
        if row.get("key") and len(bucket["sample_keys"]) < 5 and row["key"] not in bucket["sample_keys"]:
            bucket["sample_keys"].append(row["key"])

    variants = []
    for thai, bucket in variant_buckets.items():
        variants.append(
            {
                "thai": thai,
                "count": bucket["count"],
                "statuses": [name for name, _ in bucket["statuses"].most_common(5)],
                "categories": [name for name, _ in bucket["categories"].most_common(5)],
                "notes": [name for name, _ in bucket["notes"].most_common(5)],
                "sample_keys": bucket["sample_keys"],
            }
        )

    variants.sort(key=lambda item: (-item["count"], item["thai"]))
    preferred = variants[0]["thai"] if variants else None
    substantive_keys = {normalize_variant_key(item["thai"]) for item in variants}
    substantive_conflict = len(substantive_keys) > 1
    return variants, preferred, substantive_conflict


def group_entries(entries, overrides=None):
    grouped = {}
    for entry in entries:
        english = normalize_lookup(entry.get("english") or "")
        thai = normalize_newlines(entry.get("thai") or "").strip()
        if not english or not thai:
            continue

        group = grouped.setdefault(
            english,
            {
                "english": english,
                "display_english": normalize_newlines(entry.get("english") or "").strip(),
                "entry_kind": classify_entry_kind(entry),
                "variants": [],
                "entries": [],
                "token_set": set(),
            },
        )
        normalized_entry = {
            "id": entry.get("id"),
            "english": group["display_english"],
            "thai": thai,
            "table": entry.get("table"),
            "key": entry.get("key"),
            "status": entry.get("status"),
            "note": entry.get("note"),
            "date": entry.get("date"),
            "category": entry.get("category"),
            "entry_kind": group["entry_kind"],
        }
        group["entries"].append(normalized_entry)
        group["display_english"] = normalized_entry["english"]
        group["token_set"].update(extract_tokens(group["display_english"]))

    token_index = {}
    for normalized_english, group in grouped.items():
        variants, preferred, substantive_conflict = build_variant_summary(group["entries"])
        group["variants"] = variants
        group["preferred_thai"] = preferred
        group["conflict"] = len(variants) > 1
        group["substantive_conflict"] = substantive_conflict
        if group["entry_kind"] == "term" and should_auto_match(group["display_english"]):
            for token in group["token_set"]:
                token_index.setdefault(token, set()).add(normalized_english)

    return {"groups": grouped, "token_index": token_index, "overrides": overrides or []}


def summarize_group(group, match_type):
    return {
        "english": group["display_english"],
        "entry_kind": group["entry_kind"],
        "match_type": match_type,
        "conflict": group["conflict"],
        "substantive_conflict": group["substantive_conflict"],
        "preferred_thai": group.get("preferred_thai"),
        "entry_ids": [entry["id"] for entry in group["entries"]],
        "variants": group["variants"],
    }


def summarize_override(override):
    notes = [override["note"]] if override.get("note") else []
    return {
        "english": override["english"],
        "entry_kind": "phrase",
        "match_type": "override",
        "conflict": False,
        "substantive_conflict": False,
        "preferred_thai": override["thai"],
        "entry_ids": [],
        "variants": [
            {
                "thai": override["thai"],
                "count": 1,
                "statuses": [],
                "categories": [],
                "notes": notes,
                "sample_keys": [],
            }
        ],
    }


def find_matches(index, source_text, max_matches):
    grouped = index["groups"]
    overrides = index.get("overrides", [])
    lowered = source_text.casefold()
    normalized_source = normalize_space(lowered)
    normalized_lookup = normalize_lookup(source_text)
    normalized_lookup_folded = normalized_lookup.casefold()

    exact_override = next(
        (
            override
            for override in overrides
            if normalize_lookup(override["english"]).casefold() == normalized_lookup_folded
        ),
        None,
    )
    if exact_override is not None:
        return [summarize_override(exact_override)]

    exact_group = grouped.get(normalized_lookup)
    if exact_group is not None:
        return [summarize_group(exact_group, "exact")]

    raw_matches = []
    for override in overrides:
        spans = [match.span() for match in build_pattern(override["english"]).finditer(source_text)]
        if spans:
            raw_matches.append(
                {
                    "english": override["english"],
                    "summary": summarize_override(override),
                    "priority": 0,
                    "spans": spans,
                }
            )

    candidate_ids = set()
    for token in extract_tokens(source_text):
        candidate_ids.update(index["token_index"].get(token.casefold(), set()))

    for english in candidate_ids:
        group = grouped[english]
        if group["entry_kind"] != "term":
            continue

        folded_term = group["display_english"].casefold()
        normalized_term = normalize_space(folded_term)
        if folded_term not in lowered and normalized_term not in normalized_source:
            continue

        spans = [match.span() for match in build_pattern(group["display_english"]).finditer(source_text)]
        if spans:
            raw_matches.append(
                {
                    "english": group["display_english"],
                    "summary": summarize_group(group, "term"),
                    "priority": 1,
                    "spans": spans,
                }
            )

    filtered = []
    for candidate in sorted(
        raw_matches,
        key=lambda item: (item["priority"], -len(item["english"]), item["english"].lower()),
    ):
        uncovered = []
        for span in candidate["spans"]:
            if not any(
                existing_span[0] <= span[0] and existing_span[1] >= span[1]
                for existing in filtered
                for existing_span in existing["spans"]
            ):
                uncovered.append(span)

        if uncovered:
            candidate["spans"] = uncovered
            filtered.append(candidate)

    filtered.sort(key=lambda item: (item["priority"], -len(item["english"]), item["english"].lower()))
    return [item["summary"] for item in filtered[:max_matches]]


def inspect_term(index, term):
    grouped = index["groups"]
    target = normalize_space(term.casefold())
    results = []
    for group in grouped.values():
        if normalize_space(group["display_english"].casefold()) == target:
            results.append(group)
    results.sort(key=lambda item: item["display_english"].lower())
    return results


def summarize_inspect_group(group):
    return {
        "english": group["display_english"],
        "display_english": group["display_english"],
        "entry_kind": group["entry_kind"],
        "preferred_thai": group.get("preferred_thai"),
        "conflict": group["conflict"],
        "substantive_conflict": group["substantive_conflict"],
        "variants": group["variants"],
        "entries": group["entries"],
    }


def read_source(args):
    if args.text is not None:
        return args.text
    if args.file:
        return Path(args.file).read_text(encoding="utf-8")
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise SystemExit("Provide --file, --text, or piped stdin.")


def print_text_result(result):
    if result["mode"] == "inspect":
        print(f"GLOSSARY {result['glossary']}")
        if result.get("overrides"):
            print(f"OVERRIDES {result['overrides']}")
        print(f"TERM {result['term']}")
        print(f"MATCHES {len(result['results'])}")
        for group in result["results"]:
            print(f"ENGLISH {group['display_english']}")
            print(f"KIND {group['entry_kind']}")
            print(f"PREFERRED {group.get('preferred_thai') or ''}")
            for variant in group["variants"]:
                print(f"  - thai={variant['thai']}")
                if variant["categories"]:
                    print(f"    categories={', '.join(variant['categories'])}")
                if variant["notes"]:
                    print(f"    notes={', '.join(variant['notes'])}")
                if variant["statuses"]:
                    print(f"    statuses={', '.join(variant['statuses'])}")
                if variant["sample_keys"]:
                    print(f"    sample_keys={', '.join(variant['sample_keys'])}")
        return

    print(f"GLOSSARY {result['glossary']}")
    if result.get("overrides"):
        print(f"OVERRIDES {result['overrides']}")
    print(f"CLEANED_SOURCE {'yes' if result['cleaned_changed'] else 'no'}")
    print(f"MATCHES {len(result['matches'])}")
    for match in result["matches"]:
        if match["match_type"] == "override":
            kind = "OVERRIDE"
        else:
            kind = "CONFLICT" if match["conflict"] else "UNIQUE"
        print(
            f"{kind} [{match['match_type']}/{match['entry_kind']}] "
            f"{match['english']} => {match.get('preferred_thai') or ''}"
        )
        for variant in match["variants"][:5]:
            print(f"  - thai={variant['thai']}")
            if variant["categories"]:
                print(f"    categories={', '.join(variant['categories'])}")
            if variant["notes"]:
                print(f"    notes={', '.join(variant['notes'])}")
            if variant["sample_keys"]:
                print(f"    sample_keys={', '.join(variant['sample_keys'])}")


def main():
    args = parse_args()
    glossary_path = discover_glossary(args.glossary)
    overrides_path = discover_overrides(args.overrides)
    grouped = group_entries(
        load_entries(glossary_path),
        overrides=load_overrides(overrides_path),
    )

    if args.term:
        result = {
            "mode": "inspect",
            "glossary": str(glossary_path),
            "overrides": str(overrides_path) if overrides_path else None,
            "term": args.term,
            "results": [summarize_inspect_group(group) for group in inspect_term(grouped, args.term)],
        }
    else:
        source_text = read_source(args)
        cleaned = clean_source(source_text)
        result = {
            "mode": "match",
            "glossary": str(glossary_path),
            "overrides": str(overrides_path) if overrides_path else None,
            "cleaned_changed": cleaned != source_text,
            "matches": find_matches(grouped, cleaned, args.max_matches),
        }

    if args.json:
        json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
        return

    print_text_result(result)


if __name__ == "__main__":
    main()
