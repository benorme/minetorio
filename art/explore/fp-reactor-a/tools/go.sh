#!/bin/sh
# build, then scratch views: go.sh out_dir view ...
cd "$(dirname "$0")/../../../.."
nice python3 art/explore/fp-reactor-a/build.py | grep "nuclear"
nice python3 art/explore/fp-reactor-a/tools/look.py "$@"
