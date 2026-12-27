# Ready

Geometry hash: `802a557799447a7f` (checked box by box: every visible face exactly twice round one)

    cp -R art/explore/hp-base2x art/explore/<slug>
    python3 art/explore/<slug>/build.py                 bake all (about 7 s); add names to bake only those
    python3 art/explore/<slug>/shapes_digest.py         the geometry hash
    python3 art/explore/_shared2/present.py <slug> --model lab
    python3 art/explore/_shared2/check.py <slug>
    python3 art/explore/_shared2/present.py <slug>

Which file to edit at each freedom level: `README.md`. You also need your own `bible.md` (title, then a one-sentence
pitch) and `level.txt` in `local/art-directions/<slug>/`.
