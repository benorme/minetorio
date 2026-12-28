package dev.throughput.client.render;

import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.lang.ref.WeakReference;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Predicate;
import net.fabricmc.fabric.api.client.renderer.v1.mesh.QuadAtlas;
import net.fabricmc.fabric.api.client.renderer.v1.mesh.QuadEmitter;
import net.fabricmc.fabric.api.util.TriState;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.block.BlockAndTintGetter;
import net.minecraft.client.renderer.block.dispatch.BlockStateModel;
import net.minecraft.client.renderer.block.dispatch.BlockStateModelPart;
import net.minecraft.client.renderer.chunk.ChunkSectionLayer;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.client.resources.model.sprite.Material;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.resources.Identifier;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.LightLayer;
import net.minecraft.world.level.block.state.BlockState;
import org.jspecify.annotations.Nullable;

/**
 * Floors, made ground and soils, laid by {@link Laying}. A patch of 8 by 8 tiles is
 * one of the game's chunks; its tops are joined into as few quads as there are
 * runs of one sheet in one light, and only where the light bends, next to a
 * machine, is a tile drawn block by block as the game draws its own.
 */
final class FloorModel implements BlockStateModel {
	private static final int PATCH = 8;
	/** Pixels of the drawings to a block. */
	private static final float PX = 32f / Scale.BLOCKS_PER_TILE;
	/** Light lies this far off its sheet, in pixels. */
	private static final float LIFT = 0.1f;
	/** The chunk being meshed goes through all its blocks on one thread, so what its patch comes to is found once. */
	private static final ThreadLocal<Patch> LAST = new ThreadLocal<>();
	private static volatile @Nullable Codes codes;

	private final Material.Baked particle;

	FloorModel(Material.Baked particle) {
		this.particle = particle;
	}

	/** What each tile of a world's table is to the rule. */
	private record Codes(Protos protos, Laying laying, int[] byTile) {
		static Codes of(Protos protos, Laying laying) {
			Codes now = codes;

			if (now == null || now.protos != protos || now.laying != laying) {
				int[] by = new int[protos.tiles.size()];

				for (int i = 0; i < by.length; i++) {
					Protos.TileProto t = protos.tiles.get(i);
					by[i] = t.art() != null ? laying.code(t.art())
							: t.ground() == Layout.GROUND_WATER || t.ground() == Layout.GROUND_LAVA || t.ground() == Layout.GROUND_SPACE ? Laying.DROP : Laying.GROUND;
				}

				codes = now = new Codes(protos, laying, by);
			}

			return now;
		}
	}

	/** A patch and one tile round it. */
	private static final class Patch implements Laying.World {
		private static final int SIDE = PATCH + 2;

		final WeakReference<BlockAndTintGetter> level;
		final int x0;
		final int z0;
		private final int[] at = new int[SIDE * SIDE];
		/** Per tile, the light on all of it, or -1 where it bends. */
		final int[] light = new int[PATCH * PATCH];
		/** Per tile, tiles across and down of the quad that starts there; 0 for none. */
		final int[] across = new int[PATCH * PATCH];
		final int[] down = new int[PATCH * PATCH];

		Patch(BlockAndTintGetter level, ThroughputClient.View view, Codes codes, int x0, int z0) {
			this.level = new WeakReference<>(level);
			this.x0 = x0;
			this.z0 = z0;

			for (int z = -1; z <= PATCH; z++) {
				for (int x = -1; x <= PATCH; x++) {
					SimClient.Statics s = view.statics().chunk(view.surface(), x0 + x >> 5, z0 + z >> 5);
					int tile = s.tile(x0 + x, z0 + z);
					this.at[(z + 1) * SIDE + x + 1] = tile < codes.byTile.length ? codes.byTile[tile] : Laying.DROP;
				}
			}

			Laying.Sheet[] tops = new Laying.Sheet[PATCH * PATCH];

			for (int i = 0; i < tops.length; i++) {
				int x = x0 + i % PATCH;
				int z = z0 + i / PATCH;

				if (codes.laying.laid(at(x, z))) {
					this.light[i] = light(level, x, z);
					tops[i] = this.light[i] < 0 ? null : codes.laying.top(this, x, z);
				}
			}

			join(tops);
		}

		@Override
		public int at(int x, int z) {
			return this.at[(z - this.z0 + 1) * SIDE + x - this.x0 + 1];
		}

