package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.CreativeTab;
import dev.throughput.Goods;
import dev.throughput.Throughput;
import dev.throughput.sim.SimHost;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import net.fabricmc.fabric.api.client.creativetab.v1.FabricCreativeModeInventoryScreen;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.TestInput;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.gui.components.AbstractButton;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.gui.screens.inventory.CreativeModeInventoryScreen;
import net.minecraft.client.input.InputQuirks;
import net.minecraft.client.input.KeyEvent;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.client.input.MouseButtonInfo;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.CreativeModeTabs;
import net.minecraft.world.item.ItemStack;

/** The creative inventory as a player uses it, with the factory's groups between the tabs of Minecraft and those of two other mods. */
@SuppressWarnings("UnstableApiUsage")
public final class CreativeClientTest implements FabricClientGameTest {
	private static final int LEFT = InputConstants.MOUSE_BUTTON_LEFT;
	/** The first slot of the bar in this screen's own menu; before it are the nine by five. */
	private static final int BAR = 45;
	private static final String NONE = "-";

	private ClientGameTestContext context;
	private TestInput input;
	private TestSingleplayerContext game;
	private final List<String> failures = new ArrayList<>();

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static void same(Object wanted, Object got, String what) {
		check(wanted.equals(got), what + ": wanted " + wanted + ", got " + got);
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, false)) {
			return;
		}

		this.context = context;
		this.input = context.getInput();
		this.input.resizeWindow(1280, 800);
		String real = System.getProperty("throughput.test.world");

		if (real != null) {
			pictures(real);
			return;
		}

		Path yard = Path.of("creative-yard.tps").toAbsolutePath();

		try (InputStream in = CreativeClientTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		// A test before this one may have left rules behind, and new worlds begin by the rules of the last one.
		forget(FabricLoader.getInstance().getGameDir().resolve("throughput").resolve("rules"));

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			begin(g);
			open();
			Map<String, Integer> own = own();
			same(List.of(), tabs(), "without a factory there is nothing of it");
			same(2, this.context.computeOnClient(mc -> ((FabricCreativeModeInventoryScreen) mc.gui.screen()).getPageCount()), "two pages: the game's, and that of the other mods");
			close();
			g.getServer().runCommand("throughput start " + yard);
			this.context.waitTicks(20);
			scene("tabs", () -> tabs(own));
			scene("rows", this::rows);
			scene("take", this::take);
			scene("hands", this::hands);
			scene("search", this::search);
			scene("quality", this::quality);
			scene("the game's own", this::theirs);
			// The next world opens where this one was left.
			open();
			show(0);
			close();
		}

		// In a world without a factory the tab that was open last is gone. New worlds begin by the rules of the last one, so those go first.
		forget(FabricLoader.getInstance().getGameDir().resolve("throughput").resolve("rules"));

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			begin(g);
			scene("another world", () -> {
				open();
				same(List.of(), tabs(), "nothing of the factory of another world");
				check(CreativeTab.group(selected()) == null && !shown().isEmpty(), "one of the game's own is open");
				shot("no-factory");
			});
		}

		check(this.failures.isEmpty(), String.join("\n", this.failures));
	}

	// ---- scenes ----

	private void tabs(Map<String, Integer> before) {
		open();
		same(List.of("Hauling", "Making", "Wares"), tabs(), "a tab for each group, in their order");
		same(before, own(), "the game's own tabs are as they were");
		List<String> order = this.context.computeOnClient(mc -> {
			FabricCreativeModeInventoryScreen s = (FabricCreativeModeInventoryScreen) mc.gui.screen();
			List<String> out = new ArrayList<>();

			for (int i = 1; i < s.getPageCount(); i++) {
				s.getTabsOnPage(i).stream().filter(t -> !t.isAlignedRight()).forEach(t -> out.add(t.getDisplayName().getString()));
			}

			return out;
		});
		same(OtherTabs.BEFORE + 3 + OtherTabs.AFTER, order.size(), "together with those of other mods, without gaps: " + order);
		same(OtherTabs.BEFORE, order.indexOf("Hauling"), "after the one: " + order);
		same(OtherTabs.BEFORE + 2, order.indexOf("Wares"), "before the other: " + order);
		same(List.of("yard-slatway", "yard-kiln", "plate-blank"),
				this.context.computeOnClient(mc -> CreativeTab.tabs().stream().map(t -> t.getIconItem().getOrDefault(Throughput.SIM_ITEM, NONE)).toList()), "each with the first there is on it");
		// With the mouse, as one finds them.
		this.context.runOnClient(mc -> ((FabricCreativeModeInventoryScreen) mc.gui.screen()).switchToPage(1));
		settle();
		shot("page");
		click(tab(CreativeTab.tabs().get(1)));
		same("Making", selected().getDisplayName().getString(), "a click opens it");
		click(tab(CreativeTab.tabs().get(0)));
		same("Hauling", selected().getDisplayName().getString(), "and another the next");
		shot("tabs");
	}

	private void rows() {
		open();
		show(0);
		same(List.of("yard-slatway", "yard-claw", NONE, NONE, NONE, NONE, NONE, NONE, NONE, "yard-vault", "yard-crate", "yard-trough"), shown(), "a kind begins a row");
		show(1);
		same(19, shown().size(), "three rows: " + shown());
		same("yard-stone-wall", shown().get(18), "the third begins with the wall");
		same(List.of(), this.context.computeOnClient(mc -> CreativeTab.tabs().stream().flatMap(t -> t.getDisplayItems().stream()).filter(i -> "glow-bead".equals(i.get(Throughput.SIM_ITEM))).toList()),
				"what is in no list is not offered");
	}

	private void take() {
		clear();
		open();
		show(0);
		click(slot(1));
		same("1 yard-claw", carried(), "taken with the mouse");
		click(slot(BAR));
		same("1 yard-claw", at(0), "into the bar");
		same("", carried(), "and out of the hand");
		shift(slot(10));
		same("yard-crate", carried().replaceAll("^\\d+ ", ""), "with Shift a whole stack");
		check(Integer.parseInt(carried().split(" ")[0]) > 1, carried());
		String stack = carried();
		click(slot(BAR + 2));
		same(stack, at(2), "into the third slot");
		// Back into the shelf, on something else and on an empty place.
		click(slot(BAR));
		same("1 yard-claw", carried(), "taken up again");
		click(slot(9));
		same("", carried(), "put back on another thing");
		same("", at(0), "it is gone");
		click(slot(BAR + 2));
		click(slot(5));
		same("", carried() + at(2), "put back where nothing stands");
		click(slot(5));
		same("", carried(), "and nothing is to be had there");
		// A number over a thing.
		over(slot(0));
		number(4);
		check(at(4).endsWith(" yard-slatway"), "a number key puts a stack there: " + at(4));
		close();
		same(0, lying(), "nothing was thrown about");

		// Taken like that it can be put down.
		clear();
		open();
		show(0);
		click(slot(10));
		click(slot(BAR));
		close();
		int before = standing();
		this.game.getServer().runCommand("execute as @a at @s run teleport @s 9.5 ~ 13.5 0 60");
		this.context.waitTicks(10);
		number(0);
		this.context.waitTicks(5);
		this.input.pressMouse(InputConstants.MOUSE_BUTTON_RIGHT);

		for (int i = 0; i < 100 && standing() == before; i++) {
			this.context.waitTick();
		}

		same(before + 1, standing(), "a crate out of the creative inventory stands in the factory");
		shot("placed");
	}

	/** Whatever one does with the mouse and the keys does the same here as in a tab of the game's own. */
	private void hands() {
		CreativeModeTab theirs = this.context.computeOnClient(mc -> BuiltInRegistries.CREATIVE_MODE_TAB.stream().filter(t -> t.getType() == CreativeModeTab.Type.CATEGORY)
				.filter(t -> "building_blocks".equals(BuiltInRegistries.CREATIVE_MODE_TAB.getKey(t).getPath())).findFirst().orElseThrow());
		CreativeModeTab ours = this.context.computeOnClient(mc -> CreativeTab.tabs().get(0));
		List<String> wanted = gestures(theirs, 0);
		List<String> got = gestures(ours, 10);
		Throughput.LOG.info("CREATIVE hands, the game's: {}", wanted);
		Throughput.LOG.info("CREATIVE hands, ours:       {}", got);
		same(wanted, got, "the same as in the game's own");
		check(got.get(0).startsWith("left: 1 "), "and one at a time: " + got);
	}

	private List<String> gestures(CreativeModeTab tab, int at) {
		int right = InputConstants.MOUSE_BUTTON_RIGHT;
		int middle = InputConstants.MOUSE_BUTTON_MIDDLE;
		Map<String, Runnable> all = new java.util.LinkedHashMap<>();
		all.put("left", () -> click(slot(at)));
		all.put("left twice", () -> {
			click(slot(at));
			this.context.waitTicks(10);
			click(slot(at));
		});
		all.put("right", () -> click(slot(at), right));
		all.put("left, then right", () -> {
			click(slot(at));
			click(slot(at), right);
		});
		all.put("shift", () -> shift(slot(at)));
		all.put("shift, then right", () -> {
			shift(slot(at));
			click(slot(at), right);
		});
		all.put("shift, and one into the bar", () -> {
			shift(slot(at));
			click(slot(BAR), right);
		});
		all.put("shift, and all into the bar", () -> {
			shift(slot(at));
			click(slot(BAR));
		});
		all.put("middle", () -> click(slot(at), middle));
		all.put("number", () -> {
			over(slot(at));
			number(0);
		});
		all.put("drop", () -> {
			over(slot(at));
			this.input.pressKey(o -> o.keyDrop);
			settle();
		});
		all.put("beside the plate", () -> {
			shift(slot(at));
			click(new int[] {4, 4});
		});
		List<String> out = new ArrayList<>();
		all.forEach((what, how) -> {
			clear();
			open();
			show(tab);
			how.run();
			out.add(what + ": " + this.context.computeOnClient(mc -> much(((CreativeModeInventoryScreen) mc.gui.screen()).getMenu().getCarried()) + " in the hand, "
					+ much(mc.player.getInventory().getItem(0)) + " in the bar") + ", " + lying() + " thrown");
			this.context.runOnClient(mc -> ((CreativeModeInventoryScreen) mc.gui.screen()).getMenu().setCarried(ItemStack.EMPTY));
			close();
		});
		return out;
	}

	private static String much(ItemStack i) {
		return i.isEmpty() ? "nothing" : i.getCount() == i.getMaxStackSize() ? "a stack" : String.valueOf(i.getCount());
	}

	private void search() {
		clear();
		open();
		show(2);
		check(!focused(), "one has to ask for it: the number keys are for the bar");
		control(InputConstants.KEY_F);
		check(focused(), "the original's keys lead to the field");
		this.input.typeChars("cla");
		settle();
		same(List.of("yard-claw"), shown(), "found in another group");
		shot("search");
		// Letters are letters now, also those that do something elsewhere.
		press(InputConstants.KEY_E);
		check(isOpen(), "the inventory's key does not close it while one types");
		type("yard");
		same(8, shown().size(), "all that are called so: " + shown());
		check(!shown().contains(NONE), "without gaps");
		type("crate ya");
		same(List.of("yard-crate"), shown(), "in any order of the words");
		type("r");
		check(shown().size() > 1, "found within words too: " + shown());
		same("ratchet", shown().get(0), "what begins like it comes first: " + shown());
		type("nothing is called that");
		same(List.of(), shown(), "nothing found");
		type("");
		same("plate-blank", shown().get(0), "empty again it is the group");
		// Another tab forgets it.
		type("claw");
		show(0);
		same("yard-slatway", shown().get(0), "another tab shows its group");
		check(!focused(), "and one types no more");
		press(InputConstants.KEY_E);
		check(!isOpen(), "so the inventory's key closes it");

		// The game's own key for searching, and the mouse.
		open();
		this.input.pressKey(o -> o.keyChat);
		settle();
		check(focused() && CreativeTab.group(selected()) != null, "the game's key searches here");
		same("", typed(), "and is not typed");
		this.input.typeChars("kiln");
		settle();
		same(List.of("yard-kiln"), shown(), "found");
		click(slot(0));
		same("1 yard-kiln", carried(), "what is found can be taken");
		click(slot(BAR));
		same("1 yard-kiln", at(0), "into the bar");
		press(InputConstants.KEY_E);
		check(!isOpen(), "after a click elsewhere one does not type");
		open();
		show(1);
		click(this.context.computeOnClient(mc -> new int[] {field("leftPos") + 100, field("topPos") + 10}));
		check(focused(), "a click into the field");
		this.input.typeChars("ash");
		settle();
		same(List.of("ash"), shown(), "found again");
		this.input.resizeWindow(1200, 760);
		this.context.waitTicks(5);
		same(List.of("ash"), shown(), "another size of the window changes nothing");
		this.input.resizeWindow(1280, 800);
		this.context.waitTicks(5);
	}

	private void quality() {
		clear();
		open();
		show(0);
		List<int[]> grades = grades();
		same(2, grades.size(), "a button for each quality");
		click(slot(0));
		click(slot(BAR));
		click(grades.get(1));
		same(List.of("yard-slatway b-fine", "yard-claw b-fine"), shown().subList(0, 2), "all in the better one");
		click(slot(1));
		same("1 yard-claw b-fine", carried(), "taken so");
		// Held over the button and let go: it stays in the hand.
		click(grades.get(0));
		same("1 yard-claw b-fine", carried(), "the buttons take nothing out of the hand");
		same("yard-claw", shown().get(1), "and work");
		click(slot(BAR + 1));
		same("1 yard-claw b-fine", at(1), "into the bar");
		click(grades.get(1));
		show(1);
		same("yard-kiln b-fine", shown().get(0), "it stays chosen in the next tab");
		over(slot(1));
		shot("quality");
		close();
		same(0, lying(), "nothing was thrown about");
		open();
		same("yard-kiln b-fine", shown().get(0), "and the next time");
		this.input.pressKey(o -> o.keyChat);
		settle();
		this.input.typeChars("claw");
		settle();
		same(List.of("yard-claw b-fine"), shown(), "and for what is looked for");
		click(grades().get(0));
		same(List.of("yard-claw"), shown(), "what is typed stays");
	}

	private void theirs() {
		clear();
		open();
		same(CreativeModeTab.Type.SEARCH, CreativeModeTabs.searchTab().getType(), "the game's own search");
		click(tab(CreativeModeTabs.searchTab()));
		same(CreativeModeTabs.searchTab(), selected(), "a click opens it");
		check(focused(), "it is ready at once");
		this.input.typeChars("yard claw");
		settle();
		same(List.of("yard-claw"), shown(), "the game's own search finds ours, once");
		same(0, grades().size(), "no qualities there");
		CreativeModeTab other = this.context.computeOnClient(mc -> BuiltInRegistries.CREATIVE_MODE_TAB.stream().filter(t -> t.getType() == CreativeModeTab.Type.CATEGORY)
				.filter(t -> "minecraft".equals(BuiltInRegistries.CREATIVE_MODE_TAB.getKey(t).getNamespace())).findFirst().orElseThrow());
		show(other);
		check(this.context.computeOnClient(mc -> !box().isVisible()), "no field in the game's other tabs");
		same(other.getDisplayItems().size(), shown().size(), "nor gaps");
		shot("theirs");
		this.input.pressKey(o -> o.keyChat);
		settle();
		same(CreativeModeTab.Type.SEARCH, selected().getType(), "the key leads to the game's search from there");
		check(focused(), "where one types at once");
		show(0);
		check(this.context.computeOnClient(mc -> box().isVisible()), "and ours has its field");
		check(!focused(), "without going on typing");
	}

	/** {@code -Pworld=<file.tps or folder of an export>}: nothing is checked, only photographed. */
	private void pictures(String world) {
		try (TestSingleplayerContext g = this.context.worldBuilder().create()) {
			begin(g);
			// Its rules are enough, nothing has to stand there.
			g.getServer().runCommand("throughput start " + world);
			this.context.waitTicks(40);
			clear();
			open();

			for (int i = 0; i < CreativeTab.tabs().size(); i++) {
				show(i);
				over(slot(27));
				shot("real-" + (i + 1) + "-" + Goods.now().groups().get(i).name());
			}

			show(0);
			this.input.pressKey(o -> o.keyChat);
			settle();
			this.input.typeChars("belt");
			settle();
			over(slot(10));
			shot("real-search");
			List<int[]> grades = grades();

			if (!grades.isEmpty()) {
				show(1);
				click(grades.getLast());
				over(slot(28));
				shot("real-quality");
				click(slot(2));
				click(slot(BAR));
				close();
				shot("real-bar");
				open();
				click(grades().getFirst());
			}
		}
	}

	// ---- helpers ----

	private void scene(String name, Runnable r) {
		try {
			r.run();
			Throughput.LOG.info("CREATIVE {}: passed", name);
		} catch (AssertionError | RuntimeException e) {
			Throughput.LOG.error("CREATIVE {}: FAILED", name, e);
			this.failures.add(name + ": " + e);
			shot("failed-" + name.replace(' ', '-').replace("'", ""));
		}

		close();
	}

	private static void forget(Path rules) {
		if (Files.notExists(rules)) {
			return;
		}

		try (var all = Files.walk(rules)) {
			for (Path p : all.sorted(java.util.Comparator.reverseOrder()).toList()) {
				Files.delete(p);
			}
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	private void begin(TestSingleplayerContext g) {
		this.game = g;
		g.getServer().runCommand("gamerule spawn_mobs false");
		g.getServer().runCommand("gamemode creative @a");
		this.context.waitTicks(10);
	}

	private void settle() {
		this.context.waitTicks(4);
	}

	private void open() {
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitForScreen(CreativeModeInventoryScreen.class);
		settle();
	}

	private boolean isOpen() {
		return this.context.computeOnClient(mc -> mc.gui.screen() instanceof CreativeModeInventoryScreen);
	}

	private void close() {
		this.context.runOnClient(mc -> {
			if (mc.gui.screen() instanceof AbstractContainerScreen<?>) {
				mc.player.closeContainer();
			}

			mc.gui.setScreen(null);
		});
		settle();
	}

	private void clear() {
		this.game.getServer().runCommand("clear @a");
		this.game.getServer().runCommand("kill @e[type=item]");
		number(0);
	}

	private void press(int key) {
		this.input.pressKey(key);
		settle();
	}

	/** The test framework's keys never carry modifiers, so this one goes to the screen itself. */
	private void control(int key) {
		this.context.runOnClient(mc -> {
			KeyEvent e = new KeyEvent(key, 0, InputQuirks.EDIT_SHORTCUT_KEY_MODIFIER, false);
			mc.gui.screen().keyPressed(e);
			mc.gui.screen().keyReleased(e);
		});
		settle();
	}

	private void number(int slot) {
		this.input.pressKey(o -> o.keyHotbarSlots[slot]);
		settle();
	}

	/** What stands in the field is taken out and something else typed. */
	private void type(String now) {
		for (int i = typed().length(); i > 0; i--) {
			this.input.pressKey(InputConstants.KEY_BACKSPACE);
		}

		if (!now.isEmpty()) {
			this.input.typeChars(now);
		}

		settle();
		same(now, typed(), "in the field");
	}

	private List<String> tabs() {
		return this.context.computeOnClient(mc -> CreativeTab.tabs().stream().map(t -> t.getDisplayName().getString()).toList());
	}

	/** How much is in each of the game's own tabs; its search holds the factory's things too. */
	private Map<String, Integer> own() {
		return this.context.computeOnClient(mc -> {
			Map<String, Integer> out = new TreeMap<>();

			for (CreativeModeTab t : CreativeModeTabs.allTabs()) {
				String id = String.valueOf(BuiltInRegistries.CREATIVE_MODE_TAB.getKey(t));

				if (!id.startsWith("throughput:")) {
					out.put(id, (int) t.getDisplayItems().stream().filter(i -> !i.is(Throughput.ITEM)).count());
				}
			}

			return out;
		});
	}

	private void show(int i) {
		show(this.context.computeOnClient(mc -> CreativeTab.tabs().get(i)));
	}

	private void show(CreativeModeTab tab) {
		this.context.runOnClient(mc -> ((FabricCreativeModeInventoryScreen) mc.gui.screen()).setSelectedTab(tab));
		settle();
		same(tab, selected(), "the tab is open");
	}

	private CreativeModeTab selected() {
		return this.context.computeOnClient(mc -> ((FabricCreativeModeInventoryScreen) mc.gui.screen()).getSelectedTab());
	}

	private static String name(ItemStack i) {
		String sim = i.get(Throughput.SIM_ITEM);
		String quality = i.get(Throughput.SIM_QUALITY);
		return i.isEmpty() ? NONE : (sim == null ? BuiltInRegistries.ITEM.getKey(i.getItem()).getPath() : sim) + (quality == null ? "" : " " + quality);
	}

	private static String counted(ItemStack i) {
		return i.isEmpty() ? "" : i.getCount() + " " + name(i);
	}

	/** Everything in the tab, as it lies in the rows of nine. */
	private List<String> shown() {
		return this.context.computeOnClient(mc -> ((CreativeModeInventoryScreen) mc.gui.screen()).getMenu().items.stream().map(CreativeClientTest::name).toList());
	}

	private String carried() {
		return this.context.computeOnClient(mc -> counted(((CreativeModeInventoryScreen) mc.gui.screen()).getMenu().getCarried()));
	}

	/** What the server has in a slot of the bar; the client must have the same. */
	private String at(int slot) {
		settle();
		String told = this.game.getServer().computeOnServer(s -> counted(s.getPlayerList().getPlayers().getFirst().getInventory().getItem(slot)));
		same(told, this.context.computeOnClient(mc -> counted(mc.player.getInventory().getItem(slot))), "both sides agree on slot " + slot);
		return told;
	}

	private int lying() {
		return this.game.getServer().computeOnServer(s -> s.overworld().getEntitiesOfClass(ItemEntity.class, s.getPlayerList().getPlayers().getFirst().getBoundingBox().inflate(48)).size());
	}

	/** How much stands in the factory round the player. */
	private int standing() {
		return this.game.getServer().computeOnServer(s -> {
			int n = 0;

			for (int cz = -2; cz < 3; cz++) {
				for (int cx = -2; cx < 3; cx++) {
					var chunk = SimHost.active().chunk(0, cx, cz);
					n += chunk == null || chunk.data() == null ? 0 : chunk.data().entities.length;
				}
			}

			return n;
		});
	}

	// ---- the screen ----

	private static Object read(Class<?> of, String field) {
		try {
			var f = of.getDeclaredField(field);
			f.setAccessible(true);
			return f.get(net.minecraft.client.Minecraft.getInstance().gui.screen());
		} catch (ReflectiveOperationException e) {
			throw new IllegalStateException(e);
		}
	}

	private static int field(String name) {
		return (int) read(AbstractContainerScreen.class, name);
	}

	private static EditBox box() {
		return (EditBox) read(CreativeModeInventoryScreen.class, "searchBox");
	}

	private boolean focused() {
		return this.context.computeOnClient(mc -> box().isFocused() && box().isVisible());
	}

	private String typed() {
		return this.context.computeOnClient(mc -> box().getValue());
	}

	/** The middle of a slot of this screen's menu. */
	private int[] slot(int index) {
		return this.context.computeOnClient(mc -> {
			var slot = ((AbstractContainerScreen<?>) mc.gui.screen()).getMenu().slots.get(index);
			return new int[] {field("leftPos") + slot.x + 8, field("topPos") + slot.y + 8};
		});
	}

	/** The middle of a tab, whose page is open. */
	private int[] tab(CreativeModeTab tab) {
		return this.context.computeOnClient(mc -> new int[] {field("leftPos") + tab.column() * 27 + 13,
				tab.row() == CreativeModeTab.Row.TOP ? field("topPos") - 14 : field("topPos") + field("imageHeight") + 14});
	}

	/** The middles of the buttons left of the plate. */
	private List<int[]> grades() {
		return this.context.computeOnClient(mc -> {
			List<int[]> out = new ArrayList<>();

			for (var w : mc.gui.screen().children()) {
				if (w instanceof AbstractButton b && b.isVisible() && b.getX() < field("leftPos") && b.getY() >= field("topPos")) {
					out.add(new int[] {b.getX() + b.getWidth() / 2, b.getY() + b.getHeight() / 2});
				}
			}

			out.sort(java.util.Comparator.comparingInt(a -> a[1]));
			return Collections.unmodifiableList(out);
		});
	}

	private void over(int[] at) {
		double k = this.context.computeOnClient(mc -> (double) mc.getWindow().getScreenWidth() / mc.getWindow().getGuiScaledWidth());
		this.input.setCursorPos(at[0] * k, at[1] * k);
		this.context.waitTicks(2);
	}

	private void click(int[] at) {
		click(at, LEFT);
	}

	private void click(int[] at, int button) {
		over(at);
		this.input.pressMouse(button);
		settle();
	}

	/** The test framework's mouse never carries modifiers, so it goes to the screen itself. */
	private void shift(int[] at) {
		over(at);
		this.context.runOnClient(mc -> {
			MouseButtonEvent e = new MouseButtonEvent(mc.mouseHandler.getScaledXPos(mc.getWindow()), mc.mouseHandler.getScaledYPos(mc.getWindow()), new MouseButtonInfo(LEFT, InputConstants.MOD_SHIFT));
			mc.gui.screen().mouseClicked(e, false);
			mc.gui.screen().mouseReleased(e);
		});
		settle();
	}

	private void shot(String name) {
		this.context.runOnClient(mc -> {
			mc.gui.toastManager().clear();
			mc.gui.hud.getChat().clearMessages(true);
		});
		this.context.waitTicks(3);
		this.context.takeScreenshot(TestScreenshotOptions.of("creative-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}
}
