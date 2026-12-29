#!/bin/bash
# What a guest gets to read whose version of the mod is another than the host's: one game of an older version and one of this,
# on one machine, each once as the guest. And what the game says if both files lie in one mods folder.
#
#     scripts/meets.sh <commit>        an older version, for example the one of the last demo; its whole number, as GitHub finds no other
#     scripts/meets.sh <commit> both   only the two files in one folder
#     scripts/meets.sh HEAD            this version and the same with another number, as the next one will have
#
# Meant for GitHub's machines, as `meets <commit>` through scripts/try.sh: it starts two games at once, each with a window.
set -u
cd "$(dirname "$0")/.." || exit 2
here=$PWD
formerly=through && formerly=${formerly}put
older=$here/mod/build/older
[ $# -ge 1 ] || { sed -n '2,9p' "$0"; exit 2; }

if [ ! -d "$older" ]; then
	git cat-file -e "$1^{commit}" 2>/dev/null || git fetch -q origin "$1" || exit 2
	mkdir -p "$older" && git archive "$1" | tar -x -C "$older" || exit 2
fi
# The test, in place of the one that such a version has for two games.
name=$(basename "$older"/mod/src/gametest/java/dev/*)
[ "$1" = HEAD ] && sed -i 's/new VersionPayload(Layout.ABI_VERSION)/new VersionPayload(Layout.ABI_VERSION + 1)/' "$older"/mod/src/main/java/dev/*/sim/VersionPayload.java
[ "$name" = "$formerly" ] && words="s/minetorio/$formerly/g;s/Minetorio/T${formerly#t}/g" || words=
sed "s/MeetsTest/GuestClientTest/g;$words" mod/src/gametest/java/dev/*/test/MeetsTest.java >"$older/mod/src/gametest/java/dev/$name/test/GuestClientTest.java"
meet=$here/mod/run/meet
rm -rf "$meet" "$older/mod/run/meet" && mkdir -p "$meet" "$older/mod/run" mod/run/screenshots && ln -s "$meet" "$older/mod/run/meet"

# So that neither waits for the other's compiler later.
(cd mod && ./gradlew --console=plain gametestClasses) && (cd "$older/mod" && ./gradlew --console=plain gametestClasses jar) || exit 2

failed=0
[ "${2:-}" = both ] && guests= || guests="older newer"
for guest in $guests; do
	rm -f "$meet"/*
	echo "== the guest has the $guest version"
	if [ $guest = older ]; then
		(cd mod && ./gradlew --console=plain runClientGameTest -Pmeets=host) & host=$!
		(cd "$older/mod" && ./gradlew --console=plain runClientGameTest -Pguest=joins) || failed=1
	else
		(cd "$older/mod" && ./gradlew --console=plain runClientGameTest -Pguest) & host=$!
		(cd mod && ./gradlew --console=plain runClientGameTest -Pmeets=joins) || failed=1
	fi
	wait $host || failed=1
	echo "TOLD to a guest with the $guest version:" && cat "$meet/told" && echo
	grep -q 'Minetorio.*mods folder' "$meet/told" || { echo "FAILED: not in plain words"; failed=1; }
	cp "$meet"/*.png "mod/run/screenshots/meets-$guest-guest.png"
done
[ "$1" = HEAD ] && exit $failed

# Both files in one mods folder. The loader shows its window only where nothing says that this is an automatic run.
echo "== both at once"
# Java as GitHub's machines have it cannot open one.
[ "${GITHUB_ACTIONS:-}" = true ] && sudo apt-get install -q -y --no-install-recommends openjdk-25-jre >/dev/null
old=$(ls "$older"/mod/build/libs/*.jar | grep -v sources | head -1)
(cd mod && env -u CI JAVA_TOOL_OPTIONS="-Dfabric.addMods=$old" ./gradlew --console=plain runClient >"$meet/both.log" 2>&1) & both=$!
for _ in $(seq 60); do
	sleep 2
	grep -q 'Take this one out' "$meet/both.log" && break
done
sleep 15
python3 -c 'import sys; from PIL import ImageGrab; ImageGrab.grab(xdisplay="").save(sys.argv[1])' mod/run/screenshots/meets-both.png
pkill -f fabric.dli.main; kill $both 2>/dev/null
grep -A3 'Take this one out' "$meet/both.log" | grep -F "$(basename "$old")" || { echo "FAILED: the old file is not named"; tail -40 "$meet/both.log"; failed=1; }
exit $failed
