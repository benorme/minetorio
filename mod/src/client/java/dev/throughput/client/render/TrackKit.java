package dev.throughput.client.render;

import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.world.ModelBox;
import dev.throughput.world.TrackPath;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.core.Direction;
import net.minecraft.resources.Identifier;

/**
 * Lays track along a path from the art's rail, sleeper and deck pieces, for
 * every kind of piece alike: straight, curved, sloping or raised.
 */
final class TrackKit {
	private static final Identifier BALLAST = Throughput.id("block/ground/rock_0");
	/** Rail centres to either side of the path, and sleeper spacing, in pixels. */
	private static final float GAUGE = 9;
	private static final float SLEEPERS = 10;
	/** Names the gallery shows as samples. */
	private static final Set<String> SAMPLES = Set.of("straight-rail", "elevated-straight-rail", "track-curve");

	private TrackKit() {
	}

	static boolean draws(String name) {
		return SAMPLES.contains(name);
	}

	/** A sample on a footprint of {@code w} by {@code h} tiles. */
	static TpModel model(Map<String, TpModel> kit, String name, int w, int h) {
		boolean high = name.startsWith("elevated");
		int fx = 256;
		// Straight north, or from the south edge round to the east edge.
		ChunkData.Rail r = name.equals("track-curve")
				? new ChunkData.Rail(-1, fx, h * fx, w * fx, fx, 8, 4, false, false, 0)
				: new ChunkData.Rail(-1, w * fx / 2, h * fx, w * fx / 2, 0, 8, 0, high, high, 0);
		List<TpModel.Quad> out = new ArrayList<>();
		lay(out, kit, new TrackPath(r), 0, 0);
		return new TpModel(w, h, List.of(new TpModel.Part(-1, null, null, false, false, List.copyOf(out), List.of())), null, 1, 0, false, false, new float[TpModel.Driver.values().length], null);
	}

	/** All track of one sim chunk, each face with the tile under its middle. */
	static Map<Integer, BakedTpModel.BakedQuad[]> tiles(Map<String, TpModel> kit, Function<Identifier, TextureAtlasSprite> sprites,
			ChunkData.Rail[] rails, int cx, int cz) {
		Map<Integer, List<BakedTpModel.BakedQuad>> lists = new HashMap<>();
		List<TpModel.Quad> quads = new ArrayList<>();

		for (ChunkData.Rail r : rails) {
			// Counted from the chunk's corner, so floats keep their precision anywhere.
			lay(quads, kit, new TrackPath(r), cx * 32, cz * 32);
		}

		for (TpModel.Quad q : quads) {
			float mx = 0;
			float mz = 0;

			for (int i = 0; i < 4; i++) {
				mx += q.pos()[i * 3] / 64;
				mz += q.pos()[i * 3 + 2] / 64;
			}

			int x = (int) Math.floor(mx);
			int z = (int) Math.floor(mz);

			// The neighbour lists the piece too and draws its own share.
			if (x < 0 || z < 0 || x >= 32 || z >= 32) {
				continue;
			}

			TextureAtlasSprite s = sprites.apply(q.texture());
			float[] pos = new float[12];
			float[] uv = new float[8];

			for (int i = 0; i < 4; i++) {
				pos[i * 3] = (q.pos()[i * 3] - x * ModelBox.UNITS) * BakedTpModel.BLOCK;
				pos[i * 3 + 1] = q.pos()[i * 3 + 1] * BakedTpModel.BLOCK;
				pos[i * 3 + 2] = (q.pos()[i * 3 + 2] - z * ModelBox.UNITS) * BakedTpModel.BLOCK;
				uv[i * 2] = s.getU(q.uv()[i * 2]);
				uv[i * 2 + 1] = s.getV(q.uv()[i * 2 + 1]);
			}

			lists.computeIfAbsent(z * 32 + x, k -> new ArrayList<>())
					.add(new BakedTpModel.BakedQuad(pos, uv, q.face(), q.glow(), s.contents().isAnimated(), q.color(), false, null, false));
		}

		Map<Integer, BakedTpModel.BakedQuad[]> out = new HashMap<>();
		lists.forEach((k, v) -> out.put(k, v.toArray(BakedTpModel.BakedQuad[]::new)));
		return out;
	}

