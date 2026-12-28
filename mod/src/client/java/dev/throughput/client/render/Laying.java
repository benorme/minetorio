package dev.throughput.client.render;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import dev.throughput.world.Laid;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import net.minecraft.core.Direction;
import net.minecraft.resources.Identifier;
import net.minecraft.util.GsonHelper;
import org.jspecify.annotations.Nullable;

/**
 * How floors and made ground are laid: {@code art/field/laying.py} in Java. What a
 * tile shows follows from its place and from what lies beside it. Lengths are
 * pixels, 32 to a tile, from the tile's north-west corner and the top of the ground.
 */
final class Laying {
	/** What a tile is besides one of the kinds: natural and as high, or a liquid or nothing. */
	static final int GROUND = -1;
	static final int DROP = -2;
	private static final int P = 32;
	/** Sides in the order the rule goes through them, and what is left and right of each as seen from outside. */
	private static final int NORTH = 0;
	private static final int EAST = 1;
	private static final int SOUTH = 2;
	private static final int WEST = 3;
	private static final int[] DX = {0, 1, 0, -1};
	private static final int[] DZ = {-1, 0, 1, 0};
	private static final Direction[] FACES = {Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST};
	private static final int[] LEFT = {EAST, SOUTH, WEST, NORTH};
	private static final int[] RIGHT = {WEST, NORTH, EAST, SOUTH};
	private static final int KERB_ROW = 16;
	private static final int LINE_ROW = 24;
	private static final int CORNER_ROW = 32;
	/** How far strips lie above the floor, and above made ground that is flush with its edge. */
	private static final float LINE_LIFT = 0.06f;
	private static final float EDGE_LIFT = 0.16f;
	private static final float HAIR = 0.25f;

	/** What the tiles are, as codes from {@link #code}, {@link #GROUND} or {@link #DROP}. */
	interface World {
		int at(int x, int z);
	}

	/** {@code name} is the key in the rule's own words. */
	record Sheet(String name, Identifier texture, @Nullable Identifier emissive, float w, float h) {
	}

	/** Corners run top-left, bottom-left, bottom-right, top-right as seen from outside; {@code uv} is in texels. */
	record Quad(Sheet sheet, Direction face, float[] pos, float[] uv) {
	}

	private record Kind(String key, String rule, int rank, int edge, int line, int @Nullable [] lip, int @Nullable [] verge, int proud, boolean truss, int[] steps, Map<String, Sheet> sheets) {
	}

	private final List<Kind> kinds = new ArrayList<>();
	private final Map<String, Integer> codes = new HashMap<>();

	Laying(JsonObject json) {
		json.asMap().forEach((key, v) -> {
			JsonObject o = v.getAsJsonObject();
			Map<String, Sheet> sheets = new HashMap<>();
			GsonHelper.getAsJsonObject(o, "sheets", new JsonObject()).asMap().forEach((name, s) -> {
				JsonObject t = s.getAsJsonObject();
				JsonArray size = t.getAsJsonArray("size");
				sheets.put(name, new Sheet(name, Identifier.parse(t.get("texture").getAsString()), t.has("emissive") ? Identifier.parse(t.get("emissive").getAsString()) : null,
						size.get(0).getAsFloat(), size.get(1).getAsFloat()));
			});
			this.codes.put(key, this.kinds.size() * 2);
			this.codes.put(key + Laid.RIGHT, this.kinds.size() * 2 + 1);
			this.kinds.add(new Kind(key, o.get("rule").getAsString(), GsonHelper.getAsInt(o, "rank", 0), GsonHelper.getAsInt(o, "edge", 0), GsonHelper.getAsInt(o, "line", 0),
					pair(o, "lip"), pair(o, "verge"), GsonHelper.getAsInt(o, "proud", 0), GsonHelper.getAsBoolean(o, "truss", false),
					GsonHelper.getAsJsonArray(o, "steps", new JsonArray()).asList().stream().mapToInt(s -> s.getAsInt()).toArray(), sheets));
		});
	}

	private static int @Nullable [] pair(JsonObject o, String key) {
		JsonArray a = GsonHelper.getAsJsonArray(o, key, null);
		return a == null ? null : new int[] {a.get(0).getAsInt(), a.get(1).getAsInt()};
	}