		private void join(Laying.Sheet[] tops) {
			for (int i = 0; i < tops.length; i++) {
				if (tops[i] == null) {
					continue;
				}

				Laying.Sheet sheet = tops[i];
				int light = this.light[i];
				int w = 1;

				while (i % PATCH + w < PATCH && tops[i + w] == sheet && this.light[i + w] == light) {
					w++;
				}

				int h = 1;

				while (i + h * PATCH < tops.length && run(tops, i + h * PATCH, w, sheet, light)) {
					h++;
				}

				for (int k = 0; k < w * h; k++) {
					tops[i + k / w * PATCH + k % w] = null;
				}

				this.across[i] = w;
				this.down[i] = h;
			}
		}

		private boolean run(Laying.Sheet[] tops, int from, int w, Laying.Sheet sheet, int light) {
			for (int k = 0; k < w; k++) {
				if (tops[from + k] != sheet || this.light[from + k] != light) {
					return false;
				}
			}

			return true;
		}

		/** The light over a tile if it and all round it have the same and nothing throws a shade there, else -1. */
		private static int light(BlockAndTintGetter level, int x, int z) {
			BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();
			int first = -1;

			for (int bz = Scale.block(z) - 1; bz <= Scale.block(z) + Scale.BLOCKS_PER_TILE; bz++) {
				for (int bx = Scale.block(x) - 1; bx <= Scale.block(x) + Scale.BLOCKS_PER_TILE; bx++) {
					pos.set(bx, Surfaces.GROUND_Y + 1, bz);
					int here = lightAt(level, pos);
					first = first < 0 ? here : first;

					if (here != first || level.getBlockState(pos).getShadeBrightness(level, pos) < 1) {
						return -1;
					}
				}
			}

			return first;
		}
	}

	/** As the game packs it for a vertex. */
	private static int lightAt(BlockAndTintGetter level, BlockPos pos) {
		return level.getBrightness(LightLayer.BLOCK, pos) << 4 | level.getBrightness(LightLayer.SKY, pos) << 20;
	}

	@Override
	public void emitQuads(QuadEmitter out, BlockAndTintGetter level, BlockPos pos, BlockState state, RandomSource random, Predicate<@Nullable Direction> cullTest) {
		ClientLevel client = Minecraft.getInstance().level;
		ThroughputClient.View view = ThroughputClient.view(client);
		Models models = Models.current();
		Laying laying = models.laying();
		Protos protos = view == null ? null : view.sim().protos();

		if (laying == null || protos == null || pos.getY() != Surfaces.GROUND_Y) {
			return;
		}

		int x = Scale.tile(pos.getX());
		int z = Scale.tile(pos.getZ());
		int x0 = x & -PATCH;
		int z0 = z & -PATCH;
		Patch patch = LAST.get();

		if (patch == null || patch.level.get() != level || patch.x0 != x0 || patch.z0 != z0) {
			patch = new Patch(level, view, Codes.of(protos, laying), x0, z0);
			LAST.set(patch);
		}

		int code = patch.at(x, z);
		int bx = pos.getX() - Scale.block(x);
		int bz = pos.getZ() - Scale.block(z);
		boolean first = bx == 0 && bz == 0;
		String soil = laying.soil(code);

		if (soil != null) {
			BakedTpModel m = first ? models.named(soil, 1, 1) : null;

			if (m != null) {
				PartModel.emit(out, m.cell(Laying.soilShape(x, z), 0, 0, 0), 1);
			}

			return;
		}

		if (!laying.laid(code)) {
			return;
		}

		int i = (z - z0) * PATCH + x - x0;
		boolean even = patch.light[i] >= 0;

		if (even && patch.across[i] == 0 && inside(laying, patch, x, z, code)) {
			return;
		}

		List<Laying.Quad> quads = new ArrayList<>();

		if (!even || first && patch.across[i] > 0) {
			float[] uv = laying.topUv(code, x, z);
			quads.add(Laying.top(laying.top(patch, x, z), 0, 0, even ? patch.across[i] * 32 : 32, even ? patch.down[i] * 32 : 32, uv[0], uv[1]));
		}

		if (first || !even) {
			quads.addAll(laying.rest(patch, x, z));
		}

		int light = first ? lightAt(level, pos.above()) : 0;

		for (Laying.Quad q : quads) {
			if (q.face() != Direction.UP) {
				if (first) {
					emit(out, models, q, 0, 0, light, false);
				}
			} else if (even) {
				emit(out, models, q, 0, 0, light, false);
			} else {
				Laying.Quad part = clip(q, bx * PX, bz * PX, bx == 0, bx == Scale.BLOCKS_PER_TILE - 1, bz == 0, bz == Scale.BLOCKS_PER_TILE - 1);

				if (part != null) {
					emit(out, models, part, bx * PX, bz * PX, 0, true);
				}
			}
		}
	}

