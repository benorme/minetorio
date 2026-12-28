#!/bin/bash
# Brings a fresh Linux cloud machine (Ubuntu 24.04, root) to where the tests, the mod's build, the art
# and the game without a screen run. What works there and what does not: docs/CLOUD.md.
#
#     scripts/cloud_setup.sh
#
# Safe to run again. Every part is tried even if another fails; it ends with a table, and with 1 if a part failed.
# It reaches only the usual hosts of packages and, for the mod, those named in HOSTS, which the owner has to allow.
set -u
root=$(cd "$(dirname "$0")/.." && pwd)
logs=$(mktemp -d "${TMPDIR:-/tmp}/tp-cloud.XXXXXX") || exit 2
began=$(date +%s)
export DEBIAN_FRONTEND=noninteractive CARGO_TERM_COLOR=never

# Without these Gradle finds neither Fabric's build plugin nor the game.
HOSTS="maven.fabricmc.net libraries.minecraft.net piston-meta.mojang.com piston-data.mojang.com resources.download.minecraft.net"
# Java 25 for Gradle and the game; the X server without a screen; Mesa draws on the processor (llvmpipe for OpenGL, lavapipe for Vulkan).
PACKAGES="openjdk-25-jdk-headless xvfb xauth libgl1 libgl1-mesa-dri libglx-mesa0 libegl1 mesa-vulkan-drivers libxcursor1 libxi6 libxrandr2 libxss1 libxkbcommon0"

part() { # name, command...: runs it, keeps its log, writes a row
	local name=$1 from code
	shift
	from=$(date +%s)
	"$@" >"$logs/$name.log" 2>&1
	code=$?
	if [ $code -eq 0 ]; then
		printf '%-10s ok      %4d s\n' "$name" $(($(date +%s) - from)) >"$logs/$name.row"
	else
		printf '%-10s FAILED  %4d s  %s\n' "$name" $(($(date +%s) - from)) \
			"$(grep -v -e '^[[:space:]]*$' -e '^Picked up' "$logs/$name.log" | grep -m1 -iE '^E:|error|refused|not found|not allowed' || tail -1 "$logs/$name.log")" >"$logs/$name.row"
	fi
	cat "$logs/$name.row"
	return $code
}

packages() {
	local missing=
	for p in $PACKAGES; do dpkg -s "$p" >/dev/null 2>&1 || missing="$missing $p"; done
	[ -n "$missing" ] || { echo "all there"; return 0; }
	apt-get update || return 1
	# shellcheck disable=SC2086
	apt-get install -y --no-install-recommends $missing
}

rust() {
	command -v cargo || { echo "error: no cargo; get rustup from rustup.rs"; return 1; }
	cd "$root" && cargo fetch --locked
}

python() {
	python3 -c 'import PIL; print("Pillow", PIL.__version__)' || python3 -m pip install Pillow
}

refused() { # the hosts that the network does not let through
	for h in $HOSTS; do curl -sS -o /dev/null -m 20 "https://$h/" 2>/dev/null || printf ' %s' "$h"; done
}

java25() { # where it is
	local home
	for home in ${JAVA_HOME:+"$JAVA_HOME"} /usr/lib/jvm/java-25-openjdk-*; do
		[ -x "$home/bin/javac" ] || continue
		if "$home/bin/javac" -version 2>&1 | grep '^javac 25' >/dev/null; then echo "$home"; return 0; fi
	done
	return 1
}

# Gradle takes the Java of JAVA_HOME, which on these machines is an older one. Said in its own settings, it holds
# for every later call, scripts/verify.sh too, whatever JAVA_HOME says. Nothing in the repository changes.
use_java25() {
	local home settings=${GRADLE_USER_HOME:-$HOME/.gradle}/gradle.properties
	home=$(java25) || { echo "error: no Java 25"; return 1; }
	grep -qs '^org\.gradle\.java\.home=' "$settings" && return 0
	mkdir -p "$(dirname "$settings")" && echo "org.gradle.java.home=$home" >>"$settings"
}

mod() {
	local no
	use_java25 || return 1
	no=$(refused)
	[ -z "$no" ] || { echo "error: the network does not let through:$no"; return 1; }
	# Compiling fetches Gradle, Loom, the game, Fabric and JUnit; the assets are for the game itself.
	cd "$root/mod" && ./gradlew --console=plain classes clientClasses testClasses gametestClasses downloadAssets \
		-x cargoBuild -x bundleNatives
}

part packages packages &
part rust rust &
part python python &
wait
part mod mod

echo
echo "$(($(date +%s) - began)) s in all, logs in $logs"
! grep -q FAILED "$logs"/*.row
