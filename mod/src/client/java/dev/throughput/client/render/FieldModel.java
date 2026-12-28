package dev.throughput.client.render;

import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Land;
import dev.throughput.world.FieldBlock;
import dev.throughput.world.Scale;
import java.util.Arrays;
import java.util.List;
import java.util.Set;
import java.util.function.Predicate;
import net.fabricmc.fabric.api.client.renderer.v1.mesh.QuadEmitter;
import net.fabricmc.fabric.api.client.rendering.v1.BlockColorRegistry;
import net.minecraft.client.Minecraft;
import net.minecraft.client.color.block.BlockTintSource;
import net.minecraft.client.color.block.BlockTintSources;
import net.minecraft.client.renderer.block.BlockAndTintGetter;
import net.minecraft.client.renderer.block.dispatch.BlockStateModel;
import net.minecraft.client.renderer.block.dispatch.BlockStateModelPart;
import net.minecraft.client.resources.model.sprite.Material;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.LightLayer;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.properties.Property;
import org.jspecify.annotations.Nullable;

/**
 * A field of ore in an ordinary world: Minecraft's own ground, and on it the ore as {@link OreField} draws it.
 * How rich a tile is the block says, or the sim if a drill has been at it.
 */
final class FieldModel implements BlockStateModel {
	/** Tiles and blocks along one of the game's chunks. */
	private static final int PATCH = 8;
	private static final int SIDE = PATCH + 2;
	private static final int BLOCKS = PATCH * Scale.BLOCKS_PER_TILE;
	private static final ThreadLocal<Patch> LAST = new ThreadLocal<>();
	private static final List<String> NAMES = Arrays.stream(Land.Ore.values()).map(o -> o.resource).toList();
	private static volatile OreField.@Nullable Kinds kinds;

	private final BlockState base;

	FieldModel(BlockState state) {
		this.base = FieldBlock.bare(state);
	}

	/** The ground takes the colour of the land as it does without ore. */
	static void colour(Block... blocks) {
		BlockTintSource grass = BlockTintSources.grassBlock();
		BlockColorRegistry.register(List.of(new BlockTintSource() {
			@Override
			public int color(BlockState s) {
				return s.getValue(FieldBlock.BASE) == FieldBlock.Base.GRASS ? grass.color(FieldBlock.bare(s)) : -1;
			}

			@Override
			public int colorInWorld(BlockState s, BlockAndTintGetter level, BlockPos pos) {
				return s.getValue(FieldBlock.BASE) == FieldBlock.Base.GRASS ? grass.colorInWorld(FieldBlock.bare(s), level, pos) : -1;
			}

			@Override
			public Set<Property<?>> relevantProperties() {
				return Set.of(FieldBlock.BASE);
			}
		}), blocks);
	}

	private static OreField.Kinds kinds(Models models, Laying laying) {
		OreField.Kinds now = kinds;

		if (now == null || now.models() != models) {
			kinds = now = OreField.Kinds.of(null, NAMES, models, laying);
		}

		return now;
	}

	/** One of the game's chunks at the height of a field, and a tile round it. */
	private static final class Patch extends MeshPatch {
		private final int y;
		/** Per tile, the ore there shifted by 3 and how rich it is, or -1. */
		private final int[] at = new int[SIDE * SIDE];
		/** How the middle ones are drawn. */
		final int[] shown = new int[PATCH * PATCH];
		/** Per block, blocks across and down of the quad that starts there; 0 for none. */
		final int[] across = new int[BLOCKS * BLOCKS];
		final int[] down = new int[BLOCKS * BLOCKS];

		Patch(BlockAndTintGetter level, BlockPos pos, int version, @Nullable View told, OreField.Kinds kinds, int x0, int z0) {
			super(level, pos, version);
			this.y = pos.getY();
			BlockPos.MutableBlockPos p = new BlockPos.MutableBlockPos();

			for (int i = 0; i < this.at.length; i++) {
				this.at[i] = tile(level, p, told, kinds, x0 + i % SIDE - 1, z0 + i / SIDE - 1);
			}

			for (int i = 0; i < this.shown.length; i++) {
				int k = (i / PATCH + 1) * SIDE + i % PATCH + 1;
				this.shown[i] = OreField.shown(this.at[k], this.at[k - SIDE], this.at[k + 1], this.at[k + SIDE], this.at[k - 1], x0 + i % PATCH, z0 + i / PATCH);
			}

			int[] left = new int[BLOCKS * BLOCKS];

			for (int i = 0; i < left.length; i++) {
				int here = this.shown[i / BLOCKS / Scale.BLOCKS_PER_TILE * PATCH + i % BLOCKS / Scale.BLOCKS_PER_TILE];
				p.set(Scale.block(x0) + i % BLOCKS, this.y, Scale.block(z0) + i / BLOCKS);
				boolean seen = here >= 0 && level.getBlockState(p).getBlock() instanceof FieldBlock && !level.getBlockState(p.setY(this.y + 1)).isSolidRender();
				// Joined only in one light.
				left[i] = seen ? here << 8 | level.getBrightness(LightLayer.BLOCK, p) << 4 | level.getBrightness(LightLayer.SKY, p) : -1;
			}

			join(left, BLOCKS, this.across, this.down);
		}

