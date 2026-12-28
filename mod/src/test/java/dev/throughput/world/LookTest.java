package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.Set;
import javax.imageio.ImageIO;
import org.junit.jupiter.api.Test;

/** That no model is far from its tone is measured where the models are made: {@code art/tones.py}. */
class LookTest {
	/** What is never a block. */
	private static final Set<String> LOOSE = Set.of("creatures", "demolishers", "asteroids");

	private static JsonObject table() throws IOException {
		try (InputStream in = LookTest.class.getResourceAsStream("/assets/throughput/tones.json")) {
			return JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject();
		}
	}

	@Test
	void everyToneHasANameAndASquare() throws IOException {
		assertEquals(table().getAsJsonArray("tones").size(), Look.values().length);

		for (Look l : Look.values()) {
			try (InputStream in = LookTest.class.getResourceAsStream("/assets/throughput/textures/" + l.sprite.getPath() + ".png")) {
				BufferedImage image = ImageIO.read(in);
				assertEquals(table().getAsJsonArray("tones").get(l.ordinal()).getAsString(), String.format("%06x", image.getRGB(7, 7) & 0xFFFFFF));
			}
		}
	}

	@Test
	void everythingThatIsABlockHasATone() throws IOException {
		JsonObject own = table().getAsJsonObject("models");

		for (Map.Entry<String, List<String>> family : ModelInfo.families().entrySet()) {
			for (String name : family.getValue()) {
				assertTrue(own.has(name) || LOOSE.contains(family.getKey()), name + " of " + family.getKey());
			}
		}
	}

	@Test
	void aGreenTreeIsGreenFromAfar() throws IOException {
		for (String name : List.of("tree-02", "tree-03", "tree-05", "tree-08")) {
			int tone = Integer.parseInt(table().getAsJsonArray("tones").get(Look.of(name).ordinal()).getAsString(), 16);
			assertTrue((tone >> 8 & 255) > (tone >> 16 & 255) && (tone >> 8 & 255) > (tone & 255), name + " is " + Integer.toHexString(tone));
		}
	}
}
