#!/bin/bash
# Runs tests of a commit on GitHub's machines, each on one of its own, and waits for them. Nothing is computed here.
#
#     scripts/try.sh <commit> <line>...
#     scripts/try.sh land/belts-carry "game -Ponly=PlacingClientTest" "java" "rust -p tp-sim -p tp-ffi"
#     scripts/try.sh land/belts-carry "windows java" "intel-mac rust"
#
# Logs and pictures land in local/try/<name>/<line's number>/. Ends with 0 if all passed. The commit becomes public.
# Not there: the owner's factory, Factorio, a graphics chip. So no real save, no measuring of time.
set -u
root=$(cd "$(dirname "$0")/.." && pwd)
[ $# -ge 2 ] || { sed -n '2,9p' "$0"; exit 2; }
# Looked up where the caller stands, so that HEAD is theirs. All checkouts share one store.
commit=$(git rev-parse --verify "$1^{commit}") || exit 2
# What lies under local/ is never for others, and `git add -f` gets past .gitignore.
if [ -n "$(git ls-tree -r --name-only "$commit" -- :/local)" ]; then echo "the commit holds files of local/, nothing sent"; exit 2; fi
shift
g() { git -C "$root" "$@"; }

g fetch -q origin main || exit 2
if g diff "origin/main...$commit" | grep -a '^+' | grep -anE '/Users/[A-Za-z0-9]|/home/[a-z]|/private/(tmp|var)|/var/folder[s]' | cut -c1-160 | head -5 | grep .; then
	echo "Not sent: these lines name a folder of somebody's computer, and the repository is public."
	exit 2
fi

# Steps that must not become public: `local/try/held` names such a commit and says why. What is built on one is sent as
# a single step on the public main, with the same files and without what came before.
held=$(g rev-parse --path-format=absolute --git-common-dir)/../local/try/held
parent=$commit
while read -r what why; do
	if g --no-replace-objects merge-base --is-ancestor "$what" "$commit"; then
		parent=$(g rev-parse origin/main)
		echo "sent without its history: $why"
	fi
done 2>/dev/null <"$held"

# All window tests in one go take longer than one machine is given. "game" alone becomes six lines that run side by side,
# several tests to a game each, so that what one leaves behind for the next still shows. Those that need something from
# outside are left out: without it they test nothing.
parts() {
	python3 -I - 6 <(g show "$commit:mod/src/gametest/resources/fabric.mod.json") <(g show "$commit:mod/build.gradle") <<'END'
import json, re, sys
count = int(sys.argv[1])
names = [n.split('.')[-1] for n in json.load(open(sys.argv[2]))['entrypoints']['fabric-client-gametest']]
needs = re.search(r'def needs = \[(.*?)\]', open(sys.argv[3]).read(), re.S)
outside = set(re.findall(r'(\w+):', needs[1])) if needs else set()
names = [n for n in names if n not in outside]
for i in range(count):
    print('game -Ponly=' + ','.join(names[i::count]))
END
}
lines=()
for line in "$@"; do
	if [ "$line" = game ]; then
		split=$(parts) && [ -n "$split" ] || { echo "Not sent: the window tests could not be listed."; exit 2; }
		while read -r part; do lines+=("$part"); done <<<"$split"
	else
		lines+=("$line")
	fi
done
set -- "${lines[@]}"

name=$(date +%m%d-%H%M%S)-$(g rev-parse --short "$commit")-$$
index=$(mktemp -d "${TMPDIR:-/tmp}/try.XXXXXX") || exit 2
trap 'rm -rf "$index"' EXIT
export GIT_INDEX_FILE=$index/index
g read-tree "$commit"
printf '%s\n' "$@" >"$index/try"
put() { g update-index --add --cacheinfo "$1,$(g hash-object -w "$2"),$3"; }
put 100644 "$index/try" .github/try
put 100644 "$root/.github/workflows/try.yml" .github/workflows/try.yml
put 100755 "$root/scripts/try_there.sh" scripts/try_there.sh
sent=$(g commit-tree -p "$parent" -m "Try: $*" "$(g write-tree)") || exit 2
unset GIT_INDEX_FILE
g push -q origin "$sent:refs/heads/try/$name" || exit 2
echo "sent $(g rev-parse --short "$commit") as try/$name, $# to run"

out=$(g rev-parse --path-format=absolute --git-common-dir)/../local/try/$name
mkdir -p "$out" && out=$(cd "$out" && pwd)
ends=$(($(date +%s) + ${TRY_MINUTES:-60} * 60))
failed=0 done=" "
while [ "$(wc -w <<<"$done")" -lt $# ] && [ "$(date +%s)" -lt $ends ]; do
	sleep 20
	for ref in $(g ls-remote origin "refs/results/try/$name/*" | cut -f2); do
		n=${ref##*/}
		case $done in *" $n "*) continue ;; esac
		# Under a name of its own: FETCH_HEAD is overwritten by whoever else fetches from the same tree.
		g fetch -q --no-write-fetch-head origin "+$ref:$ref" || continue
		mkdir -p "$out/$n" && g archive "$ref" | tar -x -C "$out/$n" || continue
		g update-ref -d "$ref"
		done="$done$n "
		line=${*:$((n + 1)):1}
		if [ "$(cat "$out/$n/exit" 2>/dev/null)" = 0 ]; then
			echo "PASS  $line  ($out/$n)"
		elif [ ! -s "$out/$n/exit" ]; then
			# The machine was stopped from outside, by its time limit or by GitHub: that says nothing about the commit.
			failed=1
			echo "CUT OFF, not failed: send it again  $line  ($out/$n/log)"
		elif [ "$(cat "$out/$n/exit")" = 124 ]; then
			failed=1
			echo "OUT OF TIME after 25 minutes, nothing failed until then: split it  $line  ($out/$n/log)"
		else
			failed=1
			echo "FAIL  $line  ($out/$n/log)"
			grep -aE 'COULD NOT BE SET UP|FAILED|panicked|AssertionError|Exception|error:|What went wrong' "$out/$n/log" 2>/dev/null | head -8 | cut -c1-200
		fi
		g push -q origin ":$ref"
	done
done
if [ "$(wc -w <<<"$done")" -lt $# ]; then
	echo "CUT OFF, not failed: not all came back in time; look at the repository's Actions page, branch try/$name"
	exit 1
fi
g push -q origin ":refs/heads/try/$name"
exit $failed
