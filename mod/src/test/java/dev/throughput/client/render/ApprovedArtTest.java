package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.throughput.world.ModelBox;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.regex.Pattern;
import javax.imageio.ImageIO;
import net.minecraft.resources.Identifier;
import org.junit.jupiter.api.Test;

/** Every design that was approved is in the mod, whole, and is what the thing it was drawn for looks like. */
class ApprovedArtTest {
	/** What the mod lays by rule instead of from a model, and does not lay yet. */
	private static final Set<String> LAID = Set.of("stone-brick", "concrete", "hazard-concrete", "refined-concrete", "refined-hazard-concrete", "landfill",
			"foundation", "ice-platform", "space-platform-foundation", "artificial-yumako-soil", "overgrowth-yumako-soil", "artificial-jellynut-soil",
			"overgrowth-jellynut-soil");
	/** Second looks the core does not yet say when to show. */
	private static final Set<String> UNUSED = Set.of("accumulator-full", "accumulator-draining");
	/** What attacks: left out until the mod can walk a leg and swap near for far on what moves. {@code ATTACKERS} in art/states.py. */
	private static final Pattern ATTACKERS = Pattern.compile("(small|medium|big|behemoth)-(biter|spitter|worm-turret)|(biter|spitter)-spawner"
			+ "|(small|medium|big)-demolisher(-segment|-tail)?|(small|medium|big|huge)-[a-z]+-asteroid|[a-z]+-asteroid-chunk");

	/** What stands in the wild and is solid: left out until the mod can lay it. {@code NOT_YET} in art/states.py. */
	private static final Pattern NOT_YET = Pattern.compile("(big|huge)(-sand|-volcanic|-fulgora)?-rock|vulcanus-chimney(-.+)?|fulgurite(-small)?|(iron|copper)-stromatolite"
			+ "|lithium-iceberg-.+|(crater-)?cliff(-.+)?|(fulgoran|fulgora-sunk)-ruin-.+|crash-site-spaceship(-.+)?");

