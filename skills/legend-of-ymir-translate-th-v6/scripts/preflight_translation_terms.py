#!/usr/bin/env python3

import argparse
import json
import re
import sys
from pathlib import Path

from find_glossary_terms import (
    clean_source,
    discover_glossary,
    discover_overrides,
    group_entries,
    inspect_term,
    load_entries,
    load_overrides,
    normalize_lookup,
)


CANDIDATE_RE = re.compile(
    r"\b[A-Z][A-Za-z0-9'._:-]*(?:[ \t]+(?:[A-Z][A-Za-z0-9'._:-]*|of|the|and|for|to|in|on|vs)){0,5}"
)
KEYWORD_HINTS = (
    "ymir",
    "rune",
    "panteric",
    "league",
    "cup",
    "battle",
    "asgard",
    "blazon",
    "seal",
    "treasure",
    "island",
    "castle",
    "hall",
    "sindri",
    "norn",
    "yggdrasil",
    "governance",
    "genesis",
    "idun",
    "muspel",
    "sigrun",
    "valkyrie",
    "disir",
    "muninn",
    "steam",
    "skoll",
    "hati",
    "cooperation",
    "blessing",
)
GENERIC_CANDIDATES = {
    "All Server",
    "Events",
    "Main Updates",
    "New Additions",
    "Patch Notes",
    "Steam Server Exclusive",
    "Update Details",
}


def parse_args():
    parser = argparse.ArgumentParser(
        description="Preflight Legend of YMIR source text for overrides and branded term checks."
    )
    parser.add_argument("--file", help="Read source text from a file.")
    parser.add_argument("--text", help="Read source text from an inline argument.")
    parser.add_argument(
        "--glossary",
        help="Path to the glossary JSON. Defaults to the bundled v6 glossary, then workspace discovery.",
    )
    parser.add_argument(
        "--overrides",
        help="Path to the overrides JSON. Defaults to the bundled overrides asset, then workspace discovery.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON instead of plain text.",
    )
    return parser.parse_args()


def read_source(args):
    if args.text is not None:
        return args.text
    if args.file:
        return Path(args.file).read_text(encoding="utf-8")
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise SystemExit("Provide --file, --text, or piped stdin.")


def collect_candidates(source_text):
    candidates = {}
    for line in source_text.splitlines():
        for match in CANDIDATE_RE.finditer(line):
            phrase = match.group(0).strip("[](){}.,:;!?\"'")
            if len(phrase) < 3 or phrase in GENERIC_CANDIDATES:
                continue
            folded = phrase.casefold()
            if not any(hint in folded for hint in KEYWORD_HINTS):
                continue
            candidates.setdefault(normalize_lookup(phrase), phrase)
    return [candidates[key] for key in sorted(candidates)]


def main():
    args = parse_args()
    source_text = clean_source(read_source(args))
    glossary_path = discover_glossary(args.glossary)
    overrides_path = discover_overrides(args.overrides)
    overrides = load_overrides(overrides_path)
    index = group_entries(load_entries(glossary_path), overrides=overrides)

    override_lookup = {
        normalize_lookup(item["english"]).casefold(): item for item in overrides
    }
    lines = [line.strip() for line in source_text.splitlines() if line.strip()]

    override_hits = []
    exact_glossary_hits = []
    seen_overrides = set()
    seen_glossary = set()

    for line in lines:
        normalized = normalize_lookup(line)
        normalized_folded = normalized.casefold()

        override = override_lookup.get(normalized_folded)
        if override and normalized_folded not in seen_overrides:
            seen_overrides.add(normalized_folded)
            override_hits.append(
                {
                    "english": override["english"],
                    "thai": override["thai"],
                    "note": override.get("note"),
                }
            )

        group = index["groups"].get(normalized)
        if group and normalized not in seen_glossary:
            seen_glossary.add(normalized)
            exact_glossary_hits.append(
                {
                    "english": group["display_english"],
                    "thai": group.get("preferred_thai"),
                    "entry_kind": group["entry_kind"],
                }
            )

    must_check_terms = []
    unmatched_candidates = []
    for candidate in collect_candidates(source_text):
        groups = inspect_term(index, candidate)
        if groups:
            must_check_terms.append(
                {
                    "english": candidate,
                    "preferred_thai": groups[0].get("preferred_thai"),
                    "source": "glossary",
                }
            )
            continue

        normalized_folded = normalize_lookup(candidate).casefold()
        override = override_lookup.get(normalized_folded)
        if override:
            must_check_terms.append(
                {
                    "english": candidate,
                    "preferred_thai": override["thai"],
                    "source": "override",
                }
            )
            continue

        must_check_terms.append(
            {
                "english": candidate,
                "preferred_thai": None,
                "source": "unmatched",
            }
        )
        unmatched_candidates.append(candidate)

    result = {
        "glossary": str(glossary_path),
        "overrides": str(overrides_path) if overrides_path else None,
        "override_hits": override_hits,
        "exact_glossary_hits": exact_glossary_hits,
        "must_check_terms": must_check_terms,
        "unmatched_candidates": unmatched_candidates,
    }

    if args.json:
        json.dump(result, sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
        return

    print(f"GLOSSARY {result['glossary']}")
    if result["overrides"]:
        print(f"OVERRIDES {result['overrides']}")
    print(f"OVERRIDE_HITS {len(override_hits)}")
    for item in override_hits:
        print(f"OVERRIDE {item['english']} => {item['thai']}")
    print(f"EXACT_GLOSSARY_HITS {len(exact_glossary_hits)}")
    for item in exact_glossary_hits:
        print(f"EXACT {item['english']} => {item['thai'] or ''}")
    print(f"MUST_CHECK {len(must_check_terms)}")
    for item in must_check_terms:
        print(
            f"CHECK [{item['source']}] {item['english']} => "
            f"{item['preferred_thai'] or ''}"
        )
    print(f"UNMATCHED {len(unmatched_candidates)}")
    for item in unmatched_candidates:
        print(f"UNMATCHED_TERM {item}")


if __name__ == "__main__":
    main()
