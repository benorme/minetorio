package dev.throughput;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.NativeWorld;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.concurrent.TimeUnit;
import java.util.stream.Stream;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** With names of the test's own, so that it says the same before and after the mod itself is renamed. */
class OldNameTest {
	private static final Path STORED = Path.of("../crates/tp-ffi/older/survival/workshop.tps");
	private static final String WAS = "oldest";
	private static final String NOW = "newest";
	/** As the mod does it, but without the rules on this computer. */
	private static final OldName.Trial TRIAL = core -> NativeWorld.load(core).close();
	@TempDir
	static Path cache;
	@TempDir
	Path dir;
	private Path world;
	private Map<String, String> before;

	@BeforeAll
	static void library() throws IOException {
		NativeWorld.loadLibrary(cache);
	}

	@BeforeEach
	void aWorld() throws IOException {
		this.world = this.dir.resolve("world");
		put("level.dat", "of the game");
		put("data/minecraft/world_clocks.dat", "clocks");
		put("data/" + WAS + "/tale.dat", "ours");
		put("dimensions/minecraft/overworld/region/r.0.0.mca", "land");
		put("dimensions/minecraft/overworld/data/" + WAS + "/spent.dat", "spent");
		put("dimensions/minecraft/overworld/data/minecraft/raids.dat", "raids");
		put("dimensions/" + WAS + "/surface_3/region/r.0.0.mca", "land of ours");
		put("dimensions/" + WAS + "/surface_3/data/" + WAS + "/spent.dat", "spent there");
		put("dimensions/" + WAS + "/surface_4/data/DistantHorizons.sqlite", "far");
		put(WAS + "/players.json", "players");
		Files.copy(STORED, this.world.resolve(WAS + "/core.tps"));
		this.before = files(this.world);
	}

	private void put(String file, String text) throws IOException {
		Path p = this.world.resolve(file);
		Files.createDirectories(p.getParent());
		Files.writeString(p, text);
	}

	private static Map<String, String> files(Path in) throws IOException {
		Map<String, String> all = new TreeMap<>();

		try (Stream<Path> walk = Files.walk(in)) {
			for (Path p : walk.filter(Files::isRegularFile).toList()) {
				all.put(in.relativize(p).toString().replace('\\', '/'), new String(Files.readAllBytes(p), StandardCharsets.ISO_8859_1));
			}
		}

		return all;
	}

	/** Each file is where it belongs with what it held, and the older factory is kept beside it. */
	private void whole() throws IOException {
		Map<String, String> want = new TreeMap<>();
		this.before.forEach((name, text) -> want.put(name.replace(WAS, NOW), text));
		want.put(NOW + "/form-50/core.tps", this.before.get(WAS + "/core.tps"));
		want.put(NOW + "/form-50/players.json", "players");
		Map<String, String> is = files(this.world);
		assertEquals(want.keySet(), is.keySet());
		assertEquals(want, is);
	}

	@Test
	void everyFolderOfAWorldGetsTodaysName() throws IOException {
		List<String> order = new ArrayList<>();
		OldName.world(this.world, WAS, NOW, TRIAL, p -> order.add(this.world.relativize(p).toString().replace('\\', '/')));
		whole();
		assertEquals(List.of("dimensions/newest", "dimensions/minecraft/overworld/data/newest", "dimensions/newest/surface_3/data/newest", "data/newest", "newest"), order);
		OldName.world(this.world, WAS, NOW, TRIAL, p -> order.add("again"));
		assertEquals(5, order.size());
		whole();
	}

	/** The computer goes out after the first folder, the second and so on. At the next opening all is as if it had not. */
	@Test
	void whoeverIsKilledInBetweenGoesOnThere() throws Exception {
		for (int after = 1; after <= 5; after++) {
			Process p = new ProcessBuilder(Path.of(System.getProperty("java.home"), "bin", "java").toString(), "-cp", System.getProperty("java.class.path"),
					"--enable-native-access=ALL-UNNAMED", Killed.class.getName(), this.world.toString(), Integer.toString(after), cache.toString()).inheritIO().start();
			assertTrue(p.waitFor(60, TimeUnit.SECONDS));
			assertEquals(9, p.exitValue(), "killed after " + after);
			long done = files(this.world).keySet().stream().filter(f -> f.contains(NOW)).count();
			assertTrue(done > 0 && (after == 5 || files(this.world).keySet().stream().anyMatch(f -> f.contains(WAS))), "it was in the middle");
			OldName.world(this.world, WAS, NOW, TRIAL, q -> {
			});
			whole();
			delete(this.world);
			aWorld();
		}
	}

	/** Dies without any of the things a program does at its end. */
	static final class Killed {
		public static void main(String[] args) throws IOException {
			NativeWorld.loadLibrary(Path.of(args[2]));
			int[] left = {Integer.parseInt(args[1])};
			OldName.world(Path.of(args[0]), WAS, NOW, TRIAL, p -> {
				if (--left[0] == 0) {
					Runtime.getRuntime().halt(9);
				}
			});
		}
	}

	private static void delete(Path in) throws IOException {
		try (Stream<Path> all = Files.walk(in)) {
			for (Path p : all.sorted(Comparator.reverseOrder()).toList()) {
				Files.delete(p);
			}
		}
	}

	@Test
	void whereBothAreTodaysCountsAndTheOldOneStays() throws IOException {
		put("dimensions/" + NOW + "/surface_3/region/r.0.0.mca", "newer land");
		OldName.world(this.world, WAS, NOW, TRIAL, p -> {
		});
		assertEquals("newer land", Files.readString(this.world.resolve("dimensions/newest/surface_3/region/r.0.0.mca")));
		assertEquals("land of ours", Files.readString(this.world.resolve("dimensions/oldest/surface_3/region/r.0.0.mca")));
		assertEquals("players", Files.readString(this.world.resolve("newest/players.json")));
	}

