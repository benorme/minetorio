package dev.throughput.world;

import net.minecraft.core.Direction;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;

/** Ground is one block deep with nothing beneath: its underside is half of its faces and never seen, so it is not drawn. */
public final class GroundBlock extends Block {
	public GroundBlock(Properties properties) {
		super(properties);
	}

	@Override
	protected boolean skipRendering(BlockState state, BlockState neighbor, Direction direction) {
		return direction == Direction.DOWN || super.skipRendering(state, neighbor, direction);
	}
}
