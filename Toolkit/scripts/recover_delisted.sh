#!/usr/bin/env bash
# Re-create data/raw/eod2_delisted: the last version of every stock CSV that EOD2 deleted
# from eod2_data (it removes stocks after a year without trading). The deletions are still
# in the repo's git history, which starts in May 2023, so this recovers stocks delisted
# from about mid-2022 onward. Earlier delistings are NOT recoverable this way.
#
#   bash scripts/recover_delisted.sh [output_dir]
set -euo pipefail
OUT="${1:-$(dirname "$0")/../data/raw/eod2_delisted}"
mkdir -p "$OUT"
TMP=$(mktemp -d)
git clone -q --filter=blob:none --no-checkout https://github.com/BennyThadikaran/eod2_data.git "$TMP/h"
cd "$TMP/h"
git log --diff-filter=D --name-only --format='@@%H' -- daily \
  | awk '/^@@/{c=substr($1,3);next} /\.csv$/{print c, $0}' > "$TMP/deleted.txt"
while read -r c f; do git ls-tree "$c^" -- "$f"; done < "$TMP/deleted.txt" | awk '{print $3, $4}' > "$TMP/blobs.txt"
git -c fetch.negotiationAlgorithm=noop fetch -q --no-tags --no-write-fetch-head origin $(cut -d' ' -f1 "$TMP/blobs.txt" | sort -u)
while read -r oid f; do git cat-file -p "$oid" > "$OUT/$(basename "$f")"; done < "$TMP/blobs.txt"
echo "recovered $(ls "$OUT" | wc -l) files into $OUT"
rm -rf "$TMP"
