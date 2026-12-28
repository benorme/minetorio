package dev.throughput.world;

import dev.throughput.sim.SimHost;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Digging a field of ore by hand. The block gives a piece and stays, and its tile has one unit
 * less; when that was the last, all of the tile becomes the bare ground. So a field is used up
 * by mining alone. Who builds in Creative clears the ground instead: there a block goes at once.
 */
public final class Dig {
	private Dig() {
	}

	/** Instead of breaking a block of a field; what Minecraft does for a broken block is done here but for taking it away. */
	public static void piece(ServerLevel level, ServerPlayer player, BlockPos pos, BlockState state) {
		state.getBlock().playerWillDestroy(level, pos, state, player);
		ItemStack tool = player.getMainHandItem();
		ItemStack with = tool.copy();
		boolean fits = player.hasCorrectToolForDrops(state);
		tool.mineBlock(level, state, pos, player);

		// With the wrong tool one gets nothing, and nothing is lost.
		if (fits) {
			state.getBlock().playerDestroy(level, player, pos, state, null, with);
			take(level, pos, state);
		}
	}

	private static void take(ServerLevel level, BlockPos pos, BlockState state) {
		int x = Scale.tile(pos.getX());
		int z = Scale.tile(pos.getZ());
		SimHost host = SimHost.active();

		// Once a drill has been near, the sim counts.
		if (host != null && host.sync().dugOne(level, pos.getY() + 1, x, z)) {
			return;
		}

		// Else the blocks do, in steps: one goes down so seldom that on the whole it comes out right.
		if (level.getRandom().nextDouble() < FieldBlock.chance(state, Lode.left(level, pos.getY() + 1, x, z))) {
			for (int k = 0; k < Lode.BLOCKS; k++) {
				BlockPos p = Lode.block(x, z, k, pos.getY());
				BlockState s = level.getBlockState(p);

				if (s.getBlock() == state.getBlock()) {
					level.setBlock(p, FieldBlock.poorer(s), Block.UPDATE_CLIENTS);
				}
			}
		}
	}
}
