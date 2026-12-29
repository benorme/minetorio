package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.nat.SectionFrame;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Gallery;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.client.InactivityFpsLimit;
import org.jspecify.annotations.Nullable;

/**
 * Photographs a real factory given with {@code -Pplaces=}: for each kind of place, the spot with the most of
 * what makes it one, from above, from close by and from where a player's eyes are. {@code -Pwhich=} picks some.
 * {@code yard} is not in the factory: the machines of the gallery that give off smoke, steam, dust or sparks, all of them at work.
 * {@code -Pplaces=none} photographs just that.
 * {@code -Pat=<name>,<surface>,<x>,<z>;...} says where a place is, for the most of a kind need not be at work.
 */
public final class PlacesTour implements FabricClientGameTest {
	/** Side of the squares that are compared, in tiles, and how far out they are looked for, in sim chunks. */
	private static final int SQUARE = 16;
	private static final int REACH = 60;
	private static final double EYES = 1.62;
	/** Pictures of a film, if one is wanted. */
	private static final int FILM = Integer.getInteger("throughput.test.film", 0);
	/** How often smoke and the like are drawn over themselves, by turns. The game draws them once; what that costs is a sixteenth of what the last adds. */
	private static final int[] TIMES = {0, 1, 17};

	/** The first whole block that is at least one above the chimney of these. */
	private static final Map<String, Integer> CHIMNEYS = Map.of("boiler", 8, "steam-engine", 8, "steam-turbine", 6, "stone-furnace", 6);

	/** What makes a place: prototype to weight. */
	private static final Map<String, Map<String, Integer>> PLACES = new LinkedHashMap<>();

	private static void place(String name, String... of) {
		Map<String, Integer> m = new HashMap<>();

		for (String s : of) {
			String[] w = s.split(":");
			m.put(w[0], w.length > 1 ? Integer.parseInt(w[1]) : 1);
		}

		PLACES.put(name, m);
	}

	static {
		place("smelting-early", "stone-furnace:3", "steel-furnace:3", "burner-inserter");
		place("smelting", "electric-furnace");
		place("main-belt", "splitter:2", "fast-splitter:2", "express-splitter:2", "turbo-splitter:2");
		place("undergrounds", "underground-belt", "fast-underground-belt", "express-underground-belt", "turbo-underground-belt");
		place("refinery", "oil-refinery:4", "chemical-plant", "storage-tank");
		place("chemistry", "chemical-plant", "pipe", "pipe-to-ground");
		place("reactors", "nuclear-reactor:4", "heat-exchanger", "heat-pipe");
		place("turbines", "steam-turbine");
		place("steam", "steam-engine", "boiler:2", "offshore-pump:2");
		place("shore", "offshore-pump");
		place("platform-edge", "asteroid-collector");
		place("labs", "lab:2", "biolab:3");
		place("robots", "roboport", "requester-chest", "passive-provider-chest");
		place("ports", "roboport");
		place("wall", "stone-wall", "gun-turret:2", "laser-turret:2", "flamethrower-turret:2", "gate:4", "artillery-turret:3", "railgun-turret:3", "tesla-turret:3");
		place("gate", "gate");
		place("assembly", "assembling-machine-3", "beacon");
		place("assembly-early", "assembling-machine-1:2", "assembling-machine-2");
		place("solar", "solar-panel", "accumulator");
		place("mine", "electric-mining-drill", "big-mining-drill:2", "burner-mining-drill:2");
		place("oilfield", "pumpjack");
		place("silo", "rocket-silo:4", "cargo-landing-pad:4");
		place("circuits", "arithmetic-combinator", "decider-combinator", "selector-combinator", "constant-combinator", "power-switch:3", "small-lamp", "display-panel:3",
				"programmable-speaker:3");
		place("station", "train-stop:3", "rail-signal", "rail-chain-signal");
		place("raised-track", "rail-support");
		place("foundries", "foundry");
		place("recyclers", "recycler", "electromagnetic-plant");
		place("lightning", "lightning-rod", "lightning-collector:3");
		place("fusion", "fusion-reactor:3", "fusion-generator");
		place("cryogenics", "cryogenic-plant");
		place("biology", "biochamber", "agricultural-tower:2", "captive-biter-spawner:2");
		place("centrifuges", "centrifuge");
		place("platform-engines", "thruster");
		place("platform-hub", "space-platform-hub:3", "cargo-bay", "asteroid-collector:2", "crusher");
		place("defended-nest", "land-mine", "radar", "heating-tower");
	}

