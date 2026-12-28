package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.ThroughputClient;
import dev.throughput.world.LayerGenerator;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.minecraft.client.Minecraft;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.Difficulty;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.LevelSettings;
import net.minecraft.world.level.WorldDataConfiguration;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;

/**
 * How long a view of the base takes to appear in the game as a player has it:
 * {@code ./gradlew runTimes -Pworld=<file.tps>}. The game tests cannot tell: they
 * hold server and client in step, and the server makes chunks only in what is left
 * of a tick, so there it is the waiting that is measured.
 */
public final class LoadTimes implements ClientModInitializer {
	/** Where to stand, in tiles: over the base, over wild land, and over the base again, which then comes from the disk. */
	private static final int[][] VIEWS = {{-190, -300}, {-1300, -300}, {-190, -300}};
	private static final int DISTANCE = 32;
	/** Seconds without anything left to draw until a view counts as drawn. */
	private static final double STILL = 1;
	private static final int HEIGHT = 45;

	private final ThreadMXBean threads = ManagementFactory.getThreadMXBean();
	private final String world = System.getProperty("throughput.times");
	private int step = -2;
	private int wait;
	private long start;
	private double here;
	private double drawn;
	private double next;
	private long made;
	private long nanos;
	private Map<String, Long> cpu = Map.of();

	@Override
	public void onInitializeClient() {
		if (this.world != null) {
			ClientTickEvents.END_CLIENT_TICK.register(this::tick);
		}
	}

	private void tick(Minecraft mc) {
		if (this.wait > 0) {
			this.wait--;
		} else if (this.step == -2) {
			if (mc.gui.overlay() == null) {
				mc.options.pauseOnLostFocus = false;
				mc.options.renderDistance().set(DISTANCE);
				mc.options.enableVsync().set(false);
				mc.options.framerateLimit().set(120);
				this.step++;
				mc.createWorldOpenFlows().createFreshLevel("times-" + System.currentTimeMillis(),
						new LevelSettings("times", GameType.SPECTATOR, new LevelSettings.DifficultySettings(Difficulty.PEACEFUL, false, false), true, WorldDataConfiguration.DEFAULT),
						new WorldOptions(1, false, false), WorldPresets::createNormalWorldDimensions, mc.gui.screen());
			}
		} else if (this.step == -1) {
			if (mc.player != null && mc.getSingleplayerServer() != null) {
				command(mc, "throughput open " + this.world);
				this.wait = 100;
				this.step++;
			}
		} else if (this.start == 0) {
			if (this.step == VIEWS.length) {
				mc.stop();
				this.step++;
			} else if (this.step < VIEWS.length) {
				leave(mc);
			}
		} else {
			look(mc);
		}
	}

	private void leave(Minecraft mc) {
		int[] v = VIEWS[this.step];
		this.made = LayerGenerator.CHUNKS.sum();
		this.nanos = LayerGenerator.NANOS.sum();
		this.cpu = cpu();
		this.here = 0;
		this.drawn = 0;
		this.next = 0;
		this.start = System.nanoTime();
		command(mc, String.format(Locale.ROOT, "execute in throughput:surface_0 run teleport @a %.1f %d %.1f 180 35", Scale.blocks(v[0]), Surfaces.PART_Y + HEIGHT, Scale.blocks(v[1])));
		this.wait = 5;
	}

	private void look(Minecraft mc) {
		int have = 0;
		int want = 0;
		int cx = Scale.block(VIEWS[this.step][0]) >> 4;
		int cz = Scale.block(VIEWS[this.step][1]) >> 4;

		for (int z = -DISTANCE; z <= DISTANCE; z++) {
			for (int x = -DISTANCE; x <= DISTANCE; x++) {
				if (x * x + z * z <= DISTANCE * DISTANCE) {
					want++;
					have += mc.level.getChunkSource().hasChunk(cx + x, cz + z) ? 1 : 0;
				}
			}
		}

		double now = (System.nanoTime() - this.start) / 1e9;
		boolean all = Surfaces.of(mc.level) == 0 && ThroughputClient.view(mc.level) != null && have == want;

		if (now > this.next) {
			this.next += 2;
			log("view %d: %.1f s, %d of %d chunks", this.step, now, have, want);
		}

		if (all && this.here == 0) {
			this.here = now;
		}

		// What has just come is not in the queue yet, so an empty queue means something only once it stays empty.
		if (!all || !mc.levelRenderer.hasRenderedAllSections()) {
			this.drawn = 0;
		} else if (this.drawn == 0) {
			this.drawn = now;
		}

		if (now > 120 || this.drawn > 0 && now > this.drawn + STILL) {
			long chunks = LayerGenerator.CHUNKS.sum() - this.made;
			Runtime r = Runtime.getRuntime();
			log("view %d: %d chunks here after %.2f s, all drawn after %.2f s; %d laid, %.3f ms each", this.step, have, this.here, this.drawn, chunks,
					chunks == 0 ? 0 : (LayerGenerator.NANOS.sum() - this.nanos) / 1e6 / chunks);
			StringBuilder s = new StringBuilder();
			cpu().forEach((name, t) -> {
				double used = (t - this.cpu.getOrDefault(name, 0L)) / 1e9;

				if (used > 0.2) {
					s.append(String.format(Locale.ROOT, " %s %.2f", name, used));
				}
			});
			log("view %d: seconds of processor:%s; heap %d MB", this.step, s, (r.totalMemory() - r.freeMemory()) >> 20);
			this.start = 0;
			this.step++;
			this.wait = 60;
		}
	}

	/** What each kind of thread has used so far. */
	private Map<String, Long> cpu() {
		Map<String, Long> sum = new TreeMap<>();

		for (ThreadInfo t : this.threads.getThreadInfo(this.threads.getAllThreadIds())) {
			if (t != null) {
				sum.merge(t.getThreadName().replaceAll("\\d+", "#").replace(' ', '-'), Math.max(0, this.threads.getThreadCpuTime(t.getThreadId())), Long::sum);
			}
		}

		return sum;
	}

	private static void command(Minecraft mc, String command) {
		MinecraftServer server = mc.getSingleplayerServer();
		server.execute(() -> server.getCommands().performPrefixedCommand(server.createCommandSourceStack(), command));
	}

	private static void log(String format, Object... args) {
		Throughput.LOG.info("TIMES " + String.format(Locale.ROOT, format, args));
	}
}
