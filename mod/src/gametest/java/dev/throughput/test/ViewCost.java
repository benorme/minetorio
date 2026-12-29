package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.AltView;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.AltIcons;
import dev.throughput.client.render.Distance;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Marks;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.Tiles;
import it.unimi.dsi.fastutil.doubles.DoubleArrayList;
import it.unimi.dsi.fastutil.longs.LongArrayList;
import java.io.File;
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.stream.IntStream;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderEvents;
import net.fabricmc.fabric.api.event.Event;
import net.minecraft.client.InactivityFpsLimit;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.client.renderer.chunk.ChunkSectionLayer;
import net.minecraft.client.renderer.chunk.SectionMesh;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.Difficulty;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.LevelSettings;
import net.minecraft.world.level.WorldDataConfiguration;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;

/**
 * What a view of the base costs in the game as a player has it, on the graphics chip
 * and on the processor: {@code ./gradlew runView -Pworld=<file.tps>}. Each place is
 * looked at with lumps on the ore near by and with lumps everywhere, and ore flown over both ways.
 * {@code -Pherd=<n>,<n>} instead puts so many made-up creatures on open ground, and none first, to compare;
 * -1 stands for one demolisher of each size.
 * {@code -Plook=<x>,<z>,<up>,<down>,<turn>[,<time of day>];...} takes a series of pictures from each of those places, to see what
 * moves; it begins with the first shot that is fired, or after a while without. It also says what the first frames with a shot in
 * them cost, against the hundredth.
 * With {@code -Palt=true} each of those places is measured and photographed without the Alt view, with it, and without again,
 * and the pictures are not handed to the screen, which would hold them up. {@code -Pgrades=true} gives what stands
 * there better qualities first.
 * {@code -Phand=true} measures what a thing in the hand costs against an empty one, where the factory is densest: standing still and
 * walking on, turn about.
 */
public final class ViewCost implements ClientModInitializer {
	/** Where to look from: tiles, blocks above the ground, degrees down. */
	private record Place(String name, int x, int z, double up, float down) {
	}

	/** The densest ore of the save: every tile of a sim chunk, and nothing built. */
	private static final int ORE_X = 1104;
	private static final int ORE_Z = -2576;
	private static final Place ORE = new Place("along the ore", ORE_X - 90, ORE_Z, 10, 15);
	private static final Place[] PLACES = {new Place("forest from above", -232, -2090, 45, 35), new Place("forest at eye level", -232, -2100, 1.7, 0),
			new Place("ore from above", ORE_X, ORE_Z + 10, 45, 35), new Place("ore at eye level", ORE_X, ORE_Z, 1.7, 5),
			new Place("base from above", -190, -300, 45, 35), new Place("bus at eye level", -190, -300, 1.7, 5), new Place("sky", -190, -300, 45, -89)};
	/** Open ground; creatures walk in rings round a tile of it. */
	private static final Place[] HERD = {new Place("herd at eye level", ORE_X + 1, ORE_Z + 1, 1.7, 5), new Place("herd from above", ORE_X, ORE_Z + 14, 30, 40),
			new Place("herd from afar", ORE_X, ORE_Z + 45, 25, 15)};
	private static final String HERDS = System.getProperty("throughput.view.herd");
	private static final String LOOK = System.getProperty("throughput.view.look");
	private static final boolean ALT = Boolean.getBoolean("throughput.view.alt");
	private static final boolean GRADES = Boolean.getBoolean("throughput.view.grades");
	private static final String IN_HAND = System.getProperty("throughput.view.hand", "false");
	private static final boolean HAND = !IN_HAND.equals("false");
	private static final String[] THINGS = !IN_HAND.equals("true") ? IN_HAND.split(",")
			: new String[] {"medium-electric-pole", "substation", "roboport", "gun-turret", "assembling-machine-3", "inserter", "underground-belt"};
	/** Game ticks with a thing or without, how often, how fast one walks in blocks a tick, and how far in tiles. */
	private static final int GO = 70;
	private static final int ROUNDS = 3;
	private static final double WALK = 0.22;
	private static final int WAY = 24;
	private static final int EMPTY = 8;
	/** Pictures from a place, and game ticks from one to the next. */
	private static final int SERIES = 8;
	private static final int BETWEEN = 3;
	private static final int PATIENCE = 1600;
	private static final int[] FAR = {Distance.USUAL, Distance.NEVER};
	private static final int DISTANCE = Integer.getInteger("throughput.view.distance", 32);
	private static final int WATCH = 160;
	private static final int FLIGHT = 300;
	/** Blocks a tick: a little faster than a spectator flies. */
	private static final double SPEED = 1.2;

