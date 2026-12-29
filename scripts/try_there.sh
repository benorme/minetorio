#!/bin/bash
# One line of .github/try, given as LINE, on a fresh machine of GitHub's. Leaves out/log and out/exit. See scripts/try.sh.
set -u
cd "$(dirname "$0")/.." || exit 2
mkdir -p out
read -r kind options <<<"$LINE"
other=
# On these the workflow has put Java there, and Gradle fetches the rest.
case $kind in windows | intel-mac) other=$kind && read -r kind options <<<"$options" ;; esac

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

run() {
	# shellcheck disable=SC2086
	case $kind in
	rust) cargo test --profile quick --no-fail-fast --locked ${options:---workspace} ;;
	java) ready && cd mod && ./gradlew --console=plain test $options ;;
	game) ready && cd mod && timeout 1500 xvfb-run -a -s '-screen 0 1920x1080x24' ./gradlew --console=plain runClientGameTest $options ;;
	*) echo "no such kind: $kind"; false ;;
	esac
}

(run) 2>&1 | tee out/log
code=${PIPESTATUS[0]}
echo "$code" >out/exit
exit "$code"
