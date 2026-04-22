---
name: legend-of-ymir-translate-th-v6
description: Translate Legend of YMIR project content from English to Thai with the refreshed EN/TH StringALL glossary, exact phrase overrides, branded-term preflight checks, strict structure preservation, tag cleanup, and Buddhist Era year conversion. Use when working on YMIR announcements, shop or item text, UI strings, event notices, patch notes, support replies, spreadsheet snippets, or other project copy that must keep exact line breaks, bullets, numbering, symbols, placeholders, and protected proper nouns, especially when the user asks for v6 or references the 260421_LYGL_StringALL.xlsx workbook.
---

# Legend of YMIR Thai Translation v6

Apply this skill whenever a Legend of YMIR translation request needs the approved glossary, the latest StringALL wording, and strict output formatting.
Treat v6 as the canonical successor to the earlier v1, v2, v3, v4, and v5 skill variants for new work.

## Workflow

1. Refresh the local glossary asset when a newer StringALL workbook arrives.
   - Run `python3 ~/.codex/skills/legend-of-ymir-translate-th-v6/scripts/build_glossary_from_stringall.py <xlsx-path> --output <legend_of_ymir_glossary_ai_ready.json>`.
   - Use the newest workbook as the source of truth for approved English-to-Thai wording.
   - The bundled glossary shipped with this skill is built from `260421_LYGL_StringALL.xlsx`.
   - The bundled v6 glossary currently contains `59,049` EN/TH rows, `45,866` unique English strings, and `427` English strings with multiple approved Thai variants.
   - The v6 builder emits a reduced bundle that keeps only English, Thai, the source EN/TH column mapping, and the StringALL metadata needed for matching: `table`, `key`, `status`, `note`, `date`, `category`, `entry_kind`, and `search_text`.
   - Keep bare EN/TH workbook rows even when `Table`, `KEY`, `Status`, `NOTE`, `Date`, and `분류` are blank. Treat those rows as approved glossary terms, not as discardable noise.
   - Keep manual exact-phrase fixes that are not in the workbook inside `legend_of_ymir_translation_overrides.json` rather than silently mixing them into the workbook-derived glossary.
   - The builder normalizes escaped line breaks and preserves worksheet metadata such as `KEY`, `NOTE`, and `분류`.

2. Resolve glossary terms and overrides locally before translating.
   - Run `python3 ~/.codex/skills/legend-of-ymir-translate-th-v6/scripts/find_glossary_terms.py --file <path>` for source files.
   - Or pipe ad hoc text to the same script with stdin.
   - The glossary search order is: explicit `--glossary`, `YMIR_GLOSSARY_PATH`, bundled `assets/`, then `legend_of_ymir_glossary_ai_ready.json` in the current directory or its parents.
   - The override search order is: explicit `--overrides`, `YMIR_OVERRIDES_PATH`, bundled `assets/`, then `legend_of_ymir_translation_overrides.json` in the current directory or its parents.
   - If the workspace already contains an older `legend_of_ymir_glossary_ai_ready.json`, pass `--glossary ~/.codex/skills/legend-of-ymir-translate-th-v6/assets/legend_of_ymir_glossary_ai_ready.json` or set `YMIR_GLOSSARY_PATH` so the latest bundled v6 glossary wins.
   - The matcher checks bundled exact phrase overrides first, then exact StringALL sentence matches, then shorter glossary-term matches. Keep an override exactly when it appears. Example: `Share the loot, Share the glory` -> `แบ่งทั้งหมดของเชลยและเกียรติยศ`.
   - If the script prints `CONFLICT`, every listed Thai variant already exists in the translation memory. Use `category`, `note`, `status`, `date`, and `sample_keys` to choose the approved wording that matches the surrounding context. Do not invent a new translation.
   - Use `--term "<english term>"` to inspect every glossary row for one ambiguous term.
   - For patch notes, event notices, class introductions, and live-ops copy, inspect high-signal branded terms explicitly with `--term` even when they seem obvious. Do this for class names, event names, zone names, competitive labels, and new monster or item names such as `YMIR Cup`, `YMIR League`, `Server Battle`, `Muspelbor`, `Spring of Asgard`, and `Sigrun's Memory Fragment`.

3. Run the branded-term preflight before long patch notes or notices.
   - Run `python3 ~/.codex/skills/legend-of-ymir-translate-th-v6/scripts/preflight_translation_terms.py --file <path>`.
   - The preflight reports exact override hits, exact glossary line matches, must-check branded candidates, and unmatched capitalized YMIR terms that need manual inspection.
   - Treat unmatched branded candidates as a pause point before translating the full text.

4. Clean the source before translating.
   - Remove any substring that starts with `:OaiMd`.
   - Remove every `{attrs="..."}`
   - Remove zero-width characters `U+200B`, `U+200C`, and `U+FEFF`.
   - Collapse repeated spaces created by cleanup, but do not change meaningful line breaks, bullets, numbering, or spacing.

