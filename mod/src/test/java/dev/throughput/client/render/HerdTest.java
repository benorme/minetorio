package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.throughput.nat.Layout;
import dev.throughput.nat.SectionFrame;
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
		return new HerdMesh.Kind(new HerdMesh(new int[8 * HerdMesh.STRIDE]), new HerdMesh(new int[4 * HerdMesh.STRIDE]), 2, 1, null, 0);
	}

	/** The core stops a creature's box at a wall, so a long one is drawn behind its place, and turns about it with all that turns on it. */
	@Test
	void theLongOnesAreSetBack() {
		int[] mesh = new int[4 * HerdMesh.STRIDE];

		// A leg that reaches farther ahead than the head, which turns about a place of its own.
		for (int i = 0; i < 4; i++) {
			mesh[i * HerdMesh.STRIDE + 2] = Float.floatToRawIntBits(i < 2 ? -5 : i == 2 ? -3 : 4);
			mesh[i * HerdMesh.STRIDE + 9] = Float.floatToRawIntBits(-2);
			mesh[i * HerdMesh.STRIDE + 10] = Float.floatToRawIntBits(i < 2 ? HerdMesh.STEP : HerdMesh.ATTACK);
		}

		HerdMesh m = new HerdMesh(mesh);
		assertEquals(3, m.front());
		m.setBack(1.5f);
		assertEquals(1.5f, m.front());
		assertEquals(5.5f, Float.intBitsToFloat(mesh[3 * HerdMesh.STRIDE + 2]));
		assertEquals(-0.5f, Float.intBitsToFloat(mesh[9]));
		HerdMesh.Kind k = new HerdMesh.Kind(m, m, 2, 1, null, 0, 1.5f);
		// Facing north it is to the south, facing east to the west.
		assertArrayEquals(new float[] {0, 1.5f, -1.5f, 0}, new float[] {k.backX(0), k.backZ(0), k.backX(0.25f), k.backZ(0.25f)}, 1e-6f);
	}

	/** One that died is told apart by its pause; the rest of its record says how it falls. */
	@Test
	void theDeadGoDownAndVanish() {
		int[] mesh = new int[4 * HerdMesh.STRIDE];

		// A leg from the ground up, and a body half a block above it.
		for (int i = 0; i < 4; i++) {
			mesh[i * HerdMesh.STRIDE + 1] = Float.floatToRawIntBits(i < 2 ? 0 : i == 2 ? 0.5f : 1.5f);
			mesh[i * HerdMesh.STRIDE + 10] = Float.floatToRawIntBits(i < 2 ? HerdMesh.STEP : HerdMesh.STILL);
		}

		HerdMesh.Kind k = new HerdMesh.Kind(new HerdMesh(mesh), new HerdMesh(mesh), 2, 1, null, 0);
		assertEquals(0.5f, k.drop);
		assertEquals(1.5f, k.top);
		Herd h = new Herd();
		Herd.Flock f = new Herd.Flock();
		f.fall(k, 3, 4, 0.25f, 0.5f, 120, true, 7);
		h.begin();
		h.add(f, 0, 0, 0, 10, true);
		IntBuffer b = h.lay();
		assertEquals(3, Float.intBitsToFloat(b.get(0)));
		assertEquals(0, Float.intBitsToFloat(b.get(7)));
		assertEquals(120, Float.intBitsToFloat(b.get(8)));
		assertTrue(Float.intBitsToFloat(b.get(9)) < 0);
		assertEquals(128 | 384 << 16, b.get(10));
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
		int i = w.seen(7, 1, 100, 0, 0, 65000, 2, 0);
		float start = w.strides(i);
		assertEquals(65000 / 65536f, w.facing(i));
		// A quarter of a tile at two strides to a tile, and past north, which takes it three ticks.
		i = w.seen(7, 1, 102, 64, 0, 2464, 2, 0);
		assertEquals((start + 0.5f) % 1, w.strides(i), 1e-5f);
		assertEquals((65000 + 2184 - 65536) / 65536f, w.facing(i));
		assertEquals(816 / 65536f, w.turning(i), 1e-6f);
		i = w.seen(7, 1, 103, 64, 0, 2464, 2, 0);
		assertEquals(2464 / 65536f, w.facing(i));
		// After a long rest it stands as it stood.
		float stood = w.strides(i);
		i = w.seen(7, 1, 90_000, 64, 0, 2464, 2, 0);
		assertEquals(stood, w.strides(i));
		assertEquals(0, w.turning(i));
		// Another life with its number, at the same place, and one far off.
		i = w.seen(7, 2, 90_000, 64, 0, 100, 2, 0);
		assertEquals(start, w.strides(i));
		assertEquals(100 / 65536f, w.facing(i));
		w.seen(7, 2, 90_001, 128, 0, 100, 2, 0);
		i = w.seen(7, 2, 90_002, 9000, 0, 0, 2, 0);
		assertEquals(start, w.strides(i));
		// Others do not walk in step with it.
		assertNotEquals(start, w.strides(w.seen(8, 1, 90_001, 0, 0, 0, 2, 0)));
		// One whose body is a tile behind its place walks round it as it turns on the spot; for the others that is hardly a step.
		start = w.strides(w.seen(9, 1, 90_000, 0, 0, 0, 0.5f, 1));
		i = w.seen(9, 1, 90_001, 0, 0, 16384, 0.5f, 1);
		assertEquals(2 * Math.PI * 1092 / 65536 * 0.5, (w.strides(i) - start + 1) % 1, 1e-4);
	}

	/** A bite is done when the blow falls, and what is spat leaves in the middle of the motion; both by a clock that starts over. */
	@Test
	void aBlowBeginsInTime() {
		long tick = 7L * DynamicRenderer.CLOCK + 10;
		assertEquals(30 + 10 - 35, Herd.begins(strike(tick + 30, 35), tick, false));
		assertEquals(20 + 10 - 22.5f, Herd.begins(strike(tick + 20, 100), tick, true));
		// The low half of a tick starts over too.
		tick = 65530;
		assertEquals((65536 + 4) % DynamicRenderer.CLOCK - 35, Herd.begins(strike(65540, 35), tick, false));
		// One that fell already, as the frame was read late.
		assertEquals((65530 - 3) % DynamicRenderer.CLOCK - 35, Herd.begins(strike(65527, 35), tick, false));
	}

	private static SectionFrame.Creature strike(long next, int pause) {
		return new SectionFrame.Creature(1, 1, 0, 0, 0, 0, 0, 0, 0, Layout.CREATURE_STRIKE, 255, (int) next & 0xFFFF, pause);
	}

	@Test
	void aShotIsWrittenOnceForItsWholeWay() {
		Shots.Volley v = new Shots.Volley();
		v.begin(3, 101);
		v.add(Shots.Pictures.NONE, Layout.LOOK_NONE, 0, 1, 0, 5, 5, 0, 0, 0, 7);
		assertEquals(0, v.count);
		v.add(Shots.Pictures.NONE, Layout.LOOK_SPIT, 1, 2, 3, 4, 7, 0, 100, 30, 7);
		v.add(Shots.Pictures.NONE, Layout.LOOK_RAY, 1, 2, 3, 4, 7, 2.5f, 100, 0, 7);
		assertEquals(2, v.count);
		// Leaves at 100, takes 30 ticks, and rises with the length of its way, which is 5.
		assertEquals(100, Float.intBitsToFloat(v.data[3]));
		assertEquals(30, Float.intBitsToFloat(v.data[7]));
		assertEquals(0.7f, Float.intBitsToFloat(v.data[10]), 1e-5f);
		assertEquals(7, v.data[12]);
		// A ray is there at once for a moment, all of it, and lights itself.
		assertEquals(0, Float.intBitsToFloat(v.data[Shots.STRIDE + 9]));
		assertTrue(Float.intBitsToFloat(v.data[Shots.STRIDE + 7]) > 0);
		assertEquals(240 | 240 << 16, v.data[Shots.STRIDE + 12]);
		assertEquals(2.5f, Float.intBitsToFloat(v.data[Shots.STRIDE + 5]));
		assertEquals(2, v.size());
	}

	/** The frame forgets a shot when it lands, and tells of one in the air again and again. */
	@Test
	void aSplashOutlastsItsShot() {
		Shots.Picture[][] own = new Shots.Picture[8][4];
		own[Layout.LOOK_SPIT][1] = new Shots.Picture(0, 0, 1, 1, 0.5f, 2);
		own[Layout.LOOK_SPIT][2] = new Shots.Picture(0, 0, 1, 1, 1, 5);
		Shots.Pictures pictures = new Shots.Pictures(Shots.Picture.NONE, own, new Shots.Picture(0, 0, 1, 1, 1, 7));
		Shots.Volley v = new Shots.Volley();

		for (long tick : new long[] {101, 105}) {
			v.begin(1, tick);
			v.add(pictures, Layout.LOOK_SPIT, 1, 2, 3, 4, 7, 0, 100, 30, 7);
			v.end(tick);
			assertEquals(1, v.count);
			assertEquals(2, v.marked);
		}

		// The flash is over after two moments; the splash begins when the shot lands, where it lands.
		v.begin(0, 130);
		assertEquals(1, v.size());
		assertEquals(130, Float.intBitsToFloat(v.marks[3]));
		assertEquals(4, Float.intBitsToFloat(v.marks[0]));
		assertEquals(7, Float.intBitsToFloat(v.marks[2]));
		assertTrue(Float.intBitsToFloat(v.marks[9]) < 0);
		// It stands on the ground: three tenths of its two blocks up.
		assertEquals(0.6f, Float.intBitsToFloat(v.marks[1]), 1e-5f);
		assertEquals(155, v.over());
		v.begin(0, 155);
		assertEquals(0, v.size());
		// A creature's end is one more of them, as large as the creature.
		v.death(pictures, 1.5f, 8, 9, 200, 7);
		assertEquals(1, v.marked);
		assertEquals(1.5f, Float.intBitsToFloat(v.marks[8]));
		assertEquals(7, v.marks[12]);
		v.sweep(234);
		assertEquals(1, v.marked);
		v.sweep(235);
		assertEquals(0, v.marked);
	}

	/** Fire flies with the jet and swells, and what burns where it lands does not all burn on one spot. */
	@Test
	void aJetOfFuelBecomesACloud() {
		Shots.Picture[][] own = new Shots.Picture[8][4];
		own[Layout.LOOK_FLAME][2] = new Shots.Picture(0, 0, 1, 1, 1, 6);
		own[Layout.LOOK_FLAME][3] = new Shots.Picture(0, 0, 1, 1, 1, 8);
		Shots.Pictures pictures = new Shots.Pictures(Shots.Picture.NONE, own, null);
		Shots.Volley v = new Shots.Volley();
		v.begin(2, 101);
		v.add(pictures, Layout.LOOK_FLAME, 1, 2, 3, 4, 7, 0, 100, 30, 7);
		v.add(pictures, Layout.LOOK_FLAME, 1, 2, 3, 4, 7, 0, 101, 30, 7);
		assertEquals(4, v.count);

		for (int k : new int[] {0, 1, 2, 3, 4, 5, 6, 7}) {
			assertEquals(v.data[k], v.data[Shots.STRIDE + k], "the same way, number " + k);
		}

		assertEquals(v.data[10], v.data[Shots.STRIDE + 11], "as high a curve");
		assertTrue(Float.intBitsToFloat(v.data[Shots.STRIDE + 9]) < -1);
		assertEquals(2, v.marked);
		assertEquals(4, Float.intBitsToFloat(v.marks[0]), 1);
		assertNotEquals(v.marks[0], v.marks[Shots.STRIDE]);
	}

	@Test
	void thoseThatWentAreForgotten() {
		Herd.Walkers w = new Herd.Walkers();

		for (int id = 0; id < 1000; id++) {
			w.seen(id, 1, 0, id, 0, 0, 1, 0);
		}

		float[] before = new float[1000];

		for (int id = 0; id < 1000; id += 10) {
			before[id] = w.strides(w.seen(id, 1, 500, id, 0, 0, 1, 0));
		}

		w.sweep(500, 500);
		assertEquals(1000, w.count());
		w.sweep(500, 100);
		assertEquals(100, w.count());

		for (int id = 0; id < 1000; id += 10) {
			assertEquals(before[id], w.strides(w.seen(id, 1, 501, id, 0, 0, 1, 0)));
		}
	}
}
