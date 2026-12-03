#!/usr/bin/env bash
# Produit dist/renta.zip, à importer dans Claude ou ChatGPT. Les fichiers propres au cabinet
# (mon-bareme, mon-modele, ma-marque) sont inclus s'ils existent : c'est votre copie.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p dist
rm -f dist/renta.zip
zip -rq dist/renta.zip renta -x '*/__pycache__/*' '*.pyc' 'renta/sortie/*'
echo "dist/renta.zip"
