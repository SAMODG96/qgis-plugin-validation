# Rules of the official QGIS plugin repository

These rules come from the official pages, read on 8 December 2026 (plugins.qgis.org site version 4.6.0):
- https://docs.qgis.org/latest/en/docs/pyqgis_developer_cookbook/plugins/plugins.html (metadata);
- https://plugins.qgis.org/docs/publish (publishing requirements);
- https://plugins.qgis.org/docs/approval (moderator rules);
- https://plugins.qgis.org/docs/security-scanning and its sub-pages tools, rules, skipping, config-files, troubleshooting;
- https://plugins.qgis.org/docs/migrate-qgis4;
- https://plugins.qgis.org/docs/faq.

The rules change: when in doubt, re-read the relevant page.

---

## 1. ZIP structure

| Rule | Level |
|---|---|
| A single folder at the root of the ZIP: the plugin folder (its "package_name"). | Required |
| Folder name: ASCII letters, digits, `_` and `-` only, not starting with a digit. | Required |
| `metadata.txt`, `__init__.py` and `LICENSE` in that folder. | Required |
| `__init__.py` defines `classFactory(iface)`, which returns the plugin object. | Required |
| 25 MB at most. | Required |
| No binaries. | Required (a plugin that uses binaries is not approved) |
| README and icon present. | Recommended |
| No `__MACOSX`, `.git`, `__pycache__` or other hidden folder. | Recommended |
| No generated files: `ui_*.py`, `resources_rc.py`, generated help. | Recommended |
| The plugin and folder names do not repeat the word "plugin". | Recommended |
| The uploaded ZIP matches the code of the repository given in `repository`. | Recommended, checked by moderators |

The folder name cannot be changed after the first release: QGIS would treat the old plugin as uninstalled (FAQ). The displayed name can only be changed by the admin team, on a written request from the author's address.

## 2. metadata.txt

INI file encoded in UTF-8, `[general]` section. No HTML in the texts.

### Required fields

| Field | Content |
|---|---|
| `name` | Short plugin name. |
| `qgisMinimumVersion` | Minimum QGIS version, in dotted notation (`3.22`). |
| `description` | Short text, no HTML. The repository requires a short description **in English**. |
| `about` | Detailed text, no HTML. States external dependencies and restrictions. |
| `version` | Version in dotted notation. Unique for each upload. |
| `author` | Author name. |
| `email` | Author address: shown to logged-in users and in the plugin manager. |
| `repository` | Valid URL of the source code repository. |

### Optional fields

| Field | Content |
|---|---|
| `qgisMaximumVersion` | Empty: set to "major version of qgisMinimumVersion + .99" on upload. `4.99` for QGIS 4. |
| `changelog` | Multi-line text, no HTML. Moderators expect it with every new version. |
| `experimental` | `True` or `False`, for this version only. |
| `deprecated` | `True` or `False`, for the whole plugin. |
| `tags` | Comma-separated list (spaces allowed within a tag). In English; reuse existing tags. |
| `homepage` | Valid URL of a page describing the plugin. Required in practice (see §3). |
| `tracker` | Valid URL for reporting issues. Required in practice (see §3). |
| `icon` | Name or relative path of a "web" image: **PNG or JPEG**. |
| `category` | `Raster`, `Vector`, `Database`, `Mesh` or `Web` (the documentation sometimes omits `Mesh`). Omit it if the plugin lives in the Plugins menu. |
| `plugin_dependencies` | pip-like comma-separated list, using the `name` field of the other plugins: `MyOtherPlugin==1.12,YetAnother`. Since QGIS 3.8. |
| `server` | `True` or `False`: plugin for QGIS Server. |
| `hasProcessingProvider` | `True` or `False`: the plugin provides Processing algorithms. |

`supportsQt6` no longer exists (see §5): remove the line.

### Version

The repository picks the "latest" version by string comparison of the number, not by upload date. Use MAJOR.MINOR.PATCH and always increase the number. A number already uploaded cannot be uploaded a second time.

## 3. Publishing requirements and moderator rules

### Requirements (publish page)

- At least minimal documentation.
- Valid links to the home page (`homepage`), the code repository (`repository`, public, no zipped files), the issues page (`tracker`), and a licence.
- A short description in English.
- Licence compatible with GPL v2 or later. Respect the licences of bundled libraries and resources.
- External dependencies stated in `about`.
- No binaries.
- 25 MB at most.

### Advice (publish page)

