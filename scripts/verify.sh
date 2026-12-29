#!/bin/bash
# Runs every check a merge has to pass and prints one table. See README.md here.
# Works on the repository it is started in, else on the one it belongs to.
usage() {
	cat <<'U'
usage: scripts/verify.sh [--quick] [--java] [--art] [--bundle <dir>] [--ticks N] [--root <dir>]

  --quick         only the crates changed since origin/main, and the rules
  --java          also the mod's unit tests (not the in-game ones)
  --art           also compare the generated art with the generator, and every
                  design with what the owner approved or was decided
  --bundle <dir>  the export to import; default: the newest format under local/export
  --ticks N       length of the determinism and bench runs, default 600
  --root <dir>    the checkout to check, when not the one it is started in

Exit code: 0 nothing failed, 1 something failed, 2 wrong usage.
U
}
bad_usage() { echo "verify: $1" >&2; usage >&2; exit 2; }

quick= java= art= bundle= root= ticks=600
while [ $# -gt 0 ]; do
	case $1 in
	--quick) quick=1 ;;
	--java) java=1 ;;
	--art) art=1 ;;
	--bundle) [ $# -gt 1 ] || bad_usage "--bundle needs a folder"; bundle=$2; shift ;;
	--ticks) [ $# -gt 1 ] || bad_usage "--ticks needs a number"; ticks=$2; shift ;;
	--root) [ $# -gt 1 ] || bad_usage "--root needs a folder"; root=$2; shift ;;
	-h | --help) usage; exit 0 ;;
	*) bad_usage "unknown argument $1" ;;
	esac
	shift
done
case $ticks in '' | *[!0-9]* | 0*) bad_usage "--ticks needs a positive number" ;; esac
if [ -n "$bundle" ]; then
	bundle=$(cd "$bundle" 2>/dev/null && pwd) || bad_usage "--bundle: no such folder"
fi

here=$(cd "$(dirname "$0")" && pwd)
helper=$here/verify_report.py
if [ -n "$root" ]; then
	root=$(cd "$root" 2>/dev/null && pwd) || bad_usage "--root: no such folder"
	[ -d "$root/crates/tp-cli" ] || bad_usage "--root: not a checkout of this repository"
else
	root=$PWD
fi
while [ "$root" != / ] && [ ! -d "$root/crates/tp-cli" ]; do root=$(dirname "$root"); done
[ "$root" != / ] || root=$(dirname "$here")

case ${CARGO_TARGET_DIR:-} in
'') CARGO_TARGET_DIR=$root/target/verify ;;
/*) ;;
*) CARGO_TARGET_DIR=$PWD/$CARGO_TARGET_DIR ;;
esac
export CARGO_TARGET_DIR PYTHONDONTWRITEBYTECODE=1 CARGO_TERM_COLOR=never
unset TP_BLESS # Checking must never rewrite the fixtures it checks.
[ -z "$bundle" ] || export TP_BUNDLE=$bundle
cd "$root" || exit 2

tmp=${TMPDIR:-/tmp}
logs=$(mktemp -d "${tmp%/}/tp-verify.XXXXXX") || exit 2
rows=$logs/rows
world=$logs/world.tps
: >"$rows"
trap 'rm -f "$world"' EXIT
trap 'echo "verify: interrupted, logs in $logs" >&2; exit 130' INT TERM

say() { printf '[%s] %s\n' "$(date +%H:%M:%S)" "$*"; }
row() { # step, status, detail
	printf '%s\t%s\t%s\n' "$1" "$2" "$3" >>"$rows"
	say "$2  $1: $3"
}
# A failed command's own words: its first error, else its last line.
reason() {
	local line
	line=$(grep -m1 -E '^error|^tp-cli |panicked at|went wrong|Error:' "$1") || line=$(grep -v '^[[:space:]]*$' "$1" | tail -1)
	printf '%s' "$line" | tr '\t' ' ' | cut -c1-160
}

say "repository $root"
say "logs       $logs"
say "target     $CARGO_TARGET_DIR"

# ---- 1. Rust tests ---------------------------------------------------------
# The tests look for exports here and in every folder above, so a worktree
# inside the main checkout reads the main one's.
exports() {
	local d=$root
	[ -z "${TP_BUNDLE:-}" ] || printf '%s\n' "$TP_BUNDLE"
	while :; do
		for e in "$d"/local/export/huel*/; do [ ! -d "$e" ] || printf '%s\n' "${e%/}"; done
		[ "$d" != / ] || break
		d=$(dirname "$d")
	done
}
unsettled() {
	exports | while IFS= read -r e; do
		if [ ! -f "$e/manifest.json" ]; then
			echo "$e has no manifest.json"
		elif [ -n "$(find "$e" -mmin -2 2>/dev/null | head -1)" ]; then
			echo "$e changed in the last two minutes"
		fi
	done
}
settle() {
	local waited=0 what
	while what=$(unsettled) && [ -n "$what" ] && [ $waited -lt 240 ]; do
		# Nothing to wait for if an old folder just lacks its manifest.
		case $what in *"last two minutes"*) ;; *) break ;; esac
		[ $waited -gt 0 ] || say "waiting up to 4 minutes for an export being written: $what"
		sleep 10
		waited=$((waited + 10))
	done
	[ -z "$what" ] || row "exports" WARN "$(printf '%s' "$what" | tr '\n' ';'); tests that read it may fail"
}

