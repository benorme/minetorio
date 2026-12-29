package dev.throughput.client.screen;

import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import java.util.function.DoubleSupplier;
import java.util.function.ToDoubleBiFunction;

/**
 * How far a machine is in this very picture: the core's last word on it, and what
 * the machine has done since at the speed it had then. A job that is over stays
 * full until the core says what came of it, so does the bar of what comes free,
 * and a machine that stands does not move.
 */
public final class Running {
	/** For how many ticks the last word is trusted. */
	private static final double LONGEST = 20;

	private Running() {
	}

	/** The share of a job done between the last word and {@code now}, in {@link SimClient#simTime ticks of the core}. */
	private static double since(EntityDetail d, double now) {
		long tick = d.fact(Layout.FACT_TICK, -1);
		boolean works = d.status() == Layout.STATUS_WORKING || d.status() == Layout.STATUS_LOW_POWER;

		if (!works || tick < 0 || d.craftLen() <= 0) {
			return 0;
		}

		double done = Math.clamp(now - tick, 0, LONGEST) * (1 << 20) / d.craftLen() * d.clockRate() / 65535;
		return Math.min(done, 1 - d.progress() / 65535.0);
	}

	/** The current job, from 0 to 1. */
	public static double job(EntityDetail d, double now) {
		return d.progress() / 65535.0 + since(d, now);
	}

	/**
	 * What the machine's productivity has gathered for something free, from 0 to 1. It may fill many times within one job.
	 * Full, it waits for the core's word: the free piece is there in the picture in which the bar empties, not before and not after.
	 */
	public static double bonus(EntityDetail d, double now) {
		return Math.min(1, d.bonusProgress() / 10000.0 + since(d, now) * d.fact(Layout.FACT_PRODUCTIVITY, 0) / 65536);
	}

	/** One of the two for a bar, which asks in every picture. {@link SimScreen} is laid out anew with every word of the core, so the bar is never ahead of the numbers beside it. */
	static DoubleSupplier of(EntityDetail d, ToDoubleBiFunction<EntityDetail, Double> what) {
		return () -> {
			SimClient sim = ThroughputClient.sim();
			return what.applyAsDouble(d, sim == null ? 0 : sim.simTime());
		};
	}
}
