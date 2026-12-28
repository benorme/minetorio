package dev.throughput.world;

import dev.throughput.nat.Land;
import java.util.Locale;
import net.minecraft.tags.BlockTags;
import net.minecraft.util.StringRepresentable;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.EnumProperty;
import net.minecraft.world.level.block.state.properties.IntegerProperty;

/**
 * The ground of a field of ore in an ordinary world: Minecraft's own as it was there, with ore
 * on it. It says itself how much is in it, so it needs no sim: that is told when a drill is
 * built. A tile's blocks say all the same, and each holds its share.
 */
public final class FieldBlock extends Block {
	/** The ground below the ore. */
	public enum Base implements StringRepresentable {
		GRASS(Blocks.GRASS_BLOCK),
		DIRT(Blocks.COARSE_DIRT),
		PODZOL(Blocks.PODZOL),
		SAND(Blocks.SAND),
		RED_SAND(Blocks.RED_SAND),
		SNOW(Blocks.SNOW_BLOCK),
		GRAVEL(Blocks.GRAVEL),
		STONE(Blocks.STONE);

		public final Block block;

		Base(Block block) {
			this.block = block;
		}

		@Override
		public String getSerializedName() {
			return name().toLowerCase(Locale.ROOT);
		}

		/** The one that looks most like a block that ground is made of. */
		static Base of(BlockState ground) {
			for (Base b : values()) {
				if (ground.is(b.block)) {
					return b;
				}
			}

			return ground.is(Blocks.DIRT) || ground.is(Blocks.MYCELIUM) || ground.is(Blocks.ROOTED_DIRT) || ground.is(Blocks.MUD) ? DIRT
					: ground.is(Blocks.MOSS_BLOCK) ? GRASS
					: ground.is(Blocks.SANDSTONE) ? SAND
					: ground.is(Blocks.RED_SANDSTONE) || ground.is(BlockTags.TERRACOTTA) ? RED_SAND
					: ground.is(Blocks.POWDER_SNOW) || ground.is(Blocks.PACKED_ICE) || ground.is(Blocks.ICE) ? SNOW
					: ground.is(Blocks.CLAY) ? GRAVEL : STONE;
		}
	}

	public static final EnumProperty<Base> BASE = EnumProperty.create("base", Base.class);
	/** In steps, each a third more than the last. */
	private static final int STEPS = 32;
	private static final double LEAST = 20;
	private static final double STEP = 1.32;
	public static final IntegerProperty RICH = IntegerProperty.create("rich", 0, STEPS - 1);
	private static final int[] AMOUNT = new int[STEPS];

	static {
		for (int i = 0; i < STEPS; i++) {
			AMOUNT[i] = (int) Math.round(LEAST * Math.pow(STEP, i));
		}
	}

	public final Land.Ore ore;

	public FieldBlock(Properties properties, Land.Ore ore) {
		super(properties);
		this.ore = ore;
		registerDefaultState(this.stateDefinition.any().setValue(BASE, Base.GRASS).setValue(RICH, 0));
	}

	@Override
	protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
		builder.add(BASE, RICH);
	}

	/** Units in a tile of it, or the yield of a well in percent. */
	public static int amount(BlockState s) {
		return AMOUNT[s.getValue(RICH)];
	}

	/** The step for an amount: the one below or the one above, by a throw from 0 to 1, so that over a field it comes out right. */
	static int rich(int amount, double thrown) {
		int below = 0;

		while (below + 1 < STEPS && AMOUNT[below + 1] <= amount) {
			below++;
		}

		return below + 1 < STEPS && amount > AMOUNT[below] && (double) (amount - AMOUNT[below]) / (AMOUNT[below + 1] - AMOUNT[below]) > thrown ? below + 1 : below;
	}

	/** What is there when the ore is gone. */
	public static BlockState bare(BlockState s) {
		return s.getValue(BASE).block.defaultBlockState();
	}
}
