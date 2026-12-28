package dev.throughput.client.render;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.world.ModelBox;
import dev.throughput.world.ModelInfo;
import dev.throughput.world.Scale;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeSet;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;
import java.util.function.Predicate;
import net.minecraft.client.renderer.texture.SpriteContents;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.core.Direction;
import net.minecraft.resources.Identifier;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * A model bound to the block atlas. Faces are cut where tiles meet and where
 * their light bends, once per shape, then turned to each direction once and
 * reused by every entity in that pose. What moves, or comes and goes, is not
 * in there: it is gathered into {@link Group}s, which are drawn on their own.
 */
public final class BakedTpModel {
	/**
	 * Positions in blocks, UVs in atlas space. {@code light} is what each corner
	 * keeps of its brightness, null for all of it. {@code glass} is see-through.
	 * {@code strip} is there if the texture runs along it, a frame being that much
	 * of the atlas; {@code uv} is of the first frame. {@code full} means that nothing shows through it, and is only
	 * found out for faces that may lie on a tile's border.
	 */
	public record BakedQuad(float[] pos, float[] uv, Direction face, boolean glow, int color, TpModel.@Nullable Strip strip, float @Nullable [] light,
			boolean glass, boolean full) {
		/** The colour of a corner, itself dimmed by {@code shade}. */
		int color(int corner, float shade) {
			float by = this.light == null ? shade : shade * this.light[corner];
			return by == 1 ? this.color : shade(this.color, by);
		}
	}

	/** The still faces of one tile, and which of them the next tile may hide. */
	public static final class Cell {
		private static final int PX = 32;
		private static final int ROWS = 256;
		static final Cell NONE = new Cell(EMPTY);

		public final BakedQuad[] quads;
		/** Per face, 0 or, if it lies on the border: 1 + side, then its first and last column and row, 8 bits each but for the side's 3 and the columns' 5. */
		private final int[] edge;
		/** Sides that have faces on them. */
		final int sides;
		/** Per side in the order north, east, south, west: for each row of pixels from the ground up, the columns that are solid. Columns count toward east or south. */
		private final int[] @Nullable [] cover = new int[4][];

		Cell(BakedQuad[] quads) {
			this.quads = quads;
			this.edge = new int[quads.length];
			int sides = 0;

			for (int i = 0; i < quads.length; i++) {
				int side = side(quads[i]);

				if (side >= 0) {
					sides |= mark(i, side) ? 1 << side : 0;
				}
			}

			this.sides = sides;
		}

		/** The side of the tile a face lies on and looks out of, or -1. */
		private static int side(BakedQuad q) {
			int side = switch (q.face) {
			case NORTH -> 0;
			case EAST -> 1;
			case SOUTH -> 2;
			case WEST -> 3;
			default -> -1;
			};

			if (side < 0 || q.strip != null) {
				return -1;
			}

			int axis = (side & 1) == 0 ? 2 : 0;
			float at = side == 1 || side == 2 ? Scale.BLOCKS_PER_TILE : 0;

			for (int k = axis; k < 12; k += 3) {
				if (Math.abs(q.pos[k] - at) > LIFT * BLOCK * 1.5f) {
					return -1;
				}
			}

			return side;
		}

		private boolean mark(int i, int side) {
			float[] p = this.quads[i].pos;
			int along = (side & 1) == 0 ? 0 : 2;
			float to = (float) PX / Scale.BLOCKS_PER_TILE;
			float a0 = Math.min(Math.min(p[along], p[3 + along]), Math.min(p[6 + along], p[9 + along])) * to;
			float a1 = Math.max(Math.max(p[along], p[3 + along]), Math.max(p[6 + along], p[9 + along])) * to;
			float y0 = Math.min(Math.min(p[1], p[4]), Math.min(p[7], p[10])) * to;
			float y1 = Math.max(Math.max(p[1], p[4]), Math.max(p[7], p[10])) * to;

			// Only upright rectangles cover; a slanted one is neither hidden nor hides.
			for (int k = 0; k < 12; k += 3) {
				float a = p[k + along] * to;
				float y = p[k + 1] * to;

				if (Math.min(a - a0, a1 - a) > 0.01f || Math.min(y - y0, y1 - y) > 0.01f) {
					return false;
				}
			}

			if (this.quads[i].full && !this.quads[i].glass) {
				int c0 = Math.max(0, (int) Math.ceil(a0 - 0.01f));
				int c1 = Math.min(PX, (int) Math.floor(a1 + 0.01f));
				int r1 = Math.min(ROWS, (int) Math.floor(y1 + 0.01f));

				if (this.cover[side] == null) {
					this.cover[side] = new int[ROWS];
				}

				for (int r = Math.max(0, (int) Math.ceil(y0 - 0.01f)); r < r1 && c1 > c0; r++) {
					this.cover[side][r] |= columns(c0, c1);
				}
			}

			int c0 = (int) Math.floor(a0 + 0.01f);
			int c1 = (int) Math.ceil(a1 - 0.01f);
			int r0 = (int) Math.floor(y0 + 0.01f);
			int r1 = (int) Math.ceil(y1 - 0.01f);

			if (c0 < 0 || c1 > PX || r0 < 0 || r1 > ROWS || c1 <= c0 || r1 <= r0) {
				return false;
			}

			this.edge[i] = side + 1 | c0 << 3 | c1 - 1 << 8 | r0 << 13 | r1 - 1 << 21;
			return true;
		}

