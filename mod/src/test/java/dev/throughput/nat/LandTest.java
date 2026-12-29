package dev.throughput.nat;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Path;
import java.util.Collections;
import java.util.List;
import java.util.stream.IntStream;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class LandTest {
	@TempDir
	static Path dir;

	@BeforeAll
	static void load() throws Exception {
		NativeWorld.loadLibrary(dir.resolve("cache"));
	}

	/** Patches one by one are what the chunk has, on any thread, and a player begins with four of them. */
	@Test
	void patchesAndChunksAgree() {
		Land land = new Land(Land.Settings.usual(42));
		List<Land.Patch> near = land.patches(-160, -160, 160, 160);
		assertEquals(4, near.stream().filter(Land.Patch::first).map(Land.Patch::ore).distinct().count());

		IntStream.range(0, 40 * 40).parallel().forEach(i -> {
			int cx = i % 40 - 20;
			int cz = i / 40 - 20;
			int x = cx * 32;
			int z = cz * 32;
			Land.Ground g = land.chunk(cx, cz);
			int[] most = new int[1024];
			int wells = 0;

			for (Land.Patch p : land.patches(x, z, x + 32, z + 32)) {
				assertTrue(p.reach() <= land.reach(p.ore()));
				int[] here = new int[1024];
				wells += land.patch(p, x, z, x + 32, z + 32, here).size();
				IntStream.range(0, 1024).forEach(k -> most[k] = Math.max(most[k], here[k]));
			}

			assertArrayEquals(most, g.amounts());
			assertEquals(wells, g.wells().size());
			IntStream.range(0, 1024).forEach(k -> assertEquals(g.amounts()[k] == 0, g.ore(k) == null));
		});
	}

	@Test
	void nothingWhereNothingIsWanted() {
		Land.Dial none = Land.Dial.NONE;
		Land land = new Land(new Land.Settings(1, Collections.nCopies(6, none), Collections.nCopies(6, 0), none, none, none, none, Layout.LAND_NEWEST));
		assertTrue(land.patches(-5000, -5000, 5000, 5000).isEmpty());
		assertThrows(IllegalArgumentException.class, () -> land.patches(5, 5, 0, 0));
	}

	@Test
	void nothingNearerThanAsked() {
		Land land = new Land(Land.Settings.usual(7).withLeast(Land.Ore.URANIUM, 1200));
		assertEquals(1200, land.least(Land.Ore.URANIUM));
		List<Land.Patch> found = land.patches(-3000, -3000, 3000, 3000).stream().filter(p -> p.ore() == Land.Ore.URANIUM).toList();
		assertTrue(found.size() > 5 && found.stream().allMatch(p -> Math.hypot(p.x(), p.z()) >= 1199));
	}

	/** More records than there is room for at first. */
	@Test
	void manyPatches() {
		assertTrue(new Land(Land.Settings.usual(3)).patches(-5000, -5000, 5000, 5000).size() > 500);
	}
}
