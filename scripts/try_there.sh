#!/bin/bash
# One line of .github/try, given as LINE, on a fresh machine of GitHub's. Leaves out/log and out/exit. See scripts/try.sh.
set -u
cd "$(dirname "$0")/.." || exit 2
mkdir -p out
read -r kind options <<<"$LINE"
other=
# On these the workflow has put Java there, and Gradle fetches the rest.
case $kind in windows | intel-mac | mac) other=$kind && read -r kind options <<<"$options" ;; esac

setup() {
	# cloud_setup.sh installs packages only if it is root, so they are put there first.
	eval "$(grep '^PACKAGES=' scripts/cloud_setup.sh)"
	# shellcheck disable=SC2086
	sudo apt-get update -q && sudo apt-get install -q -y --no-install-recommends $PACKAGES python3-pil && scripts/cloud_setup.sh
}

# What is fetched does not always arrive the first time; what is there already is not fetched again.
ready() {
	[ -z "$other" ] || return 0
	setup || { sleep 20 && setup; } || { sleep 60 && setup; } || {
		tail -n 60 "$(ls -td "${TMPDIR:-/tmp}"/tp-cloud.* | head -1)"/mod.log
		echo "THE MACHINE COULD NOT BE SET UP: no test has run"
		false
	}
}

# The samples that the core's tests compare with, written anew. They come back as out/blessed, to be looked at and committed by hand.
bless() {
	TP_BLESS=1 cargo test --profile quick --no-fail-fast --locked -p tp-ffi
	mkdir -p out/blessed
	git status --porcelain --untracked-files=all -- crates mod | cut -c4- | while read -r file; do
		echo "blessed $file"
		cp --parents "$file" out/blessed
	done
	# And once more without: they have to be the same every time.
	cargo test --profile quick --no-fail-fast --locked -p tp-ffi
}

run() {
	# shellcheck disable=SC2086
	case $kind in
	rust) cargo test --profile quick --no-fail-fast --locked ${options:---workspace} ;;
	bless) bless ;;
	meets) ready && timeout 2300 xvfb-run -a -s '-screen 0 1920x1080x24' scripts/meets.sh $options ;;
	# The renamed state is a commit, and a commit has somebody who made it.
	jar) ready && git config user.name try && git config user.email try@localhost && scripts/jar.sh HEAD out/given.jar && rm out/given.jar ;;
	java) ready && cd mod && ./gradlew --console=plain test $options ;;
	game) ready && cd mod && timeout 1500 xvfb-run -a -s '-screen 0 1920x1080x24' ./gradlew --console=plain runClientGameTest $options ;;
	run) ready && cd mod && timeout 1500 xvfb-run -a -s '-screen 0 1920x1080x24' ./gradlew --console=plain $options ;;
	*) echo "no such kind: $kind"; false ;;
	esac
}

(run) 2>&1 | tee out/log
code=${PIPESTATUS[0]}
# GitHub takes no file above 100 MB, and then nothing at all would come back.
if [ "$(wc -c <out/log)" -gt 40000000 ]; then
	{ head -c 10000000 out/log; printf '\n--- LOG CUT: it had %s bytes ---\n' "$(wc -c <out/log)"; tail -c 10000000 out/log; } >out/short
	mv out/short out/log
fi
echo "$code" >out/exit
exit "$code"