	/** Whether its own kind is all round a tile, so that there is nothing to it but its top. */
	private static boolean inside(Laying laying, Patch patch, int x, int z, int code) {
		for (int k = 0; k < 9; k++) {
			int o = patch.at(x + k % 3 - 1, z + k / 3 - 1);

			if (o < 0 || o >> 1 != code >> 1) {
				return false;
			}
		}

		// The underside of a platform is all there still.
		return !laying.hollow(code);
	}

	/** The part of a level quad over one block; at the tile's own edges it may reach out. */
	private static Laying.@Nullable Quad clip(Laying.Quad q, float x, float z, boolean west, boolean east, boolean north, boolean south) {
		float[] p = q.pos();
		float x0 = west ? p[0] : Math.max(p[0], x);
		float x1 = east ? p[6] : Math.min(p[6], x + PX);
		float z0 = north ? p[2] : Math.max(p[2], z);
		float z1 = south ? p[5] : Math.min(p[5], z + PX);

		if (x1 - x0 < 1e-3f || z1 - z0 < 1e-3f) {
			return null;
		}

		float[] uv = new float[8];
		float[] px = {x0, x0, x1, x1};
		float[] pz = {z0, z1, z1, z0};
		float[] t = q.uv();

		for (int i = 0; i < 4; i++) {
			float a = (px[i] - p[0]) / (p[6] - p[0]);
			float b = (pz[i] - p[2]) / (p[5] - p[2]);
			// Corners are north-west, south-west, south-east, north-east.
			uv[i * 2] = t[0] + (t[6] - t[0]) * a + (t[2] - t[0]) * b;
			uv[i * 2 + 1] = t[1] + (t[7] - t[1]) * a + (t[3] - t[1]) * b;
		}

		return new Laying.Quad(q.sheet(), q.face(), new float[] {x0, p[1], z0, x0, p[1], z1, x1, p[1], z1, x1, p[1], z0}, uv);
	}

	private static void emit(QuadEmitter out, Models models, Laying.Quad q, float x, float z, int light, boolean bends) {
		emit(out, models.sprite(q.sheet().texture()), q, x, z, light, bends, false);
		Identifier glow = q.sheet().emissive();

		if (glow != null) {
			emit(out, models.sprite(glow), q, x, z, light, false, true);
		}
	}

	private static void emit(QuadEmitter out, TextureAtlasSprite sprite, Laying.Quad q, float x, float z, int light, boolean bends, boolean glow) {
		float off = glow ? LIFT : 0;

		for (int i = 0; i < 4; i++) {
			out.pos(i, (q.pos()[i * 3] - x + off * q.face().getStepX()) / PX, 1 + (q.pos()[i * 3 + 1] + off * q.face().getStepY()) / PX,
					(q.pos()[i * 3 + 2] - z + off * q.face().getStepZ()) / PX);
			out.uv(i, sprite.getU(q.uv()[i * 2] / q.sheet().w()), sprite.getV(q.uv()[i * 2 + 1] / q.sheet().h()));
			out.color(i, -1);
			// The ground keeps all light out, so this is all that its sides have.
			out.lightmap(i, light);
		}

		out.nominalFace(q.face());
		out.shadeDirectionOverride(glow ? Direction.UP : q.face());
		out.cullFace(null);
		out.atlas(QuadAtlas.BLOCK);
		out.chunkLayer(ChunkSectionLayer.CUTOUT);
		out.emissive(glow);
		out.ambientOcclusion(bends ? TriState.TRUE : TriState.FALSE);
		out.emit();
	}

	@Override
	public void collectParts(RandomSource random, List<BlockStateModelPart> parts) {
		// Without a position there is nothing to lay it by.
	}

	@Override
	public Material.Baked particleMaterial() {
		return this.particle;
	}

	@Override
	public int materialFlags() {
		return 0;
	}
}
