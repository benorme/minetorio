package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import dev.throughput.world.ModelBox;
import dev.throughput.world.ModelInfo;
import dev.throughput.world.Surfaces;
import dev.throughput.world.Wild;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;
import javax.imageio.ImageIO;
import net.minecraft.world.phys.Vec3;
import org.junit.jupiter.api.Test;

/** Trees, and whatever else stands off the grid. */
class WildTest {
	private static final Path ASSETS = Path.of("src/main/resources/assets/throughput");

	private static JsonObject read(Path path) throws IOException {
		return JsonParser.parseString(Files.readString(path)).getAsJsonObject();
	}

	private static List<String> wild() throws IOException {
		List<String> out = new ArrayList<>();

		try (Stream<Path> all = Files.list(ASSETS.resolve("tpmodels"))) {
			for (Path p : all.toList()) {
				if (read(p).has("wild")) {
					out.add(p.getFileName().toString().replace(".json", ""));
				}
			}
		}

		return out;
	}

	@Test
	void turnedAndSizedByTheRule() throws IOException {
		for (JsonElement el : read(Path.of("../art/field/laying.json")).getAsJsonArray("wild")) {
			JsonObject o = el.getAsJsonObject();
			Wild w = TpModel.parse(read(ASSETS.resolve("tpmodels/" + o.get("key").getAsString() + ".json"))).wild();
			int x = o.get("px").getAsInt();
			int z = o.get("pz").getAsInt();
			assertEquals(o.get("turn").getAsInt(), w.turn(x, z));
			assertEquals(o.get("scale").getAsFloat(), w.scale(x, z), 1e-4f);
		}
	}

	@Test
	void rocksWearTheLookOfTheirPlace() throws IOException {
		for (JsonElement el : read(Path.of("../art/field/laying.json")).getAsJsonArray("looks")) {
			JsonObject o = el.getAsJsonObject();
			Wild w = ModelInfo.of(o.get("key").getAsString()).wild();
			assertEquals(o.get("look").getAsInt(), w.look(o.get("px").getAsInt(), o.get("pz").getAsInt(), 0), o.toString());
		}
	}

	/** Where the core has it, whether its tiles have a middle one or not, if its trunk stays on them; a rock goes half the way. */
	@Test
	void standsWhereTheCoreHasIt() {
		Wild bare = new Wild(16, 1, 1, 1, new float[64]);
		Wild rock = new Wild(16, 1, 1, 1, null);
		// A trunk half a tile thick.
		Wild trunk = new Wild(4, 1, 1, 1, Wild.reach(4, new float[] {-0.25f, -0.25f, 0.25f, -0.25f, 0.25f, 0.25f, -0.25f, 0.25f}));
		Protos.EntityProto one = new Protos.EntityProto("one", 1, 1, 1, 0, 0, 0, 0);
		Protos.EntityProto two = new Protos.EntityProto("two", 2, 2, 1, 0, 0, 0, 0);

		for (Protos.EntityProto p : List.of(one, two)) {
			for (int x = -600; x < 600; x += 7) {
				int first = new ChunkData.Entity(0, 0, x, 0, 0, 0, 0).minX(p);
				float off = x / 256f - first - p.w() / 2f;
				assertTrue(Math.abs(off) <= 0.5f, "covers the tiles it stands on");
				assertEquals(off, bare.stray(x, 0, first, p.w(), true), 1e-5f);
				assertEquals(off, bare.stray(0, x, first, p.w(), false), 1e-5f);
				assertEquals(off / 2, rock.stray(x, 0, first, p.w(), true), 1e-5f);
				float most = p.w() / 2f - 0.25f;
				assertEquals(Math.clamp(off, -most, most), trunk.stray(x, 0, first, p.w(), true), 1e-5f);
			}
		}
	}

	/** They go in the layer that draws a texel or does not, so none may be half there. */
	@Test
	void sheetsAreCutOut() throws IOException {
		assertTrue(wild().size() >= 61, "some went missing");

		for (String name : wild()) {
			BufferedImage image = ImageIO.read(ASSETS.resolve("textures/block/machine/" + name + ".png").toFile());

			for (int i = 0; i < image.getWidth() * image.getHeight(); i++) {
				int a = image.getRGB(i % image.getWidth(), i / image.getWidth()) >>> 24;
				assertTrue(a == 0 || a == 255, name);
			}
		}
	}

