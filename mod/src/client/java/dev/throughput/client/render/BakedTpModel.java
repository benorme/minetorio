package dev.throughput.client.render;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.world.ModelInfo;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.core.Direction;
import net.minecraft.resources.Identifier;
import org.jspecify.annotations.Nullable;

/**
 * A model bound to the block atlas. Static parts are cut on tile borders and
 * turned to a direction once, then reused by every entity in that pose.
 */
public final class BakedTpModel {
	/** Positions in blocks, UVs in atlas space. */
	public record BakedQuad(float[] pos, float[] uv, Direction face, boolean glow, boolean animated, int color, boolean strip) {
	}

	private static final BakedQuad[] EMPTY = {};

	public final TpModel model;
	private final List<BakedQuad[]> dynamic = new ArrayList<>();
	/** Every part, for things drawn whole; made when first asked for. */
	private @Nullable List<BakedQuad[]> all;
	public final boolean hasDynamic;
	private final Function<Identifier, TextureAtlasSprite> sprites;
	/** (shape, dir) to quads per tile, row by row of the turned footprint. */
	private final ConcurrentHashMap<Integer, BakedQuad[][]> poses = new ConcurrentHashMap<>();

	BakedTpModel(TpModel model, Function<Identifier, TextureAtlasSprite> sprites) {
		this.model = model;
		this.sprites = sprites;
		boolean any = false;

		for (TpModel.Part p : model.parts()) {
			any |= p.dynamic();
			this.dynamic.add(p.dynamic() ? p.quads().stream().map(q -> bake(q.pos(), q.uv(), q, false)).toArray(BakedQuad[]::new) : EMPTY);
		}

		this.hasDynamic = any;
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

	/** Quads of a moving part, in blocks in the model's own space. */
	public BakedQuad[] dynamicQuads(int part) {
		return this.dynamic.get(part);
	}

	/** Quads of any part, in blocks in the model's own space. */
	public BakedQuad[] allQuads(int part) {
		if (this.all == null) {
			this.all = this.model.parts().stream().map(p -> p.quads().stream().map(q -> bake(q.pos(), q.uv(), q, false)).toArray(BakedQuad[]::new)).toList();
		}

		return this.all.get(part);
	}

	/** Static quads of one tile, relative to that tile. */
	public BakedQuad[] cell(int shape, int dir, int cellX, int cellZ) {
		// As in the core: only due east and west lie sideways.
		int w = (dir & 7) != 4 ? this.model.w() : this.model.h();
		int h = (dir & 7) != 4 ? this.model.h() : this.model.w();

		if (cellX < 0 || cellZ < 0 || cellX >= w || cellZ >= h) {
			return EMPTY;
		}

		return this.poses.computeIfAbsent((shape & 0xFFFF) << 4 | dir & 15, k -> (dir & 3) == 0 && !this.model.oblique() ? pose(shape, dir >> 2 & 3) : slanted(shape, dir))[cellZ * w + cellX];
	}

	private BakedQuad bake(float[] px, float[] frac, TpModel.Quad q, boolean stopped) {
		TextureAtlasSprite sprite = this.sprites.apply(stopped && q.still() != null ? q.still() : q.texture());
		float[] pos = new float[12];
		float[] uv = new float[8];

		for (int i = 0; i < 12; i++) {
			pos[i] = px[i] / 16;
		}

		for (int i = 0; i < 4; i++) {
			uv[i * 2] = sprite.getU(frac[i * 2]);
			uv[i * 2 + 1] = sprite.getV(frac[i * 2 + 1]);
		}

		return new BakedQuad(pos, uv, q.face(), q.glow(), sprite.contents().isAnimated(), q.color(), q.still() != null);
	}

	/**
	 * Directions between the four main ones. Turned faces do not lie along tile
	 * borders, so they are not cut; each goes whole to the tile under its middle.
	 */
	private BakedQuad[][] slanted(int code, int dir) {
		boolean stopped = (code & Layout.SHAPE_STOPPED) != 0;
		int shape = code & ~Layout.SHAPE_STOPPED;
		int fromW = this.model.w();
		int fromH = this.model.h();
		int w = (dir & 7) != 4 ? fromW : fromH;
		int h = (dir & 7) != 4 ? fromH : fromW;
		float sin = (float) Math.sin(dir * Math.PI / 8);
		float cos = (float) Math.cos(dir * Math.PI / 8);
		List<List<BakedQuad>> cells = new ArrayList<>();

		for (int i = 0; i < w * h; i++) {
			cells.add(new ArrayList<>());
		}

		for (TpModel.Part part : this.model.parts()) {
			if (part.dynamic() || !part.visible(shape)) {
				continue;
			}

			for (TpModel.Quad q : part.quads()) {
				float[] pos = q.pos().clone();
				float mx = 0;
				float mz = 0;

				for (int i = 0; i < 4; i++) {
					float x = pos[i * 3] - fromW * 8;
					float z = pos[i * 3 + 2] - fromH * 8;
					pos[i * 3] = w * 8 + x * cos - z * sin;
					pos[i * 3 + 2] = h * 8 + x * sin + z * cos;
					mx += pos[i * 3] / 64;
					mz += pos[i * 3 + 2] / 64;
				}

				int cx = Math.clamp((int) Math.floor(mx), 0, w - 1);
				int cz = Math.clamp((int) Math.floor(mz), 0, h - 1);
				Direction face = q.face();

				for (int i = 0; i < 4; i++) {
					pos[i * 3] -= cx * 16;
					pos[i * 3 + 2] -= cz * 16;
				}

				// Shading goes by the nearest main direction.
				for (int t = 0; face.getAxis().isHorizontal() && t < (dir + 2 >> 2 & 3); t++) {
					face = face.getClockWise();
				}

				cells.get(cz * w + cx).add(bake(pos, q.uv(), new TpModel.Quad(pos, q.uv(), face, q.texture(), q.glow(), q.color(), q.still()), stopped));
			}
		}

		return cells.stream().map(c -> c.toArray(BakedQuad[]::new)).toArray(BakedQuad[][]::new);
	}

	private BakedQuad[][] pose(int code, int turns) {
		boolean stopped = (code & Layout.SHAPE_STOPPED) != 0;
		int shape = code & ~Layout.SHAPE_STOPPED;
		int w = this.model.w();
		int h = this.model.h();
		int tw = (turns & 1) == 0 ? w : h;
		List<List<BakedQuad>> cells = new ArrayList<>();

		for (int i = 0; i < w * h; i++) {
			cells.add(new ArrayList<>());
		}

		for (TpModel.Part part : this.model.parts()) {
			if (part.dynamic() || !part.visible(shape)) {
				continue;
			}

			for (TpModel.Quad q : part.quads()) {
				for (int cz = 0; cz < h; cz++) {
					for (int cx = 0; cx < w; cx++) {
						float[] pos = q.pos().clone();
						float[] uv = q.uv().clone();

						if (!clip(pos, uv, q.face(), 0, cx, w) || !clip(pos, uv, q.face(), 2, cz, h)) {
							continue;
						}

						// Into the tile, then a quarter turn at a time about its centre.
						int tx = cx;
						int tz = cz;
						int th = h;
						Direction face = q.face();

						for (int i = 0; i < 4; i++) {
							pos[i * 3] -= cx * 16;
							pos[i * 3 + 2] -= cz * 16;
						}

						for (int t = 0, cw = w; t < turns; t++) {
							for (int i = 0; i < 4; i++) {
								float x = pos[i * 3];
								pos[i * 3] = 16 - pos[i * 3 + 2];
								pos[i * 3 + 2] = x;
							}

							int x = tx;
							tx = th - 1 - tz;
							tz = x;
							int swap = th;
							th = cw;
							cw = swap;
							face = face.getAxis().isHorizontal() ? face.getClockWise() : face;
						}

						cells.get(tz * tw + tx).add(bake(pos, uv, new TpModel.Quad(pos, uv, face, q.texture(), q.glow(), q.color(), q.still()), stopped));
					}
				}
			}
		}

		return cells.stream().map(c -> c.toArray(BakedQuad[]::new)).toArray(BakedQuad[][]::new);
	}

	/**
	 * Cuts a quad to one tile along an axis, moving UVs with it. The outer tiles
	 * keep whatever overhangs the footprint. False if nothing is left.
	 */
	private static boolean clip(float[] pos, float[] uv, Direction face, int axis, int cell, int cells) {
		float lo = cell == 0 ? Float.NEGATIVE_INFINITY : cell * 16;
		float hi = cell == cells - 1 ? Float.POSITIVE_INFINITY : (cell + 1) * 16;

		if (face.getAxis().ordinal() == axis) {
			// A face on the border belongs to the tile its box is in.
			float at = pos[axis] - 0.01f * (axis == 0 ? face.getStepX() : face.getStepZ());
			return at > lo && at < hi;
		}

		float min = Float.POSITIVE_INFINITY;
		float max = Float.NEGATIVE_INFINITY;
		int iMin = 0;
		int iMax = 0;

		for (int i = 0; i < 4; i++) {
			float p = pos[i * 3 + axis];

			if (p < min) {
				min = p;
				iMin = i;
			}

			if (p > max) {
				max = p;
				iMax = i;
			}
		}

		if (max <= lo || min >= hi) {
			return false;
		}

		// The texture runs along this axis in u or in v, never both.
		int c = 0;

		for (int i = 0; i < 4; i++) {
			for (int j = 0; j < 4; j++) {
				if (pos[i * 3 + axis] != pos[j * 3 + axis] && uv[i * 2] == uv[j * 2]) {
					c = 1;
				}
			}
		}

		float a = uv[iMin * 2 + c];
		float b = uv[iMax * 2 + c];

		for (int i = 0; i < 4; i++) {
			float p = Math.clamp(pos[i * 3 + axis], lo, hi);
			pos[i * 3 + axis] = p;
			uv[i * 2 + c] = a + (b - a) * (p - min) / (max - min);
		}

		return true;
	}
}
