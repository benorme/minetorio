package dev.throughput;

import static org.junit.jupiter.api.Assertions.assertEquals;

import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import net.minecraft.SharedConstants;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.Level;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeAll;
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

	@BeforeAll
	static void start() {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
	}

	@Test
	void aLevelOfAWorldHasTheNameOfThatWorld() {
		assertEquals("Overworld", Names.surface(Surfaces.name(Level.OVERWORLD, 170)).getString());
		assertEquals("Nether", Names.surface(Surfaces.name(Level.NETHER, 31)).getString());
		// One that is a surface as it is, without a height.
		assertEquals("Overworld", Names.surface(Level.OVERWORLD.identifier().toString()).getString());
		assertEquals("The End", Names.surface(Surfaces.name(Level.END, -3)).getString());
		var other = ResourceKey.create(Registries.DIMENSION, Identifier.parse("somewhere:the/twilight_forest"));
		assertEquals("The Twilight Forest", Names.surface(Surfaces.name(other, 64)).getString());
	}

	@Test
	void aPlanetHasItsOwn() {
		assertEquals("Some Planet", Names.surface("some-planet").getString());
		assertEquals("Platform 12", Names.surface("platform-12").getString());
	}
}
