package dev.throughput.world;

import dev.throughput.Throughput;
import net.minecraft.core.BlockPos;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.ClipContext;
import net.minecraft.world.level.Level;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import net.minecraft.world.phys.Vec3;
import org.jspecify.annotations.Nullable;

/**
 * How far a player reaches. Machines are twice the size of blocks, so an arm's length is measured
 * in tiles for them, whatever is in hand and in every world; the game's own blocks stay as far off
 * as the game has them. The same on both sides, so that nothing is offered that would be refused.
 */
public final class Reach {
	/** One reaches so many times as far to machines as an arm is long: a factory is wide. The owner's wish 36. */
	private static final double LONGER = 1.5;

	private Reach() {
	}

	/** To machines, and to where one is built, in blocks. */
	public static double far(Player player) {
		return player.blockInteractionRange() * Scale.BLOCKS_PER_TILE * LONGER;
	}

	/** Whether a block is a machine's and within reach as such; {@code more} as in the game's own question. */
	public static boolean machine(Player player, BlockPos pos, double more) {
		double far = far(player) + more;
		return new AABB(pos).distanceToSqr(player.getEyePosition()) < far * far && player.level().isLoaded(pos) && player.level().getBlockState(pos).is(Throughput.PART);
	}

	/** The first block looked at as far off as machines are reached; a miss if there is none. */
	public static BlockHitResult first(Player player, Entity eye, float partial) {
		Vec3 from = eye.getEyePosition(partial);
		Vec3 to = from.add(eye.getViewVector(partial).scale(far(player)));
		return player.level().clip(new ClipContext(from, to, ClipContext.Block.OUTLINE, ClipContext.Fluid.NONE, eye));
	}

	/** The machine looked at past where the game's own reach ends, or null if there is none or something stands before it. */
	public static @Nullable BlockHitResult beyond(Player player, Entity eye, float partial) {
		BlockHitResult hit = first(player, eye, partial);
		return hit.getType() == HitResult.Type.BLOCK && player.level().getBlockState(hit.getBlockPos()).is(Throughput.PART) ? hit : null;
	}

	/**
	 * Whether a click is on a machine further off than the game's reach, but not for the machine: somebody crouching puts a block of the game's
	 * against it. As the game has it, the player's side goes by the point clicked, the server by the block and a block more.
	 */
	public static boolean tooFar(Player player, Level level, InteractionHand hand, BlockHitResult hit) {
		ItemStack stack = player.getItemInHand(hand);

		if (!player.isSecondaryUseActive() || stack.isEmpty() || stack.is(Throughput.ITEM) || !level.getBlockState(hit.getBlockPos()).is(Throughput.PART)) {
			return false;
		}

		Vec3 eye = player.getEyePosition();
		double near = player.blockInteractionRange() + (level.isClientSide() ? 0 : 1);
		return (level.isClientSide() ? hit.getLocation().distanceToSqr(eye) : new AABB(hit.getBlockPos()).distanceToSqr(eye)) >= near * near;
	}
}
