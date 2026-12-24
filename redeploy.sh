#!/bin/bash
# Rigenera il sito (dist/) e crea site_new.zip con index.html alla radice.
# Poi caricare lo zip su Netlify: Deploys -> "Choose files for a new version".
set -e
cd "$(dirname "$0")"
python3 build_site.py
rm -f site_new.zip
(cd dist && zip -qr ../site_new.zip .)
echo "zip: $(unzip -l site_new.zip | tail -1)"