	private final String world = System.getProperty("throughput.view");
	private final ThreadMXBean threads = ManagementFactory.getThreadMXBean();
	private final long[] frames = new long[1 << 16];
	private final long[] cpu = new long[1 << 16];
	private final List<Runnable> steps = new ArrayList<>();
	private final LongArrayList ticks = new LongArrayList();
	private final Map<String, Took> took = new HashMap<>();
	private PassTimer pass;
	private long tickBegan;
	/** The west end of the free row in the factory, in tiles. */
	private int rowX;
	private int rowZ;
	private boolean walking;
	private int walked;
	private int shown;
	private int clear;
	private int step;
	private int wait;
	private boolean still;
	/** Game ticks it goes on waiting for a first shot. */
	private int quiet;
	private int count;
	private long last;
	private int flying;
	private long workers;
	private long rebuilt;
	private int hour = 6000;
	private long asked;
	/** Of the frames since the first shot of the session: how long each took, and what of it the moving layer cost. */
	private final double[][] shooting = new double[100][];
	private int shot;
	private boolean shots;

	@Override
	public void onInitializeClient() {
		if (this.world == null) {
			return;
		}

		this.pass = PassTimer.ofTheWorld();

		if (ALT) {
			PassTimer.marks = new PassTimer();
		}
		// After the mod's own, which counts what the frame before has cost.
		LevelRenderEvents.COLLECT_SUBMITS.addPhaseOrdering(Event.DEFAULT_PHASE, Throughput.id("view"));
		LevelRenderEvents.COLLECT_SUBMITS.register(Throughput.id("view"), c -> frame());
		// The whole of a tick, with all that the mod does in it.
		ClientTickEvents.START_CLIENT_TICK.addPhaseOrdering(Throughput.id("view"), Event.DEFAULT_PHASE);
		ClientTickEvents.START_CLIENT_TICK.register(Throughput.id("view"), mc -> this.tickBegan = System.nanoTime());
		ClientTickEvents.END_CLIENT_TICK.addPhaseOrdering(Event.DEFAULT_PHASE, Throughput.id("view"));
		ClientTickEvents.END_CLIENT_TICK.register(Throughput.id("view"), mc -> {
			this.ticks.add(System.nanoTime() - this.tickBegan);
			tick(mc);
		});
	}

	private void plan(Minecraft mc) {
		this.steps.add(() -> open(mc));
		this.steps.add(() -> {
			command(mc, "throughput open " + this.world);
			command(mc, "time set noon");
			command(mc, "weather clear");
			this.wait = 100;
			HandsOff.unshown = ALT || HAND;
		});

		if (HAND) {
			hand(mc);
			this.steps.add(mc::stop);
			return;
		}

		if (LOOK != null) {
			look(mc);
			this.steps.add(mc::stop);
			return;
		}

		if (HERDS != null) {
			herds(mc);
			this.steps.add(mc::stop);
			return;
		}

		for (Place p : PLACES) {
			this.steps.add(() -> go(mc, p));

			for (int far : FAR) {
				this.steps.add(() -> {
					Distance.set(far);
					mc.levelExtractor.allChanged();
					this.wait = 20;
					this.still = true;
				});
				this.steps.add(this::begin);
				this.steps.add(() -> {
					report(mc, p.name + (far == Distance.NEVER ? ", lumps everywhere" : ""));
					shot(mc, p.name + (far == Distance.NEVER ? " all" : ""));
				});
			}
		}

		for (int k = 0; k < 4; k++) {
			int far = FAR[k & 1];
			this.steps.add(() -> {
				go(mc, ORE);
				Distance.set(far);
				this.wait = 60;
				this.still = true;
			});
			this.steps.add(() -> {
				begin();
				this.flying = FLIGHT;
				this.wait = FLIGHT;
			});
			this.steps.add(() -> report(mc, "flight over the ore" + (far == Distance.NEVER ? ", lumps everywhere" : "")));
		}

		this.steps.add(mc::stop);
	}