		private static int columns(int from, int to) {
			return (int) ((1L << to) - (1L << from));
		}

		/** Whether the tile next to it, given for each side that has faces on it, covers a face altogether. */
		boolean hidden(int i, Cell[] beside) {
			int e = this.edge[i];

			if (e == 0) {
				return false;
			}

			int side = (e & 7) - 1;
			int[] solid = beside[side] == null ? null : beside[side].cover[side ^ 2];

			if (solid == null) {
				return false;
			}

			int want = columns(e >> 3 & 31, (e >> 8 & 31) + 1);

			for (int r = e >> 13 & 255; r <= (e >> 21 & 255); r++) {
				if ((solid[r] & want) != want) {
					return false;
				}
			}

			return true;
		}
	}

	static int shade(int argb, float by) {
		int k = Math.min(256, Math.round(by * 256));
		return argb & 0xFF000000 | (argb >> 16 & 255) * k >> 8 << 16 | (argb >> 8 & 255) * k >> 8 << 8 | (argb & 255) * k >> 8;
	}

	/**
	 * Quads that always move and show together, in blocks in the model's own space.
	 * {@code part} is the one whose transform they take; the rest says when they show,
	 * as in {@link TpModel.Part}.
	 */
	public record Group(int part, int @Nullable [] shapes, float idle, float unpowered, float blink, PartMesh mesh) {
		boolean shows(int shape) {
			return TpModel.visible(this.shapes, shape);
		}
	}

	/** The faces of one part, in blocks in its own space, for a picture on a screen. */
	record Piece(int part, TpModel.Part of, List<BakedQuad> quads) {
	}

	/** Blocks to a model unit: how big models are drawn. */
	static final float BLOCK = (float) Scale.BLOCKS_PER_TILE / ModelBox.UNITS;
	/** How far off, of full brightness, the light of a face may be anywhere before it is cut finer. */
	public static final float TOLERANCE = 0.2f;
	/** Still faces that reach further out of the footprint than this, in units, are left to a group: the game hides a chunk's mesh when the chunk is out of sight. */
	private static final float REACH = 12;
	private static final int MOST_CUTS = 10;
	/** Lit and see-through texels lie this far off their face, in units, so as never to flicker with it. */
	static final float LIFT = 0.05f;
	private static final BakedQuad[] EMPTY = {};

	public final TpModel model;
	private final Function<Identifier, TextureAtlasSprite> sprites;
	/** What of an entity the chunk's mesh leaves out: what may move or change, and surfaces that only run on. */
	private volatile @Nullable List<Group> groups;
	private volatile @Nullable List<Group> running;
	/** All of the model, for things that are drawn whole wherever they are. */
	private volatile @Nullable List<Group> whole;
	private @Nullable List<Piece> pieces;
	/** Render thread. */
	private TpModel.@Nullable Muzzle muzzle;
	/** How far any of it reaches from its middle, across the ground, in blocks. */
	private final float reach;
	private final boolean touches;
	/** How it is drawn if it does not stand on the grid; the chunk's mesh then takes nothing from here. */
	private final @Nullable WildModel wild;
	/** Shape to static faces, cut and lit, in units in the model's own space. */
	private final ConcurrentHashMap<Integer, List<BakedQuad>> shapes = new ConcurrentHashMap<>();
	/** (shape, dir) to quads per tile, row by row of the turned footprint. */
	private final ConcurrentHashMap<Integer, Cell[]> poses = new ConcurrentHashMap<>();