	/** The code of a kind by the name {@link Laid#art} gives it; ground if there is none. */
	int code(String art) {
		return this.codes.getOrDefault(art, GROUND);
	}

	/** Whether it is laid from sheets. */
	boolean laid(int code) {
		return code >= 0 && !this.kinds.get(code >> 1).sheets.isEmpty();
	}

	/** Whether there is an underside to see. */
	boolean hollow(int code) {
		return this.kinds.get(code >> 1).truss;
	}

	/** The model a soil is drawn from, or null for anything else. */
	@Nullable String soil(int code) {
		return code >= 0 && this.kinds.get(code >> 1).rule.equals("soil") ? this.kinds.get(code >> 1).key : null;
	}

	// ---- which piece of the drawing ----

	static int floorU(int x, int z) {
		return ((x >> 3) + 2 * (z >> 3) & 1) * 256 + (x & 7) * P;
	}

	static int floorV(int x, int z) {
		return ((x >> 3) + 2 * (z >> 3) >> 1 & 1) * 256 + (z & 7) * P;
	}

	private static int patch(int x, int z) {
		int h = (x >> 3) * 0x9E3779B1 ^ (z >> 3) * 0x85EBCA77;
		h = (h ^ h >>> 15) * 0x2C1B3C6D;
		return (h ^ h >>> 12) & 3;
	}

	static int groundU(int x, int z) {
		return ((x & 7) + 8 * (patch(x, z) & 1)) * P;
	}

	static int groundV(int x, int z) {
		return ((z & 7) + 8 * (patch(x, z) >> 1)) * P;
	}

	private static int hash(int a, int b, int c) {
		int h = 0x811C9DC5;
		h = (h ^ a & 0xFFFF) * 16777619;
		h = (h ^ b & 0xFFFF) * 16777619;
		h = (h ^ c & 0xFFFF) * 16777619;
		h ^= h >>> 13;
		h *= 0x5BD1E995;
		return h ^ h >>> 15;
	}

	/** Which of {@code turns} directions a thing that does not stand on the grid faces, clockwise; its place is as the core has it. */
	static int wildTurn(int px, int pz, int turns) {
		return (hash(px, pz, 23) >>> 4) % turns;
	}

	/** And how big it is. */
	static float wildScale(int px, int pz, float least, float most) {
		return least + (most - least) * (hash(px, pz, 24) >>> 4 & 255) / 255;
	}

	/** From how much on ore is drawn a step richer, or null if that is no ore. */
	int @Nullable [] steps(int code) {
		return code < 0 || !this.kinds.get(code >> 1).rule.equals("ore") ? null : this.kinds.get(code >> 1).steps;
	}

	Sheet oreSheet(int code) {
		return this.kinds.get(code >> 1).sheets.get("sheet");
	}

	/** How rich a tile of ore is drawn, 0 to 5. */
	static int oreStep(int[] steps, int amount) {
		int n = 0;

		while (n < steps.length && amount >= steps[n]) {
			n++;
		}

		return n;
	}

	/** The richest a tile at the edge of a patch is drawn: a full sheet that stops there would show its straight side. */
	static int oreRim(int x, int z) {
		return 1 + (hash(x, z, 32) >>> 4) % 3;
	}

	/** Where a tile of ore is in its sheet of six drawings. */
	static float oreU(int x, int step) {
		return step % 3 * 256 + (x & 7) * P;
	}

	static float oreV(int z, int step) {
		return step / 3 * 256 + (z & 7) * P;
	}

	/** The shape code of what stands on a tile of ore: its step, and one of four arrangements that it keeps. */
	static int oreLumps(int x, int z, int step) {
		return step + 8 * (hash(x, z, 31) >>> 4 & 3);
	}

	/** And the way that faces, in sixteenths. */
	static int oreTurn(int x, int z) {
		return (hash(x, z, 31) >>> 6 & 3) * 4;
	}

	private static int corner(int x, int z) {
		return hash(x, z, 91) >>> 5 & 1;
	}

	/** A soil's shape: the kinds of its corners, which neighbours share. */
	static int soilShape(int x, int z) {
		return corner(x, z) | corner(x + 1, z) << 1 | corner(x, z + 1) << 2 | corner(x + 1, z + 1) << 3;
	}

