#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Check a QGIS plugin before uploading it to plugins.qgis.org.

Usage:
    python3 check_plugin.py FOLDER_OR_ZIP [--tools] [--venv VENV_PATH] [--json]
                            [--author "Expected Name"] [--email expected@address]

Classifies each finding as BLOCKING, WARNING or INFO, based on the official rules
(see ../references/full_rules.md). Exit code 1 while a BLOCKING finding remains.
Python 3.8+, standard library only; --tools runs Bandit, detect-secrets and flake8.
"""
import argparse
import ast
import configparser
import json
import os
import re
import shutil
import stat
# runs git and the analysis tools chosen by the user, without a shell
import subprocess  # nosec B404
import sys
import tempfile
import zipfile

BLOCKING, WARNING, INFO = "BLOCKING", "WARNING", "INFO"

REQUIRED = ["name", "qgisMinimumVersion", "description", "about", "version", "author", "email",
            "repository"]
CATEGORIES = {"Raster", "Vector", "Database", "Mesh", "Web"}
MAX_SIZE = 25 * 1024 * 1024

SUSPICIOUS_EXT = {".exe", ".dll", ".so", ".dylib", ".pyd", ".sh", ".bat", ".cmd", ".com", ".msi",
                  ".ps1", ".bin", ".jar", ".app", ".scr", ".vbs", ".o", ".a", ".lib"}
TEXT_EXT = {".py", ".txt", ".md", ".rst", ".html", ".htm", ".css", ".js", ".json", ".xml", ".qml",
            ".qrc", ".ui", ".ts", ".svg", ".csv", ".ini", ".cfg", ".yml", ".yaml", ".toml", ".qpt",
            ".qgs", ".sql", ".in", ".pro", ".po", ".pot", ".geojson", ".prj", ".qss", ""}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".bmp", ".webp", ".qm"}
SCAN_CONFIGS = {".bandit", ".secrets.baseline", ".flake8"}

# severities published by the repository (https://plugins.qgis.org/docs/security-scanning/rules)
BANDIT_CRITICAL = set(("B102 B103 B105 B106 B107 B111 B201 B202 B301 B302 B304 B305 B306 B307 B312 "
                       "B321 B323 B401 B402 B412 B413 B501 B502 B503 B505 B506 B507 B601 B602 B604 "
                       "B605 B609 B610 B611 B612 B613 B615 B701").split())
BANDIT_INFO = {"B109", "B404", "B410", "B411"}
SECRETS_WARNING = {"Base64 High Entropy String", "Hex High Entropy String", "Secret Keyword"}
SECRETS_INFO = {"Public IP (ipv4)", "Public IP"}
FLAKE8_CRITICAL = {"E901", "E902", "E999", "F821", "F823", "F831"}
FLAKE8_WARNING = set(("C901 E101 E711 E712 E713 E714 E721 E722 E731 E741 E742 E743 F402 F403 F404 F405 "
                      "F811 F822 F901 W605").split())

# common French, Spanish, Portuguese and German words: a description containing them is probably not English
NON_ENGLISH_WORDS = re.compile(r"\b(le|la|les|des|une|est|avec|pour|dans|sur|qui|du|aux|sont|projet|fichier|"
                               r"couche|données|el|los|las|una|para|con|del|uma|com|não|der|die|das|und|"
                               r"mit|für|ist)\b", re.I)
ACCENTS = re.compile(r"[éèàùçêâîôûñãõäöüß]", re.I)


class Report:
    def __init__(self):
        self.findings = []

    def add(self, level, rule, message, file=""):
        self.findings.append({"level": level, "rule": rule, "message": message, "file": file})

    def count(self, level):
        return sum(1 for c in self.findings if c["level"] == level)


# ------------------------------------------------------------------ preparation
def prepare(target, r):
    """Returns (plugin folder to check, temporary folder to delete or None, ZIP info)."""
    if os.path.isdir(target):
        folder = os.path.abspath(target.rstrip("/\\"))
        copy = _copy_like_git_archive(folder, r)
        if copy:
            return copy, os.path.dirname(copy), None
        return folder, None, None
    if not zipfile.is_zipfile(target):
        sys.exit("Neither a folder nor a ZIP: %s" % target)
    info = {"size": os.path.getsize(target)}
    tmp = tempfile.mkdtemp(prefix="check_qgis_")
    with zipfile.ZipFile(target) as z:
        names = z.namelist()
        roots = {n.split("/", 1)[0] for n in names if n.strip("/")}
        info["roots"] = sorted(roots)
        info["executables"] = [i.filename for i in z.infolist()
                               if not i.is_dir() and (i.external_attr >> 16) & 0o111]
        for n in names:
            if n.startswith("/") or ".." in n.split("/"):
                r.add(BLOCKING, "ZIP_PATH", "Dangerous path in the ZIP", n)
                shutil.rmtree(tmp, ignore_errors=True)
                return None, None, info
        z.extractall(tmp)  # nosec B202
    if info["size"] > MAX_SIZE:
        r.add(BLOCKING, "SIZE", "The ZIP weighs %.1f MB: 25 MB at most." % (info["size"] / 1048576))
    if len(roots) != 1:
        r.add(BLOCKING, "ZIP_ROOT", "The ZIP must contain a single folder at its root (found: %s)."
              % ", ".join(sorted(roots)))
        folder = tmp
    else:
        folder = os.path.join(tmp, roots.pop())
        if not os.path.isdir(folder):
            r.add(BLOCKING, "ZIP_ROOT", "The root of the ZIP is a file, not the plugin folder.")
    for e in info["executables"]:
        r.add(WARNING, "FILE_EXECUTABLE", "Executable bit set.", e)
    return folder, tmp, info


def _copy_like_git_archive(folder, r):
    """Root folder of a git repository: copies only what "git archive" would put in the ZIP
    (tracked or non-ignored files, without paths marked export-ignore). None otherwise."""
    git = shutil.which("git")
    if not git or not os.path.isdir(os.path.join(folder, ".git")):
        return None
    listing = subprocess.run([git, "ls-files", "-co", "--exclude-standard", "-z"],  # nosec B603
                             cwd=folder, capture_output=True)
    if listing.returncode:
        r.add(WARNING, "GIT", "git does not respond (%s): the whole folder is checked, including what "
              "git archive would exclude. Check the final ZIP instead, or run the script with the system "
              "python3." % listing.stderr.decode("utf-8", "replace").strip()[:80])
        return None
    files = [f for f in listing.stdout.decode("utf-8", "replace").split("\0") if f]
    # a "folder/" pattern only applies to the folder: also query every parent folder
    parents = {"/".join(f.split("/")[:i]) + "/" for f in files for i in range(1, f.count("/") + 1)}
    paths = files + sorted(parents)
    attr = subprocess.run([git, "check-attr", "-z", "--stdin", "export-ignore"],  # nosec B603
                          cwd=folder, input="\0".join(paths).encode("utf-8"), capture_output=True)
    parts = attr.stdout.decode("utf-8", "replace").split("\0")
    marked = {parts[i] for i in range(0, len(parts) - 2, 3) if parts[i + 2] == "set"}
    ignored = {f for f in files if f in marked or
               any("/".join(f.split("/")[:i]) + "/" in marked for i in range(1, f.count("/") + 1))}
    tmp = tempfile.mkdtemp(prefix="check_qgis_")
    copy = os.path.join(tmp, os.path.basename(folder))
    for f in files:
        if f in ignored or not os.path.isfile(os.path.join(folder, f)):
            continue
        dest = os.path.join(copy, f)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copy2(os.path.join(folder, f), dest)
    r.add(INFO, "GIT", "Git repository: only the files that \"git archive\" would ship are checked (%d excluded "
          "by export-ignore)." % len(ignored))
    return copy


# ------------------------------------------------------------------ files
def check_files(folder, r, info):
    name = os.path.basename(folder)
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_-]*$", name):
        r.add(BLOCKING, "FOLDER_NAME", "Folder name \"%s\": ASCII letters, digits, _ and - only, "
              "not starting with a digit." % name)
    if "plugin" in name.lower():
        r.add(WARNING, "NAME_PLUGIN", "The folder name must not contain the word \"plugin\".")
    for f in ("metadata.txt", "__init__.py"):
        if not os.path.isfile(os.path.join(folder, f)):
            r.add(BLOCKING, "REQUIRED_FILE", "Required file missing: %s" % f)
    lic = os.path.join(folder, "LICENSE")
    if not os.path.isfile(lic):
        others = [f for f in os.listdir(folder) if f.upper().startswith(("LICENSE", "LICENCE", "COPYING"))]
        r.add(BLOCKING, "LICENSE", "LICENSE file missing (exact name, no extension)%s."
              % ("; found: %s" % ", ".join(others) if others else ""))
    else:
        txt = open(lic, encoding="utf-8", errors="replace").read()
        if not re.search(r"GNU GENERAL PUBLIC LICENSE|GPL|MIT License|Permission is hereby granted|"
                         r"BSD|Apache License|Mozilla Public License|LGPL|EUPL", txt, re.I):
            r.add(WARNING, "LICENSE", "Licence not recognised: it must be compatible with GPL v2 or later.")
        if "Version 2" in txt and "GNU GENERAL PUBLIC LICENSE" in txt and "or later" not in txt.lower() \
                and "any later version" not in txt.lower():
            r.add(INFO, "LICENSE", "GPL v2: check the \"or later\" wording (GPL v2 or later).")
    if not any(os.path.isfile(os.path.join(folder, f)) for f in os.listdir(folder)
               if f.lower().startswith("readme")):
        r.add(WARNING, "README", "No README (recommended).")

    total = 0
    for root, dirs, files in os.walk(folder):
        rel_root = os.path.relpath(root, folder)
        for d in list(dirs):
            if d in ("__pycache__", "__MACOSX", ".git", ".svn", ".hg", ".idea", ".vscode") or d.startswith("."):
                r.add(WARNING, "FORBIDDEN_FOLDER", "Folder that must not be shipped.", os.path.join(rel_root, d))
                dirs.remove(d)
        for f in files:
            p = os.path.join(root, f)
            rel = os.path.normpath(os.path.join(rel_root, f))
            total += os.path.getsize(p)
            ext = os.path.splitext(f)[1].lower()
            if f.startswith("."):
                if f in SCAN_CONFIGS and rel_root == ".":
                    r.add(INFO, "SCAN_CONFIG", "Scan configuration file: \"Validated (configured)\" state.", rel)
                elif f in SCAN_CONFIGS:
                    r.add(WARNING, "SCAN_CONFIG", "Ignored: must sit next to metadata.txt.", rel)
                else:
                    r.add(INFO, "FILE_HIDDEN", "Hidden file.", rel)
                continue
            if ext in (".pyc", ".pyo"):
                r.add(WARNING, "FORBIDDEN_FILE", "Compiled Python file that must not be shipped.", rel)
            elif ext in SUSPICIOUS_EXT:
                r.add(BLOCKING, "FILE_SUSPICIOUS", "Binary or executable script: plugins that use binaries "
                      "are not approved.", rel)
            elif ext in (".ttf", ".otf", ".woff", ".woff2", ".ttc"):
                r.add(WARNING, "FILE_BINARY", "Bundled font (binary file): prefer a fallback on system fonts.", rel)
            elif ext not in TEXT_EXT and ext not in IMAGE_EXT and _is_binary(p):
                r.add(WARNING, "FILE_BINARY", "Binary file: justify it or remove it.", rel)
            if re.match(r"^ui_.*\.py$|^resources(_rc)?\.py$", f):
                r.add(WARNING, "GENERATED_FILE", "Generated file that must not be shipped (generate it at "
                      "runtime).", rel)
            if f == ".DS_Store" or f == "Thumbs.db":
                r.add(WARNING, "FORBIDDEN_FILE", "System file that must not be shipped.", rel)
            if info is None and os.stat(p).st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH) \
                    and ext not in SUSPICIOUS_EXT and os.name != "nt":
                r.add(INFO, "FILE_EXECUTABLE", "Executable bit set (check the final ZIP).", rel)
    if info is None and total > MAX_SIZE:
        r.add(BLOCKING, "SIZE", "The plugin weighs %.1f MB: 25 MB at most." % (total / 1048576))


def _is_binary(path):
    with open(path, "rb") as f:
        head = f.read(4096)
    return b"\0" in head


# ------------------------------------------------------------------ metadata.txt
def check_metadata(folder, r, author="", expected_email=""):
    path = os.path.join(folder, "metadata.txt")
    if not os.path.isfile(path):
        return {}
    try:
        text = open(path, encoding="utf-8").read()
    except UnicodeDecodeError:
        r.add(BLOCKING, "METADATA_UTF8", "metadata.txt must be encoded in UTF-8.")
        return {}
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        cp.read_string(text)
    except configparser.Error as err:
        r.add(BLOCKING, "METADATA_FORMAT", "metadata.txt cannot be read: %s" % err)
        return {}
    if not cp.has_section("general"):
        r.add(BLOCKING, "METADATA_FORMAT", "[general] section missing from metadata.txt.")
        return {}
    m = {k: v.strip() for k, v in cp.items("general")}
    m_keys = {k.lower(): k for k in m}

    def val(name):
        return m.get(m_keys.get(name.lower(), name), "")

    for field in REQUIRED:
        if not val(field):
            r.add(BLOCKING, "METADATA_REQUIRED", "Required field missing or empty: %s" % field)
    for field in ("homepage", "tracker"):
        if not val(field):
            r.add(BLOCKING, "METADATA_LINKS", "%s field missing: moderators reject a plugin without a "
                  "home page and an issues page." % field)
    for field in ("description", "about", "changelog"):
        if re.search(r"<\s*/?\s*[a-zA-Z][^>]*>", val(field)):
            r.add(BLOCKING, "METADATA_HTML", "No HTML in %s." % field)
    desc = val("description")
    if desc and (len(NON_ENGLISH_WORDS.findall(desc)) >= 2 or ACCENTS.search(desc)):
        r.add(WARNING, "DESCRIPTION_ENGLISH", "The description does not look like English: a short "
              "description in English is required.")
    if len(desc) > 300:
        r.add(INFO, "DESCRIPTION_SHORT", "Description of %d characters: keep it short; details go in "
              "about." % len(desc))
    tags = val("tags")
    if tags and (len(NON_ENGLISH_WORDS.findall(tags.replace(",", " "))) or ACCENTS.search(tags)):
        r.add(WARNING, "TAGS_ENGLISH", "Tags must be written in English.")
    if not tags:
        r.add(INFO, "TAGS", "No tags.")

    version = val("version")
    if version and not re.match(r"^\d+\.\d+(\.\d+)?$", version):
        r.add(WARNING, "VERSION", "Version \"%s\": prefer MAJOR.MINOR.PATCH (string sorting)." % version)
    for field in ("qgisMinimumVersion", "qgisMaximumVersion"):
        v = val(field)
        if v and not re.match(r"^\d+\.\d+(\.\d+)?$", v):
            r.add(BLOCKING, "QGIS_VERSION", "%s must use dotted notation (e.g. 3.22)." % field)
    vmin, vmax = val("qgisMinimumVersion"), val("qgisMaximumVersion")
    if re.match(r"^\d+\.\d+", vmin):
        min_major = float(re.match(r"^(\d+\.\d+)", vmin).group(1))
        max_major = float(re.match(r"^(\d+\.\d+)", vmax).group(1)) if re.match(r"^\d+\.\d+", vmax) else None
        if min_major < 4 and (max_major is None or max_major < 4):
            r.add(INFO, "QGIS4", "Not in the \"QGIS 4 Ready\" list: set qgisMaximumVersion=4.99 if the plugin "
                  "is compatible.")
        if max_major is not None and max_major < min_major:
            r.add(BLOCKING, "QGIS_VERSION", "qgisMaximumVersion is lower than qgisMinimumVersion.")
    if "supportsqt6" in m_keys:
        r.add(WARNING, "SUPPORTSQT6", "supportsQt6 no longer exists and has no effect: remove the line "
              "(use qgisMaximumVersion=4.99).")

    email = val("email")
    if author and val("author") and val("author") != author:
        r.add(WARNING, "AUTHOR", "author \"%s\": expected \"%s\"." % (val("author"), author))
    if expected_email and email and email.lower() != expected_email.lower():
        r.add(WARNING, "AUTHOR", "email \"%s\": expected \"%s\"." % (email, expected_email))
    if email and not re.match(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$", email):
        r.add(BLOCKING, "EMAIL", "Invalid email address: %s" % email)
    for field in ("repository", "homepage", "tracker"):
        u = val(field)
        if u and not re.match(r"^https?://[^\s]+$", u):
            r.add(BLOCKING, "URL", "%s is not a valid URL: %s" % (field, u))
        if u and re.search(r"\.(zip|tar|gz|7z|rar)$", u, re.I):
            r.add(BLOCKING, "URL", "%s points to an archive: the code repository must be browsable." % field)
    repo, track = val("repository"), val("tracker")
    if repo and track and "github.com" in repo and "/issues" not in track:
        r.add(WARNING, "TRACKER", "tracker should point to the repository's issues page (…/issues).")

    for field in ("experimental", "deprecated", "server", "hasProcessingProvider"):
        v = val(field)
        if v and v.lower() not in ("true", "false"):
            r.add(BLOCKING, "BOOLEAN", "%s must be True or False (found: %s)." % (field, v))
    cat = val("category")
    if cat and cat not in CATEGORIES:
        r.add(WARNING, "CATEGORY", "category \"%s\": allowed values are Raster, Vector, Database, Mesh, Web "
              "(otherwise omit the field)." % cat)
    deps = val("plugin_dependencies")
    if deps and not all(re.match(r"^[^,=<>]+(==[^,]+)?$", d.strip()) for d in deps.split(",")):
        r.add(WARNING, "DEPENDENCIES", "plugin_dependencies: comma-separated \"Name==version\" list.")
    if not val("changelog"):
        r.add(WARNING, "CHANGELOG", "No changelog: moderators expect one with every version.")

    icon = val("icon")
    if not icon:
        r.add(WARNING, "ICON", "No icon (icon=).")
    else:
        p = os.path.join(folder, icon)
        if not os.path.isfile(p):
            r.add(BLOCKING, "ICON", "Icon not found: %s" % icon)
        elif os.path.splitext(icon)[1].lower() not in (".png", ".jpg", ".jpeg"):
            r.add(WARNING, "ICON", "Icon %s: the documentation asks for a PNG or JPEG web image." % icon)
    if re.search(r"\bplugin\b", val("name"), re.I):
        r.add(WARNING, "NAME_PLUGIN", "The name must not contain the word \"plugin\".")
    if re.search(r"(pip install|requires?|depend)", val("about"), re.I) is None and \
            _external_imports(folder):
        r.add(WARNING, "EXTERNAL_DEPENDENCIES", "External libraries imported (%s): state them in about."
              % ", ".join(sorted(_external_imports(folder))[:6]))
    return m


STDLIB_AND_QGIS = set(getattr(sys, "stdlib_module_names", ())) | {
    "qgis", "PyQt5", "PyQt6", "sip", "osgeo", "processing", "numpy", "__future__", "typing_extensions",
    "pkg_resources", "setuptools", "yaml", "dateutil", "six", "psycopg2", "requests", "owslib", "jinja2",
    "pygments", "shapely", "pyproj", "matplotlib", "lxml", "certifi", "urllib3", "chardet", "idna",
    "future", "plotly", "pytz", "PIL", "scipy", "pandas", "packaging"}


def _external_imports(folder):
    """Imported modules that belong neither to Python, nor to QGIS, nor to the plugin."""
    local = set()
    for root, dirs, files in os.walk(folder):
        local.update(os.path.splitext(f)[0] for f in files if f.endswith(".py"))
        local.update(dirs)
    external = set()
    if not getattr(sys, "stdlib_module_names", None):
        return external                       # Python < 3.10: no reliable list
    for root, _, files in os.walk(folder):
        for f in files:
            if not f.endswith(".py"):
                continue
            try:
                tree = ast.parse(open(os.path.join(root, f), encoding="utf-8", errors="replace").read())
            except SyntaxError:
                continue
            for n in ast.walk(tree):
                names = []
                if isinstance(n, ast.Import):
                    names = [a.name for a in n.names]
                elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
                    names = [n.module]
                for name in names:
                    head = name.split(".")[0]
                    if head not in STDLIB_AND_QGIS and head not in local:
                        external.add(head)
    return external


# ------------------------------------------------------------------ Python code
def check_code(folder, r):
    init = os.path.join(folder, "__init__.py")
    init_text = open(init, encoding="utf-8", errors="replace").read() if os.path.isfile(init) else None
    if init_text is not None and not re.search(r"def\s+classFactory\s*\(", init_text):
        r.add(BLOCKING, "CLASSFACTORY", "__init__.py must define classFactory(iface).")
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
        for f in files:
            if not f.endswith(".py"):
                continue
            p = os.path.join(root, f)
            rel = os.path.relpath(p, folder)
            src = open(p, encoding="utf-8", errors="replace").read()
            try:
                tree = ast.parse(src)
            except SyntaxError as err:
                r.add(BLOCKING, "E999", "Syntax error line %s: %s" % (err.lineno, err.msg), rel)
                continue
            for n in ast.walk(tree):
                if isinstance(n, ast.ExceptHandler) and len(n.body) == 1 and \
                        isinstance(n.body[0], (ast.Pass, ast.Continue)):
                    code = "B110" if isinstance(n.body[0], ast.Pass) else "B112"
                    r.add(WARNING, code, "Silent except line %d: log the error." % n.lineno, rel)
                if isinstance(n, ast.ExceptHandler) and n.type is None:
                    r.add(WARNING, "E722", "Bare except line %d: name the exception." % n.lineno, rel)
                if isinstance(n, ast.Call):
                    name = _call_name(n.func)
                    if name in ("eval", "exec"):
                        r.add(BLOCKING, "B307" if name == "eval" else "B102", "%s() line %d." % (name, n.lineno), rel)
                    if name in ("os.system", "os.popen"):
                        r.add(BLOCKING, "B605", "%s() line %d: starts a shell." % (name, n.lineno), rel)
                    if any(k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True
                           for k in n.keywords):
                        r.add(BLOCKING, "B602", "shell=True line %d." % n.lineno, rel)
                    if name in ("pickle.load", "pickle.loads", "marshal.load", "marshal.loads"):
                        r.add(BLOCKING, "B301", "%s line %d." % (name, n.lineno), rel)
                    if name == "yaml.load" and not any(k.arg == "Loader" for k in n.keywords):
                        r.add(BLOCKING, "B506", "yaml.load without a safe Loader line %d." % n.lineno, rel)
                    if name == "tempfile.mktemp":
                        r.add(BLOCKING, "B306", "tempfile.mktemp line %d: use mkstemp." % n.lineno, rel)
                    if name.endswith("exec_"):
                        r.add(INFO, "QT6_EXEC", "exec_() line %d: no longer exists in PyQt6 (QGIS 4), add a "
                              "fallback on exec()." % n.lineno, rel)
                if isinstance(n, (ast.Import, ast.ImportFrom)):
                    mod = n.module if isinstance(n, ast.ImportFrom) else ",".join(a.name for a in n.names)
                    if mod and re.match(r"^PyQt5", mod):
                        r.add(WARNING, "QT6_IMPORT", "Direct import of %s line %d: go through qgis.PyQt (QGIS 4)."
                              % (mod, n.lineno), rel)
                    if mod and re.match(r"^(requests|urllib\.request|urllib2|http\.client)", mod):
                        r.add(INFO, "NETWORK", "%s line %d: QgsNetworkAccessManager is recommended (proxy, "
                              "QGIS authentication)." % (mod, n.lineno), rel)
            for i, line in enumerate(src.splitlines(), 1):
                if re.search(r"""(password|passwd|pwd|secret|token|api_?key)\s*=\s*["'][^"'\s]{4,}["']""",
                             line, re.I) and "nosec" not in line:
                    r.add(BLOCKING, "SECRET", "Password, token or key written in the code line %d." % i, rel)
                if re.search(r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----", line):
                    r.add(BLOCKING, "PrivateKeyDetector", "Private key line %d." % i, rel)
                if re.search(r"\b(AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36}|sk-[A-Za-z0-9]{20,}|"
                             r"xox[baprs]-[A-Za-z0-9-]{10,})\b", line):
                    r.add(BLOCKING, "detect-secrets", "Token or API key line %d." % i, rel)
                if re.search(r"\bQt\.(Align(Left|Right|Center|Top|Bottom|HCenter|VCenter)|Checked|Unchecked|"
                             r"UserRole|WaitCursor|Horizontal|Vertical|ItemIsEnabled|ItemIsUserCheckable)\b",
                             line):
                    r.add(INFO, "QT6_ENUM", "Unqualified enum line %d (e.g. Qt.AlignmentFlag.AlignLeft "
                          "in Qt6)." % i, rel)


def _call_name(f):
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return _call_name(f.value) + "." + f.attr
    return ""


# ------------------------------------------------------------------ official tools
def run_tools(folder, r, venv=None):
    def exe(name):
        if venv:
            p = os.path.join(venv, "Scripts" if os.name == "nt" else "bin", name)
            if os.path.exists(p) or os.path.exists(p + ".exe"):
                return p
        return shutil.which(name)

    b = exe("bandit")
    if b:
        res = subprocess.run([b, "-r", folder, "-f", "json", "-q"], capture_output=True, text=True)  # nosec B603
        try:
            for it in json.loads(res.stdout or "{}").get("results", []):
                code = it["test_id"]
                level = BLOCKING if code in BANDIT_CRITICAL else INFO if code in BANDIT_INFO else WARNING
                r.add(level, "bandit " + code, "%s (line %d)" % (it["issue_text"], it["line_number"]),
                      os.path.relpath(it["filename"], folder))
        except ValueError:
            r.add(WARNING, "bandit", "Unreadable Bandit output: %s" % (res.stderr or "")[:200])
    else:
        r.add(INFO, "tools", "Bandit missing: pip install bandit (or --venv).")

    d = exe("detect-secrets")
    if d:
        res = subprocess.run([d, "scan", "--all-files", "."], capture_output=True, text=True,  # nosec B603
                             cwd=folder)
        try:
            for f, lst in json.loads(res.stdout or "{}").get("results", {}).items():
                for s in lst:
                    t = s.get("type", "")
                    level = WARNING if t in SECRETS_WARNING else INFO if t in SECRETS_INFO else BLOCKING
                    r.add(level, "detect-secrets", "%s (line %s)" % (t, s.get("line_number")), f)
        except ValueError:
            r.add(WARNING, "detect-secrets", "Unreadable output: %s" % (res.stderr or "")[:200])
    else:
        r.add(INFO, "tools", "detect-secrets missing: pip install detect-secrets (or --venv).")

    f8 = exe("flake8")
    if f8:
        res = subprocess.run([f8, "--max-line-length=120", "--format=%(path)s|%(row)d|%(code)s|%(text)s",  # nosec B603
                              folder], capture_output=True, text=True)
        by_code = {}
        for line in res.stdout.splitlines():
            parts = line.split("|", 3)
            if len(parts) != 4:
                continue
            path, row, code, txt = parts
            if code in FLAKE8_CRITICAL:
                r.add(BLOCKING, "flake8 " + code, "%s (line %s)" % (txt, row), os.path.relpath(path, folder))
            elif code in FLAKE8_WARNING:
                r.add(WARNING, "flake8 " + code, "%s (line %s)" % (txt, row), os.path.relpath(path, folder))
            else:
                by_code[code] = by_code.get(code, 0) + 1
        for code, n in sorted(by_code.items()):
            r.add(INFO, "flake8 " + code, "%d occurrence(s) (style, not blocking)." % n)
    else:
        r.add(INFO, "tools", "flake8 missing: pip install flake8 (or --venv).")


# ------------------------------------------------------------------ output
def display(r, target):
    order = {BLOCKING: 0, WARNING: 1, INFO: 2}
    print("Check of %s" % target)
    print("=" * 78)
    for c in sorted(r.findings, key=lambda c: (order[c["level"]], c["rule"], c["file"])):
        where = " [%s]" % c["file"] if c["file"] else ""
        print("%-9s %-22s %s%s" % (c["level"], c["rule"], c["message"], where))
    print("=" * 78)
    print("%d blocking, %d warning(s), %d info."
          % (r.count(BLOCKING), r.count(WARNING), r.count(INFO)))
    if not r.count(BLOCKING):
        print("No blocking finding. Also run the manual checks (SKILL.md).")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("target", help="plugin folder or release ZIP")
    ap.add_argument("--tools", action="store_true", help="run Bandit, detect-secrets and flake8")
    ap.add_argument("--venv", help="virtual environment where the tools are installed")
    ap.add_argument("--json", action="store_true", help="JSON output")
    ap.add_argument("--author", default="", help="expected author (empty: no check)")
    ap.add_argument("--email", default="", help="expected email address (empty: no check)")
    a = ap.parse_args()
    r = Report()
    folder, tmp, info = prepare(a.target, r)
    try:
        if folder and os.path.isdir(folder):
            check_files(folder, r, info)
            check_metadata(folder, r, a.author, a.email)
            check_code(folder, r)
            if a.tools or a.venv:
                run_tools(folder, r, a.venv)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    if a.json:
        print(json.dumps(r.findings, ensure_ascii=False, indent=1))
    else:
        display(r, a.target)
    sys.exit(1 if r.count(BLOCKING) else 0)


if __name__ == "__main__":
    main()
