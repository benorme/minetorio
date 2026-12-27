cd "$(dirname "$0")/../../../.."
nice python3 art/explore/fp-bulk-inserters/build.py | head -2
nice python3 art/explore/fp-bulk-inserters/tools/family.py
for k in bulk-inserter stack-inserter; do nice python3 art/explore/_shared2/present.py fp-bulk-inserters --model $k >/dev/null; done
nice python3 art/explore/_shared2/check.py fp-bulk-inserters | grep -iv "/ " | tail -8