	private static void lay(List<TpModel.Quad> out, Map<String, TpModel> kit, TrackPath path, int x0, int z0) {
		double length = path.length() * 16;
		boolean bends = Math.abs(Math.IEEEremainder(path.at(0).angle() - path.at(path.length()).angle(), 2 * Math.PI)) > 0.01;
		// Short runs bend well enough, and divide the length evenly.
		int runs = Math.max(1, (int) Math.round(length / (bends || path.raised() ? 8 : 16)));
		double run = length / runs;

		for (int i = 0; i < runs; i++) {
			TrackPath.At mid = path.at((i + 0.5) * run / 16);
			TrackPath.At from = path.at(i * run / 16);
			TrackPath.At to = path.at((i + 1) * run / 16);
			float rise = (float) ((to.y() - from.y()) * 16);

			for (int side = -1; side <= 1; side += 2) {
				// The outer rail of a curve is longer than the path: overlap a little.
				piece(out, kit.get("kit-rail"), 8, mid, side * GAUGE, 0, (float) (run / 16 * (bends ? 1.06 : 1)), rise, x0, z0);
			}

			if (from.y() > 0.05 || to.y() > 0.05) {
				// The deck is authored at full height; on a ramp it comes down with the track.
				piece(out, kit.get("kit-deck"), 16, mid, 0, -52, (float) (run / 16 * (bends ? 1.06 : 1)), rise, x0, z0);
			} else {
				ballast(out, from, to, (float) (i * run), (float) run, x0, z0);
			}
		}

		for (double s = SLEEPERS / 2; s < length; s += SLEEPERS) {
			piece(out, kit.get("kit-sleeper"), 16, path.at(s / 16), 0, 0, 1, 0, x0, z0);
		}
	}

	/**
	 * A kit part put on the path, {@code aside} to its right. It is {@code cx}
	 * wide on each side of its own centre line and climbs {@code rise} from end to end.
	 */
	private static void piece(List<TpModel.Quad> out, TpModel kit, float cx, TrackPath.At at, float aside, float up, float stretch, float rise,
			int x0, int z0) {
		if (kit == null) {
			return;
		}

		float sin = (float) Math.sin(at.angle());
		float cos = (float) Math.cos(at.angle());
		float ox = (float) (at.x() - x0) * 16;
		float oy = (float) at.y() * 16 + up;
		float oz = (float) (at.z() - z0) * 16;
		int turns = Math.floorMod(Math.round((float) (at.angle() / (Math.PI / 2))), 4);

		for (TpModel.Part part : kit.parts()) {
			for (TpModel.Quad q : part.quads()) {
				float[] pos = new float[12];

				for (int i = 0; i < 4; i++) {
					float x = q.pos()[i * 3] - cx + aside;
					float along = q.pos()[i * 3 + 2] - 8;
					float z = along * stretch;
					pos[i * 3] = ox + x * cos - z * sin;
					// North of the middle is further along the path.
					pos[i * 3 + 1] = q.pos()[i * 3 + 1] + oy - along / 16 * rise;
					pos[i * 3 + 2] = oz + x * sin + z * cos;
				}

				Direction face = q.face();

				for (int t = 0; face.getAxis().isHorizontal() && t < turns; t++) {
					face = face.getClockWise();
				}

				out.add(new TpModel.Quad(pos, q.uv(), face, q.texture(), q.glow(), q.color()));
			}
		}
	}

	/** A ribbon two tiles wide, a pixel above the ground. */
	private static void ballast(List<TpModel.Quad> out, TrackPath.At from, TrackPath.At to, float start, float run, int x0, int z0) {
		float v0 = 1 - start % 16 / 16;
		float v1 = Math.max(0, v0 - run / 16);

		for (int side = -1; side <= 0; side++) {
			float[] a = edge(from, side * 16, x0, z0);
			float[] b = edge(from, side * 16 + 16, x0, z0);
			float[] c = edge(to, side * 16, x0, z0);
			float[] d = edge(to, side * 16 + 16, x0, z0);
			out.add(new TpModel.Quad(new float[] {c[0], 1, c[1], a[0], 1, a[1], b[0], 1, b[1], d[0], 1, d[1]},
					new float[] {0, v1, 0, v0, 1, v0, 1, v1}, Direction.UP, BALLAST, false, -1));
		}
	}

	private static float[] edge(TrackPath.At at, float aside, int x0, int z0) {
		return new float[] {(float) ((at.x() - x0) * 16 + aside * Math.cos(at.angle())), (float) ((at.z() - z0) * 16 + aside * Math.sin(at.angle()))};
	}
}