	BakedTpModel(TpModel model, Function<Identifier, TextureAtlasSprite> sprites) {
		this.model = model;
		this.sprites = sprites;
		this.reach = span();
		this.touches = model.wild() == null && touches(model);
		this.wild = model.wild() == null ? null : new WildModel(model, sprites, false);
	}

	@Nullable WildModel wild() {
		return this.wild;
	}

	/** Whether it has still faces on its outline, which may hide or be hidden by those of the next thing. */
	public boolean touches() {
		return this.touches;
	}

	private static boolean touches(TpModel model) {
		for (TpModel.Part p : model.parts()) {
			for (TpModel.Quad q : p.dynamic() ? List.<TpModel.Quad>of() : p.quads()) {
				for (int axis = 0; axis < 3; axis += 2) {
					float a = q.pos()[axis];
					float far = (axis == 0 ? model.w() : model.h()) * ModelBox.UNITS;

					if ((a == 0 || a == far) && a == q.pos()[3 + axis] && a == q.pos()[6 + axis] && a == q.pos()[9 + axis]) {
						return true;
					}
				}
			}
		}

		return false;
	}

	float reach() {
		return this.reach;
	}

	private float span() {
		Matrix4f[] posed = this.model.posed();
		Vector3f p = new Vector3f();
		float most = Math.max(this.model.w(), this.model.h()) * ModelBox.UNITS / 2f;

		for (int i = 0; i < posed.length; i++) {
			TpModel.Part part = this.model.parts().get(i);
			float slides = part.anim() != null && part.anim().slide() ? Math.abs(part.anim().scale()) : 0;

			for (TpModel.Quad q : part.quads()) {
				for (int k = 0; k < 12; k += 3) {
					posed[i].transformPosition(q.pos()[k], q.pos()[k + 1], q.pos()[k + 2], p);
					most = Math.max(most, (float) Math.hypot(p.x - this.model.w() * ModelBox.UNITS / 2f, p.z - this.model.h() * ModelBox.UNITS / 2f) + slides);
				}
			}
		}

		return most * BLOCK;
	}

	/** Whether the thing has parts that follow a driver. */
	boolean follows(TpModel.Driver driver) {
		return this.model.parts().stream().anyMatch(p -> p.anim() != null && p.anim().driver() == driver);
	}

	boolean blinks() {
		return this.model.parts().stream().anyMatch(p -> p.blink() > 0);
	}

	/** The shape code to draw an entity with; where looks vary at will, by place. */
	public int shape(ChunkData.Entity e) {
		int n = this.model.variants();

		if (this.model.buried()) {
			int code = e.shape() & ~Layout.SHAPE_STOPPED;
			return (code == Layout.SHAPE_EXIT ? 1 : code == Layout.SHAPE_ENTRY ? 0 : code) | e.shape() & Layout.SHAPE_STOPPED;
		}

		return n == 0 ? e.shape() : ModelInfo.variant(e.x(), e.z(), e.shape(), n);
	}

	/** Vertices the chunk's mesh leaves out, all shapes together. Render thread. */
	public int loose() {
		return groups().stream().mapToInt(g -> g.mesh().vertices).sum() + running().stream().mapToInt(g -> g.mesh().vertices).sum();
	}

	/** What of an entity the chunk's mesh leaves out, but for {@link #running}. Render thread. */
	List<Group> groups() {
		List<Group> got = this.groups;
		return got != null ? got : (this.groups = gather(false, false));
	}

	/** Surfaces that run on for as long as nothing stops them. Render thread. */
	List<Group> running() {
		List<Group> got = this.running;
		return got != null ? got : (this.running = gather(false, true));
	}

	/** Render thread. */
	List<Group> whole() {
		List<Group> got = this.whole;
		return got != null ? got : (this.whole = gather(true, false));
	}

	/** All of the model, part by part. Render thread. */
	List<Piece> pieces() {
		if (this.pieces == null) {
			List<Piece> out = new ArrayList<>();

			for (int i = 0; i < this.model.parts().size(); i++) {
				TpModel.Part p = this.model.parts().get(i);

				if (p.lod() != TpModel.Part.FAR && !p.quads().isEmpty()) {
					out.add(new Piece(i, p, moving(i)));
				}
			}

			this.pieces = List.copyOf(out);
		}

		return this.pieces;
	}

	private record Key(int part, String shapes, float idle, float unpowered, float blink) {
	}