- No generated files in the repository.
- No `__MACOSX`, `.git`, `__pycache__` or hidden folders.
- README and LICENSE present.
- No word "plugin" in the name or the folder.
- ZIP code identical to the code repository.
- `QgsNetworkAccessManager` rather than urllib2 or requests.
- Comments in English. Requirements and restrictions in the description.
- Works on Windows, Linux and macOS.

### Validation rules for a new plugin (approval page)

- **Homepage**: must lead to a page describing how the plugin works. Failing that, the README or the code repository. Any other link leads to a rejection.
- **Tracker**: the issues page of the code repository.
- **Code repository**: reachable, public, and not a zipped file. Plugins that use binaries are not approved.
- Random tests check that the plugin installs and runs without crashing QGIS. It must be cross-platform (Unix and Windows).

### New versions of a published plugin

- A `changelog` and an increased version number.
- The homepage, tracker and repository links are checked again.
- "Trusted" users are approved automatically if the scan passes; the others wait for a team member.

### Upload process

1. Structure validation (metadata, package format, size).
2. Confirmation email, then an email with the scan results.
3. Version states:
   - **Validating**: queued or being scanned, not downloadable;
   - **Validated**: no critical issue, ready for approval;
   - **Validated (configured)**: same, with a scan configuration file in the ZIP;
   - **Blocked**: critical issue, neither downloadable nor approvable.
4. Full results in the version's **Security** tab.

## 4. Security scan

### Tools

| Tool | Blocks? | What it looks for |
|---|---|---|
| Bandit | **Yes** (critical rules) | Static analysis of Python: subprocess with shell=True, eval/exec/pickle, SQL injection, hard-coded passwords, weak cryptography… |
| detect-secrets | **Yes** (critical rules) | AWS and cloud credentials, API keys, OAuth tokens, private SSH keys, database connection strings, high-entropy strings. |
| Flake8 | Informational, except a few critical codes | PEP 8 style, syntax errors, undefined names, unused imports and variables. |
| File scan | Informational, except suspicious files | Executable or hidden files, suspicious types (compiled binaries, scripts), unusual permissions. |

The pages contradict each other: the overview says flake8 and the file scan never block, while the rules page classes a few of their codes as critical. To be safe, treat those codes as blocking.

Local check, before uploading:
```
pip install bandit detect-secrets flake8
bandit -r plugin_folder/
detect-secrets scan plugin_folder/
flake8 plugin_folder/
```

A manual rescan refreshes the results but does not change the state. A "Blocked" version cannot be unblocked: fix the issue and upload a new version.

### Rules and severities

205 rules in total (127 active): 68 critical, 61 warnings, 76 info. A critical rule blocks.

**Bandit — critical (blocking)**: B102 (exec), B103 (overly permissive chmod), B105, B106, B107 (hard-coded passwords), B111, B201, B202, B301 (pickle), B302 (marshal), B304, B305 (weak cipher), B306 (mktemp), B307 (eval), B312 (telnetlib), B321 (ftplib), B323, B401 (telnet), B402 (ftplib), B412, B413, B501, B502, B503 (unverified or obsolete TLS), B505 (weak key), B506 (yaml.load), B507 (SSH without host verification), B601, B602 (shell=True), B604, B605 (os.system), B609, B610, B611, B612, B613, B615, B701 (jinja2 without autoescape).

**Bandit — warnings**: B101 (assert), B104, B108 (hard-coded temp folder), B110 (try/except/pass), B112 (try/except/continue), B113 (request without timeout), B303, B308, B310 (urlopen), B311 (random), B313, B314, B315, B316, B317, B318, B319, B320 (XML parsing without defusedxml), B324 (weak hash), B403 (pickle), B405, B406, B407, B408, B409 (XML imports), B504, B508, B509, B603, B606, B607 (subprocess), B608 (SQL built from strings), B614, B702, B703, B704.

**Bandit — info**: B109, B404 (import subprocess), B410, B411.

**detect-secrets — critical**: AWSKeyDetector, ArtifactoryDetector, AzureStorageKeyDetector, BasicAuthDetector, CloudantDetector, DiscordBotTokenDetector, GitHubTokenDetector, GitLabTokenDetector, IbmCloudIamDetector, IbmCosHmacDetector, JwtTokenDetector, MailchimpDetector, NpmDetector, OpenAIDetector, PrivateKeyDetector, PypiTokenDetector, SendGridDetector, SlackDetector, SoftlayerDetector, SquareOAuthDetector, StripeDetector, TelegramBotTokenDetector, TwilioKeyDetector.

**detect-secrets — warnings**: Base64HighEntropyString, HexHighEntropyString, KeywordDetector. **Info**: IPPublicDetector.

