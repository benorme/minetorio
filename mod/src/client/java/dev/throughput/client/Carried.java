package dev.throughput.client;

import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.BeltRide;
import dev.throughput.world.Scale;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.core.BlockPos;
import net.minecraft.world.entity.MoverType;
import net.minecraft.world.phys.Vec3;

/**
 * Belts take the player along. A player moves on their own computer in this game, and the
 * server only looks at where they say they are, so it is done here, as a part of their own
 * step: nothing pulls them back, and with a slow connection it is as smooth.
 */
public final class Carried {
	/** Sim ticks to one of the game's. */
	private static final double PACE = 3;
	/** So many ticks at most the game makes up for in one frame that took long. */
	private static final int CAUGHT_UP = 10;
	/** Ticks at a time: at the fastest belt an eighth of a tile, so that no bend is cut. */
	private static final double STEP = 1;
	private static double last = Double.NaN;
	private static double pace = PACE;
	/** How far they were carried in this tick, by belts and trains. */
	private static double east;
	private static double south;

	private Carried() {
	}

	/** Before any of it. */
	public static void begin() {
		east = south = 0;
	}

	/** What the player was carried east in this tick, which the game would take for walking: legs would run and the body turn. */
	public static double east() {
		return east;
	}

	public static double south() {
		return south;
	}

	/** After the player's own step, within their tick. */
	public static void tick(LocalPlayer player) {
		ThroughputClient.View view = ThroughputClient.view(player.level());

		if (view == null) {
			return;
		}

		double ticks = ticks(view.sim().simTime());

		if (ticks <= 0 || !player.onGround() || player.isPassenger() || player.isSpectator() || player.getAbilities().flying) {
			return;
		}

		double[] at = {player.getX() / Scale.BLOCKS_PER_TILE, player.getZ() / Scale.BLOCKS_PER_TILE};

		for (double left = ticks; left > 0 && step(view, player, at, Math.min(left, STEP)); left -= STEP) {
			// Each asks anew what it is on.
		}

		Vec3 way = new Vec3(Scale.blocks(at[0]) - player.getX(), 0, Scale.blocks(at[1]) - player.getZ());

		if (way.horizontalDistanceSqr() < 1e-8) {
			return;
		}

		move(player, way);
	}

	/** Moved, but not walking: what follows from a step of their own stays as it was. */
	static void move(LocalPlayer player, Vec3 way) {
		Vec3 own = player.getDeltaMovement();
		boolean ground = player.onGround();
		boolean against = player.horizontalCollision;
		float walked = player.moveDist;
		player.moveDist = -Float.MAX_VALUE;
		double x = player.getX();
		double z = player.getZ();
		player.move(MoverType.SELF, way);
		east += player.getX() - x;
		south += player.getZ() - z;
		player.moveDist = walked;
		player.horizontalCollision = against;
		player.setDeltaMovement(own);
		player.setOnGround(ground);
	}

	private static boolean step(ThroughputClient.View view, LocalPlayer player, double[] at, double ticks) {
		BlockPos under = BlockPos.containing(Scale.blocks(at[0]), player.getY() - 0.1, Scale.blocks(at[1]));

		if (!player.level().getBlockState(under).is(Throughput.PART)) {
			return false;
		}

		ChunkData.Entity e = ThroughputClient.entity(player.level(), under);
		Protos.EntityProto p = e == null ? null : view.sim().entity(e.proto());

		if (p == null || !BeltRide.carries(p) || held(view, e)) {
			return false;
		}

		BeltRide.carry(at, e, p, ticks);
		return true;
	}

	/** Whether a circuit holds it still. Nothing announces that, so the piece itself is asked. */
	private static boolean held(ThroughputClient.View view, ChunkData.Entity e) {
		EntityDetail d = view.sim().detail(e.id());
		return ((d == null ? e.shape() : d.entity().shape()) & Layout.SHAPE_STOPPED) != 0;
	}

	/**
	 * How far the sim has come since the last of these. The game's ticks fall on frames and so
	 * come unevenly, but are drawn as if they were even: the usual pace is kept to exactly, and only
	 * a sim that is slower is followed. A late tick brings the sim a long way on and those that make up
	 * for it hardly any, so the late one has to count in full, or the ride would seem slow after it.
	 */
	static double ticks(double now) {
		double since = now - last;
		last = now;

		// A clock that is held does not move at all. One that was set back has only given up time it had
		// lost, all at once: whoever stopped for that would jerk.
		if (Double.isNaN(since) || since == 0) {
			return 0;
		}

		pace += (Math.clamp(since, 0, CAUGHT_UP * PACE) - pace) / 16;
		return pace > PACE * 5 / 6 ? PACE : pace;
	}
}