	private List<Group> gather(boolean whole, boolean running) {
		List<TpModel.Part> parts = this.model.parts();
		Map<Key, List<BakedQuad>> quads = new LinkedHashMap<>();
		Map<Key, Integer> first = new HashMap<>();
		int[] carrier = new int[parts.size()];

		for (int i = 0; i < parts.size(); i++) {
			TpModel.Part p = parts.get(i);

			if (p.lod() == TpModel.Part.FAR) {
				continue;
			}

			carrier[i] = p.anim() != null ? i : p.parent() >= 0 ? carrier[p.parent()] : -1;
			List<BakedQuad> made = new ArrayList<>();
			float idle = p.idle();

			if (whole || p.dynamic()) {
				made = running ? made : moving(i);
			} else if (running) {
				made = moving(i).stream().filter(q -> q.strip() != null && q.strip().rate() > 0).map(BakedTpModel::raised).toList();
			} else {
				boolean lights = this.model.idleLight() != 1;
				List<BakedQuad> far = p.quads().stream().anyMatch(this::outside) ? moving(i, q -> outside(q)) : List.of();
				made.addAll(far);

				if (lights) {
					Key key = new Key(-1, Arrays.toString(p.shapes()), this.model.idleLight(), 1, 0);
					first.putIfAbsent(key, i);
					quads.computeIfAbsent(key, k -> new ArrayList<>()).addAll(moving(i).stream().filter(q -> q.glow() && p.quads().stream().noneMatch(TpModel.Quad::glow)).toList());
				}
			}

			if (!made.isEmpty()) {
				Key key = new Key(carrier[i], Arrays.toString(p.shapes()), idle, p.unpowered(), p.blink());
				first.putIfAbsent(key, i);
				quads.computeIfAbsent(key, k -> new ArrayList<>()).addAll(made);
			}
		}

		List<Group> out = new ArrayList<>();
		quads.forEach((key, list) -> {
			if (!list.isEmpty()) {
				int i = first.get(key);
				out.add(new Group(key.part >= 0 ? key.part : i, parts.get(i).shapes(), key.idle, key.unpowered, key.blink, PartMesh.of(list, key.blink)));
			}
		});
		return List.copyOf(out);
	}

	/** A hair above the surface it runs over. */
	private static BakedQuad raised(BakedQuad q) {
		float[] pos = q.pos.clone();
		float[] n = normal(pos);

		for (int i = 0; i < 12; i++) {
			pos[i] += n[i % 3] * LIFT * BLOCK;
		}

		return new BakedQuad(pos, q.uv, q.face, q.glow, q.color, q.strip, q.light, q.glass, q.full);
	}

	private boolean outside(TpModel.Quad q) {
		// Trees are leaves for the most part, and by the thousand: better one gone at the edge of the picture than all of them drawn on their own.
		if (this.model.wild() != null) {
			return false;
		}

		for (int i = 0; i < 12; i += 3) {
			if (q.pos()[i] < -REACH || q.pos()[i + 2] < -REACH || q.pos()[i] > this.model.w() * ModelBox.UNITS + REACH
					|| q.pos()[i + 2] > this.model.h() * ModelBox.UNITS + REACH) {
				return true;
			}
		}

		return false;
	}

	/** Where shots leave it. */
	TpModel.Muzzle muzzle() {
		if (this.muzzle == null) {
			this.muzzle = this.model.muzzle() != null ? this.model.muzzle() : this.model.rim();
		}

		return this.muzzle;
	}

	/** How far clockwise it stands, in turns, for a thing the core says faces {@code dir}. */
	float turns(int dir) {
		return (dir + this.model.turn() & 15) / 16f;
	}

	/** Static quads of one tile, relative to that tile. */
	public BakedQuad[] cell(int shape, int faces, int cellX, int cellZ) {
		return tile(shape, faces, cellX, cellZ).quads;
	}

	/** The same with what is needed to leave out those the next tile hides. */
	public Cell tile(int shape, int faces, int cellX, int cellZ) {
		int dir = faces + this.model.turn();
		// As in the core: only due east and west lie sideways.
		int w = (dir & 7) != 4 ? this.model.w() : this.model.h();
		int h = (dir & 7) != 4 ? this.model.h() : this.model.w();

		if (cellX < 0 || cellZ < 0 || cellX >= w || cellZ >= h) {
			return Cell.NONE;
		}

		return this.poses.computeIfAbsent((shape & 0xFFFF) << 4 | dir & 15, k -> pose(shape, dir & 15, w, h))[cellZ * w + cellX];
	}

