cd "$(dirname "$0")/../../../.."
nice python3 art/explore/fp-biochamber/build.py | grep quads
nice python3 art/explore/_shared2/present.py fp-biochamber --model biochamber > /dev/null
nice python3 art/explore/_shared2/check.py fp-biochamber | grep -i "biochamber\|fail\|pass" | head
