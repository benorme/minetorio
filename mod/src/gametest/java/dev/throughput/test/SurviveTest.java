package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.CreativeTab;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.Hands;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.HandScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.HandPayload;
import dev.throughput.sim.PlacePayload;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Arrays;
import java.util.Collection;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.BooleanSupplier;
import java.util.function.Function;
import java.util.stream.IntStream;
import java.util.stream.Stream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.TestInput;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.fabricmc.fabric.api.client.message.v1.ClientReceiveMessageEvents;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.core.BlockPos;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.item.crafting.CraftingInput;
import net.minecraft.world.item.crafting.RecipeType;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.storage.LevelResource;

/**
 * The start of a world, as somebody has it who has only just put the mod in. {@code -Pordinary=<file>} goes on with
 * the rules of that file: the first machines, making things by hand, and what that opens.
 */
public final class SurviveTest implements FabricClientGameTest {
	private final List<String> chat = new CopyOnWriteArrayList<>();
	private ClientGameTestContext context;
	private TestInput input;
	private TestSingleplayerContext game;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		this.input = context.getInput();
		ClientReceiveMessageEvents.GAME.register((text, overlay) -> this.chat.add(text.getString()));
		Path yard = Path.of("survive-yard.tps").toAbsolutePath();

		try (InputStream in = SurviveTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
			forget();
			stranger(yard);
			greeted();
			untouched();
			older();
			String file = System.getProperty("throughput.test.ordinary");

			if (file != null) {
				forget();
				survive(Path.of(file));
			}
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		Throughput.LOG.info("SURVIVE all well");
	}

	// ---- helpers ----

	/** As on a computer that has never seen the mod. */
	private static void forget() throws IOException {
		Path ours = FabricLoader.getInstance().getGameDir().resolve("throughput");

		if (Files.isDirectory(ours)) {
			try (Stream<Path> all = Files.walk(ours)) {
				for (Path p : all.sorted(Comparator.reverseOrder()).toList()) {
					Files.delete(p);
				}
			}
		}
	}

	private TestSingleplayerContext world() {
		TestSingleplayerContext g = this.context.worldBuilder().adjustSettings(w -> {
			w.setGameMode(WorldCreationUiState.SelectedGameMode.SURVIVAL);
			w.setAllowCommands(false);
		}).create();
		this.game = g;
		return g;
	}

	private <T> T host(Function<MinecraftServer, T> f) {
		return this.game.getServer().computeOnServer(f::apply);
	}

	private static ServerPlayer player(MinecraftServer s) {
		return s.getPlayerList().getPlayers().getFirst();
	}

	/** Typed by the player, who may not cheat. */
	private void type(String command) {
		this.chat.clear();
		this.context.runOnClient(mc -> mc.player.connection.sendCommand(command));
	}

	private void hears(String what) {
		until("one is told: " + what, 20, () -> this.chat.stream().anyMatch(t -> t.contains(what)));
	}