**Flake8 — critical**: E901, E902, E999 (syntax error), F821 (undefined name), F823, F831.

**Flake8 — warnings**: C901 (complexity, threshold 10), E101, E711, E712, E713, E714, E721, E722 (bare except), E731, E741, E742, E743, F402, F403, F404, F405, F811, F822, F901, W605.

**Flake8 — info**: about 70 style codes, including E501 (line length, 79 by default), F401 (unused import) and F841 (unused variable).

**File scan** (this part of the page was only read in summary):
- FILE_SUSPICIOUS (critical): suspicious extension, for example .exe, .dll, .so, .sh, .bat, .cmd;
- FILE_BINARY (warning): binary file;
- FILE_EXECUTABLE (warning): executable bit set;
- FILE_HIDDEN (info): file whose name starts with a dot.

### Skipping a rule

- Only rules that are active **and** marked "skippable" can be skipped. By default, critical rules are not; warnings and info are, and info rules are disabled.
- **Web form**: a "Security Rules" panel appears under the file field when rules can be skipped. Turn a rule off to skip it, for this upload only.
- **REST API**: `Authorization: Token …` header, POST to `https://plugins.qgis.org/plugins/<plugin-slug>/version/add/`, one `skip_security_rules` field per code (case-sensitive: `B311`, `KeywordDetector`, `E722`). Unknown or non-skippable codes are silently ignored.
- **XML-RPC**: all skippable rules are skipped automatically.
- Every skip is logged and visible in the Security tab and to administrators.
- The pages do not mention `# nosec` or `# noqa` comments: do not rely on them, use a `.bandit` file instead.

### Configuration files

Only three files are recognised, **in the plugin folder, next to metadata.txt** (not in a sub-folder). Some packaging tools strip files starting with a dot: check that they really are in the ZIP. They give the "Validated (configured)" state, never lift a critical block, and the policy may limit what they suppress.

`.bandit`:
```
[bandit]
skips = B405,B314
exclude = vendor,tests/fixtures
```

`.secrets.baseline`: `detect-secrets scan plugin_folder/ > .secrets.baseline`, review it, then include it. Findings already in the baseline are accepted; new ones are reported.

`.flake8`:
```
[flake8]
extend-ignore = E501
per-file-ignores =
    vendor/*.py: E501,F401,F811
```

### False positive

1. Skip the rule on upload if it is skippable.
2. Or add a configuration file.
3. Or open a ticket for a mandatory rule: https://github.com/qgis/QGIS-Plugins-Website/issues/new?template=security_check.yml (this does not unblock the version).

The scan runs on the repository server; the code is not sent to an outside service.

## 5. QGIS 4 compatibility

- "QGIS 4 Ready" list: `qgisMaximumVersion=4.99` (or higher) in metadata.txt.
- A version is listed for QGIS 4 if `qgisMinimumVersion` ≥ 4.0 or `qgisMaximumVersion` ≥ 4.0:
  - min 3.22, max 4.99: listed for 3.22 and later, and for 4.x;
  - min 4.0, max 4.99: listed for 4.x only;
  - min 3.22, max 3.99: not listed for QGIS 4.
- Without `qgisMaximumVersion`, compatibility runs to the end of the major version of `qgisMinimumVersion`.
- `supportsQt6` was a temporary flag. It was removed from QGIS core and has no effect any more; plugins that relied only on it were removed from the list. **Remove the line.**
- Code: replace Qt5-specific APIs and `PyQt5` imports with `qgis.PyQt`. See the QGIS wiki page "Plugin migration to be compatible with Qt5 and Qt6". In practice:
  - qualified enums: `Qt.AlignmentFlag.AlignLeft` rather than `Qt.AlignLeft`, `QMessageBox.StandardButton.Yes`;
  - `exec()` rather than `exec_()`, which no longer exists in PyQt6 (keep a fallback if QGIS 3 must stay supported);
  - `QAction` comes from `QtGui` in Qt6; `qgis.PyQt.QtWidgets` still provides it for both versions.
- On upload, the pyqgis4-checker tool runs; its results are in the "Qt6 Check" tab. It is informational and does not block.
- Test on a QGIS 4 build (release or nightly).

## 6. Frequently asked questions (FAQ)

- Renaming the displayed name: only through the admin interface, on a written request from the author to the plugin admin team.
- Renaming the folder (package_name): no longer possible. Keep the original identifier.
- Version numbers: string comparison; use MAJOR.MINOR.PATCH.