	/** Too old, of a newer version, cut off, damaged, or no file at all: every folder and every byte stays for the version that made it. */
	@Test
	void aWorldThatDoesNotOpenIsNotTouched() throws IOException {
		Path core = this.world.resolve(WAS).resolve("core.tps");
		byte[] good = Files.readAllBytes(core);
		byte[] newer = good.clone();
		newer[4] = 127;
		byte[] hurt = good.clone();
		hurt[good.length / 2] ^= 1;
		byte[] old = Files.readAllBytes(Path.of("src/gametest/resources/older.tps"));

		for (byte[] bad : List.of(old, newer, hurt, java.util.Arrays.copyOf(good, 5), new byte[0])) {
			Files.write(core, bad);
			this.before = files(this.world);
			List<Path> folders = folders();
			assertThrows(OldName.Shut.class, () -> OldName.world(this.world, WAS, NOW, TRIAL, p -> {
				throw new AssertionError(p.toString());
			}));
			assertEquals(this.before, files(this.world));
			assertEquals(folders, folders());
		}

		Files.write(core, good);
		this.before = files(this.world);
		OldName.world(this.world, WAS, NOW, TRIAL, p -> {
		});
		whole();
	}

	private List<Path> folders() throws IOException {
		try (Stream<Path> walk = Files.walk(this.world)) {
			return walk.filter(Files::isDirectory).sorted().toList();
		}
	}

	/** The fourth of the five cannot be renamed: the three before it get their old names again. */
	@Test
	void ifOneFolderCannotBeRenamedNoneIs() throws IOException {
		Path data = this.world.resolve("data");

		if (!data.toFile().setWritable(false) || Files.isWritable(data)) {
			data.toFile().setWritable(true);
			return;
		}

		List<Path> folders = folders();
		int[] renamed = {0};

		try {
			assertThrows(IOException.class, () -> OldName.world(this.world, WAS, NOW, TRIAL, p -> renamed[0]++));
			assertEquals(3, renamed[0]);
			assertEquals(this.before, files(this.world));
			assertEquals(folders, folders());
		} finally {
			data.toFile().setWritable(true);
		}
	}

	@Test
	void whatCannotBeRenamedIsSaidAndNothingIsLost() throws IOException {
		Path lands = this.world.resolve("dimensions");
		// Where that can be forbidden. On Windows a file that is open would do it.
		if (!lands.toFile().setWritable(false) || Files.isWritable(lands)) {
			lands.toFile().setWritable(true);
			return;
		}

		try {
			String why = assertThrows(IOException.class, () -> OldName.world(this.world, WAS, NOW, TRIAL, p -> {
			})).getMessage();
			assertTrue(why.contains("could not be renamed"), why);
			assertTrue(Files.exists(lands.resolve(WAS)));
			assertTrue(Files.exists(this.world.resolve(WAS).resolve("core.tps")));
		} finally {
			lands.toFile().setWritable(true);
		}

		OldName.world(this.world, WAS, NOW, TRIAL, p -> {
		});
		whole();
	}

	@Test
	void aWorldWithoutAnythingOfOursStaysAsItIs() throws IOException {
		Path plain = this.dir.resolve("plain");
		Files.createDirectories(plain.resolve("region"));
		OldName.world(plain, WAS, NOW, TRIAL, p -> {
			throw new AssertionError(p.toString());
		});
		assertEquals(Map.of(), files(plain));
		OldName.world(this.dir.resolve("none"), WAS, NOW, TRIAL, p -> {
			throw new AssertionError(p.toString());
		});
		assertFalse(Files.exists(this.dir.resolve("none")));
	}

	@Test
	void whatLiesOutsideOfWorldsIsCopiedOnce() throws IOException {
		Path game = this.dir.resolve("game");
		Path config = game.resolve("config");
		Files.createDirectories(config);
		Files.createDirectories(game.resolve(WAS + "/rules/export"));
		Files.createDirectories(game.resolve(WAS + "/copying/work"));
		Files.writeString(game.resolve(WAS + "/rules/export/manifest.json"), "rules");
		Files.writeString(game.resolve(WAS + "/factorio.json"), "where");
		Files.writeString(game.resolve(WAS + "/copying/work/large"), "left over");
		Files.writeString(config.resolve(WAS + "-map.properties"), "zoom=2");
		Map<String, String> was = files(game);

		OldName.computer(game, config, WAS, NOW);
		Map<String, String> want = new TreeMap<>(was);
		want.put(NOW + "/rules/export/manifest.json", "rules");
		want.put(NOW + "/factorio.json", "where");
		want.put("config/" + NOW + "-map.properties", "zoom=2");
		assertEquals(want, files(game));

		// From now on each goes its own way.
		Files.writeString(config.resolve(NOW + "-map.properties"), "zoom=0");
		Files.writeString(game.resolve(WAS + "/factorio.json"), "elsewhere");
		OldName.computer(game, config, WAS, NOW);
		assertEquals("zoom=0", Files.readString(config.resolve(NOW + "-map.properties")));
		assertEquals("where", Files.readString(game.resolve(NOW + "/factorio.json")));
	}

	@Test
	void theLengthIsThatOfTheName() {
		assertEquals(OldName.LETTERS, OldName.ID.length());
		assertArrayEquals(OldName.ID.toCharArray(), OldName.WRITTEN.toLowerCase(Locale.ROOT).toCharArray());
	}
}
