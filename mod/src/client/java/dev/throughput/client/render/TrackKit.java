package dev.throughput.client.render;

import com.google.gson.JsonArray;
import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.world.Scale;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.core.Direction;
import net.minecraft.resources.Identifier;
import org.jspecify.annotations.Nullable;

/**
 * Lays track as {@code art/field/TRACK.md} says. Each kind of piece is made once
 * for each quarter it turns and each height, from {@code track.json}; every piece
 * in the world is one of those, so all it adds is which tile each face goes to.
 */
final class TrackKit {
	/** Longest stretch of rail in one face, in tiles: the game hides a chunk's mesh once the chunk is out of sight. */
	/** The tiles of a ramp, which its model is fitted to. */
	static final int RAMP_WIDTH = 2;
	static final int RAMP_LENGTH = 16;
	private static final double LONGEST = 2;
	private static final BakedTpModel.BakedQuad[] NONE = {};

	/** Faces of a piece that come and go together, each relative to a tile, which is counted from the piece's position. */
	record Faces(BakedTpModel.BakedQuad[] quads, int[] tiles) {
	}

	/**
	 * {@code always} is there whatever joins the piece; {@code closing} close the first and the second end.
	 * {@code odd} is the same a hair lower, for a curve that lies beside another of its kind and turn.
	 */
	record Piece(String name, int turns, int[][] ends, Faces always, Faces[] sleepers, Faces[] closing, List<Map<String, Integer>> leftOut, @Nullable Piece odd) {
		/** The one to lay with the piece's position on that tile of the world. */
		Piece at(int x, int z) {
			return this.odd != null && ((x >> 2) + (z >> 1) & 1) == 1 ? this.odd : this;
		}
	}

	private final JsonObject rule;
	private final float pixels;
	private final double raised;
	private final TextureAtlasSprite sprite;
	private final float[] size;
	/** By the directions out of a piece's first and second end, and whether it is raised. */
	private final Piece[] pieces = new Piece[16 * 16 * 2];

	TrackKit(JsonObject rule, Function<Identifier, TextureAtlasSprite> sprites) {
		this(rule, sprites.apply(Identifier.parse(rule.get("texture").getAsString())));
	}

	TrackKit(JsonObject rule, @Nullable TextureAtlasSprite sprite) {
		this.rule = rule;
		this.pixels = rule.get("pixels_per_tile").getAsFloat();
		this.raised = rule.get("raised").getAsDouble();
		this.sprite = sprite;
		this.size = new float[] {rule.getAsJsonArray("texture_size").get(0).getAsFloat(), rule.getAsJsonArray("texture_size").get(1).getAsFloat()};

		for (JsonElement el : rule.getAsJsonArray("pieces")) {
			JsonObject p = el.getAsJsonObject();

			for (int turns = 0; turns < p.get("turns").getAsInt() && p.has("cuts"); turns++) {
				for (int up = 0; up < 2; up++) {
					Piece odd = p.get("name").getAsString().startsWith("curve") ? make(p, turns, up == 1, rule.get("odd_place_lower").getAsDouble(), null) : null;
					Piece made = make(p, turns, up == 1, 0, odd);
					this.pieces[(made.ends[0][2] << 4 | made.ends[1][2]) << 1 | up] = made;
				}
			}
		}
	}

	/** The piece between two ends in those directions, whichever is named first; null if track never runs so. */
	@Nullable Piece piece(int a, int b, boolean raised) {
		int up = raised ? 1 : 0;
		Piece p = this.pieces[(a << 4 | b) << 1 | up];
		return p != null ? p : this.pieces[(b << 4 | a) << 1 | up];
	}