	/**
	 * Backs are not drawn, so each of the great sheets needs a second face that looks the other way. A flat side of something solid
	 * needs none, if whoever stands behind it sees another side: a line from its middle inwards has to come out through one.
	 */
	@Test
	void sheetsShowFromBothSides() throws IOException {
		for (String name : wild()) {
			// A rock is solid.
			if (ModelInfo.of(name).rocks() != null) {
				continue;
			}

			for (TpModel.Part p : TpModel.parse(read(ASSETS.resolve("tpmodels/" + name + ".json"))).parts()) {
				for (TpModel.Quad q : p.lod() == 0 ? p.quads() : List.<TpModel.Quad>of()) {
					float[] n = BakedTpModel.normal(q.pos());
					// Nobody sees a well from below.
					assertTrue(n[1] > 0.99f || p.quads().stream().anyMatch(o -> {
						float[] m = BakedTpModel.normal(o.pos());
						return n[0] * m[0] + n[1] * m[1] + n[2] * m[2] < -0.99f && Math.abs(o.pos()[1] - q.pos()[1]) < 1;
					}) || p.quads().stream().anyMatch(o -> behind(q.pos(), n, o.pos())), name);
				}
			}
		}
	}

	/** Whether a line from the middle of {@code q}, against its {@code n}ormal, comes out through {@code o}, or just past its edge. */
	private static boolean behind(float[] q, float[] n, float[] o) {
		float[] m = BakedTpModel.normal(o);
		float out = -(n[0] * m[0] + n[1] * m[1] + n[2] * m[2]);

		if (out < 0.02f) {
			return false;
		}

		float[] from = new float[3];
		float way = 0;

		for (int i = 0; i < 3; i++) {
			from[i] = (q[i] + q[i + 3] + q[i + 6] + q[i + 9]) / 4;
			way += m[i] * (o[i] - from[i]) / out;
		}

		float along = 0;
		float across = 0;
		float wide = 0;
		float high = 0;

		for (int i = 0; i < 3; i++) {
			float at = from[i] - n[i] * way - o[i];
			float a = o[i + 3] - o[i];
			float b = o[i + 9] - o[i];
			along += at * a;
			across += at * b;
			wide += a * a;
			high += b * b;
		}

		return way >= 0 && Math.abs(along / wide - 0.5f) <= 0.62f && Math.abs(across / high - 0.5f) <= 0.62f;
	}

	/** Leaves are nothing to bump into: what is solid stays by the trunk. */
	@Test
	void onlyTrunksAreSolid() throws IOException {
		for (String name : wild()) {
			ModelInfo m = ModelInfo.of(name);
			assertTrue(m.boxes().size() <= 8, "two for each of its shapes at most: " + name);

			for (ModelBox b : m.boxes()) {
				assertTrue(b.to()[0] - b.from()[0] >= 2 && b.to()[2] - b.from()[2] >= 2, name);
			}
		}
	}

	@Test
	void farBeginsBeyondTheChunksNearby() {
		Vec3 at = new Vec3(8, Surfaces.PART_Y, 8);
		assertFalse(Distance.beyond(at, 56, 0, Surfaces.PART_Y, 0));
		assertFalse(Distance.beyond(at, 56, 3, Surfaces.PART_Y, 0));
		assertFalse(Distance.beyond(at, 56, 4, Surfaces.PART_Y, 0), "its near edge is 56 blocks off");
		assertTrue(Distance.beyond(at, 56, 5, Surfaces.PART_Y, 0));
		assertTrue(Distance.beyond(at, 56, -5, Surfaces.PART_Y, 0));
		assertTrue(Distance.beyond(at, 56, 3, Surfaces.PART_Y, 4));
		assertTrue(Distance.beyond(at.add(0, 60, 0), 56, 0, Surfaces.PART_Y, 0), "from above too");
	}
}