	/** What was timed with a thing in the hand, or with none beside it. */
	private static final class Took {
		final LongArrayList cpu = new LongArrayList();
		final LongArrayList frames = new LongArrayList();
		final LongArrayList ticks = new LongArrayList();
		final DoubleArrayList chip = new DoubleArrayList();
		final DoubleArrayList sim = new DoubleArrayList();
		String longest = "";
		long most;
		int shown;
		int clear;
	}

	private void hand(Minecraft mc) {
		this.steps.add(() -> go(mc, PLACES[4]));
		this.steps.add(() -> {
			mc.getSingleplayerServer().submit(this::row).join();
			go(mc, this.rowX, this.rowZ + 0.5, 4, 50, -90);
		});
		this.steps.add(() -> {
			command(mc, "gamemode creative @a");
			mc.getSingleplayerServer().submit(() -> {
				Inventory bag = mc.getSingleplayerServer().getPlayerList().getPlayers().getFirst().getInventory();
				Protos protos = SimHost.active().protos();

				for (int k = 0; k < THINGS.length; k++) {
					bag.setItem(k, Throughput.stack(protos, protos.itemId(THINGS[k]), protos.baseQuality, 50));
				}
			}).join();
			this.wait = 40;
		});
		this.steps.add(() -> {
			mc.player.getAbilities().flying = true;
			mc.player.onUpdateAbilities();
			mc.player.getInventory().setSelectedSlot(EMPTY);
			this.wait = 100;
			this.still = true;
		});

		for (int round = 0; round < ROUNDS; round++) {
			for (int k = 0; k < THINGS.length; k++) {
				for (int part = 0; part < 4; part++) {
					boolean walks = part > 1;
					// Turn about which of the two comes first, or what warms up meanwhile would count for one of them.
					boolean full = (part + round & 1) == 1;
					int slot = k;
					int now = round;
					this.steps.add(() -> {
						mc.player.getInventory().setSelectedSlot(full ? slot : EMPTY);
						this.walking = walks;
						begin();
						this.ticks.clear();
						this.shown = this.clear = 0;
						this.wait = GO;
					});
					this.steps.add(() -> {
						keep(this.took.computeIfAbsent(THINGS[slot] + walks + full, n -> new Took()), now);

						if (now == 0 && full) {
							shot(mc, "hand " + THINGS[slot] + (walks ? " walking" : ""));
							this.wait = 20;
						}
					});
				}
			}
		}

		this.steps.add(() -> {
			for (String thing : THINGS) {
				for (boolean walks : new boolean[] {false, true}) {
					Took with = this.took.get(thing + walks + true);
					Took none = this.took.get(thing + walks + false);
					log("%-36s picture %.3f ms of the processor against %.3f (%+.3f), whole %.3f against %.3f, on the chip %.3f against %.3f; one in a hundred %.2f against %.2f, longest %.2f (%s) against %.2f (%s); %d pictures",
							thing + (walks ? ", walking" : ", standing"), middle(with.cpu, 0.5), middle(none.cpu, 0.5), middle(with.cpu, 0.5) - middle(none.cpu, 0.5), middle(with.frames, 0.5), middle(none.frames, 0.5),
							at(with.chip.doubleStream().sorted().toArray(), 0.5), at(none.chip.doubleStream().sorted().toArray(), 0.5), middle(with.cpu, 0.99), middle(none.cpu, 0.99), with.most / 1e6, with.longest,
							none.most / 1e6, none.longest, with.cpu.size());
					log("%-36s tick %.3f ms against %.3f (%+.3f), longest %.2f against %.2f; tick of the core %.3f against %.3f; of %d ticks with a shape in %d, clear in %d", "", middle(with.ticks, 0.5),
							middle(none.ticks, 0.5), middle(with.ticks, 0.5) - middle(none.ticks, 0.5), middle(with.ticks, 0.99999), middle(none.ticks, 0.99999), with.sim.doubleStream().average().orElse(0),
							none.sim.doubleStream().average().orElse(0), with.ticks.size(), with.shown, with.clear);
				}
			}
		});
	}

