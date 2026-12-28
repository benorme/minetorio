package dev.throughput.client.render;

import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.util.List;
import net.fabricmc.fabric.api.client.renderer.v1.mesh.QuadEmitter;
import net.minecraft.client.renderer.block.BlockAndTintGetter;
import net.minecraft.client.renderer.texture.TextureAtlasSprite;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.resources.Identifier;
import net.minecraft.world.level.LightLayer;
import org.jspecify.annotations.Nullable;

/**
 * Ore and wells, laid by {@link Laying}. The drawing on the ground is level and
 * repeats every 8 tiles, one of the game's chunks, in which tiles as rich as each
 * other share a quad. What stands on it is there near by only, and where nothing
 * is built.
 */
public final class OreField {
	private static final int PATCH = 8;
	private static final int SIDE = PATCH + 2;
	/** Pixels of the drawings to a block, and how far above the ground they lie; light a little higher. */
	static final float PX = 32f / Scale.BLOCKS_PER_TILE;
	private static final float HAIR = 0.25f;
	private static final float LIFT = 0.1f;
	/** The chunk being meshed goes through all its blocks on one thread, so what its patch comes to is found once. */
	private static final ThreadLocal<Patch> LAST = new ThreadLocal<>();
	private static volatile @Nullable Kinds kinds;

	private OreField() {
	}

	/** What each resource is to the rule: ore, or something that wells up in one place. */
	record Kinds(@Nullable Protos protos, Models models, int[] @Nullable [] steps, int[] codes, @Nullable WildModel[] lumps, @Nullable WildModel[] wells) {
		static Kinds of(Protos protos, Models models, Laying laying) {
			Kinds now = kinds;

			if (now == null || now.protos != protos || now.models != models) {
				kinds = now = of(protos, protos.resources.stream().map(Protos.ResourceProto::name).toList(), models, laying);
			}

			return now;
		}

		static Kinds of(@Nullable Protos protos, List<String> names, Models models, Laying laying) {
			int n = names.size();
			Kinds now = new Kinds(protos, models, new int[n][], new int[n], new WildModel[n], new WildModel[n]);

			for (int i = 0; i < n; i++) {
				String name = names.get(i);
				now.codes[i] = laying.code(name);
				now.steps[i] = laying.steps(now.codes[i]);

				if (now.steps[i] != null) {
					now.lumps[i] = models.lumps(name);
				} else {
					now.wells[i] = models.get(entity(name)).wild();
				}
			}

			return now;
		}
	}

	/** Ore with no rule of its own is drawn like a one-tile entity named after it. */
	private static Protos.EntityProto entity(String name) {
		return new Protos.EntityProto(name, 1, 1, 1, 0, 0, 0, 0);
	}

	/** 8 by 8 tiles and one round them. */
	private static final class Patch extends MeshPatch {
		/** Per tile, the resource there shifted by 3 and how rich it is, or -1. */
		private final int[] at = new int[SIDE * SIDE];
		/** The same as it is drawn, for the middle tiles, and tiles across and down of the quad that starts there; 0 for none. */
		final int[] shown = new int[PATCH * PATCH];
		final int[] across = new int[PATCH * PATCH];
		final int[] down = new int[PATCH * PATCH];

		Patch(BlockAndTintGetter level, BlockPos at, int version, ThroughputClient.View view, Kinds kinds, int x0, int z0) {
			super(level, at, version);

			for (int i = 0; i < this.at.length; i++) {
				int x = x0 + i % SIDE - 1;
				int z = z0 + i / SIDE - 1;
				SimClient.Statics s = view.statics().chunk(view.surface(), x >> 5, z >> 5);
				this.at[i] = s.left() == null ? -1 : step(kinds, s, ChunkData.index(x, z));
			}

			int[] left = new int[PATCH * PATCH];
			BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();

			for (int i = 0; i < left.length; i++) {
				int k = (i / PATCH + 1) * SIDE + i % PATCH + 1;
				int here = shown(this.at[k], this.at[k - SIDE], this.at[k + 1], this.at[k + SIDE], this.at[k - 1], x0 + i % PATCH, z0 + i / PATCH);
				this.shown[i] = here;
				pos.set(Scale.block(x0 + i % PATCH), Surfaces.PART_Y, Scale.block(z0 + i / PATCH));
				// Joined only in one light.
				left[i] = here < 0 ? -1 : here << 8 | level.getBrightness(LightLayer.BLOCK, pos) << 4 | level.getBrightness(LightLayer.SKY, pos);
			}

			join(left, PATCH, this.across, this.down);
		}
	}

	/** How a tile is drawn, given with those round it as a kind shifted by 3 and a step, or -1: no richer than its rim where a patch ends. */
	static int shown(int here, int north, int east, int south, int west, int x, int z) {
		boolean inside = here >> 3 == north >> 3 && here >> 3 == east >> 3 && here >> 3 == south >> 3 && here >> 3 == west >> 3;
		return here < 0 || inside ? here : here & ~7 | Math.min(here & 7, Laying.oreRim(x, z));
	}