	// ---- quads ----

	/** The sheet a tile's top is cut from. */
	Sheet top(World at, int x, int z) {
		int code = at.at(x, z);
		Kind k = this.kinds.get(code >> 1);

		if (!k.rule.equals("floor")) {
			return k.sheets.get("top");
		}

		boolean inside = k.line > 0;

		for (int dz = -1; dz <= 1 && inside; dz++) {
			for (int dx = -1; dx <= 1 && inside; dx++) {
				int o = at.at(x + dx, z + dz);
				inside = o >= 0 && o >> 1 == code >> 1;
			}
		}

		return k.sheets.get("sheet" + (inside ? "_inside" : "") + ((code & 1) == 1 ? "_right" : ""));
	}

	/** Texels at the north-west corner of a tile's top. Within a patch of 8 by 8 tiles they run on, so tops there can be one quad. */
	float[] topUv(int code, int x, int z) {
		boolean floor = this.kinds.get(code >> 1).rule.equals("floor");
		return new float[] {floor ? floorU(x, z) : groundU(x, z), floor ? floorV(x, z) : groundV(x, z)};
	}

	static Quad top(Sheet sheet, float x0, float z0, float x1, float z1, float u, float v) {
		return flat(sheet, x0, z0, x1, z1, 0, rect(u, v, u + x1 - x0, v + z1 - z0));
	}

	/** All there is of a tile but its top. */
	List<Quad> rest(World at, int x, int z) {
		List<Quad> out = new ArrayList<>();
		Kind k = this.kinds.get(at.at(x, z) >> 1);

		if (k.rule.equals("floor")) {
			floor(out, at, x, z, k);
		} else {
			ground(out, at, x, z, k);
		}

		return out;
	}

	private static float[] rect(float u0, float v0, float u1, float v1) {
		return new float[] {u0, v0, u0, v1, u1, v1, u1, v0};
	}

	/** A level quad seen from above. {@code uv} is given for its north-west, south-west, south-east and north-east corners. */
	private static Quad flat(Sheet sheet, float x0, float z0, float x1, float z1, float y, float[] uv) {
		return new Quad(sheet, Direction.UP, new float[] {x0, y, z0, x0, y, z1, x1, y, z1, x1, y, z0}, uv);
	}

	/** The same seen from below, where south is at the top. */
	private static Quad below(Sheet sheet, float y, float[] uv) {
		return new Quad(sheet, Direction.DOWN, new float[] {0, y, P, 0, y, 0, P, y, 0, P, y, P}, new float[] {uv[2], uv[3], uv[0], uv[1], uv[6], uv[7], uv[4], uv[5]});
	}

	private static float[] mirrored(int a, int b) {
		return new float[] {a, b + P, a, b, a + P, b, a + P, b + P};
	}

	/** A side of the tile, whole width, u running to the right as seen from outside; {@code inward} is the same drawing from behind. */
	private static Quad upright(Sheet sheet, int side, float y1, float y0, float u0, float u1, float v0, float v1, float i, boolean inward) {
		float b = P - i;
		float[] p = switch (side) {
		case SOUTH -> new float[] {0, b, P, b};
		case NORTH -> new float[] {P, i, 0, i};
		case EAST -> new float[] {b, P, b, 0};
		default -> new float[] {i, 0, i, P};
		};

		if (inward) {
			p = new float[] {p[2], p[3], p[0], p[1]};
			float u = u0;
			u0 = u1;
			u1 = u;
		}

		return new Quad(sheet, FACES[inward ? side ^ 2 : side], new float[] {p[0], y1, p[1], p[0], y0, p[1], p[2], y0, p[3], p[2], y1, p[3]},
				new float[] {u0, v0, u0, v1, u1, v1, u1, v0});
	}

