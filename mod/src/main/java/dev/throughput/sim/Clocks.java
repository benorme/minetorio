package dev.throughput.sim;

import dev.throughput.Throughput;
import dev.throughput.nat.Protos;
import dev.throughput.world.Surfaces;
import net.minecraft.core.Holder;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import java.util.function.Consumer;
import net.minecraft.world.clock.ServerClockManager;
import net.minecraft.world.clock.WorldClock;
import net.minecraft.world.level.Level;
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

	private final MinecraftServer server;
	private final ServerClockManager clocks;
	private final Holder<WorldClock>[] of;

	@SuppressWarnings("unchecked")
	Clocks(MinecraftServer server) {
		this.server = server;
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

	/** Of the day as Minecraft has it: when the sun begins to go down and is gone, begins to come and is there. */
	private static final Action.Day EARTH = new Action.Day(0, DAY * STEPS, PHASES / 4, PHASES * 8 / 25, PHASES * 17 / 25, PHASES * 3 / 4, 1 << 16);
	/** What the core has been told of the sheets, which it has no table of: by surface, null if nothing yet. */
	private final Protos.@Nullable SurfaceProto[] told = new Protos.SurfaceProto[Surfaces.MOST];

	/** The end has light from its sky, and even a clock, but no sun. */
	private static boolean sun(ServerLevel level) {
		return level.dimensionType().hasSkyLight() && level.dimension() != Level.END;
	}

	/** In ordinary worlds it is the other way round: Minecraft's sun leads, and the core is told when it is off. */
	void follow(Protos protos, long now, Consumer<Action> tell) {
		for (int i = 0; i < Math.min(Surfaces.MOST, protos.surfaces.size()); i++) {
			Surfaces.Sheet sheet = Surfaces.sheet(i);
			ServerLevel level = sheet == null ? null : this.server.getLevel(sheet.dimension());

			if (level == null) {
				continue;
			}

			boolean stands = !level.dimensionType().hasSkyLight() || level.dimensionType().defaultClock().map(c -> this.clocks.getInstance(c).isPaused()).orElse(true);
			long want = Math.floorMod(level.getDefaultClockTime(), DAY);
			Protos.SurfaceProto s = this.told[i];
			long off = s == null ? DAY : Math.floorMod(want - at(s, now), DAY);

			if (s != null && s.day() <= 0 == stands && Math.min(off, DAY - off) <= SLACK) {
				continue;
			}

			long phase = Math.floorMod(want - NOON, DAY) * PHASES / DAY;
			int length = stands ? 0 : EARTH.length();
			int first = (int) Math.floorMod(stands ? phase : phase - now % length * PHASES / length, PHASES);
			this.told[i] = new Protos.SurfaceProto(sheet.toString(), 0, 0, first, length);
			tell.accept(Action.setDay(i, new Action.Day(first, length, EARTH.dusk(), EARTH.evening(), EARTH.morning(), EARTH.dawn(),
					sun(level) ? EARTH.strength() : 0)));
		}
	}

	/** {@code force} sets the speed as well, for when a world has been opened. */
	void set(Protos protos, long now, boolean force) {
		for (int i = 0; i < Math.min(this.of.length, protos.surfaces.size()); i++) {
			Protos.SurfaceProto s = protos.surfaces.get(i);

			if (Surfaces.sheet(i) != null) {
				continue;
			}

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