rust_tests() {
packages=--workspace
if [ -n "$quick" ]; then
	if base=$(git merge-base origin/main HEAD 2>/dev/null) &&
		changed=$(git diff --name-only "$base" && git ls-files --others --exclude-standard); then
		if ! printf '%s\n' "$changed" | grep -qE '^Cargo\.(toml|lock)$'; then
			packages=
			for c in $(printf '%s\n' "$changed" | sed -n 's|^crates/\([^/]*\)/.*|\1|p' | sort -u); do
				[ ! -f "crates/$c/Cargo.toml" ] || packages="$packages -p $c"
			done
		fi
	else
		say "cannot compare with origin/main: testing every crate"
	fi
fi
if [ -z "$packages" ]; then
	row "rust tests" SKIP "--quick: no crate differs from origin/main"
else
	settle
	say "building the tests ($packages)"
	# shellcheck disable=SC2086
	if ! cargo test $packages --profile quick --no-run --message-format=json-render-diagnostics \
		>"$logs/tests-build.json" 2>"$logs/tests-build.log"; then
		row "rust tests" FAIL "does not build: $(reason "$logs/tests-build.log")"
	else
		say "running the tests"
		# shellcheck disable=SC2086
		cargo test $packages --profile quick --no-fail-fast 2>&1 | tee "$logs/tests.log" |
			python3 "$helper" tests "$logs/tests-build.json" "$logs/tests.row"
		code=${PIPESTATUS[0]}
		IFS=$'\t' read -r status detail <"$logs/tests.row"
		if [ "$code" -ne 0 ] && [ "$status" != FAIL ]; then
			status=FAIL detail="cargo test exited with $code; $detail"
		fi
		[ -n "$(exports)" ] || detail="$detail; no export, so tests of the real save did nothing"
		row "rust tests" "${status:-FAIL}" "${detail:-no summary, see tests.log}"
	fi
fi

}

