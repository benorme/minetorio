package dev.throughput.nat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** Drives the bundled core with no Minecraft on the scene. */
class NativeWorldTest {
	@TempDir
	static Path dir;

	@BeforeAll
	static void load() throws Exception {
		NativeWorld.loadLibrary(dir.resolve("cache"));
	}

	@Test
	void ticksFramesAndChunks() throws Exception {
		try (NativeWorld w = NativeWorld.fromBundle("demo")) {
			Protos protos = new Protos(w);
			assertEquals(1, protos.surfaces.size());
			w.setView(0, 0, 0, 0, 2, 2);
			Frame frame = new Frame();
			long moved = 0;
			int lastX = 0;

			for (int i = 1; i <= 600; i++) {
				w.tick();
				w.copyFrame(0, frame);
				assertEquals(i, frame.tick);
				assertTrue(frame.items > 100 && frame.arms > 0 && frame.anims > 0);
				assertTrue(protos.item(frame.itemId(0)) != null);
				moved += frame.itemX(0) != lastX ? 1 : 0;
				lastX = frame.itemX(0);
			}

			assertTrue(moved > 300, "belt items must move");
			assertEquals(600, w.now());
			assertEquals(600, w.stats().tick());

			ChunkData chunk = w.queryChunk(0, 0, 0);
			assertTrue(chunk.entities.length > 10);
			assertNotEquals(Layout.TILE_NONE, chunk.tile(3, 3));
			short[] cover = chunk.coverage(protos);

			// An entity covers exactly its footprint; a press sits wholly in chunk (0, -1).
			ChunkData north = w.queryChunk(0, 0, -1);
			short[] northCover = north.coverage(protos);
			int press = -1;

			for (int i = 0; i < north.entities.length; i++) {
				if (protos.entity(north.entities[i].proto()).name().equals("stub-press") && north.entities[i].x() > 2 * 256) {
					press = i;
				}
			}

			int tiles = 0;

			for (short c : northCover) {
				tiles += c == press + 1 ? 1 : 0;
			}

			assertEquals(9, tiles);
			assertEquals(1024, cover.length);
			assertEquals(Layout.TILE_NONE, w.queryChunk(0, 500, 500).tile(500 * 32, 500 * 32));
			assertNull(w.queryEntity(1 << 30));
		}
	}

	@Test
	void saveLoadKeepsTheChecksum() throws Exception {
		Path file = dir.resolve("a.tps");
		long sum;

		try (NativeWorld w = NativeWorld.fromBundle("demo")) {
			for (int i = 0; i < 100; i++) {
				w.tick();
			}

			sum = w.checksum();

			try (NativeWorld.Copy copy = w.copy()) {
				// Neither what happens afterwards nor closing the world is in it.
				w.tick();
				w.close();
				copy.write(file);
			}
		}

		try (NativeWorld w = NativeWorld.load(file)) {
			assertEquals(sum, w.checksum());
		}
	}

	@Test
	void closedWorldIsHarmless() throws Exception {
		NativeWorld w = NativeWorld.fromBundle("demo");
		w.close();
		w.close();
		w.tick();
		Frame f = new Frame();
		w.copyFrame(0, f);
		assertEquals(0, f.items);
		assertEquals(0, w.queryChunk(0, 0, 0).entities.length);
		assertThrows(IOException.class, w::copy);

		try (Arena arena = Arena.ofConfined()) {
			MemorySegment buf = arena.allocate(64);
			assertEquals(0, w.drainEvents(buf));
		}
	}

	@Test
	void aFailedCoreIsReportedNotThrown() throws Exception {
		try (NativeWorld w = NativeWorld.fromBundle("demo#panic=3")) {
			assertTrue(w.tick() && w.tick() && w.tick());
			assertNull(w.failure());
			assertFalse(w.tick());
			assertTrue(w.failure().contains("requested for tick 3"), w.failure());
			// From here on everything is empty, on any thread, and nothing is saved.
			assertFalse(w.tick());
			assertEquals(0, w.now());
			assertEquals(0, w.checksum());
			assertEquals(0, w.queryChunk(0, 0, 0).entities.length);
			assertNull(w.queryEntity(0));
			assertEquals(0, w.stats().tick());
			Frame f = new Frame();
			w.copyFrame(0, f);
			assertEquals(0, f.items);
			IOException e = assertThrows(IOException.class, w::copy);
			assertTrue(e.getMessage().contains("requested for tick 3"), e.getMessage());
		}
	}

	@Test
	void openingErrorsSayWhy() {
		IOException e = assertThrows(IOException.class, () -> NativeWorld.fromBundle("no-such-bundle"));
		assertTrue(e.getMessage().contains("no-such-bundle"), e.getMessage());
		assertThrows(IOException.class, () -> NativeWorld.load(dir.resolve("missing.tps")));
	}
}
