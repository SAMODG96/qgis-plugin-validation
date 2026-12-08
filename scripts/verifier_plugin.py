#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Contrôle d'un plugin QGIS avant dépôt sur plugins.qgis.org.

Usage :
    python3 verifier_plugin.py DOSSIER_OU_ZIP [--outils] [--venv CHEMIN_VENV] [--json]

Classe chaque constat en BLOQUANT, AVERTISSEMENT ou INFO, d'après les règles officielles
(voir ../references/regles_completes.md). Code de sortie 1 s'il reste un constat BLOQUANT.
Python 3.8+, bibliothèque standard seulement ; --outils lance Bandit, detect-secrets et flake8.
"""
import argparse
import ast
import configparser
import json
import os
import re
import shutil
import stat
# lance git et les outils d'analyse choisis par l'utilisateur, sans shell
import subprocess  # nosec B404
import sys
import tempfile
import zipfile

BLOQUANT, AVERT, INFO = "BLOQUANT", "AVERTISSEMENT", "INFO"

# auteur et contact attendus par défaut (plugins World Geomatic Solution)
AUTEUR = "World Geomatic Solution (Ouedraogo Salam)"
EMAIL = "worldgeomaticsolutions@gmail.com"

OBLIGATOIRES = ["name", "qgisMinimumVersion", "description", "about", "version", "author", "email",
                "repository"]
CATEGORIES = {"Raster", "Vector", "Database", "Mesh", "Web"}
TAILLE_MAX = 25 * 1024 * 1024

EXT_SUSPECTES = {".exe", ".dll", ".so", ".dylib", ".pyd", ".sh", ".bat", ".cmd", ".com", ".msi",
                 ".ps1", ".bin", ".jar", ".app", ".scr", ".vbs", ".o", ".a", ".lib"}
EXT_TEXTE = {".py", ".txt", ".md", ".rst", ".html", ".htm", ".css", ".js", ".json", ".xml", ".qml",
             ".qrc", ".ui", ".ts", ".svg", ".csv", ".ini", ".cfg", ".yml", ".yaml", ".toml", ".qpt",
             ".qgs", ".sql", ".in", ".pro", ".po", ".pot", ".geojson", ".prj", ".qss", ""}
EXT_IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".ico", ".bmp", ".webp", ".qm"}
CONFIGS_SCAN = {".bandit", ".secrets.baseline", ".flake8"}

# sévérités publiées par le dépôt (https://plugins.qgis.org/docs/security-scanning/rules)
BANDIT_CRITIQUES = set(("B102 B103 B105 B106 B107 B111 B201 B202 B301 B302 B304 B305 B306 B307 B312 "
                        "B321 B323 B401 B402 B412 B413 B501 B502 B503 B505 B506 B507 B601 B602 B604 "
                        "B605 B609 B610 B611 B612 B613 B615 B701").split())
BANDIT_INFOS = {"B109", "B404", "B410", "B411"}
SECRETS_AVERT = {"Base64 High Entropy String", "Hex High Entropy String", "Secret Keyword"}
SECRETS_INFO = {"Public IP (ipv4)", "Public IP"}
FLAKE8_CRITIQUES = {"E901", "E902", "E999", "F821", "F823", "F831"}
FLAKE8_AVERT = set(("C901 E101 E711 E712 E713 E714 E721 E722 E731 E741 E742 E743 F402 F403 F404 F405 "
                    "F811 F822 F901 W605").split())

MOTS_FR = re.compile(r"\b(le|la|les|des|une|est|avec|pour|dans|sur|qui|du|aux|sont|projet|fichier|"
                     r"couche|données)\b", re.I)


class Rapport:
    def __init__(self):
        self.constats = []

    def ajout(self, niveau, regle, message, fichier=""):
        self.constats.append({"niveau": niveau, "regle": regle, "message": message, "fichier": fichier})

    def nombre(self, niveau):
        return sum(1 for c in self.constats if c["niveau"] == niveau)


# ------------------------------------------------------------------ préparation
def preparer(cible, r):
    """Renvoie (dossier du plugin à contrôler, dossier temporaire à effacer ou None, infos du ZIP)."""
    if os.path.isdir(cible):
        dossier = os.path.abspath(cible.rstrip("/\\"))
        copie = _copie_comme_git_archive(dossier, r)
        if copie:
            return copie, os.path.dirname(copie), None
        return dossier, None, None
    if not zipfile.is_zipfile(cible):
        sys.exit("Ni dossier, ni ZIP : %s" % cible)
    infos = {"taille": os.path.getsize(cible)}
    tmp = tempfile.mkdtemp(prefix="verif_qgis_")
    with zipfile.ZipFile(cible) as z:
        noms = z.namelist()
        racines = {n.split("/", 1)[0] for n in noms if n.strip("/")}
        infos["racines"] = sorted(racines)
        infos["executables"] = [i.filename for i in z.infolist()
                                if not i.is_dir() and (i.external_attr >> 16) & 0o111]
        for n in noms:
            if n.startswith("/") or ".." in n.split("/"):
                r.ajout(BLOQUANT, "ZIP_CHEMIN", "Chemin dangereux dans le ZIP", n)
                shutil.rmtree(tmp, ignore_errors=True)
                return None, None, infos
        z.extractall(tmp)  # nosec B202
    if infos["taille"] > TAILLE_MAX:
        r.ajout(BLOQUANT, "TAILLE", "Le ZIP pèse %.1f Mo : 25 Mo au plus." % (infos["taille"] / 1048576))
    if len(racines) != 1:
        r.ajout(BLOQUANT, "ZIP_RACINE", "Le ZIP doit contenir un seul dossier à la racine (trouvé : %s)."
                % ", ".join(sorted(racines)))
        dossier = tmp
    else:
        dossier = os.path.join(tmp, racines.pop())
        if not os.path.isdir(dossier):
            r.ajout(BLOQUANT, "ZIP_RACINE", "La racine du ZIP est un fichier, pas le dossier du plugin.")
    for e in infos["executables"]:
        r.ajout(AVERT, "FILE_EXECUTABLE", "Bit d'exécution positionné.", e)
    return dossier, tmp, infos


def _copie_comme_git_archive(dossier, r):
    """Dossier racine d'un dépôt git : copie seulement ce que « git archive » mettrait dans le ZIP
    (fichiers suivis ou non ignorés, sans les chemins marqués export-ignore). None sinon."""
    git = shutil.which("git")
    if not git or not os.path.isdir(os.path.join(dossier, ".git")):
        return None
    lister = subprocess.run([git, "ls-files", "-co", "--exclude-standard", "-z"],  # nosec B603
                            cwd=dossier, capture_output=True)
    if lister.returncode:
        r.ajout(AVERT, "GIT", "git ne répond pas (%s) : tout le dossier est contrôlé, y compris ce que "
                "git archive exclurait. Contrôlez plutôt le ZIP final, ou lancez le script avec le python3 "
                "du système." % lister.stderr.decode("utf-8", "replace").strip()[:80])
        return None
    fichiers = [f for f in lister.stdout.decode("utf-8", "replace").split("\0") if f]
    # un motif « dossier/ » ne s'applique qu'au dossier : on interroge aussi chaque dossier parent
    parents = {"/".join(f.split("/")[:i]) + "/" for f in fichiers for i in range(1, f.count("/") + 1)}
    chemins = fichiers + sorted(parents)
    attr = subprocess.run([git, "check-attr", "-z", "--stdin", "export-ignore"],  # nosec B603
                          cwd=dossier, input="\0".join(chemins).encode("utf-8"), capture_output=True)
    morceaux = attr.stdout.decode("utf-8", "replace").split("\0")
    marques = {morceaux[i] for i in range(0, len(morceaux) - 2, 3) if morceaux[i + 2] == "set"}
    ignores = {f for f in fichiers if f in marques or
               any("/".join(f.split("/")[:i]) + "/" in marques for i in range(1, f.count("/") + 1))}
    tmp = tempfile.mkdtemp(prefix="verif_qgis_")
    copie = os.path.join(tmp, os.path.basename(dossier))
    for f in fichiers:
        if f in ignores or not os.path.isfile(os.path.join(dossier, f)):
            continue
        cible = os.path.join(copie, f)
        os.makedirs(os.path.dirname(cible), exist_ok=True)
        shutil.copy2(os.path.join(dossier, f), cible)
    r.ajout(INFO, "GIT", "Dépôt git : contrôle des seuls fichiers que « git archive » livrerait (%d exclus par "
            "export-ignore)." % len(ignores))
    return copie


# ------------------------------------------------------------------ fichiers
def controler_fichiers(dossier, r, infos):
    nom = os.path.basename(dossier)
    if not re.match(r"^[A-Za-z_][A-Za-z0-9_-]*$", nom):
        r.ajout(BLOQUANT, "NOM_DOSSIER", "Nom de dossier « %s » : lettres ASCII, chiffres, _ et - seulement, "
                "sans chiffre au début." % nom)
    if "plugin" in nom.lower():
        r.ajout(AVERT, "NOM_PLUGIN", "Le nom du dossier ne doit pas contenir le mot « plugin ».")
    for f in ("metadata.txt", "__init__.py"):
        if not os.path.isfile(os.path.join(dossier, f)):
            r.ajout(BLOQUANT, "FICHIER_OBLIGATOIRE", "Fichier obligatoire absent : %s" % f)
    lic = os.path.join(dossier, "LICENSE")
    if not os.path.isfile(lic):
        autres = [f for f in os.listdir(dossier) if f.upper().startswith(("LICENSE", "LICENCE", "COPYING"))]
        r.ajout(BLOQUANT, "LICENSE", "Fichier LICENSE absent (nom exact, sans extension)%s."
                % (" ; trouvé : %s" % ", ".join(autres) if autres else ""))
    else:
        txt = open(lic, encoding="utf-8", errors="replace").read()
        if not re.search(r"GNU GENERAL PUBLIC LICENSE|GPL|MIT License|Permission is hereby granted|"
                         r"BSD|Apache License|Mozilla Public License|LGPL|EUPL", txt, re.I):
            r.ajout(AVERT, "LICENSE", "Licence non reconnue : elle doit être compatible avec la GPL v2 ou plus.")
        if "Version 2" in txt and "GNU GENERAL PUBLIC LICENSE" in txt and "or later" not in txt.lower() \
                and "any later version" not in txt.lower():
            r.ajout(INFO, "LICENSE", "GPL v2 : vérifiez la mention « or later » (GPL v2 ou plus).")
    if not any(os.path.isfile(os.path.join(dossier, f)) for f in os.listdir(dossier)
               if f.lower().startswith("readme")):
        r.ajout(AVERT, "README", "Pas de README (recommandé).")

    total = 0
    for racine, dirs, fichiers in os.walk(dossier):
        rel_r = os.path.relpath(racine, dossier)
        for d in list(dirs):
            if d in ("__pycache__", "__MACOSX", ".git", ".svn", ".hg", ".idea", ".vscode") or d.startswith("."):
                r.ajout(AVERT, "DOSSIER_INTERDIT", "Dossier à ne pas livrer.", os.path.join(rel_r, d))
                dirs.remove(d)
        for f in fichiers:
            p = os.path.join(racine, f)
            rel = os.path.normpath(os.path.join(rel_r, f))
            total += os.path.getsize(p)
            ext = os.path.splitext(f)[1].lower()
            if f.startswith("."):
                if f in CONFIGS_SCAN and rel_r == ".":
                    r.ajout(INFO, "CONFIG_SCAN", "Fichier de configuration d'analyse : état « Validated "
                            "(configured) ».", rel)
                elif f in CONFIGS_SCAN:
                    r.ajout(AVERT, "CONFIG_SCAN", "Ignoré : doit être à côté de metadata.txt.", rel)
                else:
                    r.ajout(INFO, "FILE_HIDDEN", "Fichier caché.", rel)
                continue
            if ext in (".pyc", ".pyo"):
                r.ajout(AVERT, "FICHIER_INTERDIT", "Fichier compilé Python à ne pas livrer.", rel)
            elif ext in EXT_SUSPECTES:
                r.ajout(BLOQUANT, "FILE_SUSPICIOUS", "Binaire ou script exécutable : les plugins qui utilisent "
                        "des binaires ne sont pas approuvés.", rel)
            elif ext in (".ttf", ".otf", ".woff", ".woff2", ".ttc"):
                r.ajout(AVERT, "FILE_BINARY", "Police embarquée (fichier binaire) : préférez un repli sur les "
                        "polices du système.", rel)
            elif ext not in EXT_TEXTE and ext not in EXT_IMAGES and _est_binaire(p):
                r.ajout(AVERT, "FILE_BINARY", "Fichier binaire : à justifier ou à retirer.", rel)
            if re.match(r"^ui_.*\.py$|^resources(_rc)?\.py$", f):
                r.ajout(AVERT, "FICHIER_GENERE", "Fichier généré à ne pas livrer (générez-le à l'exécution).", rel)
            if f == ".DS_Store" or f == "Thumbs.db":
                r.ajout(AVERT, "FICHIER_INTERDIT", "Fichier système à ne pas livrer.", rel)
            if infos is None and os.stat(p).st_mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH) \
                    and ext not in EXT_SUSPECTES and os.name != "nt":
                r.ajout(INFO, "FILE_EXECUTABLE", "Bit d'exécution positionné (vérifiez le ZIP final).", rel)
    if infos is None and total > TAILLE_MAX:
        r.ajout(BLOQUANT, "TAILLE", "Le plugin pèse %.1f Mo : 25 Mo au plus." % (total / 1048576))


def _est_binaire(chemin):
    with open(chemin, "rb") as f:
        debut = f.read(4096)
    return b"\0" in debut


# ------------------------------------------------------------------ metadata.txt
def controler_metadata(dossier, r, auteur=AUTEUR, email_attendu=EMAIL):
    chemin = os.path.join(dossier, "metadata.txt")
    if not os.path.isfile(chemin):
        return {}
    try:
        texte = open(chemin, encoding="utf-8").read()
    except UnicodeDecodeError:
        r.ajout(BLOQUANT, "METADATA_UTF8", "metadata.txt doit être encodé en UTF-8.")
        return {}
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        cp.read_string(texte)
    except configparser.Error as err:
        r.ajout(BLOQUANT, "METADATA_FORMAT", "metadata.txt illisible : %s" % err)
        return {}
    if not cp.has_section("general"):
        r.ajout(BLOQUANT, "METADATA_FORMAT", "Section [general] absente de metadata.txt.")
        return {}
    m = {k: v.strip() for k, v in cp.items("general")}
    m_cles = {k.lower(): k for k in m}

    def val(nom):
        return m.get(m_cles.get(nom.lower(), nom), "")

    for champ in OBLIGATOIRES:
        if not val(champ):
            r.ajout(BLOQUANT, "METADATA_OBLIGATOIRE", "Champ obligatoire absent ou vide : %s" % champ)
    for champ in ("homepage", "tracker"):
        if not val(champ):
            r.ajout(BLOQUANT, "METADATA_LIENS", "Champ %s absent : les modérateurs refusent un plugin sans "
                    "page d'accueil ni page des problèmes." % champ)
    for champ in ("description", "about", "changelog"):
        if re.search(r"<\s*/?\s*[a-zA-Z][^>]*>", val(champ)):
            r.ajout(BLOQUANT, "METADATA_HTML", "Pas de HTML dans %s." % champ)
    desc = val("description")
    if desc and (len(MOTS_FR.findall(desc)) >= 2 or re.search(r"[éèàùçêâîôû]", desc)):
        r.ajout(AVERT, "DESCRIPTION_ANGLAIS", "La description semble en français : une description courte "
                "en anglais est exigée.")
    if len(desc) > 300:
        r.ajout(INFO, "DESCRIPTION_COURTE", "Description de %d caractères : elle doit rester courte ; le "
                "détail va dans about." % len(desc))
    tags = val("tags")
    if tags and (len(MOTS_FR.findall(tags.replace(",", " "))) or re.search(r"[éèàùç]", tags)):
        r.ajout(AVERT, "TAGS_ANGLAIS", "Mots-clés à écrire en anglais.")
    if not tags:
        r.ajout(INFO, "TAGS", "Pas de mots-clés (tags).")

    version = val("version")
    if version and not re.match(r"^\d+\.\d+(\.\d+)?$", version):
        r.ajout(AVERT, "VERSION", "Version « %s » : préférez MAJOR.MINOR.PATCH (tri par chaîne)." % version)
    for champ in ("qgisMinimumVersion", "qgisMaximumVersion"):
        v = val(champ)
        if v and not re.match(r"^\d+\.\d+(\.\d+)?$", v):
            r.ajout(BLOQUANT, "VERSION_QGIS", "%s doit être en notation pointée (ex. 3.22)." % champ)
    vmin, vmax = val("qgisMinimumVersion"), val("qgisMaximumVersion")
    if re.match(r"^\d+\.\d+", vmin):
        maj_min = float(re.match(r"^(\d+\.\d+)", vmin).group(1))
        maj_max = float(re.match(r"^(\d+\.\d+)", vmax).group(1)) if re.match(r"^\d+\.\d+", vmax) else None
        if maj_min < 4 and (maj_max is None or maj_max < 4):
            r.ajout(INFO, "QGIS4", "Absent de la liste « QGIS 4 Ready » : qgisMaximumVersion=4.99 si le plugin "
                    "est compatible.")
        if maj_max is not None and maj_max < maj_min:
            r.ajout(BLOQUANT, "VERSION_QGIS", "qgisMaximumVersion est inférieure à qgisMinimumVersion.")
    if "supportsqt6" in m_cles:
        r.ajout(AVERT, "SUPPORTSQT6", "supportsQt6 n'existe plus et n'a aucun effet : supprimez la ligne "
                "(utilisez qgisMaximumVersion=4.99).")

    email = val("email")
    if auteur and val("author") and val("author") != auteur:
        r.ajout(AVERT, "AUTEUR", "author « %s » : attendu « %s »." % (val("author"), auteur))
    if email_attendu and email and email.lower() != email_attendu.lower():
        r.ajout(AVERT, "AUTEUR", "email « %s » : attendu « %s »." % (email, email_attendu))
    if email and not re.match(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$", email):
        r.ajout(BLOQUANT, "EMAIL", "Adresse email invalide : %s" % email)
    for champ in ("repository", "homepage", "tracker"):
        u = val(champ)
        if u and not re.match(r"^https?://[^\s]+$", u):
            r.ajout(BLOQUANT, "URL", "%s n'est pas une URL valide : %s" % (champ, u))
        if u and re.search(r"\.(zip|tar|gz|7z|rar)$", u, re.I):
            r.ajout(BLOQUANT, "URL", "%s pointe vers une archive : le dépôt de code doit être consultable." % champ)
    repo, track = val("repository"), val("tracker")
    if repo and track and "github.com" in repo and "/issues" not in track:
        r.ajout(AVERT, "TRACKER", "tracker devrait pointer vers la page des issues du dépôt (…/issues).")

    for champ in ("experimental", "deprecated", "server", "hasProcessingProvider"):
        v = val(champ)
        if v and v.lower() not in ("true", "false"):
            r.ajout(BLOQUANT, "BOOLEEN", "%s doit valoir True ou False (trouvé : %s)." % (champ, v))
    cat = val("category")
    if cat and cat not in CATEGORIES:
        r.ajout(AVERT, "CATEGORIE", "category « %s » : valeurs admises Raster, Vector, Database, Mesh, Web "
                "(sinon omettre le champ)." % cat)
    deps = val("plugin_dependencies")
    if deps and not all(re.match(r"^[^,=<>]+(==[^,]+)?$", d.strip()) for d in deps.split(",")):
        r.ajout(AVERT, "DEPENDANCES", "plugin_dependencies : liste « Nom==version » séparée par des virgules.")
    if not val("changelog"):
        r.ajout(AVERT, "CHANGELOG", "Pas de changelog : les modérateurs l'attendent à chaque version.")

    icone = val("icon")
    if not icone:
        r.ajout(AVERT, "ICONE", "Pas d'icône (icon=).")
    else:
        p = os.path.join(dossier, icone)
        if not os.path.isfile(p):
            r.ajout(BLOQUANT, "ICONE", "Icône introuvable : %s" % icone)
        elif os.path.splitext(icone)[1].lower() not in (".png", ".jpg", ".jpeg"):
            r.ajout(AVERT, "ICONE", "Icône %s : la documentation demande une image web PNG ou JPEG." % icone)
    if re.search(r"\bplugin\b", val("name"), re.I):
        r.ajout(AVERT, "NOM_PLUGIN", "Le nom ne doit pas contenir le mot « plugin ».")
    if re.search(r"(pip install|requires?|dépend|depend)", val("about"), re.I) is None and \
            _imports_externes(dossier):
        r.ajout(AVERT, "DEPENDANCES_EXTERNES", "Bibliothèques externes importées (%s) : à indiquer dans about."
                % ", ".join(sorted(_imports_externes(dossier))[:6]))
    return m


STDLIB_ET_QGIS = set(getattr(sys, "stdlib_module_names", ())) | {
    "qgis", "PyQt5", "PyQt6", "sip", "osgeo", "processing", "numpy", "__future__", "typing_extensions",
    "pkg_resources", "setuptools", "yaml", "dateutil", "six", "psycopg2", "requests", "owslib", "jinja2",
    "pygments", "shapely", "pyproj", "matplotlib", "lxml", "certifi", "urllib3", "chardet", "idna",
    "future", "plotly", "pytz", "PIL", "scipy", "pandas", "packaging"}


def _imports_externes(dossier):
    """Modules importés qui ne sont ni de Python, ni de QGIS, ni du plugin."""
    locaux = set()
    for racine, dirs, fichiers in os.walk(dossier):
        locaux.update(os.path.splitext(f)[0] for f in fichiers if f.endswith(".py"))
        locaux.update(dirs)
    externes = set()
    if not getattr(sys, "stdlib_module_names", None):
        return externes                       # Python < 3.10 : pas de liste fiable
    for racine, _, fichiers in os.walk(dossier):
        for f in fichiers:
            if not f.endswith(".py"):
                continue
            try:
                arbre = ast.parse(open(os.path.join(racine, f), encoding="utf-8", errors="replace").read())
            except SyntaxError:
                continue
            for n in ast.walk(arbre):
                noms = []
                if isinstance(n, ast.Import):
                    noms = [a.name for a in n.names]
                elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
                    noms = [n.module]
                for nom in noms:
                    tete = nom.split(".")[0]
                    if tete not in STDLIB_ET_QGIS and tete not in locaux:
                        externes.add(tete)
    return externes


# ------------------------------------------------------------------ code Python
def controler_code(dossier, r):
    init = os.path.join(dossier, "__init__.py")
    texte_init = open(init, encoding="utf-8", errors="replace").read() if os.path.isfile(init) else None
    if texte_init is not None and not re.search(r"def\s+classFactory\s*\(", texte_init):
        r.ajout(BLOQUANT, "CLASSFACTORY", "__init__.py doit définir classFactory(iface).")
    for racine, dirs, fichiers in os.walk(dossier):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"]
        for f in fichiers:
            if not f.endswith(".py"):
                continue
            p = os.path.join(racine, f)
            rel = os.path.relpath(p, dossier)
            src = open(p, encoding="utf-8", errors="replace").read()
            try:
                arbre = ast.parse(src)
            except SyntaxError as err:
                r.ajout(BLOQUANT, "E999", "Erreur de syntaxe ligne %s : %s" % (err.lineno, err.msg), rel)
                continue
            for n in ast.walk(arbre):
                if isinstance(n, ast.ExceptHandler) and len(n.body) == 1 and \
                        isinstance(n.body[0], (ast.Pass, ast.Continue)):
                    code = "B110" if isinstance(n.body[0], ast.Pass) else "B112"
                    r.ajout(AVERT, code, "except silencieux ligne %d : journalisez l'erreur." % n.lineno, rel)
                if isinstance(n, ast.ExceptHandler) and n.type is None:
                    r.ajout(AVERT, "E722", "except nu ligne %d : précisez l'exception." % n.lineno, rel)
                if isinstance(n, ast.Call):
                    nom = _nom_appel(n.func)
                    if nom in ("eval", "exec"):
                        r.ajout(BLOQUANT, "B307" if nom == "eval" else "B102", "%s() ligne %d." % (nom, n.lineno), rel)
                    if nom in ("os.system", "os.popen"):
                        r.ajout(BLOQUANT, "B605", "%s() ligne %d : lance un shell." % (nom, n.lineno), rel)
                    if any(k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True
                           for k in n.keywords):
                        r.ajout(BLOQUANT, "B602", "shell=True ligne %d." % n.lineno, rel)
                    if nom in ("pickle.load", "pickle.loads", "marshal.load", "marshal.loads"):
                        r.ajout(BLOQUANT, "B301", "%s ligne %d." % (nom, n.lineno), rel)
                    if nom == "yaml.load" and not any(k.arg == "Loader" for k in n.keywords):
                        r.ajout(BLOQUANT, "B506", "yaml.load sans Loader sûr ligne %d." % n.lineno, rel)
                    if nom == "tempfile.mktemp":
                        r.ajout(BLOQUANT, "B306", "tempfile.mktemp ligne %d : utilisez mkstemp." % n.lineno, rel)
                    if nom.endswith("exec_"):
                        r.ajout(INFO, "QT6_EXEC", "exec_() ligne %d : n'existe plus en PyQt6 (QGIS 4), prévoir "
                                "un repli sur exec()." % n.lineno, rel)
                if isinstance(n, (ast.Import, ast.ImportFrom)):
                    mod = n.module if isinstance(n, ast.ImportFrom) else ",".join(a.name for a in n.names)
                    if mod and re.match(r"^PyQt5", mod):
                        r.ajout(AVERT, "QT6_IMPORT", "Import direct de %s ligne %d : passez par qgis.PyQt (QGIS 4)."
                                % (mod, n.lineno), rel)
                    if mod and re.match(r"^(requests|urllib\.request|urllib2|http\.client)", mod):
                        r.ajout(INFO, "RESEAU", "%s ligne %d : QgsNetworkAccessManager est recommandé (proxy, "
                                "authentification QGIS)." % (mod, n.lineno), rel)
            for i, ligne in enumerate(src.splitlines(), 1):
                if re.search(r"""(password|passwd|pwd|secret|token|api_?key)\s*=\s*["'][^"'\s]{4,}["']""",
                             ligne, re.I) and "nosec" not in ligne:
                    r.ajout(BLOQUANT, "SECRET", "Mot de passe, jeton ou clé écrit dans le code ligne %d." % i, rel)
                if re.search(r"-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----", ligne):
                    r.ajout(BLOQUANT, "PrivateKeyDetector", "Clé privée ligne %d." % i, rel)
                if re.search(r"\b(AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{36}|sk-[A-Za-z0-9]{20,}|"
                             r"xox[baprs]-[A-Za-z0-9-]{10,})\b", ligne):
                    r.ajout(BLOQUANT, "detect-secrets", "Jeton ou clé d'API ligne %d." % i, rel)
                if re.search(r"\bQt\.(Align(Left|Right|Center|Top|Bottom|HCenter|VCenter)|Checked|Unchecked|"
                             r"UserRole|WaitCursor|Horizontal|Vertical|ItemIsEnabled|ItemIsUserCheckable)\b",
                             ligne):
                    r.ajout(INFO, "QT6_ENUM", "Énumération non qualifiée ligne %d (ex. Qt.AlignmentFlag.AlignLeft "
                            "en Qt6)." % i, rel)


def _nom_appel(f):
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return _nom_appel(f.value) + "." + f.attr
    return ""


# ------------------------------------------------------------------ outils officiels
def lancer_outils(dossier, r, venv=None):
    def exe(nom):
        if venv:
            p = os.path.join(venv, "Scripts" if os.name == "nt" else "bin", nom)
            if os.path.exists(p) or os.path.exists(p + ".exe"):
                return p
        return shutil.which(nom)

    b = exe("bandit")
    if b:
        res = subprocess.run([b, "-r", dossier, "-f", "json", "-q"], capture_output=True, text=True)  # nosec B603
        try:
            for it in json.loads(res.stdout or "{}").get("results", []):
                code = it["test_id"]
                niv = BLOQUANT if code in BANDIT_CRITIQUES else INFO if code in BANDIT_INFOS else AVERT
                r.ajout(niv, "bandit " + code, "%s (ligne %d)" % (it["issue_text"], it["line_number"]),
                        os.path.relpath(it["filename"], dossier))
        except ValueError:
            r.ajout(AVERT, "bandit", "Sortie de Bandit illisible : %s" % (res.stderr or "")[:200])
    else:
        r.ajout(INFO, "outils", "Bandit absent : pip install bandit (ou --venv).")

    d = exe("detect-secrets")
    if d:
        res = subprocess.run([d, "scan", "--all-files", "."], capture_output=True, text=True,  # nosec B603
                             cwd=dossier)
        try:
            for f, lst in json.loads(res.stdout or "{}").get("results", {}).items():
                for s in lst:
                    t = s.get("type", "")
                    niv = AVERT if t in SECRETS_AVERT else INFO if t in SECRETS_INFO else BLOQUANT
                    r.ajout(niv, "detect-secrets", "%s (ligne %s)" % (t, s.get("line_number")), f)
        except ValueError:
            r.ajout(AVERT, "detect-secrets", "Sortie illisible : %s" % (res.stderr or "")[:200])
    else:
        r.ajout(INFO, "outils", "detect-secrets absent : pip install detect-secrets (ou --venv).")

    f8 = exe("flake8")
    if f8:
        res = subprocess.run([f8, "--max-line-length=120", "--format=%(path)s|%(row)d|%(code)s|%(text)s",  # nosec B603
                              dossier], capture_output=True, text=True)
        par_code = {}
        for ligne in res.stdout.splitlines():
            morceaux = ligne.split("|", 3)
            if len(morceaux) != 4:
                continue
            chemin, row, code, txt = morceaux
            if code in FLAKE8_CRITIQUES:
                r.ajout(BLOQUANT, "flake8 " + code, "%s (ligne %s)" % (txt, row), os.path.relpath(chemin, dossier))
            elif code in FLAKE8_AVERT:
                r.ajout(AVERT, "flake8 " + code, "%s (ligne %s)" % (txt, row), os.path.relpath(chemin, dossier))
            else:
                par_code[code] = par_code.get(code, 0) + 1
        for code, n in sorted(par_code.items()):
            r.ajout(INFO, "flake8 " + code, "%d occurrence(s) (style, non bloquant)." % n)
    else:
        r.ajout(INFO, "outils", "flake8 absent : pip install flake8 (ou --venv).")


# ------------------------------------------------------------------ sortie
def afficher(r, cible):
    ordre = {BLOQUANT: 0, AVERT: 1, INFO: 2}
    print("Contrôle de %s" % cible)
    print("=" * 78)
    for c in sorted(r.constats, key=lambda c: (ordre[c["niveau"]], c["regle"], c["fichier"])):
        lieu = " [%s]" % c["fichier"] if c["fichier"] else ""
        print("%-13s %-22s %s%s" % (c["niveau"], c["regle"], c["message"], lieu))
    print("=" * 78)
    print("%d bloquant(s), %d avertissement(s), %d info(s)."
          % (r.nombre(BLOQUANT), r.nombre(AVERT), r.nombre(INFO)))
    if not r.nombre(BLOQUANT):
        print("Aucun constat bloquant. Faites aussi les contrôles manuels (SKILL.md).")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cible", help="dossier du plugin ou ZIP de publication")
    ap.add_argument("--outils", action="store_true", help="lancer Bandit, detect-secrets et flake8")
    ap.add_argument("--venv", help="environnement virtuel où sont installés les outils")
    ap.add_argument("--json", action="store_true", help="sortie JSON")
    ap.add_argument("--auteur", default=AUTEUR, help="auteur attendu (vide : pas de contrôle)")
    ap.add_argument("--email", default=EMAIL, help="adresse attendue (vide : pas de contrôle)")
    a = ap.parse_args()
    r = Rapport()
    dossier, tmp, infos = preparer(a.cible, r)
    try:
        if dossier and os.path.isdir(dossier):
            controler_fichiers(dossier, r, infos)
            controler_metadata(dossier, r, a.auteur, a.email)
            controler_code(dossier, r)
            if a.outils or a.venv:
                lancer_outils(dossier, r, a.venv)
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    if a.json:
        print(json.dumps(r.constats, ensure_ascii=False, indent=1))
    else:
        afficher(r, a.cible)
    sys.exit(1 if r.nombre(BLOQUANT) else 0)


if __name__ == "__main__":
    main()
