package dev.throughput.sim;

import dev.throughput.Throughput;
import dev.throughput.nat.Protos;
import dev.throughput.world.Surfaces;
import net.minecraft.core.Holder;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.clock.ServerClockManager;
import net.minecraft.world.clock.WorldClock;
import org.jspecify.annotations.Nullable;

/**
 * Keeps the sky of every surface at the core's time of day, so that the sun is
 * where the solar panels think it is. Each surface has a clock of its own, which
 * runs by itself at the right speed; it is only set when it has drifted, after
 * the core had to drop time.
 */
final class Clocks {
	/** Of the clocks: ticks to a day, and which of them is noon. */
	private static final int DAY = 24_000;
	private static final int NOON = 6_000;
	private static final int PHASES = 1 << 24;
	/** Ticks of the core to one of the game's. */
	private static final int STEPS = 3;
	/** How far a clock may be off: a hundredth of a day. */
	private static final int SLACK = DAY / 100;

	private final ServerClockManager clocks;
	private final Holder<WorldClock>[] of;

	@SuppressWarnings("unchecked")
	Clocks(MinecraftServer server) {
		this.clocks = server.clockManager();
		this.of = new Holder[Surfaces.POOL];

		for (int i = 0; i < this.of.length; i++) {
			this.of[i] = server.registryAccess().lookupOrThrow(Registries.WORLD_CLOCK)
					.getOrThrow(ResourceKey.create(Registries.WORLD_CLOCK, Throughput.id("surface_" + i)));
		}
	}

	/** Where the clock should stand at a tick of the core. */
	static long at(Protos.SurfaceProto s, long now) {
		long phase = s.day() <= 0 ? Math.floorMod(s.phase(), PHASES) : (s.phase() + now % s.day() * PHASES / s.day()) % PHASES;
		return (NOON + phase * DAY / PHASES) % DAY;
	}

	/** Clock ticks to one of the game's. A clock that stands is paused: none may run at 0. */
	static float rate(Protos.SurfaceProto s) {
		return s.day() <= 0 ? 1 : (float) DAY * STEPS / s.day();
	}

	/** {@code force} sets the speed as well, for when a world has been opened. */
	void set(Protos protos, long now, boolean force) {
		for (int i = 0; i < Math.min(this.of.length, protos.surfaces.size()); i++) {
			Protos.SurfaceProto s = protos.surfaces.get(i);
			ServerClockManager.ServerClockInstance is = this.clocks.getInstance(this.of[i]);
			long want = at(s, now);
			long off = Math.floorMod(want - is.totalTicks(), DAY);

			if (force) {
				if (is.rate() != rate(s)) {
					this.clocks.setRate(this.of[i], rate(s));
				}

				if (is.isPaused() != s.day() <= 0) {
					this.clocks.setPaused(this.of[i], s.day() <= 0);
				}
			}

			if (Math.min(off, DAY - off) > SLACK) {
				// Forward, so that the moon goes on with its month.
				this.clocks.setTotalTicks(this.of[i], is.totalTicks() + off);
			}
		}
	}
}
