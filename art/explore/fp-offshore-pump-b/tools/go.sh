S=art/explore/fp-offshore-pump-b
nice python3 $S/build.py | grep offshore; nice python3 art/explore/_shared2/check.py fp-offshore-pump-b | grep -i "FAIL\|offshore"
nice python3 $S/tools/shore.py; nice python3 art/explore/_shared2/present.py fp-offshore-pump-b --model offshore-pump >/dev/null
