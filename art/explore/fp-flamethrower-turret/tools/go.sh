#!/bin/zsh
# build, then the working views
cd "${0:A:h}/../../../.."
nice -n 10 python3 art/explore/fp-flamethrower-turret/build.py 2>&1 | grep -E "Error|error|line|flamethrower-turret  " | tail -6
nice -n 10 python3 art/explore/fp-flamethrower-turret/tools/look.py "$@"
