#!/bin/sh
# Builds the release ZIP of a QGIS plugin from its git repository.
# Usage: build_zip.sh [REPOSITORY_FOLDER] [GIT_REF]   (defaults: current folder, HEAD)
# The plugin folder inside the ZIP takes the repository name (= package_name, never change it).
# Exclude development files with a .gitattributes at the repository root:
#   .gitignore export-ignore
#   .gitattributes export-ignore
#   tools/ export-ignore
#   tests/ export-ignore
set -e
REPO=${1:-.}
REF=${2:-HEAD}
cd "$REPO"
NAME=$(basename "$(git rev-parse --show-toplevel)")
VERSION=$(git show "$REF:metadata.txt" | sed -n 's/^version=//p' | tr -d '\r ')
mkdir -p dist
git archive --format=zip --prefix="$NAME/" -o "dist/$NAME-$VERSION.zip" "$REF"
echo "$(pwd)/dist/$NAME-$VERSION.zip"