	private static JsonObject json(String path) throws IOException {
		try (InputStream in = ApprovedArtTest.class.getResourceAsStream("/assets/throughput/" + path)) {
			assertNotNull(in, path + " is missing");
			return JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8)).getAsJsonObject();
		}
	}

	private static List<String> approved() throws IOException {
		List<String> out = new ArrayList<>(JsonParser.parseString(Files.readString(Path.of("../art/field/approved.json"))).getAsJsonObject().keySet());
		assertTrue(out.size() > 100);
		out.removeAll(LAID);
		out.removeAll(UNUSED);
		out.removeIf(ATTACKERS.asMatchPredicate());
		out.removeIf(NOT_YET.asMatchPredicate());
		return out;
	}

	private static TpModel model(String name) throws IOException {
		return TpModel.parse(json("tpmodels/" + name + ".json"));
	}

	@Test
	void everyOneIsThere() throws IOException {
		JsonObject index = json("tpmodels/index.json");
		Set<String> models = new HashSet<>();
		index.getAsJsonArray("models").forEach(e -> models.add(e.getAsString()));

		for (String name : approved()) {
			assertTrue(models.contains(name), name + " is not in the table of models");
			assertFalse(index.getAsJsonObject("aliases").has(name) || index.getAsJsonObject("skipped").has(name), name + " is drawn as something else");
			// The finer scale is what sets the approved art apart from what came before it.
			assertEquals(32, json("tpmodels/" + name + ".json").get("pixels_per_block").getAsInt(), name + " is old art");
		}
	}

	@Test
	void everyTextureIsThereAndOfItsSize() throws IOException {
		Set<Identifier> seen = new HashSet<>();

		for (String name : approved()) {
			TpModel m = model(name);
			assertFalse(m.parts().isEmpty(), name);

			for (TpModel.Part p : m.parts()) {
				for (TpModel.Quad q : p.quads()) {
					for (float uv : q.uv()) {
						assertTrue(uv >= 0 && uv <= 1, name + " reaches out of its texture");
					}

					seen.add(q.texture());

					if (q.light() != null) {
						seen.add(q.light().texture());
					}

					if (q.glass() != null) {
						seen.add(q.glass());
					}
				}
			}
		}

		for (Identifier id : seen) {
			try (InputStream in = ApprovedArtTest.class.getResourceAsStream("/assets/" + id.getNamespace() + "/textures/" + id.getPath() + ".png")) {
				assertNotNull(in, id + " is missing");
				var image = ImageIO.read(in);
				// One of another size would cost all blocks of the game their smaller pictures.
				assertEquals(0, image.getWidth() % 16, id + " is " + image.getWidth() + " wide");
				assertEquals(0, image.getHeight() % 16, id + " is " + image.getHeight() + " high");
			}
		}
	}

	private static int faces(TpModel m, int shape) {
		int n = 0;

		for (TpModel.Part p : m.parts()) {
			n = 31 * n + (TpModel.visible(p.shapes(), shape) ? p.quads().size() + 1 : 0);
		}

		return n;
	}

	/** Pipes and walls look different for every set of neighbours, belts for each way they are fed. */
	@Test
	void whatConnectsHasAllItsShapes() throws IOException {
		for (String name : List.of("pipe", "heat-pipe", "stone-wall")) {
			TpModel m = model(name);
			Set<Integer> looks = new HashSet<>();

			for (int shape = 0; shape < 16; shape++) {
				looks.add(faces(m, shape));
			}

			assertEquals(16, looks.size(), name);
		}

		for (String tier : List.of("", "fast-", "express-", "turbo-")) {
			TpModel belt = model(tier + "transport-belt");
			assertEquals(3, Set.of(faces(belt, 0), faces(belt, 1), faces(belt, 2)).size(), tier);
			TpModel under = model(tier + "underground-belt");
			assertTrue(under.buried());
			assertNotEquals(faces(under, 0), faces(under, 1), tier);
		}
	}

	/** Belts run, and at the speeds of their tiers; what lies on them is on their surface. */
	@Test
	void beltsRun() throws IOException {
		float[] rates = {0.5f, 1, 1.5f, 2};
		String[] tiers = {"", "fast-", "express-", "turbo-"};

		for (int i = 0; i < 4; i++) {
			for (String kind : List.of("transport-belt", "underground-belt", "splitter")) {
				TpModel m = model(tiers[i] + kind);
				float rate = rates[i];
				assertTrue(m.parts().stream().flatMap(p -> p.quads().stream()).anyMatch(q -> q.strip() != null), tiers[i] + kind);
				assertTrue(m.parts().stream().flatMap(p -> p.quads().stream()).allMatch(q -> q.strip() == null || q.strip().rate() == rate), tiers[i] + kind);
				assertTrue(m.itemY() > 0 && m.itemY() < ModelBox.UNITS, tiers[i] + kind);
			}
		}
	}

	/** An arm's hand is on its arm, and guns have something that aims; the tesla coil strikes all round. */
	@Test
	void armsHoldAndGunsAim() throws IOException {
		for (String name : List.of("burner-inserter", "inserter", "long-handed-inserter", "fast-inserter", "bulk-inserter", "stack-inserter")) {
			TpModel m = model(name);
			assertNotNull(m.hand(), name);
			assertTrue(m.parts().get(m.hand().part()).dynamic(), name);
			assertTrue(moves(m, TpModel.Driver.ARM_ROT), name);
		}

		for (String name : List.of("gun-turret", "laser-turret", "flamethrower-turret", "rocket-turret", "railgun-turret", "artillery-turret")) {
			assertTrue(moves(model(name), TpModel.Driver.AIM), name);
		}
	}

	private static boolean moves(TpModel m, TpModel.Driver driver) {
		return m.parts().stream().anyMatch(p -> p.anim() != null && p.anim().driver() == driver);
	}
}
