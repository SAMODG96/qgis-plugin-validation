# qgis-plugin-validation

Agent skill that gathers the validation rules of the official QGIS plugin repository (https://plugins.qgis.org) and checks a plugin before it is uploaded.

## Contents
- `SKILL.md`: workflow, rules that most often cause a rejection, manual checks, lessons learned from real plugins.
- `references/full_rules.md`: all the rules, page by page (ZIP structure, metadata.txt, publishing, moderator review, security scan with the severity of each rule, configuration files, QGIS 4, FAQ).
- `scripts/check_plugin.py`: automatic check of a plugin folder or ZIP. Python 3.8+ standard library only; `--tools` (or `--venv`) also runs Bandit, detect-secrets and flake8.
- `scripts/build_zip.sh`: release ZIP built from the git repository (`git archive`).

## Using the script
```
python3 scripts/check_plugin.py PLUGIN_FOLDER_OR_ZIP --tools
```
Each finding is classified as BLOCKING, WARNING or INFO. The exit code is 1 while a blocking finding remains.

## Installing the skill
Copy this folder to `~/.claude/skills/qgis-plugin-validation/` (Claude Code), or to the skills folder of your agent.

Rules read on 8 December 2026 from the official pages. They change over time: re-read the cited pages when in doubt.

## Author
World Geomatic Solution (Ouedraogo Salam)  
Contact: worldgeomaticsolutions@gmail.com  
Source (English edition): https://github.com/SAMODG96/qgis-plugin-validation/tree/english  
French edition: https://github.com/SAMODG96/qgis-plugin-validation

## Licence
MIT licence: see the `LICENSE` file. Free to use, modify and redistribute, provided the copyright notice is kept.
