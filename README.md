# qgis-plugin-validation

**English edition:** branche [`english`](https://github.com/SAMODG96/qgis-plugin-validation/tree/english) (scripts `check_plugin.py` et `build_zip.sh`, règles `references/full_rules.md`).

Skill Claude Code qui réunit les règles de validation du dépôt officiel des extensions QGIS (https://plugins.qgis.org) et contrôle un plugin avant son dépôt.

## Contenu
- `SKILL.md` : marche à suivre, règles qui font échouer le plus souvent, contrôles manuels, règles apprises sur des plugins réels.
- `references/regles_completes.md` : toutes les règles, page par page (structure du ZIP, metadata.txt, publication, validation par les modérateurs, analyse de sécurité avec la sévérité de chaque règle, fichiers de configuration, QGIS 4, FAQ).
- `scripts/verifier_plugin.py` : contrôle automatique d'un dossier de plugin ou d'un ZIP. Bibliothèque standard Python 3.8+ ; `--outils` (ou `--venv`) lance aussi Bandit, detect-secrets et flake8.
- `scripts/construire_zip.sh` : ZIP de publication à partir du dépôt git (`git archive`).

## Utilisation du script
```
python3 scripts/verifier_plugin.py CHEMIN_DU_PLUGIN_OU_DU_ZIP --outils
```
Chaque constat est classé BLOQUANT, AVERTISSEMENT ou INFO. Le code de sortie vaut 1 s'il reste un constat bloquant.

## Installation du skill
Copier ce dossier dans `~/.claude/skills/qgis-plugin-validation/`.

Règles lues le 8 décembre 2026 sur les pages officielles. Elles évoluent : relire les pages citées en cas de doute.

## Auteur
World Geomatic Solution (Ouedraogo Salam)  
Contact : worldgeomaticsolutions@gmail.com

## Licence
Licence MIT : voir le fichier `LICENSE`. Utilisation, modification et redistribution libres, à condition de conserver la mention de copyright.
