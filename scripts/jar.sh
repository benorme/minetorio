#!/bin/bash
# Builds the jar to give away from a commit and looks into it. Only one that passes gets the name asked for.
#
#     scripts/jar.sh <commit> <file.jar> [the jar given away before]
#     scripts/jar.sh land/next local/demo/minetorio-fifth.jar local/demo/minetorio-fourth.jar
#
# A commit that still has the mod's first name is renamed first (scripts/rename.py now), so the jar always has the present
# one. The version is `version` in mod/gradle.properties. The core is built for the system this runs on, and only for that.
# What was built stays in local/jar/tree, so that the next jar takes less time.
set -euo pipefail
cd "$(dirname "$0")/.."
[ $# -ge 2 ] || { sed -n '2,10p' "$0"; exit 2; }
whole() { case $1 in /*) echo "$1" ;; *) echo "$PWD/$1" ;; esac }
to=$(whole "$2")
before=${3:+$(whole "$3")}
[ ! -e "$to" ] || { echo "There is a file $to already, and it stays as it is."; exit 2; }
[ -z "$before" ] || [ -f "$before" ] || { echo "There is no $before"; exit 2; }

commit=$(git rev-parse --verify "$1^{commit}")
renamed=$(python3 scripts/rename.py now "$commit" | tail -1)
renamed=$(git rev-parse --verify "$renamed^{commit}")
echo "from $commit, renamed $renamed"

tree=$PWD/local/jar/tree
if [ -e "$tree/.git" ]; then
	[ -z "$(git -C "$tree" status --porcelain --untracked-files=no)" ] || { echo "Somebody changed files in $tree"; exit 2; }
	git -C "$tree" checkout -q --detach "$renamed"
else
	mkdir -p "$(dirname "$tree")"
	git worktree prune
	git worktree add -q --detach "$tree" "$renamed"
fi

rm -rf "$tree/mod/build/libs"
(cd "$tree/mod" && CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-3} nice -n 12 ./gradlew --no-daemon --console=plain -Pship jar)
built=$(ls "$tree"/mod/build/libs/*.jar | grep -v sources)
[ "$(echo "$built" | wc -l)" -eq 1 ] || { echo "Not one jar but: $built"; exit 1; }

python3 -I scripts/look_into_jar.py "$built" ${before:+--before "$before"}
mkdir -p "$(dirname "$to")"
cp "$built" "$to.part"
mv "$to.part" "$to"
echo "GIVEN $to"
echo "from the commit $renamed"