	/** The freest row of tiles in the densest part of the factory that has poles: what is in hand can stand there. Server thread. */
	private void row() {
		Protos protos = SimHost.active().protos();
		Map<Long, Tiles> all = new HashMap<>();
		int most = 0;

		for (int cz = -20; cz <= 20; cz++) {
			for (int cx = -20; cx <= 20; cx++) {
				Tiles t = SimHost.active().read(0, cx, cz);
				int poles = 0;

				for (ChunkData.Entity e : t.data().entities) {
					poles += protos.entity(e.proto()).around().areas().stream().anyMatch(a -> a.kind() == Layout.AREA_POWER) ? 1 : 0;
				}

				if (poles >= 3) {
					all.put((long) cx << 32 | cz & 0xFFFFFFFFL, t);
					most = Math.max(most, t.data().entities.length);
				}
			}
		}

		int best = -1;
		int machines = 0;

		for (var e : all.entrySet()) {
			int cx = (int) (e.getKey() >> 32);
			int cz = e.getKey().intValue();
			int n = e.getValue().data().entities.length;

			for (int z = 0; z < Layout.CHUNK && n >= most * 0.7; z++) {
				int free = 0;

				for (int x = 0; x < Layout.CHUNK; x++) {
					free += e.getValue().entity((cx << 5) + x, (cz << 5) + z) == null ? 1 : 0;
				}

				if (free > best || free == best && n > machines) {
					best = free;
					machines = n;
					this.rowX = (cx << 5) + 1;
					this.rowZ = (cz << 5) + z;
				}
			}
		}

		log("the row %d, %d, %d of its 32 tiles free, among %d machines; the most in a chunk with poles are %d", this.rowX, this.rowZ, best, machines, most);
	}

	/** To and fro along the row, or still in its middle, and what is shown meanwhile. */
	private void walk(Minecraft mc) {
		if (mc.player.isSpectator()) {
			return;
		}

		double way = Scale.blocks(WAY);
		double at = this.walking ? this.walked++ * WALK % (2 * way) : way / 2;
		mc.player.setDeltaMovement(0, 0, 0);
		mc.player.setPos(Scale.blocks(this.rowX) + (at > way ? 2 * way - at : at), Surfaces.PART_Y + 4, Scale.blocks(this.rowZ + 0.5));
		var ghost = Interaction.ghost(mc);
		this.shown += ghost != null ? 1 : 0;
		this.clear += ghost != null && ghost.clear() ? 1 : 0;
	}

	private void keep(Took to, int round) {
		for (int i = 0; i < this.count; i++) {
			to.cpu.add(this.cpu[i]);
			to.frames.add(this.frames[i]);

			if (this.cpu[i] > to.most) {
				to.most = this.cpu[i];
				to.longest = "the " + (i + 1) + ". of go " + (round + 1);
			}
		}

		to.ticks.addAll(this.ticks);
		to.chip.addElements(to.chip.size(), this.pass.sorted());
		to.sim.add(ThroughputClient.sim().stats().avgTickNanos() / 1e6);
		to.shown += this.shown;
		to.clear += this.clear;
	}

	private static double middle(LongArrayList of, double part) {
		return at(of.longStream().sorted().mapToDouble(t -> t / 1e6).toArray(), part);
	}

