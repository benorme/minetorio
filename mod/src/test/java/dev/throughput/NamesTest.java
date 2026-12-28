package dev.throughput;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class NamesTest {
	@TempDir
	Path temp;

	@AfterEach
	void forget() {
		Names.load(this.temp.resolve("none"));
	}

	/** A save is copied while another world may be running, whose names are its own. */
	@Test
	void namesAreMadeReadyForAWorldWithoutAChangeToTheRunningOne() throws IOException {
		Path running = this.temp.resolve("running.json");
		Path copied = this.temp.resolve("locale.json");
		Files.writeString(running, "{\"item\": {\"cog\": \"Cog\"}}");
		Files.writeString(copied, "{\"item\": {\"cog\": \"Toothed wheel\"}, \"entity\": {\"press\": \"Press\"}, \"something else\": {\"a\": \"b\"}}");
		Names.load(running);
		String ready = Names.of(copied);
		assertEquals("Cog", Names.of(Names.Kind.ITEM, "cog").getString());

		// The same as if it had been opened and saved.
		Names.load(copied);
		assertEquals(Names.saved().get(), ready);
		Path kept = this.temp.resolve("names.json");
		Files.writeString(kept, ready);
		Names.load(kept);
		assertEquals("Toothed wheel", Names.of(Names.Kind.ITEM, "cog").getString());
		assertEquals(ready, Names.saved().get());
	}
}
