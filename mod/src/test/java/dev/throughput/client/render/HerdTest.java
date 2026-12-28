package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.throughput.world.ModelBox;
import java.io.IOException;
import java.nio.IntBuffer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.SharedConstants;
import net.minecraft.server.Bootstrap;
import org.junit.jupiter.api.Test;

class HerdTest {
	static {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
	}

	private static JsonObject read(String path) throws IOException {
		return JsonParser.parseString(Files.readString(Path.of(path))).getAsJsonObject();
	}

	private static TpModel model(String name) throws IOException {
		return TpModel.parse(read("src/main/resources/assets/throughput/tpmodels/" + name + ".json"));
	}

	/** The answers are the art's own, and the shader has the same rule word for word. */
	@Test
	void aLegStepsByTheRule() throws IOException {
		int n = 0;

		for (JsonElement el : read("../art/field/laying.json").getAsJsonArray("strides")) {
			JsonObject o = el.getAsJsonObject();
			float t = o.get("travel").getAsFloat() * o.get("rate").getAsFloat() + o.get("phase").getAsFloat();
			t -= (float) Math.floor(t);
			assertEquals(o.getAsJsonArray("turned").get(0).getAsFloat(), o.get("scale").getAsFloat() * TpModel.Step.turn(t), 0.01f, o.toString());
			assertEquals(o.getAsJsonArray("turned").get(1).getAsFloat(), o.get("lift").getAsFloat() * TpModel.Step.lift(t), 0.01f, o.toString());
			n++;
		}

		assertEquals(18, n);
	}

	private static List<String> attackers() {
		List<String> out = new ArrayList<>();

		for (String size : List.of("small", "medium", "big", "behemoth")) {
			out.add(size + "-biter");
			out.add(size + "-spitter");
		}

		for (String size : List.of("small", "medium", "big")) {
			List.of("", "-segment", "-tail").forEach(part -> out.add(size + "-demolisher" + part));
		}

		for (String kind : List.of("metallic", "carbonic", "oxide", "promethium")) {
			out.add(kind + "-asteroid-chunk");
			List.of("small", "medium", "big", "huge").forEach(size -> out.add(size + "-" + kind + "-asteroid"));
		}

		return out;
	}

	/** All that moves about can be drawn in this way, and there is little of it. */
	@Test
	void everyCreatureFitsIntoTheMesh() throws IOException {
		for (String name : attackers()) {
			TpModel m = model(name);
			float strides = m.parts().stream().filter(p -> p.anim() != null && p.anim().step() != null).map(p -> p.anim().rate()).findFirst().orElse(0f);
			int[] quads = new int[2];
			int legs = 0;

			for (int i = 0; i < m.parts().size(); i++) {
				TpModel.Part p = m.parts().get(i);
				float[] how = HerdMesh.moves(m, i, strides, false, m.w() * ModelBox.UNITS / 2f, m.h() * ModelBox.UNITS / 2f);
				quads[0] += p.lod() != TpModel.Part.FAR ? p.quads().size() : 0;
				quads[1] += p.lod() != TpModel.Part.NEAR ? p.quads().size() : 0;

				if (how[3] == HerdMesh.STEP) {
					legs++;
					assertEquals(p.lod(), TpModel.Part.NEAR, name);
					// The body bobs as each three feet take over; the feet do not.
					assertEquals(0, how[14]);
				}
			}

			assertEquals(name.endsWith("biter") || name.endsWith("spitter") ? 6 : name.endsWith("-segment") ? 2 : 0, legs, name);
			assertTrue(quads[0] <= 112 && quads[1] < quads[0], name + " has " + quads[0] + " and " + quads[1]);
		}
	}

	private static HerdMesh.Kind kind() {
		return new HerdMesh.Kind(new HerdMesh(new int[8 * HerdMesh.STRIDE]), new HerdMesh(new int[4 * HerdMesh.STRIDE]), 2, 1);
	}

	private static void put(Herd.Flock f, HerdMesh.Kind k, float x) {
		f.add(k, x, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, -1);
	}

	/** Near ones first and far ones last, so that each mesh is one draw and a flock on the border is in both. */
	@Test
	void eachSortIsLaidOutByDistance() {
		HerdMesh.Kind a = kind();
		HerdMesh.Kind b = kind();
		Herd herd = new Herd();
		Herd.Flock far = new Herd.Flock();
		Herd.Flock border = new Herd.Flock();
		Herd.Flock near = new Herd.Flock();
		put(far, a, 1);
		put(border, a, 2);
		put(border, b, 3);
		put(near, a, 4);
		put(near, a, 5);
		herd.begin();
		herd.add(far, 100, 0, 200, 300, true);
		herd.add(border, 200, 0, 0, 90, true);
		herd.add(near, 300, 0, 0, 40, true);
		IntBuffer out = herd.lay();
		assertEquals(5, herd.count());
		assertArrayEquals(new int[] {0, 3, 2, 2, 4, 1, 4, 1}, herd.draws());
		float[] x = new float[5];

		for (int i = 0; i < 5; i++) {
			x[i] = Float.intBitsToFloat(out.get(i * Herd.STRIDE));
		}

		assertArrayEquals(new float[] {304, 305, 202, 101, 203}, x);
		// The same again, from the start.
		herd.lay();
		assertArrayEquals(new int[] {0, 3, 2, 2, 4, 1, 4, 1}, herd.draws());
		assertEquals((3 + 1) * 8 + (2 + 1) * 4, herd.vertices());
	}

	@Test
	void farIsFarForWholeFlocksOnly() {
		assertEquals(Herd.NEAR, Herd.side(0, 40));
		assertEquals(Herd.BORDER, Herd.side(0, Herd.SWITCH));
		assertEquals(Herd.BORDER, Herd.side(Herd.SWITCH, 200));
		assertEquals(Herd.AFAR, Herd.side(Herd.SWITCH + 8, 200));
	}

	@Test
	void aStrideGoesOnFromTickToTick() {
		Herd.Walkers w = new Herd.Walkers();
		int i = w.seen(7, 100, 0, 0, 65000, 2);
		float start = w.strides(i);
		// A quarter of a tile at two strides to a tile, and past north.
		i = w.seen(7, 102, 64, 0, 464, 2);
		assertEquals((start + 0.5f) % 1, w.strides(i), 1e-5f);
		assertEquals(500 / 65536f, w.turning(i), 1e-6f);
		// After a long rest it stands as it stood.
		float stood = w.strides(i);
		i = w.seen(7, 90_000, 64, 0, 464, 2);
		assertEquals(stood, w.strides(i));
		assertEquals(0, w.turning(i));
		// Another with its number, far off.
		i = w.seen(7, 90_001, 9000, 0, 0, 2);
		assertEquals(start, w.strides(i));
		// Others do not walk in step with it.
		assertNotEquals(start, w.strides(w.seen(8, 90_001, 0, 0, 0, 2)));
	}

	@Test
	void thoseThatWentAreForgotten() {
		Herd.Walkers w = new Herd.Walkers();

		for (int id = 0; id < 1000; id++) {
			w.seen(id, 0, id, 0, 0, 1);
		}

		float[] before = new float[1000];

		for (int id = 0; id < 1000; id += 10) {
			before[id] = w.strides(w.seen(id, 500, id, 0, 0, 1));
		}

		w.sweep(500, 500);
		assertEquals(1000, w.count());
		w.sweep(500, 100);
		assertEquals(100, w.count());

		for (int id = 0; id < 1000; id += 10) {
			assertEquals(before[id], w.strides(w.seen(id, 501, id, 0, 0, 1)));
		}
	}
}