	private void herds(Minecraft mc) {
		for (Place p : HERD) {
			this.steps.add(() -> go(mc, p));

			for (int n : Arrays.stream(("0," + HERDS).split(",")).mapToInt(Integer::parseInt).toArray()) {
				this.steps.add(() -> {
					DynamicRenderer.INSTANCE.creatures(n == 0 ? null : n < 0 ? new MadeUpRows(ORE_X, ORE_Z) : new MadeUpHerd(n, ORE_X, ORE_Z, 5));
					this.wait = 40;
				});
				this.steps.add(this::begin);
				this.steps.add(() -> {
					report(mc, p.name + ", " + n);
					log("%-44s %d creatures, %d vertices; the moving layer %.3f ms of the processor", "", DynamicRenderer.INSTANCE.herdCount(), DynamicRenderer.INSTANCE.herdVertices(),
							DynamicRenderer.INSTANCE.millis());
					shot(mc, p.name + " " + n);
					this.wait = 4;
				});

				// The same a moment later, to see the legs go.
				if (n != 0) {
					this.steps.add(() -> shot(mc, p.name + " " + n + " later"));
				}
			}
		}
	}

	private void look(Minecraft mc) {
		String[] places = LOOK.split(";");

		for (int k = 0; k < places.length; k++) {
			double[] at = Arrays.stream(places[k].split(",")).mapToDouble(Double::parseDouble).toArray();
			String name = "look " + (k + 1);
			this.steps.add(() -> {
				this.hour = at.length > 5 ? (int) at[5] : 6000;
				go(mc, at[0], at[1], at[2], at[3], at[4]);
			});

			if (GRADES) {
				grades(mc, at);
			}

			if (ALT) {
				alt(mc, name);
				continue;
			}

			// What was fired on the way here is over by the time it is loaded.
			this.steps.add(() -> this.quiet = PATIENCE);

			for (int i = 0; i < SERIES; i++) {
				String shot = name + "-" + (i + 1);
				this.steps.add(() -> {
					log("%-44s %d creatures, %d shots; the moving layer %.3f ms of the processor", shot, DynamicRenderer.INSTANCE.herdCount(), DynamicRenderer.INSTANCE.shotCount(),
							DynamicRenderer.INSTANCE.millis());
					shot(mc, shot);
					this.wait = BETWEEN;
				});
			}

			this.steps.add(() -> {
				if (this.shot == this.shooting.length) {
					double[][] all = this.shooting;
					log("%-44s %.3f ms of the processor in a frame of %.1f ms, the second %.3f in %.1f, the hundredth %.3f in %.1f; the most of any of them %.3f and %.1f", "the first frame with a shot",
							all[0][0], all[0][1], all[1][0], all[1][1], all[99][0], all[99][1], Arrays.stream(all).mapToDouble(f -> f[0]).max().orElse(0),
							Arrays.stream(all).mapToDouble(f -> f[1]).max().orElse(0));
				}
			});
		}
	}

	/** Makes what is near of better quality, every second machine itself and the rest what they make. */
	private void grades(Minecraft mc, double[] at) {
		int cx = Math.floorDiv((int) at[0], Layout.CHUNK);
		int cz = Math.floorDiv((int) at[1], Layout.CHUNK);
		Map<Marks.Entity, Integer> anew = new LinkedHashMap<>();
		this.steps.add(() -> {
			Protos protos = ThroughputClient.sim().protos();
			List<Integer> better = IntStream.range(0, protos.qualities.size()).filter(q -> q != protos.baseQuality).boxed()
					.sorted(Comparator.comparing(q -> protos.qualities.get(q).level())).toList();
			int n = 0;

			for (int k = 0; k < 9; k++) {
				Marks marks = ThroughputClient.sim().marks(0, cx + k % 3 - 1, cz + k / 3 - 1, 0);

				for (Marks.Entity e : marks == null ? new Marks.Entity[0] : marks.entities()) {
					for (Marks.Mark m : e.marks()) {
						if (m.place() != Layout.MARK_MAKES || m.kind() != Layout.MARK_RECIPE) {
							continue;
						}

						int quality = better.get(n / 2 % better.size());

						if (n++ % 2 == 0) {
							tell(mc, Action.mine(e.id()));
							tell(mc, Action.build(0, e.proto(), e.x(), e.z(), e.dir(), quality, 0));
							anew.put(e, m.id());
						} else {
							tell(mc, Action.setRecipe(e.id(), m.id(), quality));
						}
					}
				}
			}

			this.wait = 40;
		});
		this.steps.add(() -> {
			int good = 0;

			for (var e : anew.entrySet()) {
				var found = ThroughputClient.view(mc.level).statics().peekAt(0, Math.floorDiv(e.getKey().x(), 256), Math.floorDiv(e.getKey().z(), 256));

				if (found != null && found.id() != e.getKey().id()) {
					tell(mc, Action.setRecipe(found.id(), e.getValue(), ThroughputClient.sim().protos().baseQuality));
					good++;
				}
			}

			log("%d machines built anew of %d", good, anew.size());
			this.wait = 40;
		});
	}

