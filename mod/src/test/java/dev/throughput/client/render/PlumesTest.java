package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.blaze3d.platform.NativeImage;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import net.minecraft.client.renderer.texture.SpriteContents;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.client.resources.metadata.animation.FrameSize;
import net.minecraft.resources.Identifier;
import org.junit.jupiter.api.Test;

/** What machines give off, as the art says it. */
class PlumesTest {
	private static JsonObject json(String name) throws IOException {
		try (InputStreamReader in = new InputStreamReader(PlumesTest.class.getResourceAsStream("/assets/throughput/" + name), StandardCharsets.UTF_8)) {
			return JsonParser.parseReader(in).getAsJsonObject();
		}
	}

	/** The shader makes five faces of a record and counts its age by a clock that comes round. */
	@Test
	void everyGiftFitsTheShader() throws IOException {
		Map<String, Plumes.Gift[]> gifts = Plumes.Gift.read(json("tpmodels/index.json").getAsJsonObject("gives_off"));
		assertFalse(gifts.isEmpty());

		for (Map.Entry<String, Plumes.Gift[]> e : gifts.entrySet()) {
			assertEquals(json("tpmodels/index.json").getAsJsonObject("gives_off").getAsJsonArray(e.getKey()).size(), e.getValue().length, e.getKey());

			for (Plumes.Gift g : e.getValue()) {
				assertTrue(g.faces() >= 1 && g.faces() <= 5, e.getKey());
				assertEquals(0, DynamicRenderer.CLOCK % (5 * g.life()), e.getKey());
				assertTrue(g.alone() >= 1, e.getKey());
			}
		}
	}

	/** Only what has a part that moves or lights up is told whether it works. */
	@Test
	void whatGivesOffIsTold() throws IOException {
		Identifier id = Identifier.parse("throughput:blank");
		TextureAtlasSprite blank = new TextureAtlasSprite(id, new SpriteContents(id, new FrameSize(16, 16), new NativeImage(16, 16, true)), 16, 16, 0, 0, 0) {
		};

		for (String name : Plumes.Gift.read(json("tpmodels/index.json").getAsJsonObject("gives_off")).keySet()) {
			assertFalse(new BakedTpModel(TpModel.parse(json("tpmodels/" + name + ".json")), i -> blank).groups().isEmpty(), name);
		}
	}

	@Test
	void theMoreTheLess() {
		assertEquals(1, Plumes.share(1, 2));
		assertEquals(1, Plumes.share(2, 2));
		assertTrue(Plumes.share(8, 2) < 0.5f);
		// All together still give more than fewer would.
		assertTrue(50 * Plumes.share(50, 2) > 20 * Plumes.share(20, 2));
	}

	/** A turbine that follows the load up and down a little must not have the list written each time. */
	@Test
	void aRateCountsOnlyWhenItHasClearlyChanged() {
		assertEquals(0, Plumes.strength(4, false, 255));
		assertEquals(Plumes.FULL, Plumes.strength(0, true, 255));
		assertEquals(1, Plumes.strength(0, true, 1));
		int steps = 0;
		int now = Plumes.strength(0, true, 128);

		for (int i = 0; i < 1000; i++) {
			int next = Plumes.strength(now, true, 128 + (int) (40 * Math.sin(i)));
			steps += next == now ? 0 : 1;
			now = next;
		}

		assertEquals(0, steps);
		assertTrue(Plumes.strength(now, true, 40) < now);
	}
}