	/** Static vertices of a shape: whole faces, cut on tile borders, cut for light as well, and what gives light. */
	public int[] cost(int shape, float tolerance) {
		int whole = 0;
		int tiled = 0;
		int[] made = new int[2];
		build(shape, tolerance).forEach(q -> made[q.glow() ? 1 : 0] += 4);

		for (TpModel.Part p : this.model.parts()) {
			if (!p.dynamic() && p.lod() != TpModel.Part.FAR && TpModel.visible(p.shapes(), shape)) {
				for (TpModel.Quad q : p.quads()) {
					whole += 4;
					tiled += 4 * (borders(q, 0).size() - 1) * (borders(q, 1).size() - 1);
				}
			}
		}

		return new int[] {whole, tiled, made[0], made[1]};
	}

	/** Still faces of a shape, cut and lit, in units in the model's own space. */
	List<BakedQuad> faces(int code) {
		return this.shapes.computeIfAbsent(code & 0xFFFF & ~Layout.SHAPE_STOPPED, k -> build(k, TOLERANCE));
	}

	private List<BakedQuad> build(int shape, float tolerance) {
		List<Darkness.Placed> solid = new ArrayList<>();
		List<BakedQuad> out = new ArrayList<>();

		// Parts that move do not leave their shadow behind on those that stand.
		for (TpModel.Part p : this.model.parts()) {
			if (this.model.soft() && !p.dynamic() && TpModel.visible(p.shapes(), shape)) {
				p.solid().forEach(b -> solid.add(new Darkness.Placed(b, b.turn())));
			}
		}

		Darkness dark = Darkness.of(solid);

		for (TpModel.Part p : this.model.parts()) {
			if (!p.dynamic() && p.lod() != TpModel.Part.FAR && TpModel.visible(p.shapes(), shape)) {
				p.quads().stream().filter(q -> !outside(q)).forEach(q -> cut(out, q, dark, null, true, this.model.idleLight() == 1, tolerance));
			}
		}

		return out;
	}

	private List<BakedQuad> moving(int part) {
		return moving(part, q -> true);
	}

	/** A part on its own, lit as it stands in the pose the model is pictured in. */
	private List<BakedQuad> moving(int part, Predicate<TpModel.Quad> which) {
		TpModel.Part self = this.model.parts().get(part);
		int shape = self.shapes() == null ? 0 : self.shapes()[0];
		Matrix4f[] posed = this.model.posed();
		List<Darkness.Placed> solid = new ArrayList<>();

		for (int i = 0; this.model.soft() && i < posed.length; i++) {
			if (TpModel.visible(this.model.parts().get(i).shapes(), shape)) {
				for (ModelBox b : this.model.parts().get(i).solid()) {
					solid.add(new Darkness.Placed(b, b.turn() == null ? posed[i] : new Matrix4f(posed[i]).mul(b.turn())));
				}
			}
		}

		Darkness dark = Darkness.of(solid);
		List<BakedQuad> out = new ArrayList<>();
		self.quads().stream().filter(which).forEach(q -> cut(out, q, dark, posed[part], false, true, TOLERANCE));
		return out.stream().map(q -> moved(q, 0, 0)).toList();
	}

	// ---- cutting ----

	/** Places from 0 to 1 along a face at which it crosses from tile to tile; {@code way} 0 is across, 1 down. */
	private TreeSet<Float> borders(TpModel.Quad q, int way) {
		TreeSet<Float> out = new TreeSet<>(List.of(0f, 1f));
		int to = way == 0 ? 9 : 3;
		int axis = -1;

		for (int k = 0; k < 3; k++) {
			// Only edges that lie along an axis; a slanted face stays whole.
			if (Math.abs(q.pos()[to + k] - q.pos()[k]) > 1e-3f) {
				axis = axis == -1 ? k : -2;
			}

			if (Math.abs(q.pos()[6 + k] - q.pos()[to == 9 ? 3 + k : 9 + k] - q.pos()[to + k] + q.pos()[k]) > 1e-3f) {
				return out;
			}
		}

		if (axis == 0 || axis == 2) {
			float a = q.pos()[axis];
			float d = q.pos()[to + axis] - a;

			for (int i = 1; i < (axis == 0 ? this.model.w() : this.model.h()); i++) {
				float t = (i * ModelBox.UNITS - a) / d;

				if (t > 1e-3f && t < 1 - 1e-3f) {
					out.add(t);
				}
			}
		}

		return out;
	}