	/** From the server itself: it takes nothing from a spectator. */
	private static void tell(Minecraft mc, Action action) {
		mc.getSingleplayerServer().execute(() -> SimHost.active().tell(action));
	}


	private void alt(Minecraft mc, String name) {
		for (int k = 0; k < 3; k++) {
			String shot = name + (k == 1 ? " on" : k == 0 ? " off" : " off again");
			boolean on = k == 1;
			this.steps.add(() -> {
				AltView.set(on);
				this.wait = 100;
			});
			this.steps.add(() -> {
				this.asked = AltView.questions();
				begin();
			});
			this.steps.add(() -> {
				report(mc, shot);
				double[] chip = PassTimer.marks.sorted();
				log("%-44s %d pictures, %.3f ms on the chip (worst tenth %.3f, %d timed), %.3f ms of the processor; %d questions in %d ticks, %s; %.2f ms to a tick of the sim", "", AltIcons.INSTANCE.drawn(), at(chip, 0.5), at(chip, 0.9), chip.length, AltIcons.INSTANCE.millis(),
						AltView.questions() - this.asked, WATCH, AltView.settled() ? "all answered" : "not all answered", ThroughputClient.sim().stats().avgTickNanos() / 1e6);

				if (!shot.endsWith("again")) {
					shot(mc, shot);
				}

				this.wait = 4;
			});
		}
	}

	private void tick(Minecraft mc) {
		if (this.steps.isEmpty()) {
			plan(mc);
		}

		// The factory's own hour comes back once a second.
		if ((HERDS != null || LOOK != null || HAND) && this.step > 1 && mc.getSingleplayerServer() != null && mc.level != null) {
			command(mc, "time of throughput:surface_0 set " + this.hour);
		}

		if (this.flying > 0) {
			this.flying--;
			mc.player.setPos(mc.player.getX() + SPEED, mc.player.getY(), mc.player.getZ());
		}

		if (HAND && (this.rowX | this.rowZ) != 0 && mc.player != null) {
			walk(mc);
		}

		if (this.wait > 0) {
			this.wait--;
		} else if (this.still && !mc.levelRenderer.hasRenderedAllSections()) {
			this.wait = 10;
		} else if (this.quiet > 0 && DynamicRenderer.INSTANCE.shotCount() == 0) {
			this.quiet--;
		} else if (this.step < this.steps.size() && (this.step == 0 ? mc.gui.overlay() == null : mc.player != null && mc.getSingleplayerServer() != null)) {
			this.still = false;
			this.quiet = 0;
			this.steps.get(this.step++).run();
		}
	}

	private static void open(Minecraft mc) {
		mc.options.pauseOnLostFocus = false;

		// Without it there is no hand to be seen either.
		if (!HAND && !mc.gui.hud.isHidden()) {
			mc.gui.hud.toggle();
		}

		mc.options.renderDistance().set(DISTANCE);
		mc.options.enableVsync().set(false);
		mc.options.framerateLimit().set(260);
		// By default the game drops to 30 fps after a minute without input.
		mc.options.inactivityFpsLimit().set(InactivityFpsLimit.MINIMIZED);
		mc.createWorldOpenFlows().createFreshLevel("view-" + System.currentTimeMillis(),
				new LevelSettings("view", GameType.SPECTATOR, new LevelSettings.DifficultySettings(Difficulty.PEACEFUL, false, false), true, WorldDataConfiguration.DEFAULT),
				new WorldOptions(1, false, false), WorldPresets::createNormalWorldDimensions, mc.gui.screen());
	}