	/** A place found: tiles, and the thing at its middle. */
	private record Spot(int surface, int score, double x, double z, double eyeX, double eyeZ, String thing) {
	}

	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private PassTimer pass;
	private final Queue<int[]> fights = new ConcurrentLinkedQueue<>();

	@Override
	public void runTest(ClientGameTestContext context) {
		String factory = System.getProperty("throughput.test.places");

		if (factory == null) {
			return;
		}

		this.context = context;
		context.runOnClient(mc -> {
			mc.options.renderDistance().set(20);

			if (!mc.gui.hud.isHidden()) {
				mc.gui.hud.toggle();
			}

			mc.options.inactivityFpsLimit().set(InactivityFpsLimit.MINIMIZED);
			mc.options.enableVsync().set(false);
			mc.options.framerateLimit().set(260);
			this.pass = PassTimer.ofTheWorld();
		});

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			g.getServer().runCommand("gamemode spectator @a");

			// The yard needs no factory.
			if (factory.equals("none")) {
				g.getServer().runCommand("time set noon");
				g.getServer().runCommand("weather clear");
				yard();
				return;
			}

			g.getServer().runCommand("throughput open " + factory);
			g.getServer().runOnServer(s -> SimHost.active().addListener(this::fight));
			g.getServer().runCommand("time set noon");
			g.getServer().runCommand("weather clear");
			String which = System.getProperty("throughput.test.which", "");
			List<String> names = PLACES.keySet().stream().filter(n -> which.isEmpty() || List.of(which.split(",")).contains(n)).toList();
			Map<String, Spot> spots = g.getServer().computeOnServer(s -> find(names));
			List<String> all = new ArrayList<>(names);
			int on = -1;

			// Where creatures die is known only once some have.
			if (which.isEmpty() || List.of(which.split(",")).contains("attack")) {
				context.waitTicks(which.isEmpty() ? 0 : 400);
				all.add("attack");
			}

			for (String name : all) {
				Spot spot = name.equals("attack") ? g.getServer().computeOnServer(s -> fought()) : spots.get(name);

				if (spot == null) {
					Throughput.LOG.info("PLACE {}: none in this factory", name);
					continue;
				}

				Throughput.LOG.info("PLACE {}: {}", name, spot);

				if (spot.surface != on) {
					on = spot.surface;
					int surface = on;
					String to = g.getServer().computeOnServer(s -> SimHost.active().protos().surfaces.get(surface).name());
					g.getServer().runCommand("execute as @a run throughput goto " + to);
					context.waitFor(mc -> Surfaces.of(mc.level) == surface && ThroughputClient.view(mc.level) != null, 400);
				}

				if (name.equals("ports")) {
					ports(spot);
					continue;
				}

				look(spot, spot.x + 9, 14, spot.z + 17, spot.x, 0, spot.z - 1, 100);
				daylight();
				shot(name + "-above");
				smoke(name + "-above");
				look(spot, spot.x - 5, 4.5, spot.z + 7, spot.x, 1, spot.z, 20);
				shot(name + "-near");
				smoke(name + "-near");
				look(spot, spot.eyeX, EYES / Scale.BLOCKS_PER_TILE, spot.eyeZ, spot.x, 0.9, spot.z, 20);
				shot(name + "-eye");
				smoke(name + "-eye");

				if (name.equals("steam") || name.equals("turbines")) {
					afar(name, spot);
				}

				if (name.equals("station")) {
					train(spot);
				} else if (name.equals("main-belt")) {
					belts(spot);
				}
			}

			if (List.of(which.split(",")).contains("yard")) {
				yard();
				smoke("yard");
			}
		}
	}

	/** Waits for the sun where the factory has it set, though no longer than the short days of Vulcanus last. */
	private void daylight() {
		for (int i = 0; i < 95; i++) {
			long time = Math.floorMod(this.context.computeOnClient(mc -> mc.level.getDefaultClockTime()), 24_000L);

			if (time > 1000 && time < 10_000) {
				return;
			}

			this.context.waitTicks(20);
		}
	}

	private void yard() {
		this.game.getServer().runCommand("execute as @a run throughput gallery");
		this.context.waitFor(mc -> mc.level != null && mc.level.dimension() == Gallery.DIMENSION && ThroughputClient.sim() != null);

		for (ChunkData.Entity e : Gallery.get().entities) {
			Protos.EntityProto p = Gallery.get().protos.get(e.proto());

			if (e.dir() == 0 && p.name().equals("roboport")) {
				robots(Scale.blocks(e.x() / 256.0), Scale.blocks(e.z() / 256.0));
			}

			if (e.dir() != 0 || System.getProperty("throughput.test.which", "").equals("yard-robots")
					|| !this.context.computeOnClient(mc -> DynamicRenderer.INSTANCE.givesOff(p.name()))) {
				continue;
			}

			double back = Math.max(p.w(), p.h()) * 0.9 + 1;
			this.game.getServer().runCommand(String.format(Locale.ROOT, "execute in throughput:gallery run teleport @a %.3f %.3f %.3f 135 20", Scale.blocks(e.x() / 256.0 + back),
					Surfaces.PART_Y + Scale.blocks(back), Scale.blocks(e.z() / 256.0 + back)));
			this.context.waitTicks(40);
			shot("yard-" + p.name());

			if (CHIMNEYS.containsKey(p.name())) {
				plume(p.name(), Scale.blocks(e.x() / 256.0), Scale.blocks(e.z() / 256.0));
			}
		}
	}

	/** Plumes as somebody on the ground sees them from 10, 30 and 80 blocks, what each view costs, and then a film from 80 and one from above: {@code FILM} pictures each, two ticks apart. */
	private void afar(String name, Spot spot) {
		double dx = spot.eyeX - spot.x;
		double dz = spot.eyeZ - spot.z;
		double long_ = Math.max(0.1, Math.hypot(dx, dz));

		for (int blocks : new int[] {10, 30, 80}) {
			double tiles = blocks / (double) Scale.BLOCKS_PER_TILE / long_;
			look(spot, spot.x + dx * tiles, EYES / Scale.BLOCKS_PER_TILE, spot.z + dz * tiles, spot.x, blocks == 10 ? 5 : blocks / 8.0, spot.z, blocks == 80 ? 100 : 40);
			daylight();
			shot(name + "-" + blocks);
			smoke(name + "-" + blocks);
		}

		for (int i = 0; i < 2 * FILM; i++) {
			if (i == FILM) {
				look(spot, spot.x + 9, 24, spot.z + 34, spot.x, 5, spot.z - 1, 100);
				daylight();
			}

			this.context.waitTicks(2);
			shot(String.format(Locale.ROOT, "film-%s-%d-%03d", name, i / FILM, i % FILM));
		}
	}

	/**
	 * What roboports and the robots at them cost, from close by to far away: the middle of the times the main pass took on the graphics chip and the
	 * moving layer on the render thread, with robots that go in, charge and queue and with robots that only fly, by turns. The old roboport against
	 * the new is two runs.
	 */
	private void ports(Spot spot) {
		int all = this.game.getServer().computeOnServer(s -> {
			SimHost host = SimHost.active();
			int n = 0;

			for (int surface = 0; surface < host.protos().surfaces.size(); surface++) {
				for (int c = 0; c < (2 * REACH + 1) * (2 * REACH + 1); c++) {
					int cx = c % (2 * REACH + 1) - REACH;
					int cz = c / (2 * REACH + 1) - REACH;

					for (ChunkData.Entity e : host.chunk(surface, cx, cz).entities()) {
						Protos.EntityProto p = host.protos().entity(e.proto());
						n += p.name().equals("roboport") && e.minX(p) >> 5 == cx && e.minZ(p) >> 5 == cz ? 1 : 0;
					}
				}
			}

			return n;
		});
		Throughput.LOG.info("PLACE ports: {} roboports within {} chunks of the middle of all surfaces", all, REACH);
		double[][] views = {{5, 5, 7}, {12, 14, 20}, {30, 40, 45}, {60, 110, 90}};

		for (int v = 0; v < views.length; v++) {
			look(spot, spot.x + views[v][0], views[v][1], spot.z + views[v][2], spot.x, 0, spot.z, 100);
			daylight();
			double[][] chip = new double[2][0];
			double[][] thread = new double[2][0];
			int[] most = new int[3];

			for (int turn = 0; turn < 10; turn++) {
				int k = turn % 2;
				this.context.runOnClient(mc -> DynamicRenderer.INSTANCE.dock(k == 1));
				this.context.waitTicks(4);
				this.context.runOnClient(mc -> this.pass.clear());

				for (int i = 0; i < 20; i++) {
					this.context.waitTick();
					double last = this.context.computeOnClient(mc -> DynamicRenderer.INSTANCE.lastMillis());
					thread[k] = with(thread[k], last);
					int[] now = this.context.computeOnClient(mc -> DynamicRenderer.INSTANCE.robotCounts());
					Arrays.setAll(most, j -> Math.max(most[j], now[j]));
				}

				double[] took = this.context.computeOnClient(mc -> this.pass.sorted());
				chip[k] = with(chip[k], took);
			}

			shot("ports-" + v);

			for (int k = 0; k < 2; k++) {
				Throughput.LOG.info(String.format(Locale.ROOT, "PLACE ports from %.0f tiles up, robots %s: graphics chip %.3f ms in the middle of %d pictures and %.3f in the fastest tenth, render thread %.3f ms; at most %d robots, %d going in, %d arcs",
						views[v][1], k == 0 ? "only fly" : "go in, charge and queue", middle(chip[k]), chip[k].length, Arrays.stream(chip[k]).sorted().skip(chip[k].length / 10).findFirst().orElse(Double.NaN), middle(thread[k]), most[0], most[1], most[2]));
			}
		}

		// Its window with the picture of it, opened as a player opens it.
		this.game.getServer().runCommand("gamemode creative @a");
		look(spot, spot.x + 3, 1.5, spot.z + 4, spot.x, 1.2, spot.z, 6);

		try {
			this.context.waitFor(mc -> Interaction.target() != null, 40);
			this.context.getInput().pressKey(o -> o.keyUse);
			this.context.waitFor(mc -> mc.gui.screen() instanceof SimScreen, 100);
			this.context.waitTicks(20);
		} catch (AssertionError e) {
			Throughput.LOG.info("PLACE ports: its window did not open");
		}

		shot("ports-window");
		this.context.runOnClient(mc -> mc.gui.setScreen(null));
		this.game.getServer().runCommand("gamemode spectator @a");
	}

	/**
	 * What robots do at a roboport: from beside it and from above for the opening, and then one that charges from close by, across the room between it
	 * and the tower, from outside, from below and from above. One picture every five ticks, or as a film {@code FILM} of each, one a tick.
	 */
	private void robots(double x, double z) {
		// Of the last four x and z are off the coil, away from the tower and along its wall.
		double[][] eyes = {{10, 11, 10, 135, 24}, {6.5, 17, 6.5, 135, 52}, {0, 3.1, 3}, {2.6, 3.4, 1.4}, {1.2, 0.4, 2.2}, {0.9, 6.6, 0.5}};
		int[] most = new int[3];
		int many = FILM > 0 ? FILM : 60;

		for (int k = 0; k < eyes.length; k++) {
			double[] e = eyes[k];
			String to = "execute in throughput:gallery run teleport @a %.3f %.3f %.3f ";

			if (e.length > 3) {
				this.game.getServer().runCommand(String.format(Locale.ROOT, to + "%.1f %.1f", x + e[0], Surfaces.PART_Y + e[1], z + e[2], e[3], e[4]));
			} else {
				double[] coil = null;

				for (int i = 0; coil == null && i < 1600; i++) {
					this.context.waitTick();
					coil = this.context.computeOnClient(mc -> coil());
				}

				if (coil == null) {
					throw new AssertionError("no robot came to charge");
				}

				double dx = coil[0] - x;
				double dz = coil[1] - z;
				double d = Math.hypot(dx, dz);
				double atX = coil[0] + dx / d * e[0] - dz / d * e[2];
				double atZ = coil[1] + dz / d * e[0] + dx / d * e[2];
				this.game.getServer().runCommand(String.format(Locale.ROOT, to + "facing %.3f %.3f %.3f", atX, Surfaces.PART_Y + e[1], atZ, coil[0] - dx / d * 0.5,
						Surfaces.PART_Y + 4.1, coil[1] - dz / d * 0.5));
			}

			this.context.waitTicks(k < 2 ? 40 : 20);

			for (int i = 0; i < (k < 2 ? many : Math.min(many, 100)); i++) {
				this.context.waitTicks(FILM > 0 ? 1 : 5);
				shot(String.format(Locale.ROOT, "robots-%d-%03d", k, i));
				int[] now = this.context.computeOnClient(mc -> DynamicRenderer.INSTANCE.robotCounts());
				Arrays.setAll(most, j -> Math.max(most[j], now[j]));
			}
		}

		Throughput.LOG.info("PLACE roboport: at most {} robots at once, {} going in, {} arcs", most[0], most[1], most[2]);

		if (Arrays.stream(most).anyMatch(n -> n == 0)) {
			throw new AssertionError("robots, going in, arcs: " + Arrays.toString(most));
		}
	}

	/** The coil that a robot is coming down to, in blocks. */
	private static double @Nullable [] coil() {
		for (var s : ThroughputClient.sim().frame().sections()) {
			for (int i = 0; i < s.count(Layout.KIND_ROBOTS); i++) {
				SectionFrame.Robot r = s.robot(i);

				if (r.state() == Layout.ROBOT_TO_PAD) {
					return new double[] {Scale.blocks(r.toX() / 256.0), Scale.blocks(r.toZ() / 256.0)};
				}
			}
		}

		return null;
	}

	/** What leaves a chimney, in four pictures half a second apart, and then under a roof a block above it, from the side and from above. */
	private void plume(String name, double x, double z) {
		String to = "execute in throughput:gallery run teleport @a %.3f %.3f %.3f 135 %d";

		for (int blocks : new int[] {80, 30, 10}) {
			double side = blocks * Math.sqrt(0.5);
			this.game.getServer().runCommand(String.format(Locale.ROOT, to, x + side, Surfaces.PART_Y + 0.1, z + side, blocks == 10 ? -35 : blocks == 30 ? -22 : -10));
			this.context.waitTicks(40);
			shot("plume-" + name + "-at-" + blocks);
		}

		this.game.getServer().runCommand(String.format(Locale.ROOT, to, x + 9, Surfaces.PART_Y + 6.5, z + 9, -8));
		this.context.waitTicks(30);

		for (int i = 0; i < 4; i++) {
			this.context.waitTicks(10);
			shot("plume-" + name + "-" + i);
		}

		int roof = Surfaces.PART_Y + CHIMNEYS.get(name);
		String fill = String.format(Locale.ROOT, "execute in throughput:gallery run fill %d %d %d %d %d %d ", (int) x - 5, roof, (int) z - 5, (int) x + 5, roof, (int) z + 5);
		this.game.getServer().runCommand(fill + "oak_planks");
		this.context.waitTicks(140);
		shot("plume-" + name + "-roof");
		this.game.getServer().runCommand(String.format(Locale.ROOT, to, x + 9, roof + 6.0, z + 9, 30));
		this.context.waitTicks(30);
		shot("plume-" + name + "-roof-above");
		this.game.getServer().runCommand(fill + "air");
	}

	/**
	 * What smoke, steam, dust and sparks cost in a view, which has none, half and all of them by turns: the middle of the times the main pass
	 * took on the graphics chip and the moving layer on the render thread. A picture without, and how often their list is written.
	 */
	private void smoke(String name) {
		int[] before = this.context.computeOnClient(mc -> DynamicRenderer.INSTANCE.plumeCounts());

		if (before[0] == 0) {
			Throughput.LOG.info("PLACE {}: nothing smokes or steams", name);
			return;
		}

		double[][] chip = new double[TIMES.length][0];
		double[][] thread = new double[TIMES.length][0];
		int[] drawn = new int[TIMES.length];
		int[] writing = new int[TIMES.length];
		StringBuilder turns = new StringBuilder();

		for (int turn = 0; turn < 5 * TIMES.length; turn++) {
			int k = turn % TIMES.length;
			this.context.runOnClient(mc -> DynamicRenderer.INSTANCE.repeatPlumes(TIMES[k]));
			this.context.waitTicks(4);

			if (turn == 0) {
				shot(name + "-without");
			}

			this.context.runOnClient(mc -> {
				this.pass.clear();
				DynamicRenderer.INSTANCE.plumeCounts();
			});

			for (int i = 0; i < 20; i++) {
				this.context.waitTick();
				double last = this.context.computeOnClient(mc -> DynamicRenderer.INSTANCE.lastMillis());
				thread[k] = with(thread[k], last);
			}

			double[] took = this.context.computeOnClient(mc -> this.pass.sorted());
			chip[k] = with(chip[k], took);
			turns.append(String.format(Locale.ROOT, "%s%.2f", k == 0 ? " | " : " ", middle(took)));
			int[] now = this.context.computeOnClient(mc -> DynamicRenderer.INSTANCE.plumeCounts());
			drawn[k] = now[0];
			writing[k] = Math.max(writing[k], now[2]);
		}

		int written = this.context.computeOnClient(mc -> DynamicRenderer.INSTANCE.plumeCounts())[1] - before[1];

		for (int k = 0; k < TIMES.length; k++) {
			Throughput.LOG.info(String.format(Locale.ROOT, "PLACE %s: %d sources, drawn %d times over: graphics chip %.3f ms in the middle of %d pictures, render thread %.3f ms; writing the list %d us at most, cover %.0f",
					name, drawn[k], TIMES[k], middle(chip[k]), chip[k].length, middle(thread[k]), writing[k], (double) DynamicRenderer.INSTANCE.plumeCover()));
		}

		Throughput.LOG.info("PLACE {}: graphics chip turn by turn, none, once and 17 times over:{}", name, turns);
		Throughput.LOG.info("PLACE {}: list written {} times in {} s", name, written, 5 * TIMES.length * 24 / 20);
	}

	private static double[] with(double[] a, double... b) {
		double[] out = Arrays.copyOf(a, a.length + b.length);
		System.arraycopy(b, 0, out, a.length, b.length);
		return out;
	}

	private static double middle(double[] a) {
		double[] s = a.clone();
		Arrays.sort(s);
		return s.length == 0 ? Double.NaN : s[s.length / 2];
	}

	/** Where something was hurt or killed. */
	private void fight(SimEvent e) {
		if (e instanceof SimEvent.CreatureDied d) {
			this.fights.add(new int[] {d.surface(), d.x() / 256, d.z() / 256});
		} else if (e instanceof SimEvent.EntityHurt h) {
			this.fights.add(new int[] {h.surface(), h.x() / 256, h.z() / 256});
		}
	}

	/** The turret nearest to where most of that was. */
	private @Nullable Spot fought() {
		SimHost host = SimHost.active();
		Map<Long, Integer> squares = new HashMap<>();
		this.fights.forEach(f -> squares.merge((long) f[0] << 40 | (long) (Math.floorDiv(f[1], 32) & 0xFFFFF) << 20 | Math.floorDiv(f[2], 32) & 0xFFFFF, 1, Integer::sum));
		Throughput.LOG.info("PLACE attack: {} hits and deaths in {} squares", this.fights.size(), squares.size());

		for (var best : squares.entrySet().stream().sorted(Map.Entry.<Long, Integer>comparingByValue().reversed()).toList()) {
			long k = best.getKey();
			int surface = (int) (k >> 40);
			int cx = (int) (k << 24 >> 44);
			int cz = (int) (k << 44 >> 44);
			int x = cx * 32 + 16;
			int z = cz * 32 + 16;
			ChunkData.Entity near = null;

			for (int i = 0; i < 25; i++) {
				for (ChunkData.Entity e : host.chunk(surface, cx + i % 5 - 2, cz + i / 5 - 2).entities()) {
					if (host.protos().entity(e.proto()).entityClass() == Layout.CLASS_TURRET && (near == null || far(e, x, z) < far(near, x, z))) {
						near = e;
					}
				}
			}

			if (near != null) {
				double tx = near.x() / 256.0;
				double tz = near.z() / 256.0;
				double d = Math.max(1, Math.hypot(tx - x, tz - z));
				// From behind the turret, looking to where they come from.
				return new Spot(surface, best.getValue(), tx, tz, tx + (tx - x) / d * 5, tz + (tz - z) / d * 5, host.protos().entity(near.proto()).name());
			}
		}

		return null;
	}

	/** The coupling nearest to the player, from the side, from low down and from above. */
	private void train(Spot spot) {
		double[] at = this.context.computeOnClient(mc -> {
			double[] best = null;
			double least = Double.MAX_VALUE;
			List<SectionFrame.Carriage> all = new ArrayList<>();
			ThroughputClient.sim().frame().sections().forEach(s -> {
				for (int i = 0; i < s.count(Layout.KIND_CARRIAGES); i++) {
					all.add(s.carriage(i));
				}
			});

			for (SectionFrame.Carriage a : all) {
				for (SectionFrame.Carriage b : all) {
					double gap = Math.hypot(a.x() - b.x(), a.z() - b.z()) / 256;

					if (a.train() == b.train() && a.entity() < b.entity() && gap < 8) {
						double x = (a.x() + b.x()) / 512.0;
						double z = (a.z() + b.z()) / 512.0;
						double d = Math.hypot(x - spot.x, z - spot.z);

						if (d < least) {
							least = d;
							best = new double[] {x, z, (b.x() - a.x()) / 256.0 / gap, (b.z() - a.z()) / 256.0 / gap};
						}
					}
				}
			}

			return best;
		});

		if (at == null) {
			Throughput.LOG.info("PLACE no train in sight");
			return;
		}

		double sx = -at[3];
		double sz = at[2];
		look(spot, at[0] + sx * 5, 1.2, at[1] + sz * 5, at[0], 0.7, at[1], 60);
		shot("train-side");
		look(spot, at[0] + sx * 2.4 + at[2], 0.9, at[1] + sz * 2.4 + at[3], at[0], 0.4, at[1], 20);
		shot("train-coupling");
		look(spot, at[0] + sx * 6 + at[2] * 9, 4, at[1] + sz * 6 + at[3] * 9, at[0], 0.5, at[1], 20);
		shot("train");
	}

	/** Where belts do more than run straight, close by and one step after the other: nothing may jump, sink or lie in another. */
	private void belts(Spot spot) {
		for (String part : List.of("curve", "splitter", "way-down", "way-up")) {
			List<ChunkData.Entity> all = this.game.getServer().computeOnServer(s -> pieces(spot, part));
			ChunkData.Entity e = this.context.computeOnClient(mc -> all.stream().max(Comparator.comparingInt(PlacesTour::moving)).orElse(null));

			if (e == null) {
				Throughput.LOG.info("PLACE no {} near", part);
				continue;
			}

			double x = e.x() / 256.0;
			double z = e.z() / 256.0;
			look(spot, x + 1.1, 2.1, z + 1.5, x, 0.35, z, 20);
			Throughput.LOG.info("PLACE {} at {}, {}", part, x, z);

			for (int i = 0; i < 4; i++) {
				shot("belt-" + part + "-" + i);
				this.context.waitTick();
			}
		}
	}

	private static List<ChunkData.Entity> pieces(Spot spot, String part) {
		List<ChunkData.Entity> out = new ArrayList<>();
		SimHost host = SimHost.active();

		for (int i = 0; i < 25; i++) {
			for (ChunkData.Entity e : host.chunk(spot.surface, ((int) spot.x >> 5) + i % 5 - 2, ((int) spot.z >> 5) + i / 5 - 2).entities()) {
				Protos.EntityProto p = host.protos().entity(e.proto());

				if (p.entityClass() == Layout.CLASS_BELT && far(e, (int) spot.x, (int) spot.z) < 60 && switch (part) {
				case "curve" -> e.shape() == Layout.SHAPE_BELT_LEFT || e.shape() == Layout.SHAPE_BELT_RIGHT;
				case "way-down" -> e.shape() == Layout.SHAPE_ENTRY;
				case "way-up" -> e.shape() == Layout.SHAPE_EXIT;
				default -> p.variant() == Layout.BELT_SPLITTER;
				}) {
					out.add(e);
				}
			}
		}

		return out;
	}

	/** Items on the move within half a tile of a piece of belt. */
	private static int moving(ChunkData.Entity e) {
		int[] n = {0};
		ThroughputClient.sim().frame().sections().forEach(s -> {
			for (int i = 0; i < s.count(Layout.KIND_ITEMS); i++) {
				n[0] += Math.abs(s.itemX(i) - e.x()) < 128 && Math.abs(s.itemZ(i) - e.z()) < 128 && (s.itemVx(i) | s.itemVz(i)) != 0 ? 1 : 0;
			}
		});
		return n[0];
	}

	/** Heights in tiles above the ground. */
	private void look(Spot spot, double x, double y, double z, double atX, double atY, double atZ, int ticks) {
		double eyes = Surfaces.PART_Y - EYES;
		this.game.getServer().runCommand(String.format(Locale.ROOT, "execute in %s run teleport @a %.2f %.2f %.2f facing %.2f %.2f %.2f",
				Surfaces.dimension(spot.surface).identifier(), Scale.blocks(x), eyes + Scale.blocks(y), Scale.blocks(z), Scale.blocks(atX), Surfaces.PART_Y + Scale.blocks(atY),
				Scale.blocks(atZ)));
		this.context.waitTicks(ticks);

		try {
			this.context.waitFor(mc -> mc.levelRenderer.hasRenderedAllSections(), 600);
		} catch (AssertionError e) {
			Throughput.LOG.info("PLACE gave up waiting for the terrain");
		}
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("place-" + name).withSize(1920, 1080).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private static Map<String, Spot> find(List<String> names) {
		SimHost host = SimHost.active();
		Protos protos = host.protos();
		Map<String, Map<Long, Integer>> scores = new HashMap<>();

		for (int s = 0; s < protos.surfaces.size(); s++) {
			for (int cz = -REACH; cz <= REACH; cz++) {
				for (int cx = -REACH; cx <= REACH; cx++) {
					for (ChunkData.Entity e : host.chunk(s, cx, cz).entities()) {
						Protos.EntityProto p = protos.entity(e.proto());

						if (e.minX(p) >> 5 != cx || e.minZ(p) >> 5 != cz) {
							continue;
						}

						for (String name : names) {
							int w = PLACES.get(name).getOrDefault(p.name(), 0);

							if (w > 0) {
								long key = (long) s << 40 | (long) (Math.floorDiv(e.minX(p), SQUARE) & 0xFFFFF) << 20 | Math.floorDiv(e.minZ(p), SQUARE) & 0xFFFFF;
								scores.computeIfAbsent(name, k -> new HashMap<>()).merge(key, w, Integer::sum);
							}
						}
					}
				}
			}
		}

		for (String at : System.getProperty("throughput.test.at", "").split(";")) {
			String[] a = at.split(",");

			if (a.length == 4 && names.contains(a[0])) {
				long key = Long.parseLong(a[1]) << 40 | (long) (Math.floorDiv(Integer.parseInt(a[2]), SQUARE) & 0xFFFFF) << 20 | Math.floorDiv(Integer.parseInt(a[3]), SQUARE) & 0xFFFFF;
				scores.put(a[0], Map.of(key, 0));
			}
		}

		Map<String, Spot> out = new HashMap<>();
		scores.forEach((name, squares) -> {
			var best = squares.entrySet().stream().max(Map.Entry.<Long, Integer>comparingByValue().thenComparing(Map.Entry.comparingByKey())).orElseThrow();
			long k = best.getKey();
			out.put(name, spot(host, name, (int) (k >> 40), best.getValue(), (int) (k << 24 >> 44) * SQUARE, (int) (k << 44 >> 44) * SQUARE));
		});
		return out;
	}

	private static Spot spot(SimHost host, String name, int surface, int score, int x0, int z0) {
		Protos protos = host.protos();
		int mx = x0 + SQUARE / 2;
		int mz = z0 + SQUARE / 2;
		ChunkData.Entity best = null;
		boolean[][] full = new boolean[64][64];

		for (int cz = mz - 32 >> 5; cz <= mz + 31 >> 5; cz++) {
			for (int cx = mx - 32 >> 5; cx <= mx + 31 >> 5; cx++) {
				for (ChunkData.Entity e : host.chunk(surface, cx, cz).entities()) {
					Protos.EntityProto p = protos.entity(e.proto());
					boolean counts = PLACES.get(name).containsKey(p.name());

					if (counts && (best == null || far(e, mx, mz) < far(best, mx, mz))) {
						best = e;
					}

					for (int z = e.minZ(p); z < e.minZ(p) + e.depth(p); z++) {
						for (int x = e.minX(p); x < e.minX(p) + e.width(p); x++) {
							if (p.entityClass() != Layout.CLASS_STOCK && x >= mx - 32 && x < mx + 32 && z >= mz - 32 && z < mz + 32) {
								full[z - mz + 32][x - mx + 32] = true;
							}
						}
					}
				}
			}
		}

		double tx = best.x() / 256.0;
		double tz = best.z() / 256.0;
		double least = Double.MAX_VALUE;
		double[] eye = {tx, tz + 7};

		// Somewhere to stand, some six tiles off, with as little as can be in the way.
		for (int z = 1; z < 63; z++) {
			for (int x = 1; x < 63; x++) {
				double wx = x + mx - 32 + 0.5;
				double wz = z + mz - 32 + 0.5;
				double d = Math.hypot(wx - tx, wz - tz);

				if (full[z][x] || d < 4 || d > 12) {
					continue;
				}

				double cost = Math.abs(d - 6);

				for (double t = 0.5; t < d - 2; t += 0.5) {
					int ax = (int) Math.floor(wx + (tx - wx) * t / d) - mx + 32;
					int az = (int) Math.floor(wz + (tz - wz) * t / d) - mz + 32;
					cost += ax >= 0 && az >= 0 && ax < 64 && az < 64 && full[az][ax] ? t < 2 ? 2 : 0.5 : 0;
				}

				if (cost < least) {
					least = cost;
					eye = new double[] {wx, wz};
				}
			}
		}

		return new Spot(surface, score, tx, tz, eye[0], eye[1], protos.entity(best.proto()).name());
	}

	private static double far(ChunkData.Entity e, int x, int z) {
		return Math.hypot(e.x() / 256.0 - x, e.z() / 256.0 - z);
	}
}
