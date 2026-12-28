package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Land;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.Exchange;
import dev.throughput.sim.SimHost;
import java.util.List;
import java.util.function.BiPredicate;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Digging a field of ore by hand. The block gives a piece and stays, and its tile has one unit
 * less; when that was the last, all of the tile becomes the bare ground. So a field is used up
 * by mining alone. Who builds in Creative clears the ground instead: there a block goes at once.
 */
public final class Dig {
	/** Ticks a bare hand takes for a piece of what lies on the sim's own land. */
	private static final float PIECE = 40;
	/** Whether a client sees ore on this ground that a hand can dig. */
	public static BiPredicate<Level, BlockPos> seen = (level, pos) -> false;

	private Dig() {
	}

	/** How much of a piece of ore a player digs there in a tick, or -1 where none lies and the block is dug as any other. */
	public static float progress(Player player, BlockPos pos) {
		Level level = player.level();
		boolean ore = !player.preventsBlockDrops() && (level instanceof ServerLevel s ? lies(s, pos) : seen.test(level, pos));
		return ore ? player.getDestroySpeed(Blocks.STONE.defaultBlockState()) / PIECE : -1;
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

	/** What was dug goes to who dug it, and sounds as if picked up. */
	static void bag(ServerPlayer player, ItemStack stack) {
		Throughput.give(player, stack, stack.getCount());
		player.level().playSound(null, player.getX(), player.getY(), player.getZ(), SoundEvents.ITEM_PICKUP, SoundSource.PLAYERS, 0.2F, 1.4F + player.getRandom().nextFloat() * 0.6F);
	}

	/** Whether hands can get anything out of it: not out of a well, nor where it takes acid or is no thing one can hold. */
	public static boolean byHand(Protos.ResourceProto ore) {
		return ore.item() >= 0 && !ore.infinite() && !ore.name().equals(Land.Ore.URANIUM.resource);
	}

	/** Whether ore that can be dug by hand lies on a block of ground of the sim's own land. */
	private static boolean lies(ServerLevel level, BlockPos pos) {
		SimHost host = SimHost.active();
		int surface = Surfaces.of(level);

		if (host == null || surface < 0 || pos.getY() != Surfaces.PART_Y - 1) {
			return false;
		}

		int x = Scale.tile(pos.getX());
		int z = Scale.tile(pos.getZ());
		int ore = host.chunk(surface, x >> 5, z >> 5).ore()[ChunkData.index(x, z)];
		return ore > 0 && byHand(host.protos().resources.get(ore - 1));
	}

	/** Digs a piece of what lies on the sim's own land, if any does. The ground stays, whatever it is made of, and so does the ore until its tile is used up. */
	public static boolean lying(ServerLevel level, ServerPlayer player, BlockPos pos) {
		if (!lies(level, pos)) {
			return false;
		}

		SimHost host = SimHost.active();
		int surface = Surfaces.of(level);
		int x = Scale.tile(pos.getX());
		int z = Scale.tile(pos.getZ());

		for (ChunkData.Ore o : host.read(surface, x >> 5, z >> 5).data().ore) {
			if (o.tile() == ChunkData.index(x, z)) {
				host.tell(Action.setOre(surface, List.of(new Action.OreTile(x, z, o.resource(), o.amount() - 1))));
				bag(player, Exchange.one(host.protos(), host.protos().resources.get(o.resource()).item(), host.protos().baseQuality, level));
				player.causeFoodExhaustion(0.005F);
			}
		}

		return true;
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