	private void go(Minecraft mc, Place p) {
		go(mc, p.x, p.z, p.up, p.down, 180);
	}

	private void go(Minecraft mc, double x, double z, double up, double down, double turn) {
		command(mc, String.format(Locale.ROOT, "execute in throughput:surface_0 run teleport @a %.1f %.2f %.1f %.1f %.1f", Scale.blocks(x), Surfaces.PART_Y + up, Scale.blocks(z), turn, down));
		// Long enough for all chunks to come; the check that follows only knows of those that have.
		this.wait = 300;
		this.still = true;
	}

	private void begin() {
		this.count = 0;
		this.last = 0;
		this.pass.clear();

		if (PassTimer.marks != null) {
			PassTimer.marks.clear();
		}

		this.workers = workers();
		this.rebuilt = Distance.rebuilt();
		this.wait = WATCH;
	}

	private void frame() {
		long now = System.nanoTime();

		if (this.last != 0 && this.count < this.frames.length) {
			this.cpu[this.count] = Minecraft.getInstance().getFrameTimeNs();
			this.frames[this.count++] = now - this.last;
		}

		if (this.shots && this.shot < this.shooting.length) {
			this.shooting[this.shot++] = new double[] {DynamicRenderer.INSTANCE.lastMillis(), (now - this.last) / 1e6};
		}

		this.shots = DynamicRenderer.INSTANCE.shotCount() > 0 && LOOK != null;
		this.last = now;
	}

	private void report(Minecraft mc, String what) {
		long vertices = 0;
		int sections = 0;

		for (var s : mc.levelRenderer.visibleSections()) {
			sections++;

			for (ChunkSectionLayer layer : ChunkSectionLayer.values()) {
				SectionMesh.SectionDraw d = s.getSectionMesh().getSectionDraw(layer);
				vertices += d == null ? 0 : d.indexCount() / 6 * 4;
			}
		}

		double[] chip = this.pass.sorted();
		log("%-44s %5.2f M vertices in %5d sections; pass on the chip %.2f ms (worst tenth %.2f, %d timed); frame %.2f ms, of the processor %.2f, one in a hundred %.1f, longest %.1f; "
				+ "%d frames in %.1f s; workers %.2f s; %d meshes for distance", what, vertices / 1e6, sections, at(chip, 0.5), at(chip, 0.9), chip.length, middle(this.frames, 0.5), middle(this.cpu, 0.5), middle(this.frames, 0.99),
				middle(this.frames, 0.99999), this.count, Arrays.stream(this.frames, 0, this.count).sum() / 1e9,
				(workers() - this.workers) / 1e9, Distance.rebuilt() - this.rebuilt);
	}

	private static double at(double[] sorted, double part) {
		return sorted.length == 0 ? Double.NaN : sorted[(int) (sorted.length * part)];
	}

	private double middle(long[] of, double part) {
		return at(Arrays.stream(of, 0, this.count).sorted().mapToDouble(t -> t / 1e6).toArray(), part);
	}

	/** Processor time of the threads that build meshes, and all else that is done aside. */
	private long workers() {
		long sum = 0;

		for (ThreadInfo t : this.threads.getThreadInfo(this.threads.getAllThreadIds())) {
			if (t != null && t.getThreadName().startsWith("Worker-Main")) {
				sum += Math.max(0, this.threads.getThreadCpuTime(t.getThreadId()));
			}
		}

		return sum;
	}

	private static void shot(Minecraft mc, String name) {
		Screenshot.grab(new File("."), "view " + name + ".png", mc.gameRenderer.mainRenderTarget(), 1, m -> {
		});
	}

	private static void command(Minecraft mc, String command) {
		MinecraftServer server = mc.getSingleplayerServer();
		server.execute(() -> server.getCommands().performPrefixedCommand(server.createCommandSourceStack().withSuppressedOutput(), command));
	}

	private static void log(String format, Object... args) {
		Throughput.LOG.info("VIEW " + String.format(Locale.ROOT, format, args));
	}
}