# ---- 2. determinism rules --------------------------------------------------
rules() {
if python3 "$helper" rules "$root" "$logs/rules.row" >"$logs/rules.log" 2>&1; then
	grep '^crates/' "$logs/rules.log"
	IFS=$'\t' read -r status detail <"$logs/rules.row"
	row "determinism rules" "$status" "$detail"
else
	row "determinism rules" FAIL "the checker broke: $(reason "$logs/rules.log")"
fi
stored_worlds
}
# What the forms on main stored stands for the worlds of players: it is added to, never changed.
stored_worlds() {
	local base changed
	if ! base=$(git merge-base origin/main HEAD 2>/dev/null) ||
		! changed=$(git diff --name-only --no-renames --diff-filter=a "$base" -- crates/tp-ffi/older); then
		row "stored worlds" WARN "cannot compare with origin/main"
	elif [ -n "$changed" ]; then
		row "stored worlds" FAIL "changed, though on main: $(printf '%s' "$changed" | tr '\n' ' ' | cut -c1-300); see docs/DESIGN.md, Older worlds"
	else
		row "stored worlds" PASS "$(find crates/tp-ffi/older -name '*.tps' | wc -l | tr -d ' ') of $(find crates/tp-ffi/older -mindepth 1 -type d | wc -l | tr -d ' ') forms, those on main unchanged"
	fi
}

# ---- 3. the real save ------------------------------------------------------
real_save() {
	local cli=$CARGO_TARGET_DIR/release/tp-cli found one two status detail before
	if [ -n "$quick" ]; then
		row "real save" SKIP "--quick"
		return
	fi
	if [ -z "$bundle" ]; then
		if ! found=$(python3 "$helper" bundle "$root"); then
			row "real save" SKIP "$found"
			return
		fi
		bundle=$found
	fi
	say "bundle $bundle ($(python3 "$helper" format "$bundle"))"
	if ! cargo build --release -p tp-cli >"$logs/cli-build.log" 2>&1; then
		row "real save" FAIL "tp-cli does not build: $(reason "$logs/cli-build.log")"
		return
	fi

	say "checking the world"
	"$cli" check-world "$bundle" >"$logs/check-world.log" 2>&1
	python3 "$helper" check-world "$?" "$logs/check-world.log" "$logs/check.row"
	IFS=$'\t' read -r status detail <"$logs/check.row"
	row "check-world" "${status:-FAIL}" "${detail:-see check-world.log}"

	say "importing"
	"$cli" import "$bundle" "$world" >"$logs/import.log" 2>&1
	python3 "$helper" import "$?" "$logs/import.log" "$logs/import.row"
	IFS=$'\t' read -r status detail <"$logs/import.row"
	row "import" "${status:-FAIL}" "$(basename "$bundle"): ${detail:-see import.log}"
	if [ "${status:-FAIL}" = FAIL ] || [ ! -s "$world" ]; then
		row "determinism" SKIP "no world was imported"
		return
	fi

	say "running $ticks ticks twice, side by side"
	"$cli" checksum "$world" --ticks "$ticks" >"$logs/checksum.1" 2>"$logs/checksum.log" &
	one=$!
	"$cli" checksum "$world" --ticks "$ticks" >"$logs/checksum.2" 2>"$logs/checksum.2.log"
	two=$?
	wait "$one"
	one=$?
	if [ "$one" -eq 0 ] && [ "$two" -eq 0 ] && [ -s "$logs/checksum.1" ]; then
		one=$(cat "$logs/checksum.1") two=$(cat "$logs/checksum.2")
		if [ "$one" = "$two" ]; then
			row "determinism" PASS "$ticks ticks twice, both $one"
		else
			row "determinism" FAIL "$ticks ticks twice: $one, then $two"
		fi
	else
		cat "$logs/checksum.2.log" >>"$logs/checksum.log"
		row "determinism" FAIL "checksum broke: $(reason "$logs/checksum.log")"
	fi

	say "ten minutes against the real game"
	python3 "$here/ten_minutes.py" "$world" --cli "$cli" --row "$logs/ten.row" >"$logs/ten-minutes.log" 2>&1
	status= detail=
	[ ! -s "$logs/ten.row" ] || IFS=$'\t' read -r status detail <"$logs/ten.row"
	row "ten minutes" "${status:-FAIL}" "${detail:-$(reason "$logs/ten-minutes.log")}"

	say "small scenes against the real game"
	python3 "$root/bench/bench.py" run --cli "$cli" --row "$logs/scenes.row" >"$logs/scenes.log" 2>&1
	status= detail=
	[ ! -s "$logs/scenes.row" ] || IFS=$'\t' read -r status detail <"$logs/scenes.row"
	row "small scenes" "${status:-FAIL}" "${detail:-$(reason "$logs/scenes.log")}"
}