	/** All track of one sim chunk, by tile. */
	Map<Integer, BakedTpModel.BakedQuad[]> tiles(ChunkData.Rail[] rails, @Nullable BakedTpModel ramp, int cx, int cz) {
		Map<Long, List<ChunkData.Rail>> joints = new HashMap<>();
		Map<Integer, List<BakedTpModel.BakedQuad>> out = new HashMap<>();
		int x0 = cx * Layout.CHUNK;
		int z0 = cz * Layout.CHUNK;

		for (ChunkData.Rail r : rails) {
			joints.computeIfAbsent(joint(r.ax(), r.az(), r.aHigh()), k -> new ArrayList<>(2)).add(r);
			joints.computeIfAbsent(joint(r.bx(), r.bz(), r.bHigh()), k -> new ArrayList<>(2)).add(r);
		}

		for (ChunkData.Rail r : rails) {
			if (r.aHigh() != r.bHigh()) {
				if (ramp != null) {
					ramp(out, r, ramp, x0, z0);
				}

				continue;
			}

			Piece p = piece(r.aDir(), r.bDir(), r.aHigh());

			if (p == null) {
				continue;
			}

			boolean swapped = p.ends[0][2] != r.aDir();
			int x = ((swapped ? r.bx() : r.ax()) >> 8) - p.ends[0][0] - x0;
			int z = ((swapped ? r.bz() : r.az()) >> 8) - p.ends[0][1] - z0;
			p = p.at(x + x0, z + z0);
			lay(out, p.always, x, z);
			int[] left = new int[2];

			for (int end = 0; end < 2; end++) {
				boolean a = end == 0 != swapped;
				List<ChunkData.Rail> met = joints.get(a ? joint(r.ax(), r.az(), r.aHigh()) : joint(r.bx(), r.bz(), r.bHigh()));

				if (met.size() == 1) {
					lay(out, p.closing[end], x, z);
				}

				for (ChunkData.Rail o : met) {
					int dir = o.ax() == (a ? r.ax() : r.bx()) && o.az() == (a ? r.az() : r.bz()) ? o.aDir() : o.bDir();
					Piece other = o == r || dir != p.ends[end][2] || o.aHigh() != o.bHigh() ? null : piece(o.aDir(), o.bDir(), o.aHigh());

					if (other != null) {
						left[end] = Math.max(left[end], p.leftOut.get(end).getOrDefault(other.name, 0));
					}
				}
			}

			for (int i = left[0]; i < p.sleepers.length - left[1]; i++) {
				lay(out, p.sleepers[i], x, z);
			}
		}

		Map<Integer, BakedTpModel.BakedQuad[]> done = new HashMap<>();
		out.forEach((k, v) -> done.put(k, v.toArray(NONE)));
		return done;
	}

	private static long joint(int x, int z, boolean high) {
		return (long) x << 32 | (z & 0x7FFFFFFFL) << 1 | (high ? 1 : 0);
	}

	/** Gives faces to the tiles of this chunk they are over; the neighbour lists the piece too and draws its own share. */
	private static void lay(Map<Integer, List<BakedTpModel.BakedQuad>> out, Faces faces, int x, int z) {
		for (int i = 0; i < faces.quads.length; i++) {
			int tx = x + faces.tiles[i * 2];
			int tz = z + faces.tiles[i * 2 + 1];

			if (((tx | tz) & -Layout.CHUNK) == 0) {
				out.computeIfAbsent(tz * Layout.CHUNK + tx, k -> new ArrayList<>()).add(faces.quads[i]);
			}
		}
	}

	/**
	 * The model of a ramp, which climbs north, on the tiles between its ends. Only those two
	 * across hold a block, so they carry the feet of its trestles too, which stand further out.
	 */
	private static void ramp(Map<Integer, List<BakedTpModel.BakedQuad>> out, ChunkData.Rail r, BakedTpModel m, int x0, int z0) {
		int dir = r.aHigh() ? r.aDir() : r.bDir();
		boolean lies = (dir & 7) == 4;
		int w = lies ? RAMP_LENGTH : RAMP_WIDTH;
		int h = lies ? RAMP_WIDTH : RAMP_LENGTH;
		int nx = (int) Math.round((r.ax() + r.bx()) / 2.0 / Layout.FX - w / 2.0) - x0;
		int nz = (int) Math.round((r.az() + r.bz()) / 2.0 / Layout.FX - h / 2.0) - z0;

		for (int z = Math.max(0, -nz); z < Math.min(h, Layout.CHUNK - nz); z++) {
			for (int x = Math.max(0, -nx); x < Math.min(w, Layout.CHUNK - nx); x++) {
				out.computeIfAbsent((nz + z) * Layout.CHUNK + nx + x, k -> new ArrayList<>()).addAll(Arrays.asList(m.cell(0, dir, x, z)));
			}
		}
	}

	// ---- making the pieces ----

	/** A place on the line and the unit vector to its right, turned by quarters. */
	private static double[] spot(JsonElement el, int turns) {
		JsonArray a = el.getAsJsonArray();
		double[] out = {a.get(0).getAsDouble(), a.get(1).getAsDouble(), a.get(2).getAsDouble(), a.get(3).getAsDouble()};

		for (int i = 0; i < turns; i++) {
			out = new double[] {-out[1], out[0], -out[3], out[2]};
		}

		return out;
	}