	private void cut(List<BakedQuad> out, TpModel.Quad q, @Nullable Darkness dark, @Nullable Matrix4f posed, boolean tiles, boolean lights,
			float tolerance) {
		TreeSet<Float> across = tiles ? borders(q, 0) : new TreeSet<>(List.of(0f, 1f));
		TreeSet<Float> down = tiles ? borders(q, 1) : new TreeSet<>(List.of(0f, 1f));
		Darkness.Field field = dark == null || q.glow() ? null : dark.over(posed == null ? q.pos() : through(posed, q.pos()));

		if (field != null) {
			refine(field, across, down, tolerance);
		}

		// Full light does not bend, so the lit texels need one piece, just around them.
		if (q.light() != null && lights) {
			float[] at = q.light().at();
			out.add(piece(q, q.light().uv(), this.sprites.apply(q.light().texture()), at[0], at[1], at[2], at[3], null, true, false, false, LIFT));
		}

		Float[] s = across.toArray(Float[]::new);
		Float[] t = down.toArray(Float[]::new);
		TextureAtlasSprite base = this.sprites.apply(q.texture());
		boolean border = tiles && borders(q);

		for (int j = 0; j + 1 < t.length; j++) {
			for (int i = 0; i + 1 < s.length; i++) {
				// A face of nothing but glass has no solid side to draw.
				if (q.glass() == null || shows(base, q, s[i], t[j], s[i + 1], t[j + 1])) {
					out.add(piece(q, q.uv(), base, s[i], t[j], s[i + 1], t[j + 1], field, q.glow(), false, border && !holes(base, q, s[i], t[j], s[i + 1], t[j + 1]), 0));
				}

				if (q.glass() != null) {
					TextureAtlasSprite pane = this.sprites.apply(q.glass());

					if (shows(pane, q, s[i], t[j], s[i + 1], t[j + 1])) {
						out.add(piece(q, q.uv(), pane, s[i], t[j], s[i + 1], t[j + 1], field, false, true, false, LIFT));
					}
				}
			}
		}
	}

	/** Cuts all the way across or down, where that helps most, until the light is right to {@code tolerance}. */
	private static void refine(Darkness.Field f, TreeSet<Float> across, TreeSet<Float> down, float tolerance) {
		for (int n = 0; n < MOST_CUTS; n++) {
			float[] worst = worst(f, across, down);

			if (worst[0] <= tolerance) {
				return;
			}

			boolean canAcross = !across.contains(worst[1]);
			boolean canDown = !down.contains(worst[2]);

			if (!canAcross && !canDown) {
				return;
			}

			float byAcross = Float.MAX_VALUE;
			float byDown = Float.MAX_VALUE;

			if (canAcross) {
				across.add(worst[1]);
				byAcross = total(f, across, down);
				across.remove(worst[1]);
			}

			if (canDown) {
				down.add(worst[2]);
				byDown = total(f, across, down);
				down.remove(worst[2]);
			}

			(byAcross <= byDown ? across : down).add(byAcross <= byDown ? worst[1] : worst[2]);
		}
	}

	/** The greatest error, and where across and down it is. */
	private static float[] worst(Darkness.Field f, TreeSet<Float> across, TreeSet<Float> down) {
		float[] out = new float[3];

		for (int j = 0; j < f.h(); j++) {
			for (int i = 0; i < f.w(); i++) {
				float s = (i + 0.5f) / f.w();
				float t = (j + 0.5f) / f.h();
				float e = error(f, across, down, s, t);

				if (e > out[0]) {
					out[0] = e;
					out[1] = s;
					out[2] = t;
				}
			}
		}

		return out;
	}

	private static float total(Darkness.Field f, TreeSet<Float> across, TreeSet<Float> down) {
		float sum = 0;

		for (int j = 0; j < f.h(); j++) {
			for (int i = 0; i < f.w(); i++) {
				float e = error(f, across, down, (i + 0.5f) / f.w(), (j + 0.5f) / f.h());
				sum += e * e;
			}
		}

		return sum;
	}

