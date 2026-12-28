package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderEvents;
import net.fabricmc.fabric.api.event.Event;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import net.minecraft.client.InactivityFpsLimit;
import net.minecraft.client.Minecraft;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.Difficulty;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.LevelSettings;
import net.minecraft.world.level.WorldDataConfiguration;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;

/**
 * What a save costs whoever plays, in the game as a player has it:
 * {@code ./gradlew runSaves -Pworld=<file.tps>}. It looks at the base from above, where
 * thousands of belts are in view, and saves as the game does by itself every five
 * minutes: how long frames take, how long the belts stand still and how far they jump
 * afterwards, and for how long the server does nothing else. All the while it measures how evenly the
 * server ticks, and how long it waits for the core when it asks for a chunk.
 */
public final class SaveCost implements ClientModInitializer {
	private static final int SAVES = 12;
	/** Game ticks from one save to the next. */
	private static final int BETWEEN = 60;
	private static final double STEP = 1e9 / 60;

	private final String world = System.getProperty("throughput.saves");
	private final List<Runnable> steps = new ArrayList<>();
	private int step;
	private int wait;
	private boolean still;

	/** Since the start of a stretch: the longest frames, and the frames themselves. */
	private final long[] frames = new long[1 << 16];
	private int count;
	private long last;
	private double drawn;
	/** When the belts were last seen to move, and the longest they were not. */
	private long moved;
	private long stood;
	/** The furthest they went in a frame beyond what its time accounts for, in steps. */
	private double jumped;

	/** In milliseconds, a save each: all the server did for it, and what of that was the factory's. */
	private final List<double[]> server = new ArrayList<>();
	private long factory;

	/** On the server thread, in milliseconds: from each tick to the next, and what a chunk takes. */
	private final List<Double> ticks = new ArrayList<>();
	private final List<Double> chunks = new ArrayList<>();
	private long ticked;

	@Override
	public void onInitializeClient() {
		if (this.world == null) {
			return;
		}

		// After the mod's own.
		LevelRenderEvents.COLLECT_SUBMITS.addPhaseOrdering(Event.DEFAULT_PHASE, Throughput.id("saves"));
		LevelRenderEvents.COLLECT_SUBMITS.register(Throughput.id("saves"), c -> frame());
		ServerLifecycleEvents.AFTER_SAVE.addPhaseOrdering(Throughput.id("before"), Event.DEFAULT_PHASE);
		ServerLifecycleEvents.AFTER_SAVE.addPhaseOrdering(Event.DEFAULT_PHASE, Throughput.id("after"));
		ServerLifecycleEvents.AFTER_SAVE.register(Throughput.id("before"), (s, flush, force) -> this.factory = System.nanoTime());
		ServerLifecycleEvents.AFTER_SAVE.register(Throughput.id("after"), (s, flush, force) -> this.factory = System.nanoTime() - this.factory);
		ServerTickEvents.START_SERVER_TICK.register(this::serverTick);
		ClientTickEvents.END_CLIENT_TICK.register(this::tick);
	}

	private void serverTick(MinecraftServer s) {
		SimHost host = SimHost.active();
		long now = System.nanoTime();

		if (host == null) {
			return;
		}

		// In the middle of the base, another each time.
		host.read(0, -6 + s.getTickCount() % 8, -10 + s.getTickCount() / 8 % 8);
		long read = System.nanoTime() - now;

		synchronized (this.server) {
			if (this.ticked != 0) {
				this.ticks.add((now - this.ticked) / 1e6);
			}

			this.chunks.add(read / 1e6);
			this.ticked = now;
		}
	}

	private void plan(Minecraft mc) {
		this.steps.add(() -> open(mc));
		this.steps.add(() -> {
			command(mc, "throughput open " + this.world);
			this.wait = 100;
		});
		this.steps.add(() -> {
			command(mc, String.format(Locale.ROOT, "execute in throughput:surface_0 run teleport @a %.1f %.1f %.1f 180 35", Scale.blocks(-190), Surfaces.PART_Y + 45.0, Scale.blocks(-300)));
			this.wait = 300;
			this.still = true;
		});

		for (String what : new String[] {"without a save", "with saves", "without a save again", "with saves again"}) {
			boolean saves = what.startsWith("with ");
			this.steps.add(() -> {
				begin();
				this.wait = saves ? 0 : SAVES * BETWEEN;
			});

			for (int i = 0; i < SAVES && saves; i++) {
				this.steps.add(() -> {
					save(mc.getSingleplayerServer());
					this.wait = BETWEEN;
				});
			}

			this.steps.add(() -> report(what));
		}

		// Leaving while a save is on its way.
		this.steps.add(() -> {
			save(mc.getSingleplayerServer());
			mc.stop();
		});
	}

