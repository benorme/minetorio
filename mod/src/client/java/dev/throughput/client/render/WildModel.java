package dev.throughput.client.render;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.world.ModelBox;
import dev.throughput.world.Scale;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;
import java.util.function.IntPredicate;
import net.fabricmc.fabric.api.client.renderer.v1.mesh.QuadEmitter;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.resources.Identifier;

/**
 * Something that grew or fell where it stands: trees, for the most part. There are
 * hundreds of thousands, so each is a few whole faces in the chunk's mesh, neither cut
 * at tiles nor darkened in its corners, turned and sized by its place. The art has a
 * simpler version of each tree for afar. It is not used: it saves 5% of what is drawn
 * of the densest forest and nothing that shows in the time, looks thinner from above,
 * and has ten chunks a second meshed again in flight.
 */
final class WildModel {
	/** How far from the middle of its footprint one may stand, in tiles either way: its trunk stays in the blocks that are solid. */
	private static final float STRAY = 0.25f;

	/** Still faces in blocks from the foot, facing north, and which way each looks. */
	private record Look(BakedTpModel.BakedQuad[] quads, float[][] normals) {
	}

	private static final TpModel.Wild AS_IT_IS = new TpModel.Wild(16, 1, 1);

	private final TpModel.Wild wild;
	private final Look[] whole;
	/** Without what is there near by only. */
	private final Look[] bare;

	/** {@code loose}: only what is there near by, without the thing itself. */
	WildModel(TpModel model, Function<Identifier, TextureAtlasSprite> sprites, boolean loose) {
		this.wild = model.wild() == null ? AS_IT_IS : model.wild();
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
				out.add(BakedTpModel.moved(BakedTpModel.piece(q, q.uv(), sprites.apply(q.texture()), 0, 0, 1, 1, null, q.glow(), false, false, 0), x, z));

				if (q.light() != null) {
					float[] at = q.light().at();
					out.add(BakedTpModel.moved(BakedTpModel.piece(q, q.light().uv(), sprites.apply(q.light().texture()), at[0], at[1], at[2], at[3], null, true, false,
							false, BakedTpModel.LIFT), x, z));
				}
			}
		}

		return new Look(out.toArray(BakedTpModel.BakedQuad[]::new), out.stream().map(q -> BakedTpModel.normal(q.pos())).toArray(float[][]::new));
	}

	/** Draws one from the tile {@code x}, {@code z} of its footprint, which begins at {@code minX}, {@code minZ} and is {@code w} by {@code h}. */
	void emit(QuadEmitter out, ChunkData.Entity e, int minX, int minZ, int w, int h, int x, int z, boolean whole) {
		emit(out, e.shape(), (float) Laying.wildTurn(e.x(), e.z(), this.wild.turns()) / this.wild.turns(),
				Laying.wildScale(e.x(), e.z(), this.wild.least(), this.wild.most()), minX - x + w / 2f + stray(e.x(), minX, w), minZ - z + h / 2f + stray(e.z(), minZ, h), whole);
	}

	/** Draws one round a point given in tiles from the tile being drawn; {@code turns} is clockwise, 1 being all the way round. */
	void emit(QuadEmitter out, int shape, float turns, float scale, float x, float z, boolean whole) {
		Look look = (whole ? this.whole : this.bare)[Math.clamp(shape, 0, this.whole.length - 1)];
		float sin = (float) Math.sin(turns * 2 * Math.PI);
		float cos = (float) Math.cos(turns * 2 * Math.PI);
		float ox = x * Scale.BLOCKS_PER_TILE;
		float oz = z * Scale.BLOCKS_PER_TILE;

		for (int i = 0; i < look.quads.length; i++) {
			BakedTpModel.BakedQuad q = look.quads[i];
			float[] n = look.normals[i];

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

	/** How far from the middle of its footprint the core has it, half a tile at most, drawn together to {@link #STRAY}; in tiles. */
	static float stray(int at, int first, int tiles) {
		return ((at - first * Layout.FX) / (float) Layout.FX - tiles / 2f) * 2 * STRAY;
	}
}