		private int tile(BlockAndTintGetter level, BlockPos.MutableBlockPos p, @Nullable View told, OreField.Kinds kinds, int x, int z) {
			for (int k = 0; k < Scale.BLOCKS_PER_TILE * Scale.BLOCKS_PER_TILE; k++) {
				BlockState s = level.getBlockState(p.set(Scale.block(x) + k % Scale.BLOCKS_PER_TILE, this.y, Scale.block(z) + k / Scale.BLOCKS_PER_TILE));

				if (s.getBlock() instanceof FieldBlock f) {
					int[] steps = kinds.steps()[f.ore.ordinal()];
					return steps == null ? -1 : f.ore.ordinal() << 3 | Laying.oreStep(steps, told == null ? FieldBlock.amount(s) : told.amount(x, z, FieldBlock.amount(s)));
				}
			}

			return -1;
		}
	}

	/** The sheet whose drills stand on a field. */
	private record View(ThroughputClient.View of) {
		static @Nullable View over(BlockPos ground) {
			ThroughputClient.View v = ThroughputClient.view(Minecraft.getInstance().level, ground.getY() + 1);
			return v == null ? null : new View(v);
		}

		/** What is left in a tile, if the sim knows of it. */
		int amount(int x, int z, int otherwise) {
			SimClient.Statics s = this.of.statics().chunk(this.of.surface(), x >> 5, z >> 5);
			int i = ChunkData.index(x, z);
			return s.left() == null || s.ore()[i] == 0 ? otherwise : s.left()[i];
		}
	}

	private BlockStateModel ground() {
		return Minecraft.getInstance().getModelManager().getBlockStateModelSet().get(this.base);
	}

	@Override
	public void emitQuads(QuadEmitter out, BlockAndTintGetter level, BlockPos pos, BlockState state, RandomSource random, Predicate<@Nullable Direction> cullTest) {
		ground().emitQuads(out, level, pos, this.base, random, cullTest);
		Models models = Models.current();
		Laying laying = models.laying();

		if (laying == null || !(state.getBlock() instanceof FieldBlock f)) {
			return;
		}

		OreField.Kinds kinds = kinds(models, laying);
		int ore = f.ore.ordinal();
		int x = Scale.tile(pos.getX());
		int z = Scale.tile(pos.getZ());
		boolean first = Scale.block(x) == pos.getX() && Scale.block(z) == pos.getZ();
		BlockPos above = pos.above();
		int light = level.getBrightness(LightLayer.BLOCK, above) << 4 | level.getBrightness(LightLayer.SKY, above) << 20;
		// As if drawn by the block above, for this one keeps out all light.
		out.pushTransform(q -> {
			for (int i = 0; i < 4; i++) {
				q.pos(i, q.x(i), q.y(i) + 1, q.z(i));
				q.lightmap(i, light);
			}

			return true;
		});

		try {
			boolean near = first && open(level, pos) && Distance.stands(pos.getX() >> 4, Distance.height(pos.getY() >> 4), pos.getZ() >> 4);

			if (kinds.steps()[ore] == null) {
				if (first) {
					OreField.well(out, kinds, ore, x, z, near);
				}

				return;
			}

			View told = View.over(pos);
			int version = told == null ? 0 : told.of.statics().version();
			Patch patch = LAST.get();

			if (patch == null || patch.y != pos.getY() || !MeshPatch.goesOn(patch, level, pos, version)) {
				patch = new Patch(level, pos, version, told, kinds, x & -PATCH, z & -PATCH);
				LAST.set(patch);
			}

			int bx = pos.getX() & BLOCKS - 1;
			int bz = pos.getZ() & BLOCKS - 1;
			int i = bz * BLOCKS + bx;
			int step = patch.shown[(z & PATCH - 1) * PATCH + (x & PATCH - 1)] & 7;

			if (patch.across[i] > 0) {
				OreField.flat(out, models, laying, kinds, ore, Laying.oreU(x, step) + (pos.getX() - Scale.block(x)) * OreField.PX,
						Laying.oreV(z, step) + (pos.getZ() - Scale.block(z)) * OreField.PX, patch.across[i] * OreField.PX, patch.down[i] * OreField.PX);
			}

			if (near) {
				OreField.lumps(out, kinds, ore, x, z, step);
			}
		} finally {
			out.popTransform();
		}
	}

	/** Whether all of a tile is there, and nothing on it. */
	private static boolean open(BlockAndTintGetter level, BlockPos first) {
		for (int k = 0; k < Scale.BLOCKS_PER_TILE * Scale.BLOCKS_PER_TILE; k++) {
			BlockPos p = first.offset(k % Scale.BLOCKS_PER_TILE, 0, k / Scale.BLOCKS_PER_TILE);

			if (!(level.getBlockState(p).getBlock() instanceof FieldBlock) || !level.getBlockState(p.above()).isAir()) {
				return false;
			}
		}

		return true;
	}

	@Override
	public void collectParts(RandomSource random, List<BlockStateModelPart> parts) {
		ground().collectParts(random, parts);
	}

	@Override
	public Material.Baked particleMaterial() {
		return ground().particleMaterial();
	}

	@Override
	public int materialFlags() {
		return ground().materialFlags();
	}
}
