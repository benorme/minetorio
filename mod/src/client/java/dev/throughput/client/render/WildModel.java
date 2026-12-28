package dev.throughput.client.render;

import dev.throughput.nat.ChunkData;
import dev.throughput.world.ModelBox;
import dev.throughput.world.Scale;
import dev.throughput.world.Wild;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;
import java.util.function.IntPredicate;
import net.fabricmc.fabric.api.client.renderer.v1.mesh.QuadEmitter;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.resources.Identifier;
import org.jspecify.annotations.Nullable;

/**
 * Something that grew or fell where it stands: trees and rocks, for the most part. There are
 * hundreds of thousands, so each is a few whole faces in the chunk's mesh, neither cut
 * at tiles nor darkened in its corners, turned and sized by its place. The art has a
 * simpler version of each tree for afar. It is not used: it saves 5% of what is drawn
 * of the densest forest and nothing that shows in the time, looks thinner from above,
 * and has ten chunks a second meshed again in flight.
 */
final class WildModel {
	/** Still faces in blocks from the foot, facing north, and which way each looks. */
	private record Look(BakedTpModel.BakedQuad[] quads, float[][] normals) {
	}

	/** The longest a face may be, in blocks: longer ones are cut in two. */
	private static final float LONGEST = 12;
	private static final int CHUNK = 16;

	/** Whether a tile still belongs to a thing: where two overlap, the later has it. */
	interface Own {
		boolean at(int x, int z);
	}

	/** Which faces of a thing one of its tiles draws, by where their middle is, in blocks from that tile. */
	interface Share {
		Share ALL = (x, z) -> true;

		boolean has(float x, float z);
	}

	private final Wild wild;
	private final Look[] whole;
	/** Without what is there near by only. */
	private final Look[] bare;

	/** {@code loose}: only what is there near by, without the thing itself. */
	WildModel(TpModel model, Function<Identifier, TextureAtlasSprite> sprites, boolean loose) {
		this.wild = model.wild() == null ? Wild.AS_IT_IS : model.wild();
		int shapes = model.parts().stream().filter(p -> p.shapes() != null).flatMapToInt(p -> Arrays.stream(p.shapes())).max().orElse(0) + 1;
		this.whole = new Look[shapes];
		this.bare = new Look[shapes];

		for (int s = 0; s < shapes; s++) {
			this.whole[s] = look(model, sprites, s, loose ? lod -> lod == TpModel.Part.NEAR : lod -> lod != TpModel.Part.FAR);
			this.bare[s] = look(model, sprites, s, loose ? lod -> false : lod -> lod == 0);
		}
	}

	private static Look look(TpModel model, Function<Identifier, TextureAtlasSprite> sprites, int shape, IntPredicate which) {
		List<BakedTpModel.BakedQuad> out = new ArrayList<>();
		float x = model.w() * ModelBox.UNITS / 2f;
		float z = model.h() * ModelBox.UNITS / 2f;

		for (TpModel.Part p : model.parts()) {
			if (p.dynamic() || !which.test(p.lod()) || !TpModel.visible(p.shapes(), shape)) {
				continue;
			}

			for (TpModel.Quad q : p.quads()) {
				cut(out, q, sprites.apply(q.texture()), 0, 0, 1, 1, x, z);

				if (q.light() != null) {
					float[] at = q.light().at();
					out.add(BakedTpModel.moved(BakedTpModel.piece(q, q.light().uv(), sprites.apply(q.light().texture()), at[0], at[1], at[2], at[3], null, true, false,
							false, BakedTpModel.LIFT), x, z));
				}
			}
		}

		return new Look(out.toArray(BakedTpModel.BakedQuad[]::new), out.stream().map(q -> BakedTpModel.normal(q.pos())).toArray(float[][]::new));
	}

	/** Adds a face, or as many parts of it as it takes for none to be too long. */
	private static void cut(List<BakedTpModel.BakedQuad> out, TpModel.Quad q, TextureAtlasSprite sprite, float s0, float t0, float s1, float t1, float x, float z) {
		BakedTpModel.BakedQuad all = BakedTpModel.moved(BakedTpModel.piece(q, q.uv(), sprite, s0, t0, s1, t1, null, q.glow(), false, false, 0), x, z);

		if (longest(all.pos()) <= LONGEST) {
			out.add(all);
			return;
		}

		float s = (s0 + s1) / 2;
		float t = (t0 + t1) / 2;
		boolean along = longest(BakedTpModel.piece(q, q.uv(), sprite, s0, t0, s, t1, null, q.glow(), false, false, 0).pos())
				< longest(BakedTpModel.piece(q, q.uv(), sprite, s0, t0, s1, t, null, q.glow(), false, false, 0).pos());
		cut(out, q, sprite, s0, t0, along ? s : s1, along ? t1 : t, x, z);
		cut(out, q, sprite, along ? s : s0, along ? t0 : t, s1, t1, x, z);
	}

	/** Its longest edge. */
	static float longest(float[] pos) {
		float out = 0;

		for (int k = 0; k < 4; k++) {
			int a = k * 3;
			int b = (k + 1) % 4 * 3;
			out = Math.max(out, (float) Math.sqrt((pos[a] - pos[b]) * (pos[a] - pos[b]) + (pos[a + 1] - pos[b + 1]) * (pos[a + 1] - pos[b + 1])
					+ (pos[a + 2] - pos[b + 2]) * (pos[a + 2] - pos[b + 2])));
		}

		return out;
	}