5. Translate with strict preservation.
   - Reuse the exact Thai wording from StringALL when the source line or UI label matches it.
   - Reuse the exact Thai wording from the overrides file when the source line matches an approved override.
   - Apply glossary translations exactly when a matched term has one approved Thai rendering.
   - For ambiguous matches, keep the wording family that matches the source context.
   - Dialogue: preserve speaker tone, honorifics, and sentence-final politeness such as `ครับ`, `ค่ะ`, `คะ`, or neutral forms when the translation memory shows them.
   - UI or system text: prefer short label wording used in the same feature or menu instead of dialogue-style prose.
   - Do not translate these proper nouns: `Razer`, `Logitech`, `ASUS`, `WEMADE`, `Legend of YMIR`, `Razer Gold`, `Razer Silver`.
   - Keep the placeholder `[Link]` exactly as `[Link]`. Do not translate it, expand it, or replace the brackets.
   - Translate all other normal English words to Thai, including labels such as `Product`, `Price`, `Item`, `Quantity`, and `Limited Edition`.
   - Preserve the original structure exactly: line breaks, bullet points, spacing, numbering, placeholders, and kept symbols.
   - Exception: if an exact StringALL match already has approved Thai line breaks, keep that approved layout instead of forcing the English line count.
   - Keep special symbols exactly as written, including `① ② ③ ④ ⑤ ⑥ ⑦ ⑧ ⑨ ▶ ＊ ✔ ■ ※`.
   - Never insert zero-width or invisible characters.
   - Never introduce Korean-script Hangul characters into the Thai output unless the exact same Hangul characters already appear intentionally in the source. Treat this as a blocker, not a stylistic preference.
   - The list marker `ㆍ` is commonly preserved from the source and is allowed when it already exists in the input.

6. Convert years.
   - Convert CE or AD years to Thai Buddhist Era numbers by adding `543`.
   - Change only the year number. Example: `2025` becomes `2568`.
   - Do not change unrelated numeric quantities.

7. Validate when the job is long, repetitive, or file-based.
   - Run `python3 ~/.codex/skills/legend-of-ymir-translate-th-v6/scripts/validate_translation_output.py --source-file <source> --output-file <candidate>` if you write a candidate translation to disk before replying.
   - The validator checks for a single code block, leftover tags, zero-width characters, unexpected Hangul leakage, protected proper nouns, special symbols, line-count drift, and leftover Gregorian years.
   - Bare numeric score rows such as `1000` or `2000` are ignored by the year warning logic when the source already used those exact values.
   - Treat validator failures as blockers. Treat year warnings as a prompt to recheck Gregorian-year conversion manually.

8. Return the translation.
   - Output the final translation inside one fenced Markdown code block only.
   - Do not add explanations, comments, or extra text outside the code block.

## Batch Files

Use the batch helper for `.txt` and `.csv` files instead of translating a large file in one shot.

1. Prepare a workdir.
   - Run `python3 ~/.codex/skills/legend-of-ymir-translate-th-v6/scripts/batch_translate_files.py prepare <input-file> --output-dir <workdir>`.
   - For CSV, pass `--columns title,description,...` when the target columns are known. If omitted, the script auto-detects likely text columns.
   - CSV batch output appends `<column>_th` by default. Pass `--replace-columns` only when the original English columns should be overwritten.
   - Pass `--glossary` and `--overrides` explicitly when you need to force the bundled v6 assets in a workspace that already contains older local copies.
   - The workdir contains `manifest.json`, `translations.jsonl`, and `chunks/chunk-*.jsonl`.

2. Translate chunk files.
   - Fill the `translation` field inside each `chunks/chunk-*.jsonl` record.
   - Preserve per-cell or per-line structure exactly.
   - Use the embedded `glossary_matches` and `row_context` data to resolve ambiguous glossary variants.

3. Merge the finished chunks.
   - Run `python3 ~/.codex/skills/legend-of-ymir-translate-th-v6/scripts/batch_translate_files.py merge <workdir> --output <translated-file>`.
   - The merge command validates missing translations, forbidden tags, zero-width characters, unexpected Hangul leakage, proper nouns, special symbols, and line-count drift before writing the output.
   - Pass `--allow-partial` only if untranslated records should fall back to the source text.

4. Review the merged artifact.
   - For `.txt`, inspect the final text file.
   - For `.csv`, confirm the translated columns and spot-check rows with `CONFLICT` glossary matches or heavy `row_context`.

## Guardrails

- If the source already contains Thai, keep approved Thai wording unless it conflicts with the glossary or proper noun rules.
- If a workbook row has approved English and Thai but blank StringALL metadata, still reuse it exactly as a valid term-level approval.
- If a glossary match is clearly generic and the context shows it is ordinary prose rather than a game term, prefer the natural Thai translation instead of forcing an unrelated glossary label.
- If a conflict differs only by line break or punctuation, keep the variant that best preserves the source layout.
- If a conflict differs by politeness or honorifics, keep the variant that matches the speaker or UI context shown by `NOTE` and `분류`.
- If an exact branded YMIR term already has approved Thai in StringALL, keep that approved form exactly. Example: `YMIR Cup` -> `YMIR คัพ`.
- If `[Link]` appears in the source, preserve every occurrence as `[Link]` in the output.
- If `Patch Notes` appears, keep the approved override `รายละเอียดแพตช์` even though that wording is maintained in the overrides asset instead of the workbook-derived glossary.
- If the preflight flags an unmatched branded candidate, inspect it before translating the full text.
- If the source layout and natural Thai wording conflict, preserve the source layout.
- If any stray Hangul appears in a Thai draft, stop and replace it before returning the translation. Do not assume mixed Thai-Korean glyphs are safe.
