package dev.throughput.client.render;

import dev.throughput.Throughput;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import net.minecraft.core.Direction;
import net.minecraft.resources.Identifier;

/**
 * Lays track along a path from the art's rail, sleeper and deck pieces. A path
 * is anything that gives a point and a heading for a distance, so curves are
 * the same work as straights.
 */
final class TrackKit {
	private static final Identifier BALLAST = Throughput.id("block/ground/rock_0");
	/** Rail centres to either side of the path, and sleeper spacing, in pixels. */
	private static final float GAUGE = 9;
	private static final float SLEEPERS = 10;
	private static final float RAISED = 52;
	/** Names with a fixed path. Others need theirs from the core. */
	private static final Set<String> KNOWN = Set.of("straight-rail", "elevated-straight-rail", "track-curve");

	/** {@code angle} is the heading in radians clockwise from north. */
	private record At(float x, float z, float angle) {
	}

	private interface Path {
		At at(float distance);
	}

	private TrackKit() {
	}

	static boolean draws(String name) {
		return KNOWN.contains(name);
	}

	/** On a footprint of {@code w} by {@code h} tiles, running north from its south edge. */
	static TpModel model(Map<String, TpModel> kit, String name, int w, int h) {
		List<TpModel.Quad> out = new ArrayList<>();
		boolean raised = name.startsWith("elevated");

		if (name.equals("track-curve")) {
			// From the south edge round to the east edge.
			float radius = w * 16 - 16;
			lay(out, kit, raised, (float) Math.PI / 2 * radius, s -> {
				float a = s / radius;
				return new At(w * 16 - radius * (float) Math.cos(a), h * 16 - radius * (float) Math.sin(a), a);
			});
		} else {
			lay(out, kit, raised, h * 16, s -> new At(w * 8, h * 16 - s, 0));
		}

		return new TpModel(w, h, List.of(new TpModel.Part(-1, null, null, false, false, List.copyOf(out))), null, 1, 0, true, false);
	}

	private static void lay(List<TpModel.Quad> out, Map<String, TpModel> kit, boolean raised, float length, Path path) {
		float up = raised ? RAISED : 0;
		// Short runs bend well enough, and divide the length evenly.
		int runs = Math.max(1, Math.round(length / 8));
		float run = length / runs;

		for (int i = 0; i < runs; i++) {
			At mid = path.at((i + 0.5f) * run);

			for (int side = -1; side <= 1; side += 2) {
				// The outer rail of a curve is longer than the path: overlap a little.
				piece(out, kit.get("kit-rail"), 8, 8, mid, side * GAUGE, up, run / 16 * (path.at(0).angle == path.at(length).angle ? 1 : 1.12f));
			}

			if (raised) {
				piece(out, kit.get("kit-deck"), 16, 8, mid, 0, 0, run / 16);
			} else {
				ballast(out, path.at(i * run), path.at((i + 1) * run), i * run, run);
			}
		}

		for (float s = SLEEPERS / 2; s < length; s += SLEEPERS) {
			piece(out, kit.get("kit-sleeper"), 16, 8, path.at(s), 0, up, 1);
		}
	}

	/** A kit part whose own centre {@code cx, cz} is put on the path, {@code aside} to its right. */
	private static void piece(List<TpModel.Quad> out, TpModel kit, float cx, float cz, At at, float aside, float up, float stretch) {
		if (kit == null) {
			return;
		}

		float sin = (float) Math.sin(at.angle);
		float cos = (float) Math.cos(at.angle);

		for (TpModel.Part part : kit.parts()) {
			for (TpModel.Quad q : part.quads()) {
				float[] pos = new float[12];

				for (int i = 0; i < 4; i++) {
					float x = q.pos()[i * 3] - cx + aside;
					float z = (q.pos()[i * 3 + 2] - cz) * stretch;
					pos[i * 3] = at.x + x * cos - z * sin;
					pos[i * 3 + 1] = q.pos()[i * 3 + 1] + up;
					pos[i * 3 + 2] = at.z + x * sin + z * cos;
				}

				Direction face = q.face();

				for (int t = 0; face.getAxis().isHorizontal() && t < Math.round(at.angle / (Math.PI / 2)); t++) {
					face = face.getClockWise();
				}

				out.add(new TpModel.Quad(pos, q.uv(), face, q.texture(), q.glow(), q.color()));
			}
		}
	}

	/** A ribbon two tiles wide, a pixel above the ground. */
	private static void ballast(List<TpModel.Quad> out, At from, At to, float start, float run) {
		float v0 = 1 - start % 16 / 16;
		float v1 = Math.max(0, v0 - run / 16);

		for (int side = -1; side <= 0; side++) {
			float[] a = edge(from, side * 16);
			float[] b = edge(from, side * 16 + 16);
			float[] c = edge(to, side * 16);
			float[] d = edge(to, side * 16 + 16);
			out.add(new TpModel.Quad(new float[] {c[0], 1, c[1], a[0], 1, a[1], b[0], 1, b[1], d[0], 1, d[1]},
					new float[] {0, v1, 0, v0, 1, v0, 1, v1}, Direction.UP, BALLAST, false, -1));
		}
	}

	private static float[] edge(At at, float aside) {
		return new float[] {at.x + aside * (float) Math.cos(at.angle), at.z + aside * (float) Math.sin(at.angle)};
	}
}