	/**
	 * What a tile draws of a thing whose footprint begins at {@code minX}, {@code minZ} and is {@code w} by {@code h}; null if nothing.
	 * A chunk's mesh holds what is up to 8 blocks outside of it and no more, so each of the game's
	 * chunks draws what lies over it, from the first tile that the thing has there. What lies over
	 * a chunk where it has none left is drawn with the first of all.
	 */
	static @Nullable Share share(Own own, int minX, int minZ, int w, int h, int x, int z) {
		int x0 = Scale.gameChunk(minX);
		int z0 = Scale.gameChunk(minZ);
		int across = Scale.gameChunk(minX + w - 1) - x0 + 1;
		int down = Scale.gameChunk(minZ + h - 1) - z0 + 1;
		int here = (Scale.gameChunk(z) - z0) * across + Scale.gameChunk(x) - x0;

		if (!first(own, minX, minZ, w, h, x0, z0, here, across, x, z)) {
			return null;
		}

		if (across * down == 1) {
			return Share.ALL;
		}

		long mine = 1L << here;
		long none = 0;
		boolean before = false;

		for (int i = 0; i < across * down; i++) {
			if (i != here) {
				boolean some = !first(own, minX, minZ, w, h, x0, z0, i, across, Integer.MAX_VALUE, Integer.MAX_VALUE);
				before |= some && i < here;
				none |= some ? 0 : 1L << i;
			}
		}

		long all = before ? mine : mine | none;
		int bx = Scale.block(x);
		int bz = Scale.block(z);
		return (ox, oz) -> {
			int cx = Math.clamp(Math.floorDiv((int) Math.floor(bx + ox), CHUNK) - x0, 0, across - 1);
			int cz = Math.clamp(Math.floorDiv((int) Math.floor(bz + oz), CHUNK) - z0, 0, down - 1);
			return (all >> cz * across + cx & 1) != 0;
		};
	}

	/** Whether a thing has no tile before one, in the order of reading, in the {@code i}th of the game's chunks that it lies in. */
	private static boolean first(Own own, int minX, int minZ, int w, int h, int x0, int z0, int i, int across, int x, int z) {
		int tiles = CHUNK / Scale.BLOCKS_PER_TILE;
		int fx = (x0 + i % across) * tiles;
		int fz = (z0 + i / across) * tiles;

		for (int oz = Math.max(minZ, fz); oz < Math.min(minZ + h, fz + tiles) && oz <= z; oz++) {
			for (int ox = Math.max(minX, fx); ox < Math.min(minX + w, fx + tiles) && (oz < z || ox < x); ox++) {
				if (own.at(ox, oz)) {
					return false;
				}
			}
		}

		return true;
	}

	/** Draws the share that a tile has of one; see {@link #share}. */
	void emit(QuadEmitter out, ChunkData.Entity e, int minX, int minZ, int w, int h, int x, int z, boolean whole, Share share) {
		emit(out, this.wild.look(e.x(), e.z(), e.shape()), (float) this.wild.turn(e.x(), e.z()) / this.wild.turns(), this.wild.scale(e.x(), e.z()),
				minX - x + w / 2f + Wild.stray(e.x(), minX, w), minZ - z + h / 2f + Wild.stray(e.z(), minZ, h), whole, share);
	}

	/** Draws one round a point given in tiles from the tile being drawn; {@code turns} is clockwise, 1 being all the way round. */
	void emit(QuadEmitter out, int shape, float turns, float scale, float x, float z, boolean whole, Share share) {
		Look look = (whole ? this.whole : this.bare)[Math.clamp(shape, 0, this.whole.length - 1)];
		float sin = (float) Math.sin(turns * 2 * Math.PI);
		float cos = (float) Math.cos(turns * 2 * Math.PI);
		float ox = x * Scale.BLOCKS_PER_TILE;
		float oz = z * Scale.BLOCKS_PER_TILE;

		for (int i = 0; i < look.quads.length; i++) {
			BakedTpModel.BakedQuad q = look.quads[i];
			float[] n = look.normals[i];

			if (share != Share.ALL) {
				float mx = (q.pos()[0] + q.pos()[6]) / 2 * scale;
				float mz = (q.pos()[2] + q.pos()[8]) / 2 * scale;

				if (!share.has(ox + mx * cos - mz * sin, oz + mx * sin + mz * cos)) {
					continue;
				}
			}

			for (int k = 0; k < 4; k++) {
				float px = q.pos()[k * 3] * scale;
				float pz = q.pos()[k * 3 + 2] * scale;
				out.pos(k, ox + px * cos - pz * sin, q.pos()[k * 3 + 1] * scale, oz + px * sin + pz * cos);
				out.uv(k, q.uv()[k * 2], q.uv()[k * 2 + 1]);
				out.color(k, q.color());
			}

			PartModel.finish(out, ModelBox.nearest(n[0] * cos - n[2] * sin, n[1], n[0] * sin + n[2] * cos), q.glow(), false);
		}
	}
}
