package dev.throughput.world;

import net.minecraft.core.BlockPos;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.BooleanProperty;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;

/**
 * Stands in every tile a sim entity covers. It holds no factory state: what is
 * here is always asked of the sim. {@code low} only picks the collision box, so
 * players can walk along belts.
 */
public final class PartBlock extends Block {
	public static final BooleanProperty LOW = BooleanProperty.create("low");
	private static final VoxelShape LOW_SHAPE = Block.box(0, 0, 0, 16, 4, 16);

	public PartBlock(Properties properties) {
		super(properties);
		registerDefaultState(this.stateDefinition.any().setValue(LOW, false));
	}

	@Override
	protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> builder) {
		builder.add(LOW);
	}

	@Override
	protected VoxelShape getShape(BlockState state, BlockGetter level, BlockPos pos, CollisionContext context) {
		return state.getValue(LOW) ? LOW_SHAPE : Shapes.block();
	}

	@Override
	protected boolean propagatesSkylightDown(BlockState state) {
		return true;
	}
}