	private void save(MinecraftServer s) {
		s.execute(() -> {
			long start = System.nanoTime();
			s.saveEverything(true, false, false);
			long all = System.nanoTime() - start;

			synchronized (this.server) {
				this.server.add(new double[] {all / 1e6, this.factory / 1e6});
			}
		});
	}

	private void tick(Minecraft mc) {
		if (this.steps.isEmpty()) {
			plan(mc);
		}

		if (this.wait > 0) {
			this.wait--;
		} else if (this.still && !mc.levelRenderer.hasRenderedAllSections()) {
			this.wait = 10;
		} else if (this.step < this.steps.size() && (this.step == 0 ? mc.gui.overlay() == null : mc.player != null && mc.getSingleplayerServer() != null)) {
			this.still = false;
			this.steps.get(this.step++).run();
		}
	}

	private static void open(Minecraft mc) {
		mc.options.pauseOnLostFocus = false;
		mc.options.renderDistance().set(32);
		mc.options.enableVsync().set(false);
		mc.options.framerateLimit().set(120);
		mc.options.inactivityFpsLimit().set(InactivityFpsLimit.MINIMIZED);
		mc.createWorldOpenFlows().createFreshLevel("saves-" + System.currentTimeMillis(),
				new LevelSettings("saves", GameType.SPECTATOR, new LevelSettings.DifficultySettings(Difficulty.PEACEFUL, false, false), true, WorldDataConfiguration.DEFAULT),
				new WorldOptions(1, false, false), WorldPresets::createNormalWorldDimensions, mc.gui.screen());
	}

	private void begin() {
		this.count = 0;
		this.last = 0;
		this.stood = 0;
		this.jumped = 0;

		synchronized (this.server) {
			this.server.clear();
			this.ticks.clear();
			this.chunks.clear();
			this.ticked = 0;
		}
	}

	private void frame() {
		long now = System.nanoTime();
		double shown = DynamicRenderer.INSTANCE.drawnTick();

		if (this.last != 0 && this.count < this.frames.length) {
			this.frames[this.count++] = now - this.last;
			this.jumped = Math.max(this.jumped, shown - this.drawn - (now - this.last) / STEP);
		}

		if (this.last == 0 || shown > this.drawn) {
			this.moved = now;
		}

		this.stood = Math.max(this.stood, now - this.moved);
		this.drawn = shown;
		this.last = now;
	}

	private void report(String what) {
		double[] f = Arrays.stream(this.frames, 0, this.count).sorted().mapToDouble(t -> t / 1e6).toArray();
		log("%-22s %5d frames: middle %.1f ms, one in a hundred %.1f, longest %.1f; belts stood still for %.0f ms at most and jumped by %.1f steps at most; a tick of the core %.2f ms; %d MB",
				what, this.count, f[f.length / 2], f[f.length * 99 / 100], f[f.length - 1], this.stood / 1e6, this.jumped,
				SimHost.active().stats().avgTickNanos() / 1e6, memory());

		synchronized (this.server) {
			for (int k = 0; k < 2 && !this.server.isEmpty(); k++) {
				int part = k;
				double[] t = this.server.stream().mapToDouble(s -> s[part]).sorted().toArray();
				log("%-22s the server stood still for %.0f ms at best, %.0f in the middle, %.0f at worst, of %d saves%s", what, t[0], t[t.length / 2], t[t.length - 1], t.length,
						k == 0 ? "" : ": the factory's part of it");
			}

			spread(what, "from one tick of the server to the next", this.ticks);
			spread(what, "for a chunk of the core", this.chunks);
		}
	}

	private static void spread(String what, String of, List<Double> all) {
		double[] t = all.stream().mapToDouble(Double::doubleValue).sorted().toArray();
		log("%-22s %s: %.2f ms in the middle, one in a hundred %.2f, %.2f at worst, of %d", what, of, t[t.length / 2], t[t.length * 99 / 100], t[t.length - 1], t.length);
	}

	/** What the whole process holds, the core included. */
	private static long memory() {
		try {
			Process p = new ProcessBuilder("ps", "-o", "rss=", "-p", String.valueOf(ProcessHandle.current().pid())).start();
			return Long.parseLong(new String(p.getInputStream().readAllBytes()).strip()) >> 10;
		} catch (IOException e) {
			return 0;
		}
	}

	private static void command(Minecraft mc, String command) {
		MinecraftServer server = mc.getSingleplayerServer();
		server.execute(() -> server.getCommands().performPrefixedCommand(server.createCommandSourceStack().withSuppressedOutput(), command));
	}

	private static void log(String format, Object... args) {
		Throughput.LOG.info("SAVES " + String.format(Locale.ROOT, format, args));
	}
}
