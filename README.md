# Legend of YMIR Thai v6 Skill

Public share repo for the full `legend-of-ymir-translate-th-v6` Codex skill.

## Repo

https://github.com/nuttyjibaso-svg/legend-of-ymir-translate-th-v6-share

## Included

- `skills/legend-of-ymir-translate-th-v6/SKILL.md`
- `skills/legend-of-ymir-translate-th-v6/agents/openai.yaml`
- `skills/legend-of-ymir-translate-th-v6/assets/legend_of_ymir_glossary_ai_ready.json`
- `skills/legend-of-ymir-translate-th-v6/assets/legend_of_ymir_translation_overrides.json`
- `skills/legend-of-ymir-translate-th-v6/scripts/`

## Install

```bash
git clone https://github.com/nuttyjibaso-svg/legend-of-ymir-translate-th-v6-share.git
cd legend-of-ymir-translate-th-v6-share
python3 install.py
```

The installer will:

- install Python dependencies from `requirements.txt`
- copy the skill folder into `$CODEX_HOME/skills` or `~/.codex/skills`

After install, restart Codex.

## Use

Example prompt:

```text
Use $legend-of-ymir-translate-th-v6 to translate this Legend of YMIR notice from English to Thai with the refreshed StringALL glossary, override checks, branded-term preflight, and strict formatting preservation.
```

Batch file example:

```text
Use $legend-of-ymir-translate-th-v6 to prepare and translate this Legend of YMIR TXT or CSV file to Thai.
```

## Notes

- `requirements.txt` includes `openpyxl` for the glossary rebuild script.
- The shared copy includes the full skill folder, not only `SKILL.md`.

## Manual install

If needed, copy `skills/legend-of-ymir-translate-th-v6/` into `$CODEX_HOME/skills/`, then run:

```bash
python3 -m pip install -r requirements.txt
```
