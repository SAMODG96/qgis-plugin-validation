---
name: qgis-plugin-validation
description: Règles de validation du dépôt officiel des extensions QGIS (plugins.qgis.org) et contrôle automatique d'un plugin avant dépôt. À utiliser dès qu'il s'agit de préparer, publier, mettre à jour ou corriger un plugin QGIS pour le dépôt officiel : metadata.txt (champs obligatoires, description en anglais, icône, version), LICENSE, ZIP de publication, analyse de sécurité (Bandit, detect-secrets, flake8, fichiers suspects), version « Blocked », compatibilité « QGIS 4 Ready », règles des modérateurs. Aussi quand l'utilisateur demande si son plugin « respecte les règles de QGIS ».
---

# Validation d'un plugin pour le dépôt officiel QGIS

Le dépôt officiel est https://plugins.qgis.org. Le dépôt d'un ZIP se fait avec un compte OSGeo, par l'utilisateur lui-même : Claude prépare et contrôle, mais ne dépose pas.

Les règles complètes, page par page, sont dans `references/regles_completes.md`. Lis ce fichier avant de dire à l'utilisateur que son plugin « respecte toutes les règles ».

## Marche à suivre

1. **Contrôle automatique.** Lance le script sur le dossier du plugin ou sur le ZIP :
   ```
   python3 scripts/verifier_plugin.py CHEMIN_DU_PLUGIN_OU_DU_ZIP --outils
   ```
   - `--outils` lance aussi Bandit, detect-secrets et flake8 s'ils sont installés. Sinon, installe-les dans un environnement virtuel du dossier temporaire : `python3 -m venv V && V/bin/pip install bandit detect-secrets flake8`, puis `--venv V`.
   - Sur le dossier racine d'un dépôt git, le script ne contrôle que ce que `git archive` livrerait (`.gitignore` et `export-ignore` respectés). Lance-le avec le `python3` du système : le Python de QGIS-LTR sur Mac (Intel sous Rosetta) ne peut pas appeler `git`.
   - Le script classe chaque constat en **BLOQUANT** (refus à coup sûr), **AVERTISSEMENT** (risque de refus par un modérateur, ou alerte du scan) et **INFO**. Il renvoie le code 1 s'il reste un constat bloquant.
2. **Corrige** les constats bloquants, puis les avertissements, puis relance le script jusqu'à ce qu'il ne reste plus rien de bloquant.
3. **Contrôles manuels** que le script ne peut pas faire (voir la liste plus bas).
4. **Construis le ZIP** depuis le dépôt git, pas à la main : `scripts/construire_zip.sh` (git archive, fichiers de développement exclus par `.gitattributes`). Relance le script sur le ZIP obtenu.
5. **Explique à l'utilisateur** comment déposer : https://plugins.qgis.org › Upload a plugin (première version), ou page du plugin › Add version (versions suivantes).

## Auteur et contact des plugins

Les plugins de l'utilisateur sont publiés au nom de World Geomatic Solution. Dans `metadata.txt` :
```
author=World Geomatic Solution (Ouedraogo Salam)
email=worldgeomaticsolutions@gmail.com
```
Reprends les mêmes lignes à la fin de `about` (« Author: … », « Email: … ») et dans la section « Auteur » du README. Le script de contrôle signale un auteur ou une adresse différents (options `--auteur` et `--email` pour un autre auteur).

## Les règles qui font échouer le plus souvent

- **Fichiers obligatoires** dans un dossier unique à la racine du ZIP : `metadata.txt`, `__init__.py` avec `classFactory(iface)`, `LICENSE` (exactement ce nom, sans extension, licence compatible GPL v2 ou plus).
- **metadata.txt**, champs obligatoires : `name`, `qgisMinimumVersion`, `description`, `about`, `version`, `author`, `email`, `repository`. Les modérateurs exigent aussi `homepage` et `tracker` valides. Pas de HTML. Description courte **en anglais**, tags en anglais.
- **Dépôt de code public**, pas un fichier zippé, avec le même code que le ZIP. `homepage` doit décrire le plugin (README du dépôt accepté) ; tout autre lien entraîne un refus. `tracker` = page des problèmes (issues) du dépôt.
- **Pas de binaires** : un plugin qui utilise des binaires n'est pas approuvé (.exe, .dll, .so, .dylib, .pyd, .sh, .bat…). Les polices .ttf/.otf et autres fichiers non texte sont signalés comme binaires : préfère ne pas les embarquer.
- **Pas de** `__pycache__`, `.pyc`, `.git`, `__MACOSX`, dossiers ou fichiers cachés, fichiers générés (`ui_*.py`, `resources_rc.py`). 25 Mo au plus.
- **Analyse de sécurité** : Bandit et detect-secrets **bloquent** sur une règle critique ; la version reste « Blocked » et il faut déposer une nouvelle version (nouveau numéro). Flake8 et l'analyse des fichiers sont surtout informatifs, mais quelques codes sont classés critiques (E999, E901, E902, F821, F823, F831, fichier suspect).
- **Numéro de version** unique et croissant (MAJOR.MINOR.PATCH) : le dépôt trie par comparaison de chaînes.
- **QGIS 4** : `qgisMaximumVersion=4.99` suffit pour la liste « QGIS 4 Ready ». `supportsQt6` n'existe plus : supprime la ligne.
- **Icône** : PNG ou JPEG demandé par la documentation (un SVG passe souvent, mais ajoute un PNG).

## Contrôles manuels

- Le plugin s'installe depuis le ZIP et s'ouvre sans planter QGIS (les modérateurs font des essais au hasard), sous Windows comme sous Linux et macOS.
- Les licences des bibliothèques et ressources embarquées sont respectées et citées.
- Les dépendances externes (bibliothèques Python à installer) sont indiquées dans `about`.
- `homepage`, `tracker` et `repository` s'ouvrent et sont publics.
- Le nom affiché et le nom du dossier ne contiennent pas le mot « plugin » et ne copient pas un plugin existant. Le nom du dossier (package) ne peut plus jamais changer après la première publication.
- Réseau : utiliser `QgsNetworkAccessManager` plutôt que `urllib`/`requests`.
- Commentaires du code en anglais (recommandé, pas bloquant).

## Règles apprises sur des plugins réels

- Un `try/except/pass` ou `except: continue` silencieux est signalé (B110, B112) : journalise l'erreur (`QgsMessageLog` ou `logging`).
- `subprocess` est signalé (B404, B603, B607) : pour ouvrir un dossier ou un fichier, utilise `QDesktopServices.openUrl(QUrl.fromLocalFile(...))`.
- `xml.etree.ElementTree` est signalé (B405, B314, avertissement) : `defusedxml` n'est pas fourni avec QGIS. Ajoute `# nosec B405` / `# nosec B314` en fin de ligne, la justification sur la ligne du dessus : après `nosec`, Bandit lit chaque mot comme un code de règle. Le dépôt ne garantit pas la prise en compte de `nosec` ; la voie officielle est un fichier `.bandit` à côté de metadata.txt (voir les règles).
- Une police embarquée pour l'interface : remplace-la par un repli sur les polices du système (Inter si installée, sinon Helvetica Neue / Segoe UI / DejaVu Sans).
- Ne mets ni mot de passe, ni jeton, ni clé d'API dans le code : detect-secrets bloque.