	private static int step(Kinds kinds, SimClient.Statics s, int tile) {
		int ore = s.ore()[tile] - 1;
		int[] steps = ore < 0 || ore >= kinds.steps.length ? null : kinds.steps[ore];
		return steps == null ? -1 : ore << 3 | Laying.oreStep(steps, s.left()[tile]);
	}

	/**
	 * The game's chunks, of the 16 in a sim chunk, row by row, in which ore looks different
	 * now from what it did. Whether there is any at all changes only with an event.
	 */
	public static int changed(Protos protos, SimClient.Statics old, SimClient.Statics now) {
		Models models = Models.current();
		Laying laying = models.laying();
		int out = 0;

		if (laying != null && old.left() != null && now.left() != null) {
			Kinds kinds = Kinds.of(protos, models, laying);

			for (int i = 0; i < Layout.CHUNK * Layout.CHUNK; i++) {
				if (old.left()[i] != now.left()[i] && step(kinds, old, i) != step(kinds, now, i)) {
					out |= 1 << (i / Layout.CHUNK / PATCH * (Layout.CHUNK / PATCH) + i % Layout.CHUNK / PATCH);
				}
			}
		}

		return out;
	}

	/** What a tile of ore adds to the mesh; {@code pos} is its first block. */
	static void emit(QuadEmitter out, BlockAndTintGetter level, ThroughputClient.View view, Models models, SimClient.Statics statics, BlockPos pos, int x, int z,
			boolean built) {
		int ore = statics.ore()[ChunkData.index(x, z)] - 1;
		Protos protos = view.sim().protos();
		Laying laying = models.laying();

		if (ore < 0 || protos == null || laying == null) {
			return;
		}

		Kinds kinds = Kinds.of(protos, models, laying);
		boolean near = !built && Distance.stands(pos.getX() >> 4, Surfaces.PART_Y, pos.getZ() >> 4);

		if (kinds.steps[ore] == null) {
			if (kinds.wells[ore] != null) {
				well(out, kinds, ore, x, z, near);
			} else if (!built) {
				PartModel.emit(out, models.get(entity(protos.resources.get(ore).name())).cell(0, 0, 0, 0), 0);
			}

			return;
		}

		int x0 = x & -PATCH;
		int z0 = z & -PATCH;
		int version = view.statics().version();
		Patch patch = LAST.get();

		if (!MeshPatch.goesOn(patch, level, pos, version)) {
			patch = new Patch(level, pos, version, view, kinds, x0, z0);
			LAST.set(patch);
		}

		int i = (z - z0) * PATCH + x - x0;
		int step = patch.shown[i] & 7;

		if (patch.across[i] > 0) {
			flat(out, models, laying, kinds, ore, Laying.oreU(x, step), Laying.oreV(z, step), patch.across[i] * 32, patch.down[i] * 32);
		}

		if (near) {
			lumps(out, kinds, ore, x, z, step);
		}
	}

	/** What stands on a tile of ore near by; the block being drawn is its first. */
	static void lumps(QuadEmitter out, Kinds kinds, int ore, int x, int z, int step) {
		if (kinds.lumps[ore] != null) {
			kinds.lumps[ore].emit(out, Laying.oreLumps(x, z, step), Laying.oreTurn(x, z) / 16f, 1, 0.5f, 0.5f, true, WildModel.Share.ALL);
		}
	}

	static void well(QuadEmitter out, Kinds kinds, int ore, int x, int z, boolean near) {
		if (kinds.wells[ore] != null) {
			kinds.wells[ore].emit(out, new ChunkData.Entity(-1, -1, x * 256 + 128, z * 256 + 128, 0, 0, 0), x, z, 1, 1, x, z, near, WildModel.Share.ALL);
		}
	}

	/** The drawing on the ground from the corner of the block on, {@code w} by {@code h} pixels of it. */
	static void flat(QuadEmitter out, Models models, Laying laying, Kinds kinds, int ore, float u, float v, float w, float h) {
		Laying.Sheet sheet = laying.oreSheet(kinds.codes[ore]);
		flat(out, models.sprite(sheet.texture()), sheet, u, v, w, h, false);
		Identifier glow = sheet.emissive();

		if (glow != null) {
			flat(out, models.sprite(glow), sheet, u, v, w, h, true);
		}
	}

	private static void flat(QuadEmitter out, TextureAtlasSprite sprite, Laying.Sheet sheet, float u, float v, float w, float h, boolean glow) {
		float y = (glow ? HAIR + LIFT : HAIR) / PX;

		for (int k = 0; k < 4; k++) {
			float a = k < 2 ? 0 : w;
			float b = k == 0 || k == 3 ? 0 : h;
			out.pos(k, a / PX, y, b / PX);
			out.uv(k, sprite.getU((u + a) / sheet.w()), sprite.getV((v + b) / sheet.h()));
			out.color(k, -1);
		}

		PartModel.finish(out, Direction.UP, glow, false);
	}
}
