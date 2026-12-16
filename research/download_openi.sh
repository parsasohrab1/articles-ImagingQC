#!/bin/sh
# Public Open-i Indiana chest radiographs. Not committed.
# Licence: CC BY-NC-ND 4.0. Cite Demner-Fushman et al., JAMIA 2016.
set -eu
dest="${1:-data}"
mkdir -p "$dest"
base="https://openi.nlm.nih.gov/imgs/collections"
curl -L --fail --retry 3 -o "$dest/NLMCXR_reports.tgz" "$base/NLMCXR_reports.tgz"
curl -L --fail --retry 3 -o "$dest/NLMCXR_png.tgz" "$base/NLMCXR_png.tgz"
tar -xzf "$dest/NLMCXR_reports.tgz" -C "$dest"
tar -xzf "$dest/NLMCXR_png.tgz" -C "$dest"
mkdir -p "$dest/png"
find "$dest" -maxdepth 1 -name '*.png' -exec mv {} "$dest/png/" \;
echo "reports: $dest/ecgen-radiology  images: $dest/png"
