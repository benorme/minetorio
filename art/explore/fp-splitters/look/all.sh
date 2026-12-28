nice python3 art/explore/fp-splitters/build.py | head -5
for k in splitter fast-splitter express-splitter turbo-splitter; do nice python3 art/explore/_shared2/present.py fp-splitters --model $k >/dev/null; done
nice python3 art/explore/_shared2/check.py fp-splitters | grep -iE "splitter|rules|fail|error"
nice python3 art/explore/fp-splitters/look/contact.py; nice python3 art/explore/fp-splitters/look/look.py