	private static float error(Darkness.Field f, TreeSet<Float> across, TreeSet<Float> down, float s, float t) {
		float s0 = across.floor(s);
		float t0 = down.floor(t);
		Float s1 = across.higher(s);
		Float t1 = down.higher(t);
		s1 = s1 == null ? 1f : s1;
		t1 = t1 == null ? 1f : t1;
		float x = s1 == s0 ? 0 : (s - s0) / (s1 - s0);
		float y = t1 == t0 ? 0 : (t - t0) / (t1 - t0);
		float a = f.at(s0, t0) + (f.at(s1, t0) - f.at(s0, t0)) * x;
		float b = f.at(s0, t1) + (f.at(s1, t1) - f.at(s0, t1)) * x;
		return Math.abs(a + (b - a) * y - f.at(s, t));
	}

	/** Whether a face is upright and lies along a border between tiles. */
	private static boolean borders(TpModel.Quad q) {
		for (int axis = 0; axis < 3; axis += 2) {
			float a = q.pos()[axis];

			if (Math.abs(a - Math.round(a / ModelBox.UNITS) * ModelBox.UNITS) < 1e-3f && a == q.pos()[3 + axis] && a == q.pos()[6 + axis] && a == q.pos()[9 + axis]) {
				return true;
			}
		}

		return false;
	}

	/** Whether any texel of a piece of a face is there at all in the first picture of a sprite. */
	private static boolean shows(TextureAtlasSprite sprite, TpModel.Quad q, float s0, float t0, float s1, float t1) {
		return any(sprite, q, s0, t0, s1, t1, false);
	}

	/** Whether any is not. */
	private static boolean holes(TextureAtlasSprite sprite, TpModel.Quad q, float s0, float t0, float s1, float t1) {
		return any(sprite, q, s0, t0, s1, t1, true);
	}

	private static boolean any(TextureAtlasSprite sprite, TpModel.Quad q, float s0, float t0, float s1, float t1, boolean clear) {
		SpriteContents c = sprite.contents();
		float u0 = q.uv()[0] + (q.uv()[6] - q.uv()[0]) * s0;
		float u1 = q.uv()[0] + (q.uv()[6] - q.uv()[0]) * s1;
		float v0 = q.uv()[1] + (q.uv()[3] - q.uv()[1]) * t0;
		float v1 = q.uv()[1] + (q.uv()[3] - q.uv()[1]) * t1;
		int x1 = Math.min(c.width(), (int) Math.ceil(Math.max(u0, u1) * c.width() - 1e-3f));
		int y1 = Math.min(c.height(), (int) Math.ceil(Math.max(v0, v1) * c.height() - 1e-3f));

		for (int y = Math.max(0, (int) (Math.min(v0, v1) * c.height() + 1e-3f)); y < y1; y++) {
			for (int x = Math.max(0, (int) (Math.min(u0, u1) * c.width() + 1e-3f)); x < x1; x++) {
				if (c.isTransparent(0, x, y) == clear) {
					return true;
				}
			}
		}

		return false;
	}

	/** Part of a face, still in units; {@code uv} are those of the whole face, or a part's own least and greatest. */
	static BakedQuad piece(TpModel.Quad q, float[] uvs, TextureAtlasSprite sprite, float s0, float t0, float s1, float t1, Darkness.@Nullable Field field,
			boolean glow, boolean glass, boolean full, float lift) {
		float[] s = {s0, s0, s1, s1};
		float[] t = {t0, t1, t1, t0};
		float[] light = null;
		int first = 0;

		if (field != null) {
			light = new float[4];

			for (int i = 0; i < 4; i++) {
				light[i] = field.at(s[i], t[i]);
			}

			// Two triangles meet along the line from the first corner to the third: put it where it bends least.
			float middle = field.at((s0 + s1) / 2, (t0 + t1) / 2);
			first = Math.abs((light[0] + light[2]) / 2 - middle) <= Math.abs((light[1] + light[3]) / 2 - middle) ? 0 : 1;
		}

		float[] pos = new float[12];
		float[] uv = new float[8];
		float[] turned = light == null ? null : new float[4];
		float[] n = lift == 0 ? new float[3] : normal(q.pos());

		for (int i = 0; i < 4; i++) {
			int from = i + first & 3;

			for (int k = 0; k < 3; k++) {
				pos[i * 3 + k] = blend(q.pos(), 3, k, s[from], t[from]) + n[k] * lift;
			}

			boolean own = uvs.length == 4;
			uv[i * 2] = sprite.getU(own ? uvs[s[from] == s0 ? 0 : 2] : blend(uvs, 2, 0, s[from], t[from]));
			uv[i * 2 + 1] = sprite.getV(own ? uvs[t[from] == t0 ? 1 : 3] : blend(uvs, 2, 1, s[from], t[from]));

			if (light != null) {
				turned[i] = light[from];
			}
		}

		TpModel.Strip strip = q.strip() == null ? null : new TpModel.Strip((sprite.getV1() - sprite.getV0()) * q.strip().frame(), q.strip().frames(), q.strip().rate());
		return new BakedQuad(pos, uv, q.face(), glow, q.color(), strip, turned, glass, full);
	}