	private void until(String what, int seconds, BooleanSupplier done) {
		for (int i = 0; i < seconds * 10; i++) {
			if (done.getAsBoolean()) {
				return;
			}

			this.context.waitTicks(2);

			try {
				Thread.sleep(80);
			} catch (InterruptedException e) {
				throw new AssertionError(e);
			}
		}

		throw new AssertionError("not in " + seconds + " s: " + what + "; the chat says " + this.chat);
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("survive-" + name).withSize(1600, 900).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private Path saved() {
		return host(s -> s.getWorldPath(LevelResource.ROOT).resolve("throughput"));
	}

	private int offered() {
		return this.context.computeOnClient(mc -> CreativeTab.tabs().stream().mapToInt(t -> t.getDisplayItems().size()).sum());
	}

	// ---- the start ----

	private void stranger(Path yard) {
		this.chat.clear();

		try (TestSingleplayerContext g = world()) {
			hears("There are no machines on this computer yet");
			shot("stranger");
			check(host(s -> SimHost.active() == null), "nothing runs without rules");
			this.chat.clear();
			type("throughput");
			hears("in the list of worlds, or");
			type("throughput start nothing");
			hears("There is no file ");
			hears("or of a file that ends in .tps");
			type("throughput start " + FabricLoader.getInstance().getGameDir().toAbsolutePath());
			hears("is not a factory file");
			type("throughput start \"" + yard + "\"");
			until("the owner of a world may begin without cheating", 20, () -> host(s -> SimHost.active() != null));
			type("throughput");
			hears("The rules of this world are from survive-yard.tps");
			shot("told");
		}

		this.chat.clear();
	}

	/** Whoever comes for the first time is told how to make things, once, and nothing of ore: that one finds with one's own eyes. */
	private void greeted() {
		String line = "to make machines by hand";
		TestWorldSave save;

		try (TestSingleplayerContext g = this.context.worldBuilder().setUseConsistentSettings(false).adjustSettings(w -> {
			w.setSeed("3");
			Which.fields(w);
			w.setGameMode(WorldCreationUiState.SelectedGameMode.SURVIVAL);
			w.setAllowCommands(false);
		}).create()) {
			this.game = g;
			save = g.getWorldSave();
			hears(line);
			this.context.waitTicks(60);
			silent();
			check(this.chat.stream().filter(t -> t.contains(line)).count() == 1, "once: " + this.chat);
			type("throughput");
			hears("Commands: ");
			check(this.chat.stream().noneMatch(t -> t.contains("throughput field")), "nor does the help speak of the command for our tests: " + this.chat);
			this.chat.clear();
			type("throughput field");
			hears("Stone: ");
			check(this.chat.stream().filter(t -> t.contains(" blocks ")).count() == 4, "the way to four ores: " + this.chat);
			shot("way");
			this.chat.clear();
			type("throughput field oil");
			hears("oil<--[HERE]");
			this.chat.clear();
		}

		try (TestSingleplayerContext g = save.open()) {
			this.game = g;
			this.context.waitTicks(40);
			check(this.chat.stream().noneMatch(t -> t.contains(line)), "and not again: " + this.chat);
			silent();
		}

		this.chat.clear();
	}

	/** Nobody has said a word of ore. */
	private void silent() {
		check(this.chat.stream().noneMatch(t -> t.toLowerCase(Locale.ROOT).matches(".*\\b(ore|iron|copper|coal|stone|blocks (north|east|south|west))\\b.*")), "nobody speaks of ore: " + this.chat);
	}

	private void untouched() throws IOException {
		TestWorldSave save;
		Path ours;

		try (TestSingleplayerContext g = world()) {
			save = g.getWorldSave();
			ours = saved();
			check(host(s -> SimHost.active() != null), "a new world has a core from the start");
			this.context.waitTicks(60);
			check(this.chat.isEmpty(), "nobody is told anything: " + this.chat);
			check(host(s -> SimHost.active().ticks()) == 0, "it sleeps until somebody builds");
			g.getServer().runCommand("gamemode creative @a");
			this.context.waitTicks(5);
			this.input.pressKey(o -> o.keyInventory);
			this.context.waitTicks(5);
			check(offered() > 10, "all of it is in the inventory at once, not " + offered());
			this.input.pressKey(InputConstants.KEY_ESCAPE);
			this.context.waitTicks(5);
			g.getServer().runOnServer(s -> s.saveEverything(true, true, false));
			check(!Files.exists(ours), "nothing is saved with a world in which nobody builds");
		}

		check(!Files.exists(ours), "nor when it is left");

		try (TestSingleplayerContext g = save.open()) {
			this.game = g;
			g.getServer().runCommand("gamemode creative @a");
			int y = ground();
			place("crate", y, 5, 2);
			check(host(s -> SimHost.active().ticks()) > 0, "building wakes it");
		}

		check(Files.exists(ours.resolve("core.tps")) && Files.exists(ours.resolve("rules.json")), "what is built is saved, and where its rules are from");
		// Other rules on the computer are not those of a world that has its own.
		Files.writeString(FabricLoader.getInstance().getGameDir().resolve("throughput").resolve("rules").resolve("about.json"), "{\"file\":\"other.tps\",\"game\":\"9.9\",\"kept\":\"2030-01-01\"}");

		try (TestSingleplayerContext g = save.open()) {
			this.game = g;
			this.context.waitTicks(5);
			type("throughput");
			hears("The rules of this world are from survive-yard.tps");
		}
	}

	/** Rules that an older version of the mod kept: made anew from the export beside them, or one is told to take them once more. */
	private void older() throws IOException {
		Path rules = FabricLoader.getInstance().getGameDir().resolve("throughput").resolve("rules");
		Path core = rules.resolve("core.tps");
		Path export = Path.of("../../../../crates/tp-import/tests/data/mini").toAbsolutePath().normalize();
		forget();

		try (TestSingleplayerContext g = world()) {
			type("throughput start " + export);
			until("begins by an export", 20, () -> host(s -> SimHost.active() != null));
		}

		byte[] current = Files.readAllBytes(core);

		try (InputStream in = SurviveTest.class.getResourceAsStream("/older.tps")) {
			Files.copy(in, core, StandardCopyOption.REPLACE_EXISTING);
		}

		check(Files.readAllBytes(core)[4] != current[4], "a file of an older version");

		try (TestSingleplayerContext g = world()) {
			check(host(s -> SimHost.active() != null && SimHost.active().protos().itemId("zinc-peg") >= 0), "a new world has the rules that the older version kept");
			check(Files.readAllBytes(core)[4] == current[4], "and they are kept anew");
		}

		try (InputStream in = SurviveTest.class.getResourceAsStream("/older.tps")) {
			Files.copy(in, core, StandardCopyOption.REPLACE_EXISTING);
		}

		// As if they had been taken out of a single file.
		try (Stream<Path> all = Files.walk(rules.resolve("export"))) {
			for (Path p : all.sorted(Comparator.reverseOrder()).toList()) {
				Files.delete(p);
			}
		}

		this.chat.clear();

		try (TestSingleplayerContext g = world()) {
			hears("were kept by another version of the mod");
			check(host(s -> SimHost.active() == null), "nothing runs by rules one cannot read");
			type("throughput start " + export);
			until("one takes them once more", 20, () -> host(s -> SimHost.active() != null));
		}

		check(Files.readAllBytes(core)[4] == current[4], "and that is that");
		this.chat.clear();
	}

	private int ground() {
		int y = host(s -> s.overworld().getHeight(Heightmap.Types.MOTION_BLOCKING, 8, 8));
		this.game.getServer().runCommand("teleport @a 9 " + y + " 11");
		this.context.waitTicks(5);
		return y;
	}

	private void place(String name, int y, int tx, int tz) {
		this.game.getServer().runOnServer(s -> {
			Protos protos = SimHost.active().protos();
			int proto = IntStream.range(0, protos.entities.size()).filter(i -> protos.entity(i).name().equals(name)).findFirst().orElseThrow();
			Protos.EntityProto p = protos.entity(proto);
			SimHost.active().place(player(s), new PlacePayload(y, proto, tx * 256 + p.w() * 128, tz * 256 + p.h() * 128, (byte) 0, (byte) protos.qualityId(null)));
		});
		until(name + " is built", 20, () -> at(y, tx, tz) != null);
	}

	private ChunkData.Entity at(int y, int tx, int tz) {
		return host(s -> Surfaces.in(s.overworld()).stream().filter(h -> h.y() == y).findFirst().map(h -> SimHost.active().at(h.surface(), tx, tz)).orElse(null));
	}

	// ---- with real rules ----

	private int has(Item item) {
		return host(s -> player(s).getInventory().countItem(item));
	}

	private static int count(Collection<ItemStack> all, String name) {
		return all.stream().filter(i -> name.equals(i.get(Throughput.SIM_ITEM))).mapToInt(ItemStack::getCount).sum();
	}

	private int has(String name) {
		return host(s -> count(IntStream.range(0, player(s).getInventory().getContainerSize()).mapToObj(player(s).getInventory()::getItem).toList(), name));
	}

	private void crafts(String name, int count, int width, Item... grid) {
		ItemStack made = host(s -> {
			CraftingInput in = CraftingInput.of(width, grid.length / width, Stream.of(grid).map(i -> i == Items.AIR ? ItemStack.EMPTY : new ItemStack(i)).toList());
			return s.getRecipeManager().getRecipeFor(RecipeType.CRAFTING, in, s.overworld()).map(r -> r.value().assemble(in)).orElse(ItemStack.EMPTY);
		});
		check(made.getCount() == count && name.equals(made.get(Throughput.SIM_ITEM)), "a crafting table makes " + count + " " + name + ", not " + made);
		ItemStack own = host(s -> Throughput.stack(SimHost.active().protos(), SimHost.active().protos().itemId(name), SimHost.active().protos().baseQuality, 1));
		check(ItemStack.isSameItemSameComponents(made, own), "it stacks with what the factory makes: " + name);
	}

	private void click(String name, int button) {
		until("there is " + name + " to click", 10, () -> this.context.computeOnClient(mc -> ((HandScreen) mc.gui.screen()).buttonCentre(name)) != null);
		double[] at = this.context.computeOnClient(mc -> ((HandScreen) mc.gui.screen()).buttonCentre(name));
		double scale = this.context.computeOnClient(mc -> (double) mc.getWindow().getGuiScale());
		this.input.setCursorPos(at[0] * scale, at[1] * scale);
		this.context.waitTicks(3);
		this.input.pressMouse(button);
	}

	private boolean shown(String name) {
		return this.context.computeOnClient(mc -> ((HandScreen) mc.gui.screen()).buttonCentre(name)) != null;
	}

	/** Goes through the groups until this is among what is shown. */
	private void find(String name) {
		until("the list is there", 10, () -> shown("group 1") || shown(name));

		for (int i = 1; !shown(name) && shown("group " + i); i++) {
			click("group " + i, InputConstants.MOUSE_BUTTON_LEFT);
			this.context.waitTicks(3);
		}

		check(shown(name), name + " can be made by hand");
	}

	private void survive(Path file) throws IOException {
		TestWorldSave save;
		int y;

		try (TestSingleplayerContext g = world()) {
			save = g.getWorldSave();
			g.getServer().runCommand("time set noon");
			type("throughput start " + file);
			until("the factory begins", 120, () -> host(s -> SimHost.active() != null));
			this.context.waitFor(mc -> ThroughputClient.any() != null);
			check(host(s -> SimHost.active().force(0).research().techs().stream().allMatch(t -> t.level() == 0)), "in survival nothing has been researched");
			Item i = Items.IRON_INGOT;
			Item r = Items.REDSTONE;
			Item c = Items.COPPER_INGOT;
			crafts("burner-mining-drill", 1, 3, i, i, i, r, Items.FURNACE, Items.AIR);
			crafts("assembling-machine-1", 1, 3, i, r, i, c, i, c, i, r, i);
			crafts("stone-furnace", 1, 3, Items.FURNACE, Items.COBBLESTONE, Items.COBBLESTONE);
			crafts("transport-belt", 4, 2, i, r);
			crafts("burner-inserter", 1, 3, i, i, r);
			crafts("wooden-chest", 1, 1, Items.CHEST);

			for (String give : List.of("iron_ingot 64", "copper_ingot 32", "cobblestone 32", "birch_log 8", "coal 16")) {
				g.getServer().runCommand("give @a minecraft:" + give);
			}

			byHand();
			y = ground();
			exchange(y);
			opens(y);
			// Leaves in the middle of it.
			this.context.runOnClient(mc -> Hands.ask(HandPayload.MAKE, recipe("iron-gear-wheel"), 5));
			until("it is begun", 20, () -> !this.context.computeOnClient(mc -> Hands.now().jobs().isEmpty()));
		}

		int before = this.iron;

		try (TestSingleplayerContext g = save.open()) {
			this.game = g;
			until("what was in hand comes back", 20, () -> iron() == before);
			this.context.waitTicks(20);
			check(iron() == before, "and only once");
			check(at(y, 5, 2) != null, "what was built stands");
			cost();
		}
	}

	/** Iron the player has, whatever it has become, as of the end of {@link #opens}. */
	private int iron;

	private int iron() {
		return has(Items.IRON_INGOT) + 2 * has("iron-gear-wheel");
	}

	private static int recipe(String name) {
		return SimHost.active().protos().recipes.stream().map(Protos.RecipeProto::name).toList().indexOf(name);
	}

	private void byHand() {
		int before = has(Items.IRON_INGOT);
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitTicks(5);
		shot("inventory");
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(3);
		this.input.pressKey(o -> Hands.OPEN);
		this.context.waitFor(mc -> mc.gui.screen() instanceof HandScreen);
		String gear = this.context.computeOnClient(mc -> Names.of(Names.Kind.RECIPE, "iron-gear-wheel").getString());
		find(gear);
		click(gear, InputConstants.MOUSE_BUTTON_RIGHT);
		this.context.waitTicks(4);
		shot("hands");
		until("five are made", 30, () -> has("iron-gear-wheel") == 5);
		check(has(Items.IRON_INGOT) == before - 10, "of two ingots each");
		// Given up half way: what is not used up comes back.
		click(gear, InputConstants.MOUSE_BUTTON_RIGHT);
		until("more are begun", 10, () -> has(Items.IRON_INGOT) == before - 20);
		click(gear + ", ", InputConstants.MOUSE_BUTTON_LEFT);
		until("one less, and its two ingots are back", 10, () -> has(Items.IRON_INGOT) == before - 18);
		click(gear + ", ", InputConstants.MOUSE_BUTTON_RIGHT);
		until("it is given up", 10, () -> this.context.computeOnClient(mc -> Hands.now().jobs().isEmpty()));
		until("nothing is lost of " + before, 10, () -> iron() == before);
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(3);
	}

	private void exchange(int y) {
		this.game.getServer().runCommand("give @a throughput:item[throughput:sim_item=\"wooden-chest\"]");
		this.game.getServer().runCommand("give @a throughput:item[throughput:sim_item=\"stone-furnace\"]");
		this.context.waitTicks(3);
		place("wooden-chest", y, 5, 2);
		check(has("wooden-chest") == 0, "in survival a machine is spent when it is built");
		int chest = at(y, 5, 2).id();
		int logs = has(Items.BIRCH_LOG);
		int ingots = has(Items.IRON_INGOT);
		this.game.getServer().runOnServer(s -> {
			for (int k = 0; k < player(s).getInventory().getContainerSize(); k++) {
				ItemStack stack = player(s).getInventory().getItem(k);

				if (stack.is(Items.BIRCH_LOG) || stack.is(Items.IRON_INGOT)) {
					SimHost.active().quickPut(player(s), chest, stack);
				}
			}
		});
		until("ingots are plates in a factory's chest, and logs wood", 20, () -> inside(chest, "iron-plate") == ingots && inside(chest, "wood") == logs);
		this.game.getServer().runOnServer(s -> {
			for (EntityDetail.Slot slot : SimHost.active().entity(chest).inventories().getFirst().slots()) {
				if (slot.count() > 0) {
					SimHost.active().push(player(s), Action.takeStack(chest, SimHost.active().entity(chest).inventories().getFirst().role(), Layout.ANY_SLOT, slot.item(), slot.count()), false);
				}
			}
		});
		until("they come back as Minecraft's", 20, () -> has(Items.IRON_INGOT) == ingots && has(Items.OAK_LOG) == logs);
		place("stone-furnace", y, 8, 2);
		// By hand, as one breaks a block.
		this.game.getServer().runCommand(String.format(Locale.ROOT, "execute as @a anchored eyes run teleport @s %.1f %d %.1f facing %.1f %.1f %.1f", Scale.blocks(9), y, Scale.blocks(5.5),
				Scale.blocks(9), y + 0.7, Scale.blocks(4)));
		this.context.waitTicks(10);
		shot("furnace");
		long start = System.nanoTime();
		this.input.holdKey(o -> o.keyAttack);
		until("a machine breaks", 20, () -> at(y, 8, 2) == null);
		this.input.releaseKey(o -> o.keyAttack);
		Throughput.LOG.info("SURVIVE a furnace is taken up by hand in {} ms", (System.nanoTime() - start) / 1_000_000);
		until("and is back in the bag", 10, () -> has("stone-furnace") == 1);
	}

	private int inside(int entity, String item) {
		int id = host(s -> SimHost.active().protos().itemId(item));
		return host(s -> SimHost.active().entity(entity).inventories().stream().flatMap(i -> i.slots().stream()).filter(i -> i.item() == id).mapToInt(EntityDetail.Slot::count).sum());
	}

	/** Without a lab new things come with what one does. */
	/** Ten plates of copper out of furnaces open the first things that work by current. */
	private void opens(int y) {
		int known = host(s -> SimHost.active().force(0).byHand().size());
		int[][] places = {{8, 2}, {11, 2}, {14, 2}, {8, 8}, {11, 8}};
		this.chat.clear();
		this.game.getServer().runCommand("give @a throughput:item[throughput:sim_item=\"stone-furnace\"] 4");
		this.context.waitTicks(3);

		for (int[] t : places) {
			place("stone-furnace", y, t[0], t[1]);
			int furnace = at(y, t[0], t[1]).id();
			this.game.getServer().runOnServer(s -> {
				Protos p = SimHost.active().protos();
				SimHost.active().quickPut(player(s), furnace, new ItemStack(Items.COAL, 2));
				SimHost.active().quickPut(player(s), furnace, Throughput.stack(p, p.itemId("copper-ore"), p.baseQuality, 3));
			});
		}

		until("ten plates are made and open something", 60, () -> this.chat.stream().anyMatch(t -> t.contains("Researched: ")));
		until("there is more to make", 20, () -> host(s -> SimHost.active().force(0).byHand().size()) > known);
		this.input.pressKey(o -> Hands.OPEN);
		this.context.waitFor(mc -> mc.gui.screen() instanceof HandScreen);
		this.context.waitTicks(20);
		shot("hands-more");
		this.input.pressKey(o -> Hands.OPEN);
		this.context.waitFor(mc -> mc.gui.screen() == null);
		this.iron = iron();
	}

	/** What a core costs that has nothing to do: the time of a tick of the server, with it asleep and awake. */
	private void cost() {
		for (boolean asleep : new boolean[] {false, true, false, true}) {
			long[] took = new long[200];
			this.game.getServer().runOnServer(s -> {
				for (int i = 0; i < took.length; i++) {
					long start = System.nanoTime();

					if (!asleep) {
						SimHost.active().serverTick();
					}

					took[i] = System.nanoTime() - start;
				}
			});
			Arrays.sort(took);
			Throughput.LOG.info("SURVIVE a tick of the server's part {}: {} ns in the middle, {} at worst; the core {} us a tick", asleep ? "left out" : "with a small factory", took[100], took[199],
					host(s -> SimHost.active().stats().avgTickNanos()) / 1000);
		}
	}
}
