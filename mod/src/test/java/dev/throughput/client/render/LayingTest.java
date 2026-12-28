package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.throughput.world.Laid;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

/** Floors and made ground are laid as the rule in {@code art/field} lays them. */
class LayingTest {
	private static JsonObject read(String path) throws IOException {
		return JsonParser.parseString(Files.readString(Path.of(path))).getAsJsonObject();
	}

	private static Laying laying() throws IOException {
		return new Laying(read("src/main/resources/assets/throughput/laying.json"));
	}

	private static float[] numbers(JsonArray corners) {
		List<Float> out = new ArrayList<>();
		corners.forEach(c -> c.getAsJsonArray().forEach(v -> out.add(v.getAsFloat())));
		float[] a = new float[out.size()];

		for (int i = 0; i < a.length; i++) {
			a[i] = out.get(i);
		}

		return a;
	}

	@Test
	void placesAreTheWrittenOnes() throws IOException {
		for (JsonElement el : read("../art/field/laying.json").getAsJsonArray("places")) {
			JsonObject p = el.getAsJsonObject();
			int x = p.get("x").getAsInt();
			int z = p.get("z").getAsInt();
			assertEquals(p.getAsJsonArray("floor_uv").get(0).getAsInt(), Laying.floorU(x, z));
			assertEquals(p.getAsJsonArray("floor_uv").get(1).getAsInt(), Laying.floorV(x, z));
			assertEquals(p.getAsJsonArray("ground_uv").get(0).getAsInt(), Laying.groundU(x, z));
			assertEquals(p.getAsJsonArray("ground_uv").get(1).getAsInt(), Laying.groundV(x, z));
			assertEquals(p.get("soil_shape").getAsInt(), Laying.soilShape(x, z));
			assertEquals(p.getAsJsonArray("ore_uv").get(0).getAsInt(), Laying.oreU(x, 4));
			assertEquals(p.getAsJsonArray("ore_uv").get(1).getAsInt(), Laying.oreV(z, 4));
			assertEquals(p.getAsJsonArray("ore_lumps").get(0).getAsInt(), Laying.oreLumps(x, z, 4));
			assertEquals(p.getAsJsonArray("ore_lumps").get(1).getAsInt(), Laying.oreTurn(x, z));
			assertEquals(p.get("ore_rim").getAsInt(), Laying.oreRim(x, z));
		}
	}

	@Test
	void oreIsAsRichAsWritten() throws IOException {
		Laying rule = laying();
		int seen = 0;

		for (JsonElement el : read("../art/field/laying.json").getAsJsonArray("worlds")) {
			JsonObject w = el.getAsJsonObject();
			JsonArray around = w.getAsJsonArray("around");

			if (!around.get(4).getAsString().contains("-ore/")) {
				continue;
			}

			int[] at = new int[9];

			for (int i = 0; i < 9; i++) {
				String[] name = around.get(i).getAsString().split("/");
				at[i] = name.length == 1 ? -1 : rule.code(name[0]) << 3 | Integer.parseInt(name[1]);
			}

			int x = w.get("x").getAsInt();
			int z = w.get("z").getAsInt();
			int step = OreField.shown(at[4], at[1], at[5], at[7], at[3], x, z) & 7;
			JsonArray uv = w.getAsJsonArray("quads").get(0).getAsJsonObject().getAsJsonArray("uv").get(0).getAsJsonArray();
			assertEquals(uv.get(0).getAsFloat(), Laying.oreU(x, step), around.toString());
			assertEquals(uv.get(1).getAsFloat(), Laying.oreV(z, step), around.toString());
			seen++;
		}

		assertEquals(3, seen);
		int[] steps = rule.steps(rule.code("iron-ore"));
		int[] amounts = {1, 149, 150, 399, 400, 1299, 1300, 2900, 5499, 5500, 90000};
		int[] want = {0, 0, 1, 1, 2, 2, 3, 4, 4, 5, 5};

		for (int i = 0; i < want.length; i++) {
			assertEquals(want[i], Laying.oreStep(steps, amounts[i]));
		}
	}

	@Test
	void tilesAreTheWrittenOnes() throws IOException {
		Laying rule = laying();

		for (JsonElement el : read("../art/field/laying.json").getAsJsonArray("worlds")) {
			JsonObject w = el.getAsJsonObject();
			int x = w.get("x").getAsInt();
			int z = w.get("z").getAsInt();
			JsonArray around = w.getAsJsonArray("around");

			if (around.get(4).getAsString().contains("-ore/")) {
				continue;
			}

			Laying.World at = (i, k) -> {
				String name = around.get((k - z + 1) * 3 + i - x + 1).getAsString();
				return name.equals("ground") ? Laying.GROUND : name.equals("drop") ? Laying.DROP : rule.code(name);
			};
			List<Laying.Quad> got = new ArrayList<>();
			float[] uv = rule.topUv(at.at(x, z), x, z);
			got.add(Laying.top(rule.top(at, x, z), 0, 0, 32, 32, uv[0], uv[1]));
			got.addAll(rule.rest(at, x, z));
			JsonArray want = w.getAsJsonArray("quads");
			assertEquals(want.size(), got.size(), around.toString());

			for (JsonElement q : want) {
				JsonObject o = q.getAsJsonObject();
				float[] pos = numbers(o.getAsJsonArray("pos"));
				float[] tex = numbers(o.getAsJsonArray("uv"));
				assertTrue(got.removeIf(g -> g.sheet().name().equals(o.get("sheet").getAsString()) && g.face().getSerializedName().equals(o.get("face").getAsString())
						&& same(pos, g.pos()) && same(tex, g.uv())), around + " has no " + o);
			}
		}
	}

	private static boolean same(float[] a, float[] b) {
		for (int i = 0; i < a.length; i++) {
			if (Math.abs(a[i] - b[i]) > 1e-3) {
				return false;
			}
		}

		return true;
	}

	@Test
	void tilesAreKnownByName() throws IOException {
		Laying rule = laying();

		for (String tile : List.of("stone-path", "concrete", "frozen-concrete", "hazard-concrete-left", "refined-hazard-concrete-right", "red-refined-concrete", "landfill", "foundation",
				"ice-platform", "space-platform-foundation", "overgrowth-jellynut-soil")) {
			assertTrue(rule.code(Laid.art(tile)) >= 0, tile);
		}

		assertEquals(rule.code("hazard-concrete") + 1, rule.code(Laid.art("hazard-concrete-right")));
		assertEquals("overgrowth-jellynut-soil", rule.soil(rule.code("overgrowth-jellynut-soil")));
		assertNull(rule.soil(rule.code("concrete")));
		assertNull(Laid.art("grass-1"));
		assertNull(Laid.art("volcanic-soil-dark"));
		assertArrayEquals(new float[] {0, 0}, rule.topUv(rule.code("concrete"), 0, 0));
	}
}