	/**
	 * A strip {@code w} wide lying along a side, {@code past} of it over the edge. {@code u, v} is its inner
	 * side at the left end as seen from outside; the cuts shorten the left and the right end.
	 */
	private static Quad strip(Sheet sheet, int side, float w, float y, float u, float v, float past, float cutLeft, float cutRight) {
		float[] x = new float[4];
		float[] z = new float[4];
		float[] cu = new float[4];
		float[] cv = new float[4];
		int n = 0;

		for (int e = 0; e < 2; e++) {
			float s = e == 0 ? cutLeft : P - cutRight;

			for (int o = 0; o < 2; o++) {
				float d = P - w + past + o * w;
				x[n] = side == SOUTH ? s : side == NORTH ? P - s : side == EAST ? d : P - d;
				z[n] = side == SOUTH ? d : side == NORTH ? P - d : side == EAST ? P - s : s;
				cu[n] = u + s;
				cv[n++] = v + o * w;
			}
		}

		float x0 = Math.min(x[0], x[3]);
		float x1 = Math.max(x[0], x[3]);
		float z0 = Math.min(z[0], z[3]);
		float z1 = Math.max(z[0], z[3]);
		float[] uv = new float[8];

		for (int i = 0; i < 4; i++) {
			int at = (x[i] == x0 ? 0 : 2) + (z[i] == z0 ? 0 : 1);
			// North-west, south-west, south-east, north-east.
			int c = at == 0 ? 0 : at == 1 ? 1 : at == 3 ? 2 : 3;
			uv[c * 2] = cu[i];
			uv[c * 2 + 1] = cv[i];
		}

		return flat(sheet, x0, z0, x1, z1, y, uv);
	}

	// ---- floors ----

	private int rank(int code) {
		return code < 0 ? 0 : this.kinds.get(code >> 1).rank;
	}

	private void floor(List<Quad> out, World at, int x, int z, Kind k) {
		Sheet sheet = k.sheets.get("edge");
		// Counted toward east and south on every side.
		int[] a = {(x & 7) * P, (z & 7) * P, (x & 7) * P, (z & 7) * P};

		for (int s = 0; s < 4; s++) {
			if (at.at(x + DX[s], z + DZ[s]) == DROP) {
				boolean back = s == NORTH || s == EAST;
				out.add(upright(sheet, s, 0, -16, a[s] + (back ? P : 0), a[s] + (back ? 0 : P), 0, 16, 0, false));
			}
		}

		if (k.line > 0) {
			border(out, at, x, z, k, sheet, a, false);
		}

		border(out, at, x, z, k, sheet, a, true);
	}

	/** The lining against floors of other kinds, or the edge against what is lower. */
	private boolean meets(World at, int x, int z, Kind k, boolean edge) {
		int n = at.at(x, z);
		boolean lower = rank(n) < k.rank;
		return edge ? lower : !lower && (n < 0 || this.kinds.get(n >> 1) != k);
	}

	private void border(List<Quad> out, World at, int x, int z, Kind k, Sheet sheet, int[] a, boolean edge) {
		int row = edge ? KERB_ROW : LINE_ROW;
		int w = edge ? k.edge : k.line;
		int corner = edge ? 0 : 8;
		float lift = edge ? EDGE_LIFT : LINE_LIFT;
		boolean[] on = new boolean[4];

		for (int s = 0; s < 4; s++) {
			on[s] = meets(at, x + DX[s], z + DZ[s], k, edge);
		}

		// Row 0 is the outside; mirrored across the strip, never along it.
		for (int s = 0; s < 4; s++) {
			if (on[s]) {
				float u = a[s];
				out.add(switch (s) {
				case NORTH -> flat(sheet, 0, 0, P, w, lift, new float[] {u, row, u, row + w, u + P, row + w, u + P, row});
				case SOUTH -> flat(sheet, 0, P - w, P, P, lift, new float[] {u, row + w, u, row, u + P, row, u + P, row + w});
				case WEST -> flat(sheet, 0, 0, w, P, lift + 0.05f, new float[] {u, row, u + P, row, u + P, row + w, u, row + w});
				default -> flat(sheet, P - w, 0, P, P, lift + 0.05f, new float[] {u, row + w, u + P, row + w, u + P, row, u, row});
				});
			}
		}

		for (int i = 0; i < 4; i++) {
			boolean south = i >= 2;
			boolean east = (i & 1) == 1;

			if (!on[south ? SOUTH : NORTH] && !on[east ? EAST : WEST] && meets(at, x + (east ? 1 : -1), z + (south ? 1 : -1), k, edge)) {
				out.add(corner(sheet, w, lift, corner, CORNER_ROW, east, south, true));
			}
		}
	}