	/** Everything {@code down} by that much; what lies over other track has a level of its own besides. */
	private Piece make(JsonObject p, int turns, boolean up, double down, @Nullable Piece odd) {
		double lower = p.getAsJsonArray("lower").get(turns).getAsDouble();
		double low = (up ? this.raised : 0) - down - lower;
		double y = (up ? this.raised : 0) - down - lower * this.rule.get("rails_lower").getAsDouble();
		JsonArray cuts = p.getAsJsonArray("cuts");
		JsonArray rows = p.getAsJsonArray("rows");
		JsonObject section = this.rule.getAsJsonObject("section");
		int parts = rows.size() > 1 ? 1 : (int) Math.ceil(p.get("length").getAsDouble() / this.pixels / LONGEST - 1e-3);
		List<BakedTpModel.BakedQuad> made = new ArrayList<>();

		for (int i = 0; i < rows.size(); i++) {
			double[] a = spot(cuts.get(i), turns);
			double[] b = spot(cuts.get(i + 1), turns);
			double from = rows.get(i).getAsJsonArray().get(0).getAsDouble();
			double to = rows.get(i).getAsJsonArray().get(1).getAsDouble();

			for (int k = 0; k < parts; k++) {
				double s = (double) k / parts;
				double e = (k + 1.0) / parts;
				double[] near = between(a, b, s);
				double[] far = between(a, b, e);

				for (String group : List.of("rails", up ? "raised" : "ground")) {
					for (JsonElement strip : section.getAsJsonArray(group)) {
						made.add(strip(strip.getAsJsonObject(), near, far, from + (to - from) * s, from + (to - from) * e, group.equals("rails") ? y : low));
					}
				}
			}
		}

		JsonArray versions = this.rule.getAsJsonArray("sleeper_versions");
		JsonArray places = p.getAsJsonArray("sleepers");
		Faces[] sleepers = new Faces[places.size()];

		for (int i = 0; i < sleepers.length; i++) {
			double[] at = spot(places.get(i), turns);
			JsonArray shift = versions.get(i % versions.size()).getAsJsonArray();
			List<BakedTpModel.BakedQuad> quads = new ArrayList<>();

			for (JsonElement q : this.rule.getAsJsonArray("sleeper")) {
				if (!up || !q.getAsJsonObject().get("ground_only").getAsBoolean()) {
					quads.add(put(q.getAsJsonObject(), at, low, shift.get(0).getAsDouble(), shift.get(1).getAsDouble()));
				}
			}

			sleepers[i] = faces(quads);
		}

		Faces[] closing = new Faces[2];
		int[][] ends = new int[2][];
		List<Map<String, Integer>> leftOut = new ArrayList<>();

		for (int end = 0; end < 2; end++) {
			double[] at = spot(cuts.get(end == 0 ? 0 : cuts.size() - 1), turns);
			List<BakedTpModel.BakedQuad> quads = new ArrayList<>();

			for (String group : up ? List.of("rails", "raised") : List.of("rails")) {
				for (JsonElement q : this.rule.getAsJsonObject("ends").getAsJsonArray(group)) {
					if (q.getAsJsonObject().get("side").getAsString().equals(end == 0 ? "behind" : "ahead")) {
						quads.add(put(q.getAsJsonObject(), at, group.equals("rails") ? y : low, 0, 0));
					}
				}
			}

			closing[end] = faces(quads);
			JsonArray e = p.getAsJsonArray("ends").get(end).getAsJsonArray();
			int x = e.get(0).getAsInt();
			int z = e.get(1).getAsInt();

			for (int i = 0; i < turns; i++) {
				int was = x;
				x = -z;
				z = was;
			}

			ends[end] = new int[] {x, z, e.get(2).getAsInt() + 4 * turns & 15};
			Map<String, Integer> left = new HashMap<>();
			p.getAsJsonArray("left_out").get(end).getAsJsonObject().asMap().forEach((k, v) -> left.put(k, v.getAsInt()));
			leftOut.add(left);
		}

		return new Piece(p.get("name").getAsString(), turns, ends, faces(made), sleepers, closing, leftOut, odd);
	}

	private static double[] between(double[] a, double[] b, double t) {
		double[] out = new double[4];

		for (int i = 0; i < 4; i++) {
			out[i] = a[i] + (b[i] - a[i]) * t;
		}

		return out;
	}

