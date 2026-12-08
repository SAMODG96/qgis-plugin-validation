#!/bin/sh
# Construit le ZIP de publication d'un plugin QGIS depuis son dépôt git.
# Usage : construire_zip.sh [DOSSIER_DU_DEPOT] [REF_GIT]   (défauts : dossier courant, HEAD)
# Le dossier du plugin dans le ZIP prend le nom du dépôt (= package_name, à ne jamais changer).
# Exclure les fichiers de développement avec un .gitattributes à la racine du dépôt :
#   .gitignore export-ignore
#   .gitattributes export-ignore
#   outils/ export-ignore
#   tests/ export-ignore
set -e
DEPOT=${1:-.}
REF=${2:-HEAD}
cd "$DEPOT"
NOM=$(basename "$(git rev-parse --show-toplevel)")
VERSION=$(git show "$REF:metadata.txt" | sed -n 's/^version=//p' | tr -d '\r ')
mkdir -p dist
git archive --format=zip --prefix="$NOM/" -o "dist/$NOM-$VERSION.zip" "$REF"
echo "$(pwd)/dist/$NOM-$VERSION.zip"
