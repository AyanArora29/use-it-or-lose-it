#!/bin/sh
# retro_fetch.sh - fetch the Retrosheet regular-season event files for 2015-2025 and convert them with Chadwick's cwevent
# into the layout code/engine/retro_parse.py expects: data/raw/retrosheet/header.csv and events_<season>.csv.
#
# Usage:  sh code/engine/retro_fetch.sh [work_dir]
# Then:   python code/engine/retro_parse.py && python code/engine/wp_count.py build && python code/engine/wp_model.py fit
#         python code/analysis/wp_rebuild_check.py <dir_with_shipped_cubes> data/derived
#
# Source: the Chadwick Baseball Bureau's copy of the Retrosheet event files, https://github.com/chadwickbureau/retrosheet
#         (the Nov 29, 2026 rebuild used commit ee82e50bad713c27df6ca12a81d206de4267e073).
# Tool:   Chadwick 0.10.0, https://github.com/chadwickbureau/chadwick (needs a C compiler and make).
#
# The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may
# contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.
set -e
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
WORK="${1:-$ROOT/data/raw/_retrosheet_work}"
OUT="$ROOT/data/raw/retrosheet"
mkdir -p "$WORK" "$OUT"
cd "$WORK"

if [ ! -x cw/bin/cwevent ]; then
  curl -sL -o chadwick-0.10.0.tar.gz https://github.com/chadwickbureau/chadwick/releases/download/v0.10.0/chadwick-0.10.0.tar.gz
  tar xzf chadwick-0.10.0.tar.gz
  (cd chadwick-0.10.0 && ./configure --prefix="$WORK/cw" > /dev/null && make -j2 > /dev/null && make install > /dev/null)
fi

if [ ! -d retrosheet ]; then
  git clone -q --depth 1 --filter=blob:none --sparse https://github.com/chadwickbureau/retrosheet retrosheet
fi
(cd retrosheet && git sparse-checkout set seasons/2015 seasons/2016 seasons/2017 seasons/2018 seasons/2019 seasons/2020 seasons/2021 seasons/2022 seasons/2023 seasons/2024 seasons/2025 && git rev-parse HEAD)

# regular-season team files only (.EVA, .EVN); all 97 standard and 63 extended cwevent fields
for y in 2015 2016 2017 2018 2019 2020 2021 2022 2023 2024 2025; do
  (cd "retrosheet/seasons/$y" && "$WORK/cw/bin/cwevent" -q -f 0-96 -x 0-62 -y "$y" "$y"*.EVA "$y"*.EVN > "$OUT/events_$y.csv")
  echo "$y: $(wc -l < "$OUT/events_$y.csv") event rows, $(cut -d, -f1 "$OUT/events_$y.csv" | sort -u | wc -l) games"
done
(cd retrosheet/seasons/2025 && "$WORK/cw/bin/cwevent" -q -n -f 0-96 -x 0-62 -y 2025 2025ANA.EVA | head -1 > "$OUT/header.csv")
echo "header fields: $(tr ',' '\n' < "$OUT/header.csv" | wc -l)"
