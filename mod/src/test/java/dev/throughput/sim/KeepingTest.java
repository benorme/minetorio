package dev.throughput.sim;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.NativeWorld;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.List;
import java.util.stream.Stream;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** Worlds as the fourth demo stored them, from the core's tests. */
class KeepingTest {
	private static final Path STORED = Path.of("../crates/tp-ffi/older/survival");
	private static final int FORM = 50;

	@TempDir
	static Path cache;
	@TempDir
	Path dir;
	private Path core;

	@BeforeAll
	static void library() throws IOException {
		NativeWorld.loadLibrary(cache);
	}

	@BeforeEach
	void anOlderWorld() throws IOException {
		this.core = this.dir.resolve("core.tps");
		Files.copy(STORED.resolve("workshop.tps"), this.core);
		Files.writeString(this.dir.resolve("players.json"), "of players");
		Files.writeString(this.dir.resolve("names.json"), "of names");
		Files.writeString(this.dir.resolve("names.json.tmp"), "half");
	}

	private static List<String> in(Path folder) throws IOException {
		try (Stream<Path> all = Files.list(folder)) {
			return all.map(f -> f.getFileName().toString()).sorted().toList();
		}
	}

	/** As the game does it, in today's form. */
	private void save() throws IOException {
		Path next = this.dir.resolve("next");

		try (NativeWorld w = NativeWorld.load(this.core); NativeWorld.Copy copy = w.copy()) {
			copy.write(next);
		}

		Files.move(next, this.core, StandardCopyOption.REPLACE_EXISTING);
	}

	@Test
	void theFilesAreKeptOnceAsTheyWere() throws IOException {
		byte[] was = Files.readAllBytes(this.core);
		assertEquals(FORM, NativeWorld.form(this.core));
		Keeping.older(this.core, FORM, 0);
		Path kept = this.dir.resolve("form-50");
		assertEquals(List.of("core.tps", "names.json", "players.json"), in(kept));
		assertArrayEquals(was, Files.readAllBytes(kept.resolve("core.tps")));
		assertEquals("of players", Files.readString(kept.resolve("players.json")));

		// Every later save is one of today's form, and what is kept stays what it is.
		save();
		assertEquals(0, NativeWorld.form(this.core));
		Files.writeString(this.dir.resolve("players.json"), "later");
		Keeping.older(this.core, FORM, 0);
		assertArrayEquals(was, Files.readAllBytes(kept.resolve("core.tps")));
		assertEquals("of players", Files.readString(kept.resolve("players.json")));
		assertEquals(List.of("core.tps", "form-50", "names.json", "names.json.tmp", "players.json"), in(this.dir));
	}

	@Test
	void whoWentBackToTheEarlierVersionHasTheLastOfItKept() throws IOException {
		Keeping.older(this.core, FORM, 0);
		Files.copy(STORED.resolve("line.tps"), this.core, StandardCopyOption.REPLACE_EXISTING);
		Keeping.older(this.core, FORM, 0);
		assertArrayEquals(Files.readAllBytes(this.core), Files.readAllBytes(this.dir.resolve("form-50/core.tps")));
		assertEquals(List.of("core.tps", "form-50", "names.json", "names.json.tmp", "players.json"), in(this.dir));
	}

	@Test
	void withoutRoomNothingIsBegun() throws IOException {
		byte[] was = Files.readAllBytes(this.core);
		String why = assertThrows(IOException.class, () -> Keeping.older(this.core, FORM, was.length)).getMessage();
		assertTrue(why.contains("no room") && why.contains("1 MB"), why);
		assertEquals(List.of("core.tps", "names.json", "names.json.tmp", "players.json"), in(this.dir));
		assertArrayEquals(was, Files.readAllBytes(this.core));
	}

	/** The save that comes next must not take its place. */
	@Test
	void whatCannotBeKeptIsNotWrittenOver() throws IOException {
		byte[] was = Files.readAllBytes(this.core);
		Files.writeString(this.dir.resolve("form-50.tmp"), "in the way");
		Throwable[] outcome = new Throwable[1];
		Saver saver = new Saver(t -> outcome[0] = t);
		saver.write(List.of(new Saver.Entry(this.core, f -> {
			Keeping.older(this.core, FORM, 0);
			Files.writeString(f, "new");
		})), () -> {
		});
		saver.await();
		assertTrue(outcome[0] instanceof IOException, String.valueOf(outcome[0]));
		assertArrayEquals(was, Files.readAllBytes(this.core));
		assertFalse(Files.exists(this.dir.resolve("form-50")));
	}

	@Test
	void aDamagedFileIsKeptUnderANameOfItsOwn() throws IOException {
		Path players = this.dir.resolve("players.json");
		assertEquals("players.json.damaged", Keeping.damaged(players));
		assertEquals("players.json.damaged", Keeping.damaged(players));
		Files.writeString(players, "damaged once more");
		assertEquals("players.json.damaged-2", Keeping.damaged(players));
		assertEquals("of players", Files.readString(this.dir.resolve("players.json.damaged")));
		assertEquals("damaged once more", Files.readString(players));
	}
}
