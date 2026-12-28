#!/bin/bash
# One line of .github/try, given as LINE, on a fresh machine of GitHub's. Leaves out/log and out/exit. See scripts/try.sh.
set -u
cd "$(dirname "$0")/.." || exit 2
mkdir -p out
read -r kind options <<<"$LINE"

setup() {
	# cloud_setup.sh installs packages only if it is root, so they are put there first.
	eval "$(grep '^PACKAGES=' scripts/cloud_setup.sh)"
	# shellcheck disable=SC2086
	sudo apt-get update -q && sudo apt-get install -q -y --no-install-recommends $PACKAGES python3-pil && scripts/cloud_setup.sh
}

run() {
	# shellcheck disable=SC2086
	case $kind in
	rust) cargo test --profile quick --no-fail-fast --locked ${options:---workspace} ;;
	java) setup && cd mod && ./gradlew --console=plain test $options ;;
	game) setup && cd mod && timeout 1500 xvfb-run -a -s '-screen 0 1920x1080x24' ./gradlew --console=plain runClientGameTest $options ;;
	*) echo "no such kind: $kind"; false ;;
	esac
}

(run) 2>&1 | tee out/log
code=${PIPESTATUS[0]}
echo "$code" >out/exit
exit "$code"
