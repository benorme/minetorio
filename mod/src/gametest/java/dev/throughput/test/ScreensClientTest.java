package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.Hands;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.HandScreen;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.client.screen.State;
import dev.throughput.client.screen.StatisticsScreen;
import dev.throughput.nat.Circuit;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Part;
import dev.throughput.nat.Protos;
import dev.throughput.nat.Schedule;
import dev.throughput.nat.Requests;
import dev.throughput.sim.Action;
import dev.throughput.sim.Handiwork;
import dev.throughput.sim.OpenPayload;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.SimMenu;
import dev.throughput.world.Surfaces;
import java.lang.reflect.Field;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.function.Predicate;
import java.util.function.Supplier;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.TestInput;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphicsExtractor;
import net.minecraft.client.gui.render.GuiRenderer;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.client.input.MouseButtonInfo;
import net.minecraft.client.renderer.GameRenderer;
import net.minecraft.client.renderer.state.gui.GuiRenderState;
import net.minecraft.world.item.Items;

/**
 * Opens the screens of trains, robots, fluids and circuits on things in a world,
 * changes a setting on each with mouse and keyboard, and asks the core whether it
 * took. Circuits are in {@code circuits.tps}; the rest needs a real factory, given
 * with {@code -Pscreens=}. Needs a core that sends detail parts.
 */