	/** A value between the four corners, {@code k} of {@code size} to a corner. */
	private static float blend(float[] v, int size, int k, float s, float t) {
		float top = v[k] + (v[3 * size + k] - v[k]) * s;
		float bottom = v[size + k] + (v[2 * size + k] - v[size + k]) * s;
		return top + (bottom - top) * t;
	}

	static float[] normal(float[] p) {
		// Across the diagonals, so that it holds for faces that are not quite flat.
		Vector3f n = new Vector3f(p[6] - p[0], p[7] - p[1], p[8] - p[2]).cross(p[9] - p[3], p[10] - p[4], p[11] - p[5]);
		n = n.lengthSquared() < 1e-9f ? n.set(0, 1, 0) : n.normalize();
		return new float[] {n.x, n.y, n.z};
	}

	private static float[] through(Matrix4f m, float[] pos) {
		float[] out = new float[pos.length];
		Vector3f p = new Vector3f();

		for (int i = 0; i < pos.length; i += 3) {
			m.transformPosition(pos[i], pos[i + 1], pos[i + 2], p);
			out[i] = p.x;
			out[i + 1] = p.y;
			out[i + 2] = p.z;
		}

		return out;
	}

	// ---- turning ----

	/** From units to blocks, less a corner given in units. */
	static BakedQuad moved(BakedQuad q, float x, float z) {
		float[] pos = new float[12];

		for (int i = 0; i < 4; i++) {
			pos[i * 3] = (q.pos[i * 3] - x) * BLOCK;
			pos[i * 3 + 1] = q.pos[i * 3 + 1] * BLOCK;
			pos[i * 3 + 2] = (q.pos[i * 3 + 2] - z) * BLOCK;
		}

		return new BakedQuad(pos, q.uv, q.face, q.glow, q.color, q.strip, q.light, q.glass, q.full);
	}

	private Cell[] pose(int shape, int dir, int w, int h) {
		int half = ModelBox.UNITS / 2;
		// Exactly 0 or 1 for the main directions, or faces would stray off the grid.
		float sin = (dir & 3) == 0 ? new int[] {0, 1, 0, -1}[dir >> 2] : (float) Math.sin(dir * Math.PI / 8);
		float cos = (dir & 3) == 0 ? new int[] {1, 0, -1, 0}[dir >> 2] : (float) Math.cos(dir * Math.PI / 8);
		List<List<BakedQuad>> cells = new ArrayList<>();

		for (int i = 0; i < w * h; i++) {
			cells.add(new ArrayList<>());
		}

		for (BakedQuad q : faces(shape)) {
			float[] pos = q.pos.clone();
			float mx = 0;
			float mz = 0;

			for (int i = 0; i < 4; i++) {
				float x = pos[i * 3] - this.model.w() * half;
				float z = pos[i * 3 + 2] - this.model.h() * half;
				pos[i * 3] = w * half + x * cos - z * sin;
				pos[i * 3 + 2] = h * half + x * sin + z * cos;
				mx += pos[i * 3] / 4;
				mz += pos[i * 3 + 2] / 4;
			}

			float[] n = normal(pos);
			// A piece goes to the tile under its middle; one on the border, to the tile its box is in.
			int cx = Math.clamp((int) Math.floor((mx - n[0] * 0.1f) / ModelBox.UNITS), 0, w - 1);
			int cz = Math.clamp((int) Math.floor((mz - n[2] * 0.1f) / ModelBox.UNITS), 0, h - 1);
			BakedQuad turned = new BakedQuad(pos, q.uv, dir == 0 ? q.face : ModelBox.nearest(n[0], n[1], n[2]), q.glow, q.color, q.strip, q.light,
					q.glass, q.full);
			cells.get(cz * w + cx).add(moved(turned, cx * ModelBox.UNITS, cz * ModelBox.UNITS));
		}

		return cells.stream().map(c -> new Cell(c.toArray(BakedQuad[]::new))).toArray(Cell[]::new);
	}
}