# Timed after everything else has finished, never beside it.
bench() {
	local cli=$CARGO_TARGET_DIR/release/tp-cli status detail before
	[ -z "$quick" ] || return 0
	if [ ! -s "$world" ]; then
		row "bench" SKIP "no world was imported"
		return
	fi
	say "timing $ticks ticks"
	before=$(python3 "$helper" load)
	"$cli" bench "$world" --ticks "$ticks" >"$logs/bench.log" 2>&1
	python3 "$helper" bench "$?" "$logs/bench.log" "$logs/bench.row" "$before"
	IFS=$'\t' read -r status detail <"$logs/bench.row"
	row "bench" "${status:-FAIL}" "${detail:-see bench.log}"
}

# ---- 4. Java and art -------------------------------------------------------
java_tests() {
if [ -z "$java" ]; then
	row "java tests" SKIP "not asked for (--java)"
else
	say "building the native library"
	case $(uname -s) in Darwin) lib=libtp_ffi.dylib ;; Linux) lib=libtp_ffi.so ;; *) lib=tp_ffi.dll ;; esac
	if ! cargo build --release -p tp-ffi >"$logs/ffi-build.log" 2>&1; then
		row "java tests" FAIL "tp-ffi does not build: $(reason "$logs/ffi-build.log")"
	else
		say "running the mod's unit tests"
		touch "$logs/java.start"
		# The library is handed over, so Gradle does not build it again elsewhere.
		(cd mod && ./gradlew --no-daemon --console=plain cleanTest test \
			"-Pnative=$CARGO_TARGET_DIR/release/$lib") >"$logs/java.log" 2>&1
		python3 "$helper" java "$?" "$root/mod/build/test-results/test" "$logs/java.start" "$logs/java.row"
		IFS=$'\t' read -r status detail <"$logs/java.row"
		row "java tests" "${status:-FAIL}" "${detail:-see java.log}"
	fi
fi
}
art_check() {
if [ -z "$art" ]; then
	row "art" SKIP "not asked for (--art)"
else
	say "building the art in memory"
	if python3 art/build.py --check >"$logs/art.log" 2>&1; then
		row "art" PASS "$(tr '\n' ';' <"$logs/art.log" | sed 's/;$//; s/;/; /g')"
	else
		row "art" FAIL "$(tail -1 "$logs/art.log" | cut -c1-600)" # names every design that changed
	fi
fi

}

# ---- running them ----------------------------------------------------------
# No part needs another's result, so they run side by side; cargo queues their
# builds by itself. Each writes its own rows, and the table keeps the old order.
n=0
for part in rust_tests rules real_save java_tests art_check; do
	n=$((n + 1))
	(rows=$logs/rows.$n; : >"$rows"; "$part") &
done
wait
cat "$logs"/rows.[1-5] >"$rows"
for n in 1 2 3 4 5; do [ -s "$logs/rows.$n" ] || row "part $n" FAIL "ended without a result"; done
bench

# ---- the table -------------------------------------------------------------
echo
awk -F '\t' '{ printf "%-18s %-5s %s\n", $1, $2, $3 }' "$rows"
echo
echo "logs: $logs"
failed=$(awk -F '\t' '$2 == "FAIL"' "$rows" | wc -l | tr -d ' ')
if [ "$failed" -gt 0 ]; then
	echo "REJECT: $failed failed"
	exit 1
fi
echo "ACCEPT: nothing failed, $(awk -F '\t' '$2 == "WARN"' "$rows" | wc -l | tr -d ' ') warnings, $(awk -F '\t' '$2 == "SKIP"' "$rows" | wc -l | tr -d ' ') skipped"