	/** A square in a corner of the tile, drawn for the north-west or the south-east one and mirrored for the others. */
	private static Quad corner(Sheet sheet, int w, float y, float u, float v, boolean east, boolean south, boolean drawnNorthWest) {
		float x0 = east ? P - w : 0;
		float z0 = south ? P - w : 0;
		boolean flipU = east == drawnNorthWest;
		boolean flipV = south == drawnNorthWest;
		float u0 = u + (flipU ? w : 0);
		float u1 = u + (flipU ? 0 : w);
		float v0 = v + (flipV ? w : 0);
		float v1 = v + (flipV ? 0 : w);
		return flat(sheet, x0, z0, x0 + w, z0 + w, y, rect(u0, v0, u1, v1));
	}

	// ---- made ground ----

	private static int along(int side, int x, int z) {
		return P * switch (side) {
		case SOUTH -> x & 7;
		case NORTH -> 7 - (x & 7);
		case EAST -> 7 - (z & 7);
		default -> z & 7;
		};
	}

	private void ground(List<Quad> out, World at, int x, int z, Kind k) {
		int self = at.at(x, z) >> 1;
		// What lies along each side: its width and how far it goes over the edge, or null.
		int[][] on = new int[4][];
		String[] what = new String[4];
		boolean[] open = new boolean[4];
		int opens = 0;

		for (int s = 0; s < 4; s++) {
			int n = at.at(x + DX[s], z + DZ[s]);
			on[s] = n == DROP ? k.lip : n == GROUND ? k.verge : null;
			what[s] = n == DROP ? "lip" : "verge";
			open[s] = n < 0 || n >> 1 != self;
			opens += open[s] ? 1 : 0;
		}

		for (int s = 0; s < 4; s++) {
			if (on[s] == null) {
				continue;
			}

			int a = along(s, x, z);

			if (what[s].equals("lip")) {
				float h = k.truss ? P : P + k.proud;
				out.add(upright(k.sheets.get("side"), s, k.proud, k.proud - h, a, a + P, 0, h, 0, false));
			}

			int w = on[s][0];
			int[] left = on[LEFT[s]];
			int[] right = on[RIGHT[s]];
			float y = k.proud > 0 ? k.proud : HAIR;

			if (s == EAST || s == WEST) {
				// These keep their length, and turn the corner in the drawing.
				out.add(strip(k.sheets.get(what[s]), s, w, y, a, w * ((left != null ? 1 : 0) + (right != null ? 2 : 0)), on[s][1], 0, 0));
			} else {
				out.add(strip(k.sheets.get(what[s]), s, w, y, a, 0, on[s][1], left == null ? 0 : left[0] - left[1], right == null ? 0 : right[0] - right[1]));
			}
		}

		for (int i = 0; i < 4 && k.proud > 0; i++) {
			boolean south = i >= 2;
			boolean east = (i & 1) == 1;

			if (!open[south ? SOUTH : NORTH] && !open[east ? EAST : WEST] && at.at(x + (east ? 1 : -1), z + (south ? 1 : -1)) == DROP) {
				out.add(corner(k.sheets.get("corner"), k.lip[0], k.proud, 0, 0, east, south, false));
			}
		}

		if (k.truss) {
			out.add(below(k.sheets.get("under"), -5, mirrored((x & 3) * P, (z & 3) * P)));

			// The truss from behind, up to the underside.
			for (int s = 0; s < 4 && opens < 4; s++) {
				if (open[s]) {
					int a = along(s, x, z);
					out.add(upright(k.sheets.get("side"), s, -5, -31, a, a + P, 6, 32, 1, true));
				}
			}

			if (opens > 0) {
				int a = (x & 1) * P;
				int b = (z & 1) * P;
				out.add(below(k.sheets.get("rim"), -31, mirrored(a, b)));

				if (opens != 3) {
					out.add(flat(k.sheets.get("rim"), 0, 0, P, P, -28, rect(a, b, a + P, b + P)));
				}
			}
		}
	}
}