public final class ScreensClientTest implements FabricClientGameTest {
	/** From a player's feet to the eyes, which do not grow with the tiles. */
	private static final double EYES = 1.62;

	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private TestInput input;
	private final List<String> failures = new ArrayList<>();
	/** Texts that are cut, and where. */
	private final Map<String, String> cuts = new TreeMap<>();

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static void log(String s) {
		Throughput.LOG.info("SCREENS {}", s);
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, false)) {
			return;
		}

		this.context = context;
		this.input = context.getInput();
		this.input.resizeWindow(1280, 800);
		String factory = System.getProperty("throughput.test.screens");
		String menus = System.getProperty("throughput.test.menus");

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			command("gamemode creative @a");

			if (menus != null) {
				String[] worlds = menus.split(",");
				open(worlds[0]);
				showroom();

				if (worlds.length > 1) {
					open(worlds[1]);
					menus();
					real();
				}
			}

			if (factory != null) {
				open(factory);
				real();
			} else {
				open(Path.of("../../../src/test/resources/circuits.tps").toAbsolutePath().normalize().toString());
				circuits();
				scene("slots of circuits", this::everySlot);
				open(Path.of("../../../src/test/resources/line.tps").toAbsolutePath().normalize().toString());
				scene("slots of a line", this::everySlot);
				scene("pole", () -> pole("pole"));
				scene("packs into a lab with Shift", this::packs);
				scene("states of a line", this::states);
				open(Path.of("../../../src/test/resources/railway.tps").toAbsolutePath().normalize().toString());
				scene("colours on a small railway", this::colours);
				scene("an interrupt on a small railway", this::interrupts);
			}
		}

		scene("no text is cut", () -> check(this.cuts.isEmpty(), this.cuts.toString()));
		check(this.failures.isEmpty(), String.join("\n", this.failures));
	}

	/** One scene failing does not hide the others. */
	private void scene(String name, Runnable r) {
		try {
			r.run();
			log(name + ": passed");
		} catch (AssertionError | RuntimeException e) {
			log(name + ": FAILED " + e);
			Throughput.LOG.error("scene {}", name, e);
			this.failures.add(name + ": " + e);
			shot("failed-" + name);
		}

		for (int i = 0; i < 3 && this.context.computeOnClient(mc -> mc.gui.screen() != null); i++) {
			this.input.pressKey(InputConstants.KEY_ESCAPE);
			this.context.waitTicks(2);
		}
	}

	// ---- helpers ----

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private void open(String world) {
		command("throughput open " + world);
		check(this.game.getServer().computeOnServer(s -> SimHost.active() != null), "the world must open");
		command("execute as @a run throughput goto " + this.game.getServer().computeOnServer(s -> SimHost.active().protos().surfaces.getFirst().name()));
		this.context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null, 1200);
		this.context.runOnClient(mc -> {
			mc.player.getAbilities().flying = true;
			mc.player.onUpdateAbilities();
		});
	}

	private void shot(String name) {
		texts(name);
		this.context.takeScreenshot(TestScreenshotOptions.of("screen-" + name).disableCounterPrefix()
				.withDestinationDir(Path.of("../../../run/screenshots")));
	}

	/** Notes each text on the screen that is cut, but for names a player gave and the thing's own, which is told whole on pointing at it. */
	private void texts(String where) {
		for (String s : this.context.computeOnClient(mc -> {
			if (mc.gui.screen() instanceof HandScreen hands) {
				return hands.cuts();
			}

			if (!(mc.gui.screen() instanceof SimScreen screen) || !(mc.player.containerMenu instanceof SimMenu menu)) {
				return List.<String>of();
			}

			EntityDetail d = ThroughputClient.sim().detail(menu.entity);
			Set<String> names = new TreeSet<>(Set.of(screen.getTitle().getString()));

			if (d != null) {
				names.addAll(d.has(Part.STATIONS) ? d.part(Part.STATIONS) : List.of());
				names.addAll(d.has(Part.TRAIN) ? d.part(Part.TRAIN).schedule().stops.stream().map(o -> o.station).toList() : List.of());
				names.addAll(d.has(Part.SHIP) ? List.of(d.part(Part.SHIP).name()) : List.of());
				names.addAll(d.has(Part.SILO) ? d.part(Part.SILO).overhead().stream().map(o -> o.name()).toList() : List.of());
			}

			return screen.cuts().stream().filter(c -> names.stream().noneMatch(n -> !n.isEmpty() && c.contains(n))).toList();
		})) {
			this.cuts.putIfAbsent(s, where);
		}
	}

	private static EntityDetail entity(int id) {
		return SimHost.active().entity(id);
	}

	private static <T> T part(int id, Part<T> part) {
		return entity(id).part(part);
	}

	/** The first entity of a class that will do, on the home surface if there is one. */
	private int find(String what, int entityClass, Predicate<EntityDetail> good) {
		int n = SimHost.active().stats().entities() * 2;

		for (boolean home : new boolean[] {true, false}) {
			for (int id = 0; id < n; id++) {
				EntityDetail d = entity(id);

				if (d != null && (home ? d.surface() == 0 : d.surface() < Surfaces.POOL) && d.entityClass() == entityClass && good.test(d)) {
					log(what + " is entity " + id + " at " + d.entity().x() / 256 + ", " + d.entity().z() / 256 + " of " + d.surface());
					return id;
				}
			}
		}

		EntityDetail some = null;
		int of = 0;

		for (int id = 0; id < n; id++) {
			EntityDetail d = entity(id);

			if (d != null && d.entityClass() == entityClass) {
				of++;
				some = d;
			}
		}

		throw new AssertionError("no " + what + " among " + of + " of its class, such as " + some);
	}

	/** Hovers over it and looks down at it. */
	private void hover(int id) {
		EntityDetail d = entity(id);
		Protos.EntityProto p = SimHost.active().protos().entity(d.entity().proto());
		double x = d.entity().x() / 256.0;
		double z = d.entity().z() / 256.0;
		// Off the middle, for some are hollow there.
		double off = Math.min(p.w(), p.h()) % 2 == 0 ? 0.5 : 0;
		command(String.format(Locale.ROOT, "execute in %s run teleport @a %.2f %.2f %.2f 180 90", Surfaces.dimension(d.surface()).identifier(), Scale.blocks(x + off),
				Surfaces.PART_Y + Scale.blocks(Math.max(1.5, p.height()) + 1.2) - (Scale.BLOCKS_PER_TILE - 1) * EYES, Scale.blocks(z + off)));
		this.context.waitTicks(5);
		this.context.waitFor(mc -> mc.level != null && mc.level.dimension() == Surfaces.dimension(d.surface()), 200);
		this.game.getConnection().waitForChunksRender();
		this.context.runOnClient(mc -> {
			mc.player.getAbilities().flying = true;
			mc.player.setDeltaMovement(0, 0, 0);
		});
	}

	/** Uses it, as a player does. */
	private void visit(int id) {
		hover(id);

		try {
			this.context.waitFor(mc -> Interaction.target() != null && Interaction.target().entity().id() == id, 100);
		} catch (AssertionError e) {
			throw new AssertionError("aimed at " + this.context.computeOnClient(mc -> Interaction.target() == null ? "nothing" : "entity "
					+ Interaction.target().entity().id() + " of class " + Interaction.target().entityClass()) + " instead of " + id);
		}

		this.input.pressKey(o -> o.keyUse);
		shows(id);
	}

	private void shows(int id) {
		this.context.waitFor(mc -> mc.gui.screen() instanceof SimScreen s && s.getMenu().entity == id && s.buttonCentre("tab:") != null
				|| mc.gui.screen() instanceof SimScreen t && t.getMenu().entity == id && ThroughputClient.sim().detail(id) != null, 100);
		this.context.waitTicks(4);
	}

	private void aim(double[] at, String what) {
		check(at != null, "nothing called \"" + what + "\" on the screen");
		double scale = this.context.computeOnClient(mc -> (double) mc.getWindow().getGuiScale());
		this.input.setCursorPos(at[0] * scale, at[1] * scale);
	}

	private static double[] centre(Minecraft mc, String name) {
		return mc.gui.screen() instanceof HandScreen hands ? hands.buttonCentre(name) : ((SimScreen) mc.gui.screen()).buttonCentre(name);
	}

	private void away() {
		this.input.setCursorPos(2, 2);
		this.context.waitTicks(2);
	}

	private void press(String name, int button) {
		aim(this.context.computeOnClient(mc -> centre(mc, name)), name);
		this.input.pressMouse(button);
		this.context.waitTicks(4);
	}

	private void press(String name) {
		press(name, InputConstants.MOUSE_BUTTON_LEFT);
	}

	/** Right-clicking a field empties it. */
	private void type(String field, String text) {
		press(field, InputConstants.MOUSE_BUTTON_RIGHT);
		this.input.typeChars(text);
		this.context.waitTick();
		this.input.pressKey(InputConstants.KEY_RETURN);
		this.context.waitTicks(4);
	}

	/** In an open picker: narrows by name and takes the first. */
	private void pick(String text) {
		this.input.typeChars(text);
		this.context.waitTicks(2);
		this.input.pressKey(InputConstants.KEY_RETURN);
		this.context.waitTicks(4);
	}

	private void slot(int role, int index, int button) {
		aim(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).slotCentre(role, index)), "slot " + role + "/" + index);
		this.input.pressMouse(button);
		this.context.waitTicks(4);
	}

	private void until(String what, Supplier<Boolean> true_) {
		// Long, for the machine may be busy with other things.
		for (int i = 0; i < 200; i++) {
			if (true_.get()) {
				return;
			}

			this.context.waitTick();
		}

		throw new AssertionError("the core did not take it: " + what);
	}

	private void close() {
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitFor(mc -> mc.gui.screen() == null);
	}

	// ---- circuits ----

	private static <T> T params(int id, Class<T> kind) {
		return kind.cast(part(id, Part.COMBINATOR).params());
	}

	private static String signal(int id) {
		return SimHost.active().protos().signal(id).name();
	}

	private void circuits() {
		scene("constant", () -> {
			visit(0);
			type("Signal 1.1 value", "42");
			until("a constant", () -> params(0, Circuit.Constant.class).sections.getFirst().values.getFirst().value == 42);
			press("Add a signal to section 1");
			shot("picker-signals");
			pick("teal");
			until("a third signal", () -> params(0, Circuit.Constant.class).sections.getFirst().values.size() == 3);
			check(signal(params(0, Circuit.Constant.class).sections.getFirst().values.getLast().signal).equals("sig-teal"), "the signal picked");
			away();
			shot("combinator-constant");
		});
		scene("arithmetic", () -> {
			visit(1);
			press("Operation");
			until("the operation", () -> params(1, Circuit.Arithmetic.class).op == 1);
			// Two changes at once: neither may undo the other.
			press("Operation");
			type("Right number", "-6");
			until("both changes", () -> params(1, Circuit.Arithmetic.class).op == 2 && params(1, Circuit.Arithmetic.class).second.constant == -6);
			until("the sum", () -> part(1, Part.COMBINATOR).output().stream().anyMatch(v -> v.value == 36));
			away();
			shot("combinator-arithmetic");
			press("tab:Circuit");
			away();
			shot("combinator-signals");
		});
		scene("decider", () -> {
			visit(2);

			// It starts with whatever a new one has.
			while (params(2, Circuit.Decider.class).tests.size() < 2) {
				int n = params(2, Circuit.Decider.class).tests.size();
				press("Add a condition");
				until("a condition", () -> params(2, Circuit.Decider.class).tests.size() == n + 1);
			}

			press("Condition 1 first");
			pick("sig a");
			until("its signal", () -> params(2, Circuit.Decider.class).tests.getFirst().when.first.signal >= 0);
			press("Condition 2 first");
			pick("sig b");
			press("Join condition 2");
			press("Condition 1 comparison");
			type("Condition 1 second number", "10");
			until("the conditions", () -> params(2, Circuit.Decider.class).tests.getFirst().when.second.constant == 10
					&& params(2, Circuit.Decider.class).tests.get(1).when.first.signal >= 0);

			if (params(2, Circuit.Decider.class).outputs.isEmpty()) {
				press("Add an output");
				until("an output", () -> !params(2, Circuit.Decider.class).outputs.isEmpty());
			}

			press("Output 1: what value");
			press("Output 1: no signal");
			pick("umber");
			until("its output", () -> params(2, Circuit.Decider.class).outputs.getFirst().signal >= 0);
			away();
			shot("combinator-decider");
		});
		scene("selector", () -> {
			visit(3);
			press("What it does");
			until("the mode", () -> params(3, Circuit.Selector.class).mode == Circuit.Selector.COUNT);
			press("Count");
			pick("sig c");
			until("its signal", () -> params(3, Circuit.Selector.class).signals[0] >= 0);
			away();
			shot("combinator-selector");
		});
		scene("lamp", () -> {
			visit(4);
			type("Colour", "3060ff");
			until("the colour", () -> ((Circuit.Lamp) part(4, Part.DEVICE).settings()).colour == 0x3060FF);
			press("tab:Circuit");
			press("Works only while");
			until("the condition", () -> part(4, Part.CONTROL).settings().gated);
			press("Condition first");
			pick("sig a");
			until("its signal", () -> part(4, Part.CONTROL).settings().when.first.signal >= 0);
			away();
			shot("circuit-lamp");
			press("tab:Circuit");
			away();
			shot("lamp");
		});
		scene("switch", () -> {
			visit(5);
			boolean was = ((Circuit.Switch) part(5, Part.DEVICE).settings()).closed;
			press("Handle set to closed");
			until("the handle", () -> ((Circuit.Switch) part(5, Part.DEVICE).settings()).closed != was);
			away();
			shot("switch");
		});
		scene("speaker", () -> {
			visit(6);
			type("Alert text", "Low on plate");
			until("the text", () -> ((Circuit.Speaker) part(6, Part.DEVICE).settings()).text.equals("Low on plate"));
			away();
			shot("speaker");
		});
		scene("panel", () -> {
			visit(7);
			press("Add a message");
			until("a message", () -> ((Circuit.Panel) part(7, Part.DEVICE).settings()).messages.size() == 1);
			type("Message 1 text", "All is well");
			until("its text", () -> ((Circuit.Panel) part(7, Part.DEVICE).settings()).messages.getFirst().text.equals("All is well"));
			away();
			shot("panel");
		});
		scene("chest-circuit", () -> {
			visit(8);
			press("tab:Circuit");
			press("Send contents");
			until("what it sends", () -> part(8, Part.CONTROL).settings().reads == Circuit.READ_CONTENTS);
			away();
			shot("circuit-chest");
		});
		scene("sort a few", () -> {
			Protos p = SimHost.active().protos();
			visit(8);

			for (int[] put : new int[][] {{1, 2}, {2, 0}, {3, 2}}) {
				command("give @a throughput:item[throughput:sim_item=\"" + p.items.get(put[1]).name() + "\"] 3");
				this.context.waitTicks(2);
				this.context.runOnClient(mc -> ThroughputClient.sim().push(Action.putStack(8, Layout.ROLE_MAIN, put[0], put[1], p.baseQuality, 3)));
			}

			until("three stacks and a gap", () -> disorder(entity(8)) > 1 && contents(8).values().stream().mapToInt(n -> n).sum() == 9);
			close();
			sort(8);
			check(contents(8).values().stream().mapToInt(n -> n).sum() == 9, "nothing is lost: " + contents(8));
		});
		scene("states of circuits", this::states);
		scene("chest-full", () -> fullChest(8));
	}

	/** What the game draws flat on the screen, one draw after another. It empties the list after each frame, so this one remembers. */
	private static final class Draws extends ArrayList<Object> {
		int last;

		@Override
		public void clear() {
			this.last = size();
			super.clear();
		}
	}

	private static Draws watched() {
		try {
			Field renderer = GameRenderer.class.getDeclaredField("guiRenderer");
			Field list = GuiRenderer.class.getDeclaredField("draws");
			renderer.setAccessible(true);
			list.setAccessible(true);
			Draws out = new Draws();
			list.set(renderer.get(Minecraft.getInstance().gameRenderer), out);
			return out;
		} catch (ReflectiveOperationException e) {
			throw new AssertionError(e);
		}
	}

	/** Microseconds to lay the open screen out, the middle one of many times. */
	private double layout() {
		return this.context.computeOnClient(mc -> {
			long[] took = new long[400];

			for (int i = 0; i < took.length; i++) {
				long t = System.nanoTime();
				mc.gui.screen().extractRenderStateWithTooltipAndSubtitles(new GuiGraphicsExtractor(mc, new GuiRenderState(), 2, 2));
				took[i] = System.nanoTime() - t;
			}

			Arrays.sort(took);
			return took[took.length / 2] / 1e3;
		});
	}

	/** As it is in a real factory: dozens of slots, a dozen kinds of thing. */
	private void realChest() {
		int id = find("a full chest", Layout.CLASS_CHEST, d -> d.inventory(Layout.ROLE_MAIN).slots().size() >= 40
				&& d.inventory(Layout.ROLE_MAIN).slots().stream().allMatch(s -> s.count() > 0));
		Draws draws = this.context.computeOnClient(mc -> watched());
		command("clear @a");
		visit(id);
		away();
		int slots = entity(id).inventory(Layout.ROLE_MAIN).slots().size();
		int full = this.context.computeOnClient(mc -> draws.last);
		log("chest-real: " + slots + " slots, " + full + " draws, " + layout() + " us to lay out");
		shot("chest-real");
		aim(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).slotCentre(Layout.ROLE_MAIN, slots / 2)), "a slot");
		this.context.waitTicks(4);
		shot("chest-real-tooltip");
		check(full < slots, slots + " slots cost " + full + " draws");
	}

	/** A chest with something in every slot: icons and counts of all slots go to the GPU together, not one by one. */
	private void fullChest(int id) {
		Protos p = SimHost.active().protos();
		int slots = entity(id).inventory(Layout.ROLE_MAIN).slots().size();
		Draws draws = this.context.computeOnClient(mc -> watched());
		command("clear @a");
		visit(id);
		away();
		int before = this.context.computeOnClient(mc -> draws.last);
		double took = layout();
		log("chest-full: at first " + before + " draws, " + took + " us to lay out");

		for (int i = 0; i < slots; i++) {
			if (entity(id).inventory(Layout.ROLE_MAIN).slots().get(i).count() == 0) {
				int item = i % p.items.size();
				int at = i;
				int n = Math.min(p.items.get(item).stackSize(), 2 + i * 7 % 60);
				command("give @a throughput:item[throughput:sim_item=\"" + p.items.get(item).name() + "\"] " + n);
				this.context.waitTicks(2);
				this.context.runOnClient(mc -> ThroughputClient.sim().push(Action.putStack(id, Layout.ROLE_MAIN, at, item, p.baseQuality, n)));
			}
		}

		until("a full chest", () -> entity(id).inventory(Layout.ROLE_MAIN).slots().stream().allMatch(s -> s.count() > 0));
		this.context.waitTicks(10);
		int full = this.context.computeOnClient(mc -> draws.last);
		log("chest-full: " + slots + " slots, " + full + " draws, " + layout() + " us to lay out");
		shot("chest-full");
		aim(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).slotCentre(Layout.ROLE_MAIN, slots - 1)), "a slot");
		this.context.waitTicks(4);
		shot("chest-tooltip");
		check(full <= before + 6, slots + " slots cost " + (full - before) + " draws more than what was in it at first");
	}

	// ---- a real factory ----

	private void real() {
		int train = find("a train at a stop", Layout.CLASS_STOCK, d -> d.has(Part.TRAIN) && d.part(Part.TRAIN).state() == 4
				&& d.part(Part.TRAIN).cars().getFirst() == d.entity().id() && d.part(Part.TRAIN).cars().size() > 1);
		scene("chest-real", this::realChest);
		scene("train", () -> train(train));
		scene("wagon", () -> wagon(train));
		scene("stop", () -> {
			int id = find("a train stop", Layout.CLASS_TRAIN_STOP, d -> d.has(Part.STOP) && d.part(Part.STOP).rail() >= 0);
			visit(id);
			away();
			shot("stop-before");
			Part.TrainStop was = part(id, Part.STOP);
			type("Name", "Test yard");
			type("Priority", "77");
			until("name and priority", () -> part(id, Part.STOP).name().equals("Test yard") && part(id, Part.STOP).priority() == 77);
			check(part(id, Part.STOP).limit() == was.limit() && part(id, Part.STOP).enabled() == was.enabled(), "the rest must stay as it was");
			away();
			shot("stop");
		});
		scene("rail-signal", () -> {
			int id = find("a rail signal", Layout.CLASS_RAIL_SIGNAL, d -> d.has(Part.RAIL_SIGNAL) && d.part(Part.RAIL_SIGNAL).occupied());
			visit(id);
			away();
			shot("rail-signal");
		});
		scene("roboport", this::roboport);
		scene("states", this::states);
		scene("sort", () -> sort(find("a chest in disorder", Layout.CLASS_CHEST, d -> !d.has(Part.SHIP) && !d.has(Part.DOCK) && disorder(d) > 1)));
		scene("throw a fluid away", this::throwAway);
		scene("colours", this::colours);
		scene("requester", () -> {
			int id = find("a requester chest", Layout.CLASS_CHEST, d -> d.has(Part.LOGISTIC_CHEST) && d.part(Part.LOGISTIC_CHEST).mode() == Part.LogisticChest.REQUESTER
					&& d.part(Part.LOGISTIC_CHEST).sections().stream().anyMatch(s -> !s.filters.isEmpty()));
			visit(id);
			away();
			List<Requests.Section> was = part(id, Part.LOGISTIC_CHEST).sections();
			int s = 0;

			while (was.get(s).filters.isEmpty()) {
				s++;
			}

			int k = s;
			press(dev.throughput.Names.of(dev.throughput.Names.Kind.ITEM, SimHost.active().protos().items.get(was.get(k).filters.getFirst().item).name()).getString());
			type("min " + s + ".0", "123");
			until("a request", () -> part(id, Part.LOGISTIC_CHEST).sections().get(k).filters.getFirst().min == 123);
			away();
			shot("request");
			press("Close");
			boolean exact = part(id, Part.LOGISTIC_CHEST).rules().exact;
			press("Exact counts");
			until("a rule", () -> part(id, Part.LOGISTIC_CHEST).rules().exact != exact);
			away();
			shot("requester");
		});
		scene("storage", () -> {
			int id = find("a storage chest", Layout.CLASS_CHEST, d -> d.has(Part.LOGISTIC_CHEST) && d.part(Part.LOGISTIC_CHEST).mode() == Part.LogisticChest.STORAGE);
			visit(id);
			press("Storage filter");
			this.input.typeChars("iron");
			this.context.waitTicks(3);
			away();
			shot("picker-items");
			this.input.pressKey(InputConstants.KEY_RETURN);
			until("the filter", () -> part(id, Part.LOGISTIC_CHEST).filterItem() >= 0);
			away();
			shot("storage");
		});
		scene("tank", () -> {
			int id = find("a tank", Layout.CLASS_PIPE, d -> SimHost.active().protos().entity(d.entity().proto()).w() == 3 && d.has(Part.FLUIDS)
					&& d.part(Part.FLUIDS).getFirst().fluid() >= 0);
			visit(id);
			away();
			shot("tank");
		});
		scene("pump", () -> {
			int id = find("a pump", Layout.CLASS_PUMP, d -> d.has(Part.FLUIDS) && d.part(Part.FLUIDS).size() == 2 && d.part(Part.FLUIDS).getFirst().fluid() >= 0
					&& d.facts().stream().anyMatch(f -> f.key() == Layout.FACT_PUMP_FILTER && f.value() == -1));
			visit(id);
			int fluid = part(id, Part.FLUIDS).getFirst().fluid();
			press("Pump filter");
			shot("picker-fluids");
			pick(dev.throughput.Names.of(dev.throughput.Names.Kind.FLUID, SimHost.active().protos().fluids.get(fluid).name()).getString());
			until("the filter", () -> entity(id).fact(Layout.FACT_PUMP_FILTER, -1) == fluid);
			away();
			shot("pump");
		});
		scene("boiler", () -> {
			int id = find("a boiler", Layout.CLASS_BOILER, d -> d.inventory(Layout.ROLE_FUEL) != null && d.inventory(Layout.ROLE_FUEL).slots().getFirst().count() < 5);
			hold(id, "coal");
			slot(Layout.ROLE_FUEL, 0, InputConstants.MOUSE_BUTTON_RIGHT);
			// It may burn it at once, so what counts is that it left the player for good.
			until("one put in", () -> carried() == 4);
			this.context.waitTicks(20);
			check(carried() == 4, "what was put in must not come back");
			away();
			shot("boiler");
		});
		scene("reactor", () -> {
			int id = find("a reactor", Layout.CLASS_REACTOR, d -> true);
			visit(id);
			away();
			shot("reactor");
		});
		scene("generator", () -> {
			int id = find("a generator", Layout.CLASS_GENERATOR, d -> d.has(Part.FLUIDS));
			visit(id);
			away();
			shot("generator");
		});
		scene("beacon", () -> {
			int id = find("a beacon", Layout.CLASS_BEACON, d -> d.part(Part.BEACON) != null && d.part(Part.BEACON).machines().size() > 3
					&& d.inventory(Layout.ROLE_MODULES).slots().getFirst().count() == 0);
			putAndTake(id, Layout.ROLE_MODULES, "speed-module", "beacon");
		});
		scene("research", () -> {
			int id = find("a lab", Layout.CLASS_LAB, d -> d.has(Part.RESEARCH));
			visit(id);
			press("tab:Research");
			away();
			shot("research");
			Part.Research r = part(id, Part.RESEARCH);
			Protos p = SimHost.active().protos();
			int t = 0;

			while (r.current() == t || p.techs.get(t).packs().isEmpty() || r.techs().get(t).level() >= Math.max(1, p.techs.get(t).maxLevel()) || !p.techs.get(t).needs().stream().allMatch(n -> r.techs().get(n).level() > 0)) {
				t++;
			}

			int tech = t;
			String name = dev.throughput.Names.of(dev.throughput.Names.Kind.TECHNOLOGY, p.techs.get(t).name()).getString();
			press("research:search");
			this.input.typeChars(name);
			this.input.pressKey(InputConstants.KEY_RETURN);
			this.context.waitTicks(3);
			press(name);
			shot("research-chosen");
			press("Research now");
			until("research " + name, () -> part(id, Part.RESEARCH).current() == tech);
			press("Stop");
			until("no research", () -> part(id, Part.RESEARCH).current() == -1);
		});
		scene("pole-real", () -> pole("pole-real"));
	}

	/** A click on a pole ends in the statistics of its network. */
	private void pole(String name) {
		int id = find("a pole", Layout.CLASS_POLE, d -> d.fact(Layout.FACT_NETWORK, -1) >= 0 && !d.has(Part.SIGNALS));
		hover(id);
		this.context.waitFor(mc -> Interaction.target() != null && Interaction.target().entity().id() == id, 100);
		this.input.pressKey(o -> o.keyUse);
		this.context.waitFor(mc -> mc.gui.screen() instanceof StatisticsScreen s && s.ready(), 400);
		this.context.waitTicks(20);
		shot(name);
	}

	// ---- every machine ----

	private void size(int w, int h, int scale) {
		this.input.resizeWindow(w, h);
		this.context.runOnClient(mc -> {
			mc.options.guiScale().set(scale);
			mc.resizeGui();
		});
		this.context.waitTicks(4);
	}

	/** Opens it without having to hit it with the crosshair, which small and hollow things make hard. */
	private void open(int id) {
		hover(id);
		this.game.getServer().runOnServer(s -> OpenPayload.handle(new OpenPayload(id), s.getPlayerList().getPlayers().getFirst()));
	}

	/** One of each kind of thing in the world: whatever slots the core gives it can be seen on its screen, if need be by scrolling. */
	private void everySlot() {
		Map<Integer, Integer> kinds = new TreeMap<>();
		int n = SimHost.active().stats().entities() * 2;

		for (int id = 0; id < n; id++) {
			EntityDetail d = entity(id);

			if (d != null && d.surface() == 0) {
				kinds.putIfAbsent(d.entity().proto(), id);
			}
		}

		List<String> wrong = new ArrayList<>();
		int slots = 0;

		for (int id : kinds.values()) {
			String name = SimHost.active().protos().entity(entity(id).entity().proto()).name();
			Set<String> given = given(id);
			slots += given.size();
			open(id);

			// Walls and the like have none.
			if (given.isEmpty()) {
				this.context.waitTicks(10);

				if (!this.context.computeOnClient(mc -> mc.gui.screen() instanceof SimScreen)) {
					continue;
				}
			}

			try {
				shows(id);
			} catch (AssertionError e) {
				wrong.add(name + ": no screen, but slots " + given);
				continue;
			}

			for (int[] size : new int[][] {{960, 720, 3}, {1280, 800, 3}}) {
				size(size[0], size[1], size[2]);
				texts(name + " at " + size[0]);
				Set<String> hidden = hidden(id);

				if (!hidden.isEmpty()) {
					wrong.add(name + " at " + size[0] + " x " + size[1] + ": " + hidden);
					shot("hidden-" + name + "-" + size[0]);
				}

				for (String tab : this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).tabs())) {
					press("tab:" + tab);
					texts(name + ", " + tab + ", at " + size[0]);
					press("tab:" + tab);
				}
			}

			close();
		}

		log("slots: " + kinds.size() + " kinds, " + slots + " slots");
		check(wrong.isEmpty(), String.join("\n", wrong));
	}

	private static Set<String> given(int id) {
		Set<String> given = new TreeSet<>();
		entity(id).inventories().forEach(i -> IntStream.range(0, i.slots().size()).forEach(k -> given.add(i.role() + "." + k)));
		return given;
	}

	/** Slots that never come into sight. On a belt each thing has one, and is gone the next moment: then it is looked for again. */
	private Set<String> hidden(int id) {
		Set<String> hidden = Set.of();

		for (int i = 0; i < 5; i++) {
			hidden = given(id);
			hidden.removeAll(seen(id));
			hidden.retainAll(given(id));

			if (hidden.isEmpty()) {
				break;
			}
		}

		return hidden;
	}

	/** Every slot that comes into sight on the way down the page. */
	private Set<String> seen(int id) {
		Set<String> seen = new TreeSet<>();
		aim(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).middle()), "the page");

		for (int at = -1; at != scrolled();) {
			at = scrolled();
			seen.addAll(this.context.computeOnClient(mc -> {
				List<String> now = new ArrayList<>();

				for (EntityDetail.Inventory i : ThroughputClient.sim().detail(id).inventories()) {
					for (int k = 0; k < i.slots().size(); k++) {
						if (((SimScreen) mc.gui.screen()).slotCentre(i.role(), k) != null) {
							now.add(i.role() + "." + k);
						}
					}
				}

				return now;
			}));
			this.input.scroll(-1);
			this.context.waitTick();
		}

		this.input.scroll(100);
		this.context.waitTick();
		check(scrolled() == 0, "the page must scroll back");
		return seen;
	}

	private int scrolled() {
		return this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).scrolled());
	}

	/** The same screen in a middle, a small and a large window. */
	private void sort(int id) {
		visit(id);
		away();
		shot("menu-sort-before");
		Map<Integer, Integer> was = contents(id);
		press("Sort");
		until("order", () -> disorder(entity(id)) == 0);
		away();
		shot("menu-sort-after");
		// Arms go on putting in and taking out meanwhile.
		check(contents(id).keySet().containsAll(was.keySet()) || was.size() > 3, "nothing is lost: " + was + " and now " + contents(id));
	}

	private void throwAway() {
		int id = find("a full tank", Layout.CLASS_PIPE, d -> SimHost.active().protos().entity(d.entity().proto()).w() == 3 && d.part(Part.FLUIDS).getFirst().amount() > 0);
		visit(id);
		Part.Tank was = part(id, Part.FLUIDS).getFirst();
		aim(this.context.computeOnClient(mc -> centre(mc, "Throw it away")), "the cross");
		this.context.waitTicks(4);
		shot("menu-tank-throw-away");
		press("Throw it away");
		until("an emptier tank", () -> part(id, Part.FLUIDS).getFirst().amount() < was.amount() / 2);
	}

	private void colours() {
		int id = find("a stop nobody painted", Layout.CLASS_TRAIN_STOP, d -> d.has(Part.STOP) && d.part(Part.STOP).colour() < 0);
		visit(id);
		press("Painted");
		until("a colour", () -> part(id, Part.STOP).colour() >= 0);
		int first = part(id, Part.STOP).colour();
		press("Green");
		until("another green", () -> (part(id, Part.STOP).colour() ^ first) << 16 >>> 24 != 0 && ((part(id, Part.STOP).colour() ^ first) & 0xFF00FF) == 0);
		sizes("stop-painted");
		press("Painted");
		until("no colour", () -> part(id, Part.STOP).colour() < 0);
		close();
		int engine = find("a locomotive", Layout.CLASS_STOCK, d -> d.has(Part.TRAIN) && d.has(Part.CARRIAGE) && d.part(Part.CARRIAGE).kind() == 0);
		boolean manual = part(engine, Part.TRAIN).manual();
		// It has to stand while one looks at it.
		this.context.runOnClient(mc -> ThroughputClient.sim().push(Action.setTrainManual(engine, true)));
		until("a train that stands", () -> part(engine, Part.TRAIN).speed() == 0);
		visit(engine);
		sizes("locomotive");
		this.context.runOnClient(mc -> ThroughputClient.sim().push(Action.setTrainManual(engine, manual)));
	}

	private Schedule orders(int engine) {
		return part(engine, Part.TRAIN).schedule();
	}

	/** From the server, for a train that has left is out of a player's reach. */
	private void drives(int engine, boolean manual) {
		this.game.getServer().runOnServer(s -> SimHost.active().tell(Action.setTrainManual(engine, manual)));
		until("its driver", () -> part(engine, Part.TRAIN).manual() == manual);
	}

	/** Made by hand, and then the train does it: it leaves for the stop of the interrupt, not for the next of its schedule. */
	private void interrupts() {
		int engine = find("a locomotive that goes about", Layout.CLASS_STOCK, d -> d.has(Part.TRAIN) && d.has(Part.CARRIAGE) && d.part(Part.CARRIAGE).kind() == 0
				&& d.part(Part.TRAIN).schedule().stops.size() > 1);
		boolean manual = part(engine, Part.TRAIN).manual();
		drives(engine, true);
		until("a train that stands", () -> part(engine, Part.TRAIN).speed() == 0);
		visit(engine);
		press("tab:Schedule");
		int n = orders(engine).interrupts.size();
		press("Interrupt");
		until("an interrupt", () -> orders(engine).interrupts.size() == n + 1);
		this.context.waitTicks(4);
		away();
		shot("menu-interrupt-new");
		type("Interrupt name", "Nobody aboard");
		until("its name", () -> orders(engine).interrupts.get(n).name.equals("Nobody aboard"));
		press("What has to happen");
		pick("no passenger");
		until("when", () -> orders(engine).interrupts.get(n).when.size() == 1 && orders(engine).interrupts.get(n).when.getFirst().kind == Schedule.Kind.NO_PASSENGER);
		press("Add a stop");
		String to = part(engine, Part.STATIONS).getFirst();
		pick(to);
		until("where to", () -> orders(engine).interrupts.get(n).targets.size() == 1 && orders(engine).interrupts.get(n).targets.getFirst().station.equals(to));
		press("Even during another");
		until("even during another", () -> orders(engine).interrupts.get(n).insideInterrupt);
		press("Even during another");
		until("not during another", () -> !orders(engine).interrupts.get(n).insideInterrupt);
		sizes("interrupt");
		press("Back");
		toTheEnd();
		away();
		shot("menu-interrupts");
		close();
		drives(engine, false);
		boolean gone = false;

		for (int i = 0; i < 120 && !gone; i++) {
			this.context.waitTicks(10);
			gone = orders(engine).stops.stream().anyMatch(o -> o.byInterrupt && o.temporary && o.station.equals(to));
		}

		check(gone, "the train goes where the interrupt says");
		drives(engine, true);
		until("a train that stands again", () -> part(engine, Part.TRAIN).speed() == 0);
		visit(engine);
		press("tab:Schedule");
		toTheEnd();
		press("Remove interrupt " + (n + 1));
		until("no interrupt", () -> orders(engine).interrupts.size() == n);
		close();
		drives(engine, manual);
	}

	/** How often a thing stands behind one it should stand before, or behind a gap. */
	private static int disorder(EntityDetail d) {
		int out = 0;
		Set<Integer> done = new HashSet<>();
		int last = -1;
		boolean gap = false;

		for (EntityDetail.Slot slot : d.inventory(Layout.ROLE_MAIN) == null ? List.<EntityDetail.Slot>of() : d.inventory(Layout.ROLE_MAIN).slots()) {
			if (slot.count() == 0) {
				gap = true;
				continue;
			}

			int kind = slot.item() << 8 | slot.quality();
			out += gap || kind != last && !done.add(kind) ? 1 : 0;
			last = kind;
		}

		return out;
	}

	private Map<Integer, Integer> contents(int id) {
		Map<Integer, Integer> out = new TreeMap<>();
		entity(id).inventory(Layout.ROLE_MAIN).slots().stream().filter(s -> s.count() > 0).forEach(s -> out.merge(s.item(), s.count(), Integer::sum));
		return out;
	}

	/** What all of these can say of themselves, by class. */
	private static final Set<Integer> TELLS = Set.of(Layout.CLASS_CRAFTER, Layout.CLASS_DRILL, Layout.CLASS_LAB, Layout.CLASS_INSERTER, Layout.CLASS_PUMP, Layout.CLASS_BOILER,
			Layout.CLASS_GENERATOR, Layout.CLASS_SOURCE, Layout.CLASS_REACTOR, Layout.CLASS_RADAR, Layout.CLASS_TURRET, Layout.CLASS_ROBOPORT, Layout.CLASS_BEACON, Layout.CLASS_DEVICE,
			Layout.CLASS_THRUSTER, Layout.CLASS_COLLECTOR);

	/** Whatever runs says what it is doing, or why it does nothing; what each kind says is noted. */
	private void states() {
		Map<Integer, List<EntityDetail>> some = new TreeMap<>();
		int n = SimHost.active().stats().entities() * 2;

		for (int id = 0; id < n; id++) {
			EntityDetail d = entity(id);

			if (d != null && TELLS.contains(d.entityClass())) {
				List<EntityDetail> of = some.computeIfAbsent(d.entity().proto(), k -> new ArrayList<>());

				if (of.size() < 200) {
					of.add(d);
				}
			}
		}

		List<String> silent = new ArrayList<>();
		some.forEach((proto, all) -> {
			Set<String> said = this.context.computeOnClient(mc -> all.stream().map(d -> State.of(d).text().replaceAll("[0-9]+", "#")).collect(Collectors.toCollection(TreeSet::new)));
			String name = SimHost.active().protos().entity(proto).name();
			log("says " + name + ": " + String.join(" | ", said));

			if (said.contains("")) {
				silent.add(name);
			}
		});
		check(silent.isEmpty(), "these say nothing of themselves: " + silent);
	}

	private void sizes(String name) {
		for (int[] size : new int[][] {{960, 720, 3}, {1920, 1080, 3}, {1280, 800, 3}}) {
			size(size[0], size[1], size[2]);
			away();
			shot("menu-" + name + "-" + size[0]);
		}
	}

	private static int proto(String name) {
		return IntStream.range(0, SimHost.active().protos().entities.size()).filter(i -> SimHost.active().protos().entity(i).name().equals(name)).findFirst().orElse(-1);
	}

	private void showroom() {
		scene("every slot", this::everySlot);
		scene("states of the showroom", this::states);
		scene("splitter", () -> {
			int id = find("a splitter", Layout.CLASS_BELT, d -> d.fact(Layout.FACT_IN_SIDE, -1) >= 0);
			visit(id);
			press("Input: left first");
			press("Output: right first");
			until("both sides", () -> entity(id).fact(Layout.FACT_IN_SIDE, -1) == 0 && entity(id).fact(Layout.FACT_OUT_SIDE, -1) == 1);
			press("Splitter filter");
			pick("iron gear");
			until("its filter", () -> entity(id).fact(Layout.FACT_SPLIT_FILTER, -1) >= 0);
			away();
			shot("menu-splitter-set");
			press("Output: none first");
			until("no filter without a side", () -> entity(id).fact(Layout.FACT_SPLIT_FILTER, 0) < 0);
		});
		scene("turret", () -> {
			int id = find("a turret", Layout.CLASS_TURRET, d -> d.has(Part.TURRET) && d.part(Part.TURRET).foes().size() > 2);
			visit(id);

			for (int n = 1; n < 3; n++) {
				int k = n;
				press("Add");
				this.input.pressKey(InputConstants.KEY_RETURN);
				until("target " + k, () -> part(id, Part.TURRET).first().size() == k);
				this.context.waitTicks(4);
			}

			press("Nothing but these");
			until("only those", () -> part(id, Part.TURRET).only());
			away();
			shot("menu-turret-set");
		});
		scene("silo", () -> {
			int id = find("a silo", Layout.CLASS_CRAFTER, d -> d.has(Part.SILO));
			visit(id);
			press("Load what platforms ask for");
			until("an automatic silo", () -> part(id, Part.SILO).automatic());
			away();
			shot("menu-silo-set");
		});
		scene("burner arm", () -> {
			int id = find("a burner arm", Layout.CLASS_INSERTER, d -> d.energy() == Layout.ENERGY_BURNER);
			hold(id, "coal");

			if (entity(id).inventory(Layout.ROLE_FUEL) != null) {
				slot(Layout.ROLE_FUEL, 0, InputConstants.MOUSE_BUTTON_RIGHT);
				until("its fuel", () -> carried() == 4);
			}

			aim(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).playerSlotCentre(27)), "the hotbar");
			this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
			press("At most at once");
			sizes("burner-arm");
		});
	}

	// ---- pictures of the menus in a real factory ----

	private void menus() {
		scene("by hand", this::byHand);
		scene("assembler", () -> {
			int id = find("an assembler", Layout.CLASS_CRAFTER, d -> d.status() == Layout.STATUS_WORKING && d.has(Part.RECIPES) && d.inventory(Layout.ROLE_INPUT) != null
					&& d.inventory(Layout.ROLE_INPUT).slots().size() >= 3 && d.inventory(Layout.ROLE_MODULES) != null && d.bonusProgress() > 0);
			visit(id);
			sizes("assembler");
			press("Change");
			sizes("recipes");
			aim(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).buttonCentre("group 3")), "a group");
			this.context.waitTicks(4);
			shot("menu-recipes-group");
			this.input.typeChars("plate");
			this.context.waitTicks(3);
			away();
			shot("menu-recipes-search");
		});
		scene("furnace", () -> {
			visit(find("a furnace", Layout.CLASS_CRAFTER, d -> d.status() == Layout.STATUS_WORKING && !d.has(Part.RECIPES)));
			sizes("furnace");
		});
		scene("arm", () -> {
			visit(find("an arm with filters", Layout.CLASS_INSERTER, d -> d.fact(Layout.FACT_FILTERING, 0) != 0 && d.surface() == 0
					&& d.inventory(Layout.ROLE_MAIN).slots().stream().anyMatch(s -> s.filter() >= 0 || s.item() >= 0)));
			sizes("arm");
		});
		scene("chest", () -> {
			int id = find("a chest", Layout.CLASS_CHEST, d -> !d.has(Part.LOGISTIC_CHEST) && d.inventory(Layout.ROLE_MAIN).slots().size() >= 40
					&& d.inventory(Layout.ROLE_MAIN).bar() < d.inventory(Layout.ROLE_MAIN).slots().size() && d.inventory(Layout.ROLE_MAIN).slots().getFirst().count() > 0);
			visit(id);
			sizes("chest");
			int shut = entity(id).inventory(Layout.ROLE_MAIN).bar();
			aim(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).slotCentre(Layout.ROLE_MAIN, shut)), "a closed place");
			this.context.waitTicks(4);
			shot("menu-chest-closed");
		});
		scene("requester", () -> {
			visit(find("a requester chest", Layout.CLASS_CHEST, d -> d.has(Part.LOGISTIC_CHEST) && d.part(Part.LOGISTIC_CHEST).mode() == Part.LogisticChest.REQUESTER
					&& d.part(Part.LOGISTIC_CHEST).sections().stream().anyMatch(s -> s.filters.size() > 2)));
			sizes("requester");
		});
		scene("pole", () -> pole("menu-pole"));
		picture("silo", Layout.CLASS_CRAFTER, d -> d.has(Part.SILO));
		scene("where a rocket goes", () -> {
			visit(find("a silo with a rocket", Layout.CLASS_CRAFTER, d -> d.has(Part.SILO) && d.part(Part.SILO).rocket() == Part.Silo.READY && d.part(Part.SILO).overhead().size() > 1));
			press("Launch to...");
			away();
			shot("menu-silo-platforms");
		});
		scene("a new platform asked for", () -> {
			int id = find("a silo at a place", Layout.CLASS_CRAFTER, d -> d.has(Part.SILO) && d.part(Part.SILO).place() >= 0);
			int before = part(id, Part.SILO).overhead().size();
			visit(id);
			press("New platform...");
			away();
			shot("menu-silo-new-platform");
			pick("Far shore");
			until("a platform of that name", () -> part(id, Part.SILO).overhead().size() == before + 1
					&& part(id, Part.SILO).overhead().stream().anyMatch(o -> o.name().equals("Far shore")));
			away();
			shot("menu-silo-asked");
		});
		picture("drill", Layout.CLASS_DRILL, d -> d.progress() > 0 && d.fact(Layout.FACT_ORE_KIND, -1) >= 0);
		picture("gun-turret", Layout.CLASS_TURRET, d -> d.inventory(Layout.ROLE_AMMO) != null);
		picture("laser-turret", Layout.CLASS_TURRET, d -> d.energy() == Layout.ENERGY_ELECTRIC);
		picture("beacon", Layout.CLASS_BEACON, d -> d.part(Part.BEACON).machines().size() > 3);
		picture("tank", Layout.CLASS_PIPE, d -> SimHost.active().protos().entity(d.entity().proto()).w() == 3 && d.part(Part.FLUIDS).getFirst().fluid() >= 0);
		picture("pump", Layout.CLASS_PUMP, d -> d.fact(Layout.FACT_PUMP_FLOW, 0) > 0);
		picture("roboport", Layout.CLASS_ROBOPORT, d -> d.has(Part.LOGISTIC_NETWORK));
		picture("stop", Layout.CLASS_TRAIN_STOP, d -> d.has(Part.STOP) && d.part(Part.STOP).trains() > 0);
		picture("belt", Layout.CLASS_BELT, d -> d.fact(Layout.FACT_BELT_ITEMS, 0) > 4);
		picture("splitter", Layout.CLASS_BELT, d -> d.fact(Layout.FACT_IN_SIDE, -1) >= 0);
		picture("lab", Layout.CLASS_LAB, d -> true);
		picture("train", Layout.CLASS_STOCK, d -> d.has(Part.TRAIN) && !d.part(Part.TRAIN).schedule().stops.isEmpty());
		picture("landing-pad", Layout.CLASS_CHEST, d -> d.has(Part.DOCK) && !d.part(Part.DOCK).hub());
		picture("collector", Layout.CLASS_COLLECTOR, d -> d.has(Part.COLLECTOR));
		picture("hub", Layout.CLASS_CHEST, d -> d.has(Part.SHIP));
		scene("hub", () -> {
			int id = find("a hub", Layout.CLASS_CHEST, d -> d.has(Part.SHIP) && d.part(Part.SHIP).schedule().stops.size() > 1);
			visit(id);
			press("tab:Orders");
			away();
			shot("menu-hub-orders");
			boolean paused = part(id, Part.SHIP).paused();
			press(paused ? "Paused" : "Automatic");
			until("a pause, or its end", () -> part(id, Part.SHIP).paused() != paused);
			int stops = part(id, Part.SHIP).schedule().stops.size();
			press("Remove stop 1");
			until("a stop less", () -> part(id, Part.SHIP).schedule().stops.size() == stops - 1);
			int n = part(id, Part.SHIP).schedule().interrupts.size();
			press("Interrupt");
			until("an interrupt", () -> part(id, Part.SHIP).schedule().interrupts.size() == n + 1);
			this.context.waitTicks(4);
			press("What has to happen");
			pick("damage taken");
			until("when", () -> part(id, Part.SHIP).schedule().interrupts.get(n).when.size() == 1);
			press("Add a stop");
			this.context.waitTicks(2);
			this.input.pressKey(InputConstants.KEY_RETURN);
			until("where to", () -> part(id, Part.SHIP).schedule().interrupts.get(n).targets.size() == 1);
			away();
			shot("menu-hub-interrupt");
			press("Back");
			toTheEnd();
			press("Remove interrupt " + (n + 1));
			until("no interrupt", () -> part(id, Part.SHIP).schedule().interrupts.size() == n);
		});
		scene("goods dropped from a hub", () -> {
			int id = find("a hub over a landing pad, with goods", Layout.CLASS_CHEST, d -> d.has(Part.SHIP) && d.has(Part.DOCK) && d.part(Part.DOCK).pad()
					&& d.inventory(Layout.ROLE_MAIN).slots().stream().anyMatch(o -> o.count() > 0));
			visit(id);
			// It must not leave meanwhile.
			boolean paused = part(id, Part.SHIP).paused();
			this.context.runOnClient(mc -> ThroughputClient.sim().push(Action.setPlatformPaused(part(id, Part.SHIP).id(), true)));
			until("a pause", () -> part(id, Part.SHIP).paused());
			EntityDetail.Slot first = entity(id).inventory(Layout.ROLE_MAIN).slots().stream().filter(o -> o.count() > 0).findFirst().orElseThrow();
			int before = contents(id).get(first.item());
			press("Drop to ");
			away();
			shot("menu-hub-drop");
			this.input.pressKey(InputConstants.KEY_RETURN);
			this.context.waitTicks(4);
			away();
			shot("menu-hub-drop-many");
			pick("one");
			until("a pod with one of them", () -> contents(id).getOrDefault(first.item(), 0) < before);
			this.context.runOnClient(mc -> ThroughputClient.sim().push(Action.setPlatformPaused(part(id, Part.SHIP).id(), paused)));
		});
		picture("reactor", Layout.CLASS_REACTOR, d -> true);
		picture("turbine", Layout.CLASS_GENERATOR, d -> d.has(Part.FLUIDS));
		picture("accumulator", Layout.CLASS_SOURCE, d -> d.fact(Layout.FACT_CHARGE_CAPACITY, 0) > 0);
	}

	private static String recipe(String name) {
		return Names.of(Names.Kind.RECIPE, name).getString();
	}

	private boolean shown(String name) {
		return this.context.computeOnClient(mc -> centre(mc, name)) != null;
	}

	/** Goes through the groups until this is among what can be made by hand. */
	private void group(String name) {
		for (int i = 1; !shown(name) && shown("group " + i); i++) {
			press("group " + i);
		}

		check(shown(name), name + " can be made by hand");
	}

	/** The screen for making things by hand. */
	private void byHand() {
		command("clear @a");

		for (String give : List.of("minecraft:iron_ingot 64", "minecraft:copper_ingot 64", "minecraft:cobblestone 40", "minecraft:coal 30", "throughput:item[throughput:sim_item=\"electronic-circuit\"] 12")) {
			command("give @a " + give);
		}

		this.context.waitTicks(20);
		// What the game says of the new things in the bag.
		this.context.runOnClient(mc -> mc.gui.toastManager().clear());
		this.input.pressKey(o -> Hands.OPEN);
		this.context.waitFor(mc -> mc.gui.screen() instanceof HandScreen);
		this.context.waitTicks(20);
		sizes("hands");
		group(recipe("iron-gear-wheel"));
		sizes("hands-group");
		aim(this.context.computeOnClient(mc -> centre(mc, recipe("iron-gear-wheel"))), "a gear wheel");
		this.context.waitTicks(4);
		shot("menu-hands-tip");
		int before = this.context.computeOnClient(mc -> mc.player.getInventory().countItem(Items.IRON_INGOT));

		for (String what : List.of("iron-gear-wheel", "copper-cable", "iron-stick")) {
			for (int i = 0; i < 2; i++) {
				press(recipe(what), InputConstants.MOUSE_BUTTON_RIGHT);
			}
		}

		until("six jobs", () -> this.context.computeOnClient(mc -> Hands.now().jobs().size()) >= 5);
		sizes("hands-busy");

		// Some fifteen seconds of work.
		for (int i = 0; i < 6 && this.context.computeOnClient(mc -> !Hands.now().jobs().isEmpty()); i++) {
			this.context.waitTicks(100);
		}

		check(this.context.computeOnClient(mc -> Hands.now().jobs().isEmpty()), "all of it gets done");
		check(this.context.computeOnClient(mc -> mc.player.getInventory().countItem(Items.IRON_INGOT)) < before, "it takes iron");
		type("picker", "belt");
		away();
		shot("menu-hands-search");
		type("picker", "");
		log(this.context.computeOnClient(mc -> {
			Protos p = ThroughputClient.any().protos();
			Handiwork.Book book = Handiwork.Book.of(p, ThroughputClient.any().force(Hands.now().force()).byHand());
			Map<Integer, Integer> stock = Hands.stock(p, mc.player.getInventory());
			long start = System.nanoTime();
			int can = (int) book.known().stream().filter(r -> Handiwork.most(book, r, stock, Handiwork.MOST) > 0).count();
			return "counting all " + book.known().size() + " recipes by hand, " + can + " of them possible, takes " + (System.nanoTime() - start) / 1000 + " us";
		}));
		// The same key closes it.
		this.input.pressKey(o -> Hands.OPEN);
		this.context.waitFor(mc -> mc.gui.screen() == null);
		command("clear @a");
	}

	/** The screen of the first that will do, in a middle and a small window. */
	private void picture(String name, int entityClass, Predicate<EntityDetail> good) {
		scene("picture of " + name, () -> {
			visit(find(name, entityClass, good));

			for (int[] size : new int[][] {{960, 720, 3}, {1280, 800, 3}}) {
				size(size[0], size[1], size[2]);
				away();
				shot("menu-" + name + "-" + size[0]);
			}

			// The lower end of a long one.
			aim(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).middle()), "the page");

			for (int at = -1; at != scrolled();) {
				at = scrolled();
				this.input.scroll(-1);
				this.context.waitTick();
			}

			if (scrolled() > 0) {
				away();
				shot("menu-" + name + "-end");
			}
		});
	}

	private int carried() {
		return this.context.computeOnClient(mc -> mc.player.containerMenu.getCarried().getCount());
	}

	/** Opens the screen with five of an item on the cursor. */
	private void hold(int id, String item) {
		command("clear @a");
		command("give @a throughput:item[throughput:sim_item=\"" + item + "\"] 5");
		visit(id);
		aim(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).playerSlotCentre(27)), "the hotbar");
		this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		until("the item on the cursor", () -> carried() == 5);
	}

	/** One of five into the machine and back again. */
	private void putAndTake(int id, int role, String item, String name) {
		hold(id, item);
		slot(role, 0, InputConstants.MOUSE_BUTTON_RIGHT);
		until("one put in", () -> entity(id).inventory(role).slots().getFirst().count() == 1);
		check(carried() == 4, "four must be left on the cursor");
		// Away from the panel would drop them.
		aim(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).playerSlotCentre(27)), "the hotbar");
		this.input.pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTicks(4);
		away();
		shot(name);
		slot(role, 0, InputConstants.MOUSE_BUTTON_LEFT);
		until("and taken out", () -> entity(id).inventory(role).slots().getFirst().count() == 0
				&& carried() == 1);
	}

	private void train(int id) {
		visit(id);
		away();
		shot("train");
		press("tab:Schedule");
		away();
		shot("train-schedule");
		int n = part(id, Part.TRAIN).schedule().stops.size();
		press("Automatic");
		until("manual", () -> part(id, Part.TRAIN).manual());
		press("Add a stop");
		shot("picker-stops");
		String name = part(id, Part.STATIONS).getFirst();
		pick(name);
		until("a stop more", () -> part(id, Part.TRAIN).schedule().stops.size() == n + 1);

		toTheEnd();
		press("Wait for something at stop " + (n + 1));
		pick("item count");
		until("a condition", () -> part(id, Part.TRAIN).schedule().stops.getLast().wait.size() == 1);
		type("Wait " + (n + 1) + ".1 count", "2k");
		until("its count", () -> part(id, Part.TRAIN).schedule().stops.getLast().wait.getFirst().count == 2000);
		away();
		shot("train-edited");
		press("Earlier: stop " + (n + 1));
		until("the stop moved", () -> part(id, Part.TRAIN).schedule().stops.get(n - 1).wait.size() == 1
				&& part(id, Part.TRAIN).schedule().stops.get(n - 1).wait.getFirst().count == 2000);
		press("Remove stop " + n);
		until("the stop gone", () -> part(id, Part.TRAIN).schedule().stops.size() == n);
	}

	/** Down the list of orders. */
	private void toTheEnd() {
		aim(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).buttonCentre("Stop 1")), "the list");

		for (int i = 0; i < 30; i++) {
			this.input.scroll(-1);
		}

		this.context.waitTicks(3);
	}

	private void packs() {
		int id = find("a lab", Layout.CLASS_LAB, d -> true);
		Protos p = SimHost.active().protos();
		int pack = p.techs.stream().flatMap(t -> t.packs().stream()).findFirst().orElseThrow().item();
		command("clear @a");
		visit(id);
		// Not in the hotbar alone: what is made by hand lies in the bag.
		for (String place : new String[] {"hotbar.1", "inventory.1"}) {
			command("item replace entity @a " + place + " with throughput:item[throughput:sim_item=\"" + p.items.get(pack).name() + "\"] 5");
			this.context.waitTicks(4);
			int had = holds(id, pack);
			double[] at = this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).playerSlotCentre(place.startsWith("hotbar") ? 28 : 1));
			aim(at, place);
			this.context.waitTicks(2);
			this.context.runOnClient(mc -> {
				MouseButtonEvent e = new MouseButtonEvent(at[0], at[1], new MouseButtonInfo(InputConstants.MOUSE_BUTTON_LEFT, InputConstants.MOD_SHIFT));
				mc.gui.screen().mouseClicked(e, false);
				mc.gui.screen().mouseReleased(e);
			});
			until("packs out of " + place + " in the lab, which had " + had, () -> holds(id, pack) > had);
		}

		shot("lab-packs");
	}

	private static int holds(int id, int item) {
		return entity(id).inventory(Layout.ROLE_INPUT).slots().stream().filter(k -> k.item() == item).mapToInt(EntityDetail.Slot::count).sum();
	}

	private void wagon(int id) {
		List<Integer> cars = part(id, Part.TRAIN).cars();
		int k = 1;

		while (k < cars.size() && entity(cars.get(k)).inventory(Layout.ROLE_MAIN) == null) {
			k++;
		}

		check(k < cars.size(), "no cargo wagon");
		// From the one before it, for a train may be longer than a player's reach.
		visit(cars.get(k - 1));
		press("carriage " + (k + 1));
		int wagon = cars.get(k);
		shows(wagon);
		slot(Layout.ROLE_MAIN, 1, InputConstants.MOUSE_BUTTON_MIDDLE);
		pick("coal");
		until("a filter", () -> entity(wagon).inventory(Layout.ROLE_MAIN).slots().get(1).filter() >= 0);
		away();
		shot("wagon");
	}

	private void roboport() {
		int id = find("a roboport", Layout.CLASS_ROBOPORT, d -> d.inventory(Layout.ROLE_ROBOTS) != null && !d.inventory(Layout.ROLE_ROBOTS).slots().isEmpty()
				&& d.has(Part.LOGISTIC_NETWORK));
		visit(id);
		away();
		shot("roboport");
		int held = entity(id).inventory(Layout.ROLE_ROBOTS).slots().getFirst().count();
		slot(Layout.ROLE_ROBOTS, 0, InputConstants.MOUSE_BUTTON_RIGHT);
		until("robots out", () -> this.context.computeOnClient(mc -> mc.player.containerMenu.getCarried().getCount()) > 0);
		log("took " + this.context.computeOnClient(mc -> mc.player.containerMenu.getCarried().getCount()) + " robots of " + held);
		slot(Layout.ROLE_MAIN, 0, InputConstants.MOUSE_BUTTON_LEFT);
		press("tab:Network");
		away();
		shot("network");
		press("network:search");
		this.input.typeChars("plate");
		this.context.waitTicks(3);
		away();
		shot("network-search");
	}
}