	/** One strip of the cross-section from place to place; rows run with the line. */
	private BakedTpModel.BakedQuad strip(JsonObject c, double[] near, double[] far, double first, double last, double up) {
		JsonArray from = c.getAsJsonArray("from");
		JsonArray to = c.getAsJsonArray("to");
		double u0 = c.getAsJsonArray("u").get(0).getAsDouble();
		double u1 = c.getAsJsonArray("u").get(1).getAsDouble();
		// Which corner is at the far end, and which at the strip's second edge.
		int[] corners = switch (c.get("side").getAsString()) {
		case "up" -> new int[] {2, 0, 1, 3};
		case "down" -> new int[] {0, 2, 3, 1};
		case "left" -> new int[] {2, 3, 1, 0};
		default -> new int[] {0, 1, 3, 2};
		};
		double[] pos = new double[12];
		double[] uv = new double[8];

		for (int i = 0; i < 4; i++) {
			double[] at = (corners[i] & 2) != 0 ? far : near;
			JsonArray edge = (corners[i] & 1) != 0 ? to : from;
			pos[i * 3] = at[0] + at[2] * edge.get(0).getAsDouble();
			pos[i * 3 + 1] = up + edge.get(1).getAsDouble();
			pos[i * 3 + 2] = at[1] + at[3] * edge.get(0).getAsDouble();
			uv[i * 2] = (corners[i] & 1) != 0 ? u1 : u0;
			uv[i * 2 + 1] = (corners[i] & 2) != 0 ? last : first;
		}

		return bake(pos, uv);
	}

	/** A face given as across, up and along from a spot. */
	private BakedTpModel.BakedQuad put(JsonObject q, double[] at, double up, double du, double dv) {
		double[] pos = new double[12];
		double[] uv = new double[8];

		for (int i = 0; i < 4; i++) {
			JsonArray p = q.getAsJsonArray("at").get(i).getAsJsonArray();
			double across = p.get(0).getAsDouble();
			double along = p.get(2).getAsDouble();
			// Ahead is a quarter against the clock from the right.
			pos[i * 3] = at[0] + at[2] * across + at[3] * along;
			pos[i * 3 + 1] = up + p.get(1).getAsDouble();
			pos[i * 3 + 2] = at[1] + at[3] * across - at[2] * along;
			uv[i * 2] = q.getAsJsonArray("uv").get(i).getAsJsonArray().get(0).getAsDouble() + du;
			uv[i * 2 + 1] = q.getAsJsonArray("uv").get(i).getAsJsonArray().get(1).getAsDouble() + dv;
		}

		return bake(pos, uv);
	}

	/** In blocks from the piece's position, on the atlas. */
	private BakedTpModel.BakedQuad bake(double[] px, double[] texels) {
		float[] pos = new float[12];
		float[] uv = new float[8];

		for (int i = 0; i < 12; i++) {
			pos[i] = (float) Scale.blocks(px[i] / this.pixels);
		}

		for (int i = 0; i < 8; i++) {
			float at = (float) texels[i] / this.size[i & 1];
			uv[i] = this.sprite == null ? at : (i & 1) == 0 ? this.sprite.getU(at) : this.sprite.getV(at);
		}

		double ax = px[3] - px[0];
		double ay = px[4] - px[1];
		double az = px[5] - px[2];
		double bx = px[9] - px[0];
		double by = px[10] - px[1];
		double bz = px[11] - px[2];
		double nx = ay * bz - az * by;
		double ny = az * bx - ax * bz;
		double nz = ax * by - ay * bx;
		Direction face = Math.abs(ny) > Math.max(Math.abs(nx), Math.abs(nz)) ? ny > 0 ? Direction.UP : Direction.DOWN
				: Math.abs(nx) > Math.abs(nz) ? nx > 0 ? Direction.EAST : Direction.WEST : nz > 0 ? Direction.SOUTH : Direction.NORTH;
		return new BakedTpModel.BakedQuad(pos, uv, face, false, -1, null, null, false, false);
	}

	/** Each made relative to the tile its middle is over; one on the border, to the tile it closes. */
	private static Faces faces(List<BakedTpModel.BakedQuad> quads) {
		int[] tiles = new int[quads.size() * 2];

		for (int i = 0; i < quads.size(); i++) {
			float[] pos = quads.get(i).pos();
			float[] out = BakedTpModel.normal(pos);

			for (int way = 0; way < 2; way++) {
				int k = way * 2;
				double middle = (pos[k] + pos[k + 3] + pos[k + 6] + pos[k + 9]) / 4 / Scale.BLOCKS_PER_TILE;
				int tile = (int) Math.floor(middle - out[k] * 0.01);
				tiles[i * 2 + way] = tile;

				for (int c = k; c < 12; c += 3) {
					pos[c] -= (float) Scale.blocks(tile);
				}
			}
		}

		return new Faces(quads.toArray(NONE), tiles);
	}
}
