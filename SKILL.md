---
name: qgis-plugin-validation
description: Use when the user asks to prepare, publish, update or fix a QGIS plugin for the official repository (plugins.qgis.org), or asks whether their plugin "meets the QGIS rules". Checks metadata.txt (required fields, English description, icon, version), LICENSE, the release ZIP, the security scan (Bandit, detect-secrets, flake8, suspicious files), "Blocked" versions, "QGIS 4 Ready" compatibility and moderator rules, with a ready-to-run checker script.
---

# Validating a plugin for the official QGIS repository

The official repository is https://plugins.qgis.org. A ZIP is uploaded by the user themselves, with an OSGeo account: Claude prepares and checks, but does not upload.

The full rules, page by page, are in `references/full_rules.md`. Read that file before telling the user that their plugin "meets all the rules".

## Workflow

1. **Automatic check.** Run the script on the plugin folder or on the ZIP:
   ```
   python3 scripts/check_plugin.py PLUGIN_FOLDER_OR_ZIP --tools
   ```
   - `--tools` also runs Bandit, detect-secrets and flake8 if they are installed. Otherwise, install them in a virtual environment in a temporary folder: `python3 -m venv V && V/bin/pip install bandit detect-secrets flake8`, then pass `--venv V`.
   - On the root folder of a git repository, the script only checks what `git archive` would ship (`.gitignore` and `export-ignore` are honoured). Run it with the system `python3`: on a Mac, the Python bundled with QGIS-LTR (Intel build under Rosetta) cannot call `git`.
   - The script classifies each finding as **BLOCKING** (certain rejection), **WARNING** (risk of rejection by a moderator, or a scan alert) and **INFO**. It exits with code 1 while a blocking finding remains.
   - `--author "Name"` and `--email address` also check that `author` and `email` in metadata.txt match the expected values.
2. **Fix** the blocking findings, then the warnings, then run the script again until nothing blocking is left.
3. **Manual checks** that the script cannot do (see the list below).
4. **Build the ZIP** from the git repository, not by hand: `scripts/build_zip.sh` (git archive, development files excluded through `.gitattributes`). Run the script again on the resulting ZIP.
5. **Tell the user how to upload**: https://plugins.qgis.org › Upload a plugin (first version), or the plugin page › Add version (later versions).

## Rules that most often cause a rejection

- **Required files** in a single folder at the root of the ZIP: `metadata.txt`, `__init__.py` with `classFactory(iface)`, `LICENSE` (exactly this name, no extension, a licence compatible with GPL v2 or later).
- **metadata.txt**, required fields: `name`, `qgisMinimumVersion`, `description`, `about`, `version`, `author`, `email`, `repository`. Moderators also require valid `homepage` and `tracker`. No HTML. Short description **in English**, tags in English.
- **Public code repository**, not a zipped file, holding the same code as the ZIP. `homepage` must describe the plugin (the repository README is accepted); any other link leads to a rejection. `tracker` = the repository's issues page.
- **No binaries**: a plugin that uses binaries is not approved (.exe, .dll, .so, .dylib, .pyd, .sh, .bat…). .ttf/.otf fonts and other non-text files are reported as binaries: better not to bundle them.
- **No** `__pycache__`, `.pyc`, `.git`, `__MACOSX`, hidden files or folders, generated files (`ui_*.py`, `resources_rc.py`). 25 MB at most.
- **Security scan**: Bandit and detect-secrets **block** on a critical rule; the version stays "Blocked" and a new version (new number) must be uploaded. Flake8 and the file scan are mostly informational, but a few codes are critical (E999, E901, E902, F821, F823, F831, suspicious file).
- **Version number** unique and increasing (MAJOR.MINOR.PATCH): the repository sorts versions by string comparison.
- **QGIS 4**: `qgisMaximumVersion=4.99` is enough to appear in the "QGIS 4 Ready" list. `supportsQt6` no longer exists: remove the line.
- **Icon**: PNG or JPEG, as the documentation asks (an SVG often passes, but add a PNG).

## Manual checks

- The plugin installs from the ZIP and opens without crashing QGIS (moderators run random tests), on Windows as well as Linux and macOS.
- Licences of bundled libraries and resources are respected and credited.
- External dependencies (Python libraries to install) are stated in `about`.
- `homepage`, `tracker` and `repository` open and are public.
- The displayed name and the folder name do not contain the word "plugin" and do not copy an existing plugin. The folder (package) name can never change after the first release.
- Network: use `QgsNetworkAccessManager` rather than `urllib`/`requests`.
- Code comments in English (recommended, not blocking).

## Lessons learned from real plugins

- A silent `try/except/pass` or `except: continue` is reported (B110, B112): log the error (`QgsMessageLog` or `logging`).
- `subprocess` is reported (B404, B603, B607): to open a folder or a file, use `QDesktopServices.openUrl(QUrl.fromLocalFile(...))`.
- `xml.etree.ElementTree` is reported (B405, B314, warning): `defusedxml` is not shipped with QGIS. Add `# nosec B405` / `# nosec B314` at the end of the line, with the justification on the line above: after `nosec`, Bandit reads every word as a rule code. The repository does not guarantee that `nosec` is honoured; the official route is a `.bandit` file next to metadata.txt (see the rules).
- A font bundled for the interface: replace it with a fallback on system fonts (Inter if installed, otherwise Helvetica Neue / Segoe UI / DejaVu Sans).
- Never put a password, token or API key in the code: detect-secrets blocks.
