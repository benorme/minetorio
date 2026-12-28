package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.mojang.blaze3d.platform.NativeImage;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.ModelBox;
import dev.throughput.world.ModelInfo;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.Wild;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.lang.reflect.Proxy;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.stream.Stream;
import javax.imageio.ImageIO;
import net.fabricmc.fabric.api.client.renderer.v1.mesh.QuadEmitter;
import net.minecraft.client.renderer.texture.SpriteContents;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.client.resources.metadata.animation.FrameSize;
import net.minecraft.resources.Identifier;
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
		assertTrue(wild().size() >= 83, "some went missing");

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
			// A rock is solid, and so are the ribs of a ruin.
			if (ModelInfo.of(name).rocks() != null || ModelInfo.of(name).solid() != null) {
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

	/**
	 * What is drawn into a chunk's mesh may lie 8 blocks outside the chunk at most, or it comes out somewhere else.
	 * So whatever tile a thing begins at, each of its faces is drawn once, and from a chunk near enough.
	 */
	@Test
	void everyFaceIsDrawnOnceFromNearBy() throws IOException {
		Identifier id = Identifier.parse("throughput:blank");
		TextureAtlasSprite blank = new TextureAtlasSprite(id, new SpriteContents(id, new FrameSize(16, 16), new NativeImage(16, 16, true)), 16, 16, 0, 0, 0) {
		};

		for (String name : wild()) {
			TpModel model = TpModel.parse(read(ASSETS.resolve("tpmodels/" + name + ".json")));
			ModelInfo m = ModelInfo.of(name);
			Protos.EntityProto p = new Protos.EntityProto(name, m.w(), m.h(), 1, 0, 0, 0, 0);
			List<float[]> drawn = new ArrayList<>();
			float[] pos = new float[12];
			WildModel w = new WildModel(model, t -> blank, false);

			for (int at = 0; at < 64; at++) {
				int fx = at % 8 - 16;
				int fz = at / 8 + 40;
				ChunkData.Entity e = new ChunkData.Entity(1, 0, fx * Layout.FX + p.w() * Layout.FX / 2, fz * Layout.FX + p.h() * Layout.FX / 2, 0, 0, 0);
				// Something else lies over its first two tiles.
				Wild.Own own = at % 3 != 0 ? (x, z) -> true : (x, z) -> z != fz || x > fx + 1;
				int faces = 0;
				drawn.clear();

				for (int i = 0; i < p.w() * p.h(); i++) {
					int x = fx + i % p.w();
					int z = fz + i / p.w();
					WildModel.Share share = own.at(x, z) ? WildModel.share(own, fx, fz, p.w(), p.h(), x, z) : null;

					if (share != null) {
						int bx = Math.floorMod(Scale.block(x), 16);
						int bz = Math.floorMod(Scale.block(z), 16);
						w.emit(collector(pos, () -> {
							for (int k = 0; k < 4; k++) {
								assertTrue(pos[k * 3] + bx >= -8 && pos[k * 3] + bx < 24 && pos[k * 3 + 2] + bz >= -8 && pos[k * 3 + 2] + bz < 24 && pos[k * 3 + 1] < 23,
										name + " at " + fx + " " + fz);
							}

							drawn.add(new float[] {pos[0] + Scale.block(x), pos[1], pos[2] + Scale.block(z), pos[6] + Scale.block(x), pos[7], pos[8] + Scale.block(z)});
						}), e, fx, fz, p.w(), p.h(), x, z, true, share);
					}
				}

				w.emit(collector(pos, () -> drawn.add(null)), e, fx, fz, p.w(), p.h(), fx, fz, true, WildModel.Share.ALL);
				long whole = drawn.stream().filter(Objects::isNull).count();

				if (p.w() * p.h() > 2 || at % 3 != 0) {
					assertEquals(whole, drawn.size() - whole, name + " at " + fx + " " + fz);
				}
			}
		}
	}

	/** Tells of each face it is given, its corners being in {@code pos} then. */
	private static QuadEmitter collector(float[] pos, Runnable each) {
		return (QuadEmitter) Proxy.newProxyInstance(WildTest.class.getClassLoader(), new Class<?>[] {QuadEmitter.class}, (self, method, args) -> {
			if (method.getName().equals("pos") && args.length == 4) {
				for (int k = 0; k < 3; k++) {
					pos[(int) args[0] * 3 + k] = (float) args[k + 1];
				}
			} else if (method.getName().equals("emit")) {
				each.run();
			}

			return method.getReturnType().isInstance(self) ? self : null;
		});
	}
}
