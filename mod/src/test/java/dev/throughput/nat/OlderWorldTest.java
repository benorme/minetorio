package dev.throughput.nat;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** Stored worlds of other forms than today's. */
class OlderWorldTest {
	/** Of the fourth demo, from the core's tests. */
	private static final Path STORED = Path.of("../crates/tp-ffi/older/survival/workshop.tps");

	@TempDir
	static Path dir;
	private static Path today;

	@BeforeAll
	static void library() throws IOException {
		NativeWorld.loadLibrary(dir.resolve("cache"));
		today = dir.resolve("today.tps");

		try (NativeWorld w = NativeWorld.load(STORED); NativeWorld.Copy copy = w.copy()) {
			copy.write(today);
		}
	}

	private static String refused(int form, int hurt) throws IOException {
		Path file = dir.resolve("other.tps");
		byte[] b = Files.readAllBytes(today);
		b[4] = (byte) form;
		b[b.length / 2] ^= (byte) hurt;
		Files.write(file, b);
		return assertThrows(IOException.class, () -> NativeWorld.load(file)).getMessage();
	}

	@Test
	void theFormIsKnownBeforeItIsOpened() throws IOException {
		assertEquals(50, NativeWorld.form(STORED));
		assertEquals(0, NativeWorld.form(today));
		assertThrows(IOException.class, () -> NativeWorld.form(dir.resolve("none.tps")));
	}

	@Test
	void itSaysWhereWhatItsRulesLackCameFrom() throws IOException {
		try (NativeWorld alone = NativeWorld.load(STORED); NativeWorld rules = NativeWorld.load(today); NativeWorld by = NativeWorld.load(STORED, rules);
				NativeWorld now = NativeWorld.load(today, rules)) {
			assertTrue(alone.told().contains("no rules are kept here"), alone.told());
			assertTrue(by.told().contains("from the kept rules"), by.told());
			assertEquals("", now.told());
			assertEquals(now.now(), by.now());
			assertEquals(now.checksum(), by.checksum());
		}
	}

	@Test
	void whatDoesNotOpenSaysWhy() throws IOException {
		int form = Files.readAllBytes(today)[4];
		assertTrue(refused(form + 1, 0).contains("newer snapshot version"));
		assertTrue(refused(49, 0).contains("older snapshot version"));
		assertTrue(refused(form, 1).contains("damaged"));
	}
}
