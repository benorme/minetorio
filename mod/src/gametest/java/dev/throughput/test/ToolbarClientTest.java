package dev.throughput.test;

import com.mojang.authlib.GameProfile;
import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.bar.Rows;
import dev.throughput.bar.Toolbar;
import dev.throughput.client.bar.Bar;
import dev.throughput.client.screen.RowsScreen;
import dev.throughput.nat.Protos;
import dev.throughput.sim.PlacePayload;
import dev.throughput.sim.SimHost;
import io.netty.channel.embedded.EmbeddedChannel;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Random;
import java.util.TreeMap;
import java.util.UUID;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;
import java.util.function.Function;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.TestInput;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.client.gui.screens.inventory.CreativeModeInventoryScreen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.client.input.MouseButtonInfo;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.network.Connection;
import net.minecraft.network.protocol.PacketFlow;
import net.minecraft.resources.Identifier;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.ItemStackTemplate;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.levelgen.Heightmap;

/**
 * The toolbar played with its keys and the mouse: rows, slots that remember, a second row, and all the game does with its bar by
 * itself, which has to stay as it was. Whatever is pressed, and when, nothing is lost and nothing doubled.
 */
@SuppressWarnings("UnstableApiUsage")
public final class ToolbarClientTest implements FabricClientGameTest {
	private static final UUID GUEST = new UUID(0x7470, 3);
	private static final int LEFT = InputConstants.MOUSE_BUTTON_LEFT;
	private static final int MIDDLE = InputConstants.MOUSE_BUTTON_MIDDLE;
	private static final int RIGHT = InputConstants.MOUSE_BUTTON_RIGHT;

	private ClientGameTestContext context;
	private TestInput input;
	private TestSingleplayerContext game;
	private int y;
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
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		this.input = context.getInput();
		this.input.resizeWindow(1280, 800);
		Path yard = Path.of("bar-yard.tps").toAbsolutePath();

		try (InputStream in = ToolbarClientTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		TestWorldSave save;

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			this.y = host(s -> s.overworld().getHeight(Heightmap.Types.MOTION_BLOCKING, 8, 8));
			command("gamerule spawn_mobs false");
			command("teleport @a 9 " + this.y + " 11 0 20");
			// What needs no factory comes first, in a world that has none.
			scene("ordinary", this::ordinary);
			scene("rows", this::turning);
			scene("set", this::set);
			scene("inventory", this::inventory);
			scene("list", this::list);
			scene("creative", this::creative);
			scene("full", this::full);
			scene("death", this::death);
			command("throughput start " + yard);
			this.context.waitTicks(20);
			scene("side by side", this::side);
			scene("factory", this::factory);
			scene("guest", this::guest);
			scene("looks", this::looks);
			fresh(GameType.SURVIVAL);
			put(0, "stone", 5);
			settle();
			press(Bar.KEEP);
			press(Bar.OTHER);
			save = g.getWorldSave();
		}

		try (TestSingleplayerContext g = save.open()) {
			this.game = g;
			this.context.waitTicks(20);
			scene("again", () -> {
				same(1, hand(), "the row in hand is kept with the world");
				press(Bar.OTHER, 9);
				same("5 stone", at(0), "and so is what was in the first");
				check(rows().place(0, 0) != null && rows().place(0, 0).set(), "which is still set");
			});
		}

		check(this.failures.isEmpty(), String.join("\n", this.failures));
	}

	// ---- scenes ----

	/** The game's own bar, for one who uses none of this. */
	private void ordinary() {
		fresh(GameType.SURVIVAL);
		put(0, "stone", 2);
		put(9, "stone", 30);
		put(1, "dirt", 1);
		settle();
		same("null", onSlot(0), "the number is that of the stack");
		number(1);
		same(1, selected(), "a number takes a slot");
		this.input.pressKey(o -> o.keyDrop);
		settle();
		same("", at(1), "what is dropped last leaves an empty slot");
		this.input.scroll(-1);
		settle();
		same(2, selected(), "the wheel goes on");
		this.input.scroll(1);
		this.input.scroll(1);
		settle();
		same(0, selected(), "and back");
		this.input.pressKey(o -> o.keySwapOffhand);
		settle();
		same("2 stone", at(40), "the other hand takes it");
		same("", at(0), "and the slot is empty");
		run(s -> one(s).getInventory().placeItemBackInInventory(stack("oak_log", 3), net.minecraft.util.Prediction.SERVER_ONLY));
		settle();
		same("3 oak_log", at(0), "what comes takes the first place");
		check(host(s -> Toolbar.of(one(s))).equals(Rows.NONE) && rows().equals(Rows.NONE), "nothing is remembered: " + rows());
		shot("ordinary");
	}

	private void turning() {
		fresh(GameType.SURVIVAL);
		put(0, "stone", 64);
		put(1, "dirt", 32);
		put(3, "iron_pickaxe", 1);
		put(13, "stone", 40);
		settle();
		Map<String, Integer> before = all();
		press(Bar.OTHER);
		same(1, hand(), "the second row");
		same("...", at(0) + "." + at(1) + "." + at(3) + ".", "is empty");
		same(before, all(), "all is still there");
		press(Bar.OTHER, 9);
		same(0, hand(), "after ten the first");
		same("64 stone, 32 dirt, 1 iron_pickaxe", at(0) + ", " + at(1) + ", " + at(3), "as it was");
		same(before, all(), "all is still there");

		// Together with a number the key is the game's own.
		this.input.holdKey(Bar.OTHER);
		this.context.waitTicks(2);
		number(1);
		this.input.releaseKey(Bar.OTHER);
		settle();
		same(0, hand(), "a number with it leaves the row");

		// The key for rows, with a number and with the wheel.
		number(0);
		this.input.holdKey(Bar.CHOOSE);
		this.context.waitTicks(2);
		number(4);
		same(4, hand(), "the fifth row");
		same(0, selected(), "and the slot in hand is the same");
		this.input.scroll(1);
		settle();
		same(3, hand(), "the wheel goes back a row");
		this.input.scroll(-1);
		this.input.scroll(-1);
		settle();
		same(5, hand(), "and on two");
		same(0, selected(), "and the slot in hand is still the same");
		number(0);
		this.input.releaseKey(Bar.CHOOSE);
		settle();
		same("64 stone", at(0), "back to the first");
		same(before, all(), "all is still there");

		// Two rows change places.
		ask(Toolbar.ABOVE, 1);
		same(1, above(), "the second above");
		press(Bar.OTHER);
		same("1 0", hand() + " " + above(), "they change places");
		put(0, "torch", 7);
		settle();
		press(Bar.OTHER);
		same("0 1", hand() + " " + above(), "and back");
		same("64 stone", at(0), "with what was there");
		press(Bar.OTHER, 2);
		same("0 1", hand() + " " + above(), "twice is as before");
		shot("two-rows");
		ask(Toolbar.ABOVE, -1);
	}

	private void set() {
		fresh(GameType.SURVIVAL);
		put(0, "stone", 3);
		put(1, "dirt", 5);
		put(20, "stone", 10);
		settle();
		number(0);
		press(Bar.KEEP);
		check(rows().place(0, 0) != null && rows().place(0, 0).set(), "the slot is set");
		same("null", onSlot(0), "a stack has its own number");

		// Thrown away, all of it.
		this.input.holdControl();
		this.input.pressKey(o -> o.keyDrop);
		this.input.releaseControl();
		settle();
		same("10 stone", at(0), "the next stack comes by itself");
		same("", at(20), "out of the bag");
		clearFloor();
		this.input.holdControl();
		this.input.pressKey(o -> o.keyDrop);
		this.input.releaseControl();
		settle();
		same("", at(0), "nothing is left");
		check(rows().place(0, 0) != null, "but it is remembered");
		clearFloor();
		shot("run-out");

		// Others pass it by, its own comes to it.
		pickUp("oak_log", 4);
		same("4 oak_log", at(2), "something else goes to the next free slot");
		pickUp("stone", 6);
		same("6 stone", at(0), "its own to its slot");
		command("clear @a stone");
		settle();
		command("give @a oak_planks 2");
		settle();
		same("", at(0), "given things pass it by too");
		command("give @a stone 2");
		settle();
		same("2 stone", at(0), "but for its own");
		// Used up by building with it.
		command("clear @a stone");
		command("give @a stone 1");
		settle();
		look(50);
		this.input.pressMouse(RIGHT);
		settle();
		same("", at(0), "built with the last");
		check(rows().place(0, 0) != null, "it is still remembered");

		// With the key again it is for nothing.
		press(Bar.KEEP);
		check(rows().equals(Rows.NONE), "cleared: " + rows());
		pickUp("cobblestone", 1);
		same("1 cobblestone", at(0), "and anything goes there");

		// The slot in hand for a tool: any wear is as good.
		put(0, "iron_pickaxe", 1);
		settle();
		press(Bar.KEEP);
		run(s -> {
			ItemStack worn = stack("iron_pickaxe", 1);
			worn.setDamageValue(100);
			one(s).getInventory().setItem(15, worn);
			one(s).getInventory().setItem(0, ItemStack.EMPTY);
		});
		settle();
		same("1 iron_pickaxe", at(0), "a worn one takes its place");

		// The other hand, and back.
		this.input.pressKey(o -> o.keySwapOffhand);
		settle();
		same("1 iron_pickaxe", at(40), "in the other hand");
		same("", at(0), "it leaves its slot empty");
		this.input.pressKey(o -> o.keySwapOffhand);
		settle();
		same("1 iron_pickaxe", at(0), "and comes back");

		// Picking a block: its own slot, or one that is free, not the one that waits.
		put(40, "", 0);
		put(0, "", 0);
		put(25, "grass_block", 9);
		settle();
		look(90);
		this.context.runOnClient(mc -> mc.player.setPos(9.5, this.y, 9.5));
		this.context.waitTicks(3);
		this.input.pressKey(o -> o.keyPickItem);
		settle();
		check(at(0).isEmpty(), "a picked block does not go to the slot that waits: " + at(0));
		same("9 grass_block", at(selected()), "but to another, in hand");

		// Two slots for one thing, and only one stack: it comes to whichever is taken in hand.
		fresh(GameType.SURVIVAL);
		put(0, "stone", 8);
		settle();
		press(Bar.KEEP);
		this.context.runOnClient(mc -> Bar.set(4, stack("stone", 1)));
		settle();
		same("8 stone", at(0) + at(4), "it stays where it is");
		same("null 8", onSlot(0) + " " + onSlot(4), "a slot that only points at it says how much there is in all");
		number(4);
		same("8 stone", at(4), "until the other is taken in hand");
		same("", at(0), "out of the first");
		number(0);
		same("8 stone", at(0), "and back");
	}

	/** In the inventory, with the mouse. */
	private void inventory() {
		fresh(GameType.SURVIVAL);
		put(0, "stone", 3);
		put(1, "dirt", 5);
		put(12, "oak_log", 7);
		settle();
		number(5);
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitForScreen(InventoryScreen.class);
		// Of the menu: 36 to 44 are the bar.
		over(36);
		press(Bar.KEEP);
		over(37);
		this.input.pressMouse(MIDDLE);
		settle();
		check(rows().place(0, 0) != null && rows().place(0, 1) != null, "both are set, with the key and with the middle button: " + rows());

		// With Shift, one after the other.
		shift(36);
		same("3 stone", at(0), "it fills itself again, for that is what it is set for");
		command("clear @a stone");
		settle();
		shift(menu(find("7 oak_log")));
		check(find("7 oak_log") < 9 && find("7 oak_log") > 1, "a log goes past those that wait: " + find("7 oak_log"));
		shot("inventory");

		// By hand, something else: it is for that now.
		over(menu(find("7 oak_log")));
		this.input.pressMouse(LEFT);
		settle();
		over(37);
		this.input.pressMouse(LEFT);
		settle();
		same("7 oak_log", at(1), "laid there by hand");
		check(rows().place(0, 1).thing().create().is(stack("oak_log", 1).getItem()), "the slot is for logs now");
		over(menu(30));
		this.input.pressMouse(LEFT);
		settle();
		same("5 dirt", at(30), "and the earth is where it was put");
		// The number keys over a slot, as ever.
		over(menu(30));
		number(2);
		same("5 dirt", at(2), "a number brings it there");
		over(36);
		this.input.pressMouse(MIDDLE);
		settle();
		check(rows().place(0, 0) == null, "cleared with the middle button");
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		settle();

		// A chest, with Shift.
		fresh(GameType.SURVIVAL);
		put(0, "stone", 1);
		settle();
		number(0);
		press(Bar.KEEP);
		put(0, "", 0);
		command("setblock 9 " + this.y + " 13 chest{Items:[{Slot:0b,id:\"minecraft:dirt\",count:4},{Slot:1b,id:\"minecraft:stone\",count:5}]}");
		settle();
		lookAt(9, this.y, 13);
		this.input.pressMouse(RIGHT);
		this.context.waitFor(mc -> mc.gui.screen() instanceof AbstractContainerScreen<?> s && !(s instanceof InventoryScreen));
		shift(0);
		shift(1);
		same("5 stone", at(0), "out of a chest it goes to the slot that waits");
		check(find("4 dirt") > 0, "and the earth to another");
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		command("setblock 9 " + this.y + " 13 air");
	}

	/** All rows on the screen, and what one does not have. */
	private void list() {
		fresh(GameType.SURVIVAL);
		put(0, "stone", 3);
		settle();
		number(4);
		press(Bar.KEEP);
		this.context.waitForScreen(RowsScreen.class);
		this.input.typeChars("diamond pick");
		this.context.waitTicks(3);
		same(List.of("diamond pickaxe"), this.context.computeOnClient(mc -> ((RowsScreen) mc.gui.screen()).names()), "what is looked for");
		click(RowsScreen::first, LEFT);
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "chosen and closed");
		check(rows().place(0, 4) != null && rows().place(0, 4).set(), "the slot is set for what one does not have");
		same("", at(4), "and nothing was made");
		same("3 stone", at(0), "nor moved");
		shot("chosen");
		command("give @a diamond_pickaxe");
		settle();
		same("1 diamond_pickaxe", at(4), "it goes there when it comes");

		press(Bar.ALL);
		this.context.waitForScreen(RowsScreen.class);
		// The third row's second slot, then something for it.
		click(s -> s.middle(2 * 9 + 1), LEFT);
		click(s -> s.first(), LEFT);
		check(rows().place(2, 1) != null && this.context.computeOnClient(mc -> mc.gui.screen() instanceof RowsScreen), "set, and the screen stays: " + rows());
		shot("list");
		click(s -> s.middle(2 * 9 + 1), RIGHT);
		check(rows().place(2, 1) == null, "right click clears it");
		click(s -> s.middle(-1 - 2), LEFT);
		same(2, hand(), "a click on a number takes that row");
		click(s -> s.middle(-1 - 3), RIGHT);
		same(3, above(), "a right click shows it above");
		click(s -> s.middle(-1 - 3), RIGHT);
		same(-1, above(), "or takes it away");
		// In the text field the keys are letters.
		click(s -> new int[] {s.first()[0], s.first()[1] - 20}, LEFT);
		this.input.pressKey(Bar.ALL);
		settle();
		check(this.context.computeOnClient(mc -> mc.gui.screen() instanceof RowsScreen), "who types a b does not close it");
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		settle();
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "closed");
	}

	private void creative() {
		fresh(GameType.CREATIVE);
		put(0, "stone", 1);
		settle();
		number(0);
		press(Bar.KEEP);
		press(Bar.OTHER);
		same("", at(0), "an empty row");
		press(Bar.OTHER, 9);
		same("1 stone", at(0), "the row brings it");
		same(Map.of("minecraft:stone", 1), all(), "but once");

		// As long as one likes, and the bag is not filled with it.
		press(Bar.OTHER, 40);
		same(Map.of("minecraft:stone", 1), all(), "and does not fill the bag");

		// What is set for something one does not have is there at once.
		this.context.runOnClient(mc -> Bar.set(3, stack("diamond_block", 1)));
		settle();
		same("1 diamond_block", at(3), "in Creative it is at hand");

		// The game's own menu: another thing put into the slot.
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitForScreen(CreativeModeInventoryScreen.class);
		this.context.waitTicks(3);
		shot("creative");
		// Of its menu: 45 to 53 are the bar. The middle button copies there, as ever.
		over(45);
		this.input.pressMouse(MIDDLE);
		settle();
		over(47);
		this.input.pressMouse(LEFT);
		settle();
		same("64 stone", at(2), "copied with the middle button");
		check(rows().place(0, 0) != null && rows().place(0, 2) == null, "and nothing set or cleared by it");
		// The key is a letter to whoever looks for something, and sets a slot otherwise.
		this.input.pressKey(o -> o.keyChat);
		settle();
		over(47);
		press(Bar.KEEP);
		check(rows().place(0, 2) == null, "not while typing");
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		settle();
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitForScreen(CreativeModeInventoryScreen.class);
		this.context.runOnClient(mc -> {
			// The page with the player's own inventory, whose slots are wrapped in others.
			for (var tab : net.minecraft.world.item.CreativeModeTabs.allTabs()) {
				if (tab.getType() == net.minecraft.world.item.CreativeModeTab.Type.INVENTORY) {
					try {
						var select = CreativeModeInventoryScreen.class.getDeclaredMethod("selectTab", net.minecraft.world.item.CreativeModeTab.class);
						select.setAccessible(true);
						select.invoke(mc.gui.screen(), tab);
					} catch (ReflectiveOperationException e) {
						throw new IllegalStateException(e);
					}
				}
			}
		});
		this.context.waitTicks(3);
		// This page leaves out the places to craft in: 31 to 39 are the bar.
		over(33);
		press(Bar.KEEP);
		check(rows().place(0, 2) != null && rows().place(0, 2).set(), "set on the page of one's own inventory: " + rows());
		shot("creative-own");
		press(Bar.KEEP);
		check(rows().place(0, 2) == null, "and cleared");
		put(2, "", 0);
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		settle();

		// The game's own saved toolbars, with C and X and a number.
		this.input.holdKey(o -> o.keySaveHotbarActivator);
		this.context.waitTicks(2);
		number(6);
		this.input.releaseKey(o -> o.keySaveHotbarActivator);
		settle();
		press(Bar.KEEP);
		put(0, "", 0);
		put(3, "", 0);
		this.context.runOnClient(mc -> Bar.set(3, null));
		settle();
		put(3, "", 0);
		settle();
		same("", at(0) + at(3), "cleared");
		this.input.holdKey(o -> o.keyLoadHotbarActivator);
		this.context.waitTicks(2);
		number(6);
		this.input.releaseKey(o -> o.keyLoadHotbarActivator);
		settle();
		same("1 stone, 1 diamond_block", at(0) + ", " + at(3), "a saved toolbar comes back");
		same(0, hand(), "and the row is the same");
		number(0);
		press(Bar.KEEP);
		// Picking a block in Creative makes it, in a free slot.
		look(90);
		this.input.pressKey(o -> o.keyPickItem);
		settle();
		same("1 stone", at(0), "a picked block leaves the set slot alone");
		check(!at(selected()).isEmpty(), "and is in hand");
	}

	/** Thirty-six different things, and keys pressed faster than anything can come back. */
	private void full() {
		fresh(GameType.SURVIVAL);
		String[] colours = {"white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray", "light_gray", "cyan", "purple", "blue", "brown", "green", "red", "black"};
		String[] kinds = {"wool", "carpet", "concrete"};

		for (int i = 0; i < 36; i++) {
			put(i, colours[i % 16] + "_" + kinds[i / 16], i + 1);
		}

		settle();
		Map<String, Integer> before = all();
		same(36, before.size(), "a full bag");
		Random random = new Random(3);

		for (int i = 0; i < 60; i++) {
			switch (random.nextInt(6)) {
			case 0 -> this.input.pressKey(Bar.KEEP);
			case 1 -> this.input.pressKey(o -> o.keySwapOffhand);
			case 2 -> {
				int n = random.nextInt(9);
				this.input.pressKey(o -> o.keyHotbarSlots[n]);
			}
			case 3 -> this.input.scroll(random.nextBoolean() ? 1 : -1);
			case 4 -> this.context.runOnClient(mc -> Bar.ask(random.nextInt(7), random.nextInt(200) - 100));
			default -> this.input.pressKey(Bar.OTHER);
			}
		}

		settle();
		same(before, all(), "with a full bag all is still there");
		same(host(s -> Toolbar.of(one(s))), rows(), "the client knows what the server knows");
		shot("full");
	}

	private void death() {
		fresh(GameType.SURVIVAL);
		put(0, "stone", 9);
		put(1, "dirt", 9);
		settle();
		number(0);
		press(Bar.KEEP);
		Map<String, Integer> before = all();
		this.input.pressKey(Bar.OTHER);
		command("kill @a");
		this.input.pressKey(Bar.OTHER);
		this.context.waitTicks(10);
		same(before, all(), "who dies in between drops what they had, once");
		int hand = host(s -> Toolbar.of(one(s)).hand());
		this.context.runOnClient(mc -> mc.player.respawn());
		this.context.waitFor(mc -> mc.player != null && mc.player.isAlive());
		this.context.runOnClient(mc -> mc.gui.setScreen(null));
		settle();
		same(hand, hand(), "the rows outlive the player");
		check(rows().place(0, 0) != null, "and what they are for");
		clearFloor();
		command("teleport @a 9 " + this.y + " 11 0 20");
	}

	/** As one arrives in a new world: more of a thing than one place holds. */
	private void side() {
		fresh(GameType.SURVIVAL);
		run(s -> {
			for (int slot : new int[] {4, 5}) {
				ItemStack some = crate(1);
				some.setCount(slot == 4 ? 64 : 36);
				one(s).getInventory().setItem(slot, some);
			}
		});
		settle();
		same("64 yard-crate, 36 yard-crate", at(4) + ", " + at(5), "a hundred in two places");
		same("null, null", onSlot(4) + ", " + onSlot(5), "each says what lies there, not twice how much there is in all");
		shot("side-by-side");
		number(4);
		press(Bar.KEEP);
		same("null", onSlot(4), "also when it is set");
	}

	/** The factory's items remember themselves. */
	private void factory() {
		fresh(GameType.SURVIVAL);
		run(s -> {
			one(s).getInventory().setItem(2, crate(1));
			one(s).getInventory().setItem(17, crate(1));
			one(s).getInventory().setItem(3, stack("stone", 1));
		});
		settle();
		number(2);
		same("null", onSlot(2), "a stack has its own number");
		int stood = standing();
		build(2, 2);
		until("built", () -> standing() == stood + 1);
		settle();
		same("1 yard-crate", at(2), "the next one comes by itself");
		check(rows().equals(Rows.NONE), "nothing to remember yet");
		build(4, 2);
		until("built again", () -> standing() == stood + 2);
		settle();
		same("", at(2), "none is left");
		check(rows().place(0, 2) != null && !rows().place(0, 2).set(), "its picture stays: " + rows());
		shot("factory-run-out");
		pickUp("dirt", 3);
		check(at(2).isEmpty() && find("3 dirt") >= 0, "something else goes past it: " + find("3 dirt"));
		run(s -> Throughput.give(one(s), crate(1), 5));
		settle();
		same("5 yard-crate", at(2), "some come in again, and go there");
		check(rows().equals(Rows.NONE), "nothing to remember any more: " + rows());

		// By hand something else goes there, and the picture is forgotten.
		run(s -> one(s).getInventory().setItem(2, crate(1)));
		settle();
		build(6, 2);
		until("built a third time", () -> standing() == stood + 3);
		settle();
		check(rows().place(0, 2) != null, "its picture is there again");
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitForScreen(InventoryScreen.class);
		over(39);
		this.input.pressMouse(LEFT);
		settle();
		over(38);
		shot("factory-inventory");
		this.input.pressMouse(LEFT);
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		settle();
		same("1 stone", at(2), "laid there by hand");
		check(rows().equals(Rows.NONE), "and nothing else is remembered: " + rows());

		// Qualities are different things.
		run(s -> {
			Protos p = SimHost.active().protos();
			Rows.Place place = Rows.Place.of(0, ItemStackTemplate.fromNonEmptyStack(crate(1)), true, s.registryAccess());
			ItemStack better = crate(1);
			better.set(Throughput.SIM_QUALITY, "some-other");
			check(place.takes(crate(9)) && !place.takes(better), "another quality is another thing " + p.qualities.size());

			// What is written with the world, read again after a mod is gone.
			var ops = net.minecraft.resources.RegistryOps.create(net.minecraft.nbt.NbtOps.INSTANCE, s.registryAccess());
			Rows rows = new Rows(3, 1, 0, List.of(place, Rows.Place.of(31, ItemStackTemplate.fromNonEmptyStack(stack("stone", 3)), false, s.registryAccess())));
			var written = Rows.CODEC.encodeStart(ops, rows).getOrThrow();
			same(rows, Rows.CODEC.parse(ops, written).getOrThrow(), "read as it was written");
			var gone = net.minecraft.nbt.NbtOps.INSTANCE.convertTo(net.minecraft.nbt.NbtOps.INSTANCE, written).toString().replace("minecraft:stone", "nosuch:thing");
			Rows left;

			try {
				left = Rows.CODEC.parse(ops, net.minecraft.nbt.TagParser.parseCompoundFully(gone)).getOrThrow();
			} catch (com.mojang.brigadier.exceptions.CommandSyntaxException e) {
				throw new IllegalStateException(e);
			}

			same(new Rows(3, 1, 0, List.of(place)), left, "only what is no longer known is gone");
		});
	}

	/** Somebody else on the same server: rows are each one's own. */
	private void guest() {
		fresh(GameType.SURVIVAL);
		put(0, "stone", 4);
		settle();
		number(0);
		press(Bar.KEEP);
		Rows mine = rows();
		run(s -> {
			CommonListenerCookie cookie = CommonListenerCookie.createInitial(new GameProfile(GUEST, "Guest"), false);
			ServerPlayer p = new ServerPlayer(s, s.overworld(), cookie.gameProfile(), cookie.clientInformation());
			Connection c = new Connection(PacketFlow.SERVERBOUND);
			new EmbeddedChannel(c);
			s.getPlayerList().placeNewPlayer(c, p, cookie);
			p.setGameMode(GameType.SURVIVAL);
			p.teleportTo(30, this.y, 30);
			p.getInventory().clearContent();
			p.getInventory().setItem(0, stack("dirt", 8));
			p.getInventory().setItem(1, stack("torch", 2));
		});
		this.context.waitTicks(3);
		run(s -> {
			ServerPlayer p = s.getPlayerList().getPlayer(GUEST);
			// Both in the same tick, and more than once.
			Toolbar.handle(new Toolbar.Ask(Toolbar.KEEP, 0, Optional.empty()), p);
			Toolbar.handle(new Toolbar.Ask(Toolbar.OTHER, 1, Optional.empty()), p);
			Toolbar.handle(new Toolbar.Ask(Toolbar.OTHER, 1, Optional.empty()), one(s));
			Toolbar.handle(new Toolbar.Ask(Toolbar.OTHER, 1, Optional.empty()), p);
			Toolbar.handle(new Toolbar.Ask(Toolbar.SET, 9999, Optional.empty()), p);
			Toolbar.handle(new Toolbar.Ask(77, -5, Optional.empty()), p);
		});
		settle();
		check(host(s -> {
			ServerPlayer p = s.getPlayerList().getPlayer(GUEST);
			return Toolbar.of(p).hand() == 2 && p.getInventory().getItem(0).isEmpty() && p.getInventory().countItem(stack("dirt", 1).getItem()) == 8
					&& p.getInventory().countItem(stack("torch", 1).getItem()) == 2 && p.getInventory().countItem(stack("stone", 1).getItem()) == 0;
		}), "the guest has their own row and their own things");
		same(1, hand(), "and I mine");
		press(Bar.OTHER, 9);
		same("4 stone", at(0), "my things are mine");
		same(mine, rows(), "my rows are mine");
		check(this.context.computeOnClient(mc -> mc.level.players().stream().filter(p -> p != mc.player).allMatch(p -> Toolbar.of(p).equals(Rows.NONE))), "nobody is told of another's");
		run(s -> s.getPlayerList().getPlayer(GUEST).connection.disconnect(net.minecraft.network.chat.Component.literal("gone")));
		this.context.waitTicks(3);
	}

	/** What it looks like with things that have a picture. Nothing is checked here. */
	private void looks() {
		fresh(GameType.SURVIVAL);
		String[] first = {"transport-belt", "inserter", "assembling-machine-1", "small-electric-pole", "iron-plate", "", "", "stone-furnace"};
		String[] second = {"rail", "train-stop", "locomotive", "cargo-wagon", "", "pipe", "pump", "storage-tank", "steel-chest"};

		for (int i = 0; i < second.length; i++) {
			hold(i, second[i], new int[] {36, 3, 0, 1, 0, 64, 2, 4, 1}[i]);
		}

		press(Bar.OTHER);

		for (int i = 0; i < first.length; i++) {
			hold(i, first[i], new int[] {64, 34, 7, 1, 64, 0, 0, 1}[i]);
		}

		put(5, "iron_pickaxe", 1);
		put(6, "torch", 23);

		for (int i = 9; i < 27; i++) {
			hold(i, i % 5 == 0 ? "iron-plate" : "transport-belt", 64);
		}

		settle();
		number(0);
		press(Bar.KEEP);
		number(6);
		press(Bar.KEEP);
		number(1);
		run(s -> {
			// Two are used up.
			for (int i : new int[] {3, 7}) {
				ItemStack one = one(s).getInventory().getItem(i).copyWithCount(1);
				one(s).getInventory().setItem(i, ItemStack.EMPTY);
				Toolbar.used(one(s), i, one);
			}
		});
		ask(Toolbar.ABOVE, 0);
		this.context.runOnClient(mc -> Bar.set(2 * 9 + 3, stack("oak_log", 1)));
		settle();
		look(-10);

		for (int size = 0; size < 4; size++) {
			String name = List.of("small", "scale-5", "wide", "least").get(size);
			size(List.of(1280, 2560, 1920, 960).get(size), List.of(800, 1440, 1080, 720).get(size), List.of(2, 5, 3, 3).get(size));
			shot("play-" + name);
			press(Bar.ALL);
			this.context.waitForScreen(RowsScreen.class);
			point(this.context.computeOnClient(mc -> ((RowsScreen) mc.gui.screen()).middle(9 + 3)));
			shot("rows-" + name);
			this.input.pressKey(InputConstants.KEY_ESCAPE);
			this.input.pressKey(o -> o.keyInventory);
			this.context.waitForScreen(InventoryScreen.class);
			this.input.setCursorPos(5, 5);
			shot("bag-" + name);
			this.input.pressKey(InputConstants.KEY_ESCAPE);
			settle();
		}

		size(2560, 1440, 5);
		put(40, "shield", 1);
		settle();
		shot("offhand-scale-5");
		put(40, "", 0);
		ask(Toolbar.ABOVE, -1);
		shot("one-scale-5");
		size(1280, 800, 2);
		shot("one-small");
	}

	// ---- helpers ----

	private void scene(String name, Runnable r) {
		try {
			r.run();
			Throughput.LOG.info("BAR {}: passed", name);
		} catch (AssertionError | RuntimeException e) {
			Throughput.LOG.error("BAR {}: FAILED", name, e);
			this.failures.add(name + ": " + e);
			shot("failed-" + name);
		}

		for (int k : new int[] {InputConstants.KEY_LSHIFT, InputConstants.KEY_LCONTROL, InputConstants.KEY_Z, InputConstants.KEY_X}) {
			this.input.releaseKey(k);
		}

		this.context.runOnClient(mc -> {
			if (mc.gui.screen() instanceof AbstractContainerScreen<?>) {
				mc.player.closeContainer();
			}

			mc.gui.setScreen(null);
		});
		this.context.waitTicks(2);
	}

	/** An empty bag, no rows, the first slot in hand. */
	private void fresh(GameType mode) {
		run(s -> {
			ServerPlayer p = one(s);
			p.setGameMode(mode);
			p.getInventory().clearContent();
			p.setAttached(Rows.TYPE, Rows.NONE);
			p.setHealth(20);
		});
		clearFloor();
		command("fill 5 " + this.y + " 7 13 " + (this.y + 3) + " 15 air");
		command("teleport @a 9 " + this.y + " 11 0 20");
		number(0);
		settle();
	}

	private void clearFloor() {
		run(s -> s.overworld().getEntitiesOfClass(ItemEntity.class, one(s).getBoundingBox().inflate(48)).forEach(ItemEntity::discard));
	}

	private void settle() {
		this.context.waitTicks(5);
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private <T> T host(Function<MinecraftServer, T> f) {
		return this.game.getServer().computeOnServer(f::apply);
	}

	private void run(Consumer<MinecraftServer> what) {
		this.game.getServer().runOnServer(what::accept);
	}

	private void until(String what, BooleanSupplier done) {
		for (int i = 0; i < 200; i++) {
			if (done.getAsBoolean()) {
				return;
			}

			this.context.waitTick();
		}

		throw new AssertionError("not in time: " + what);
	}

	private static ServerPlayer one(MinecraftServer s) {
		return s.getPlayerList().getPlayers().stream().filter(p -> !p.getUUID().equals(GUEST)).findFirst().orElseThrow();
	}

	private static ItemStack stack(String item, int n) {
		return item.isEmpty() ? ItemStack.EMPTY : new ItemStack(BuiltInRegistries.ITEM.getValue(Identifier.withDefaultNamespace(item)), n);
	}

	private static ItemStack crate(int n) {
		Protos p = SimHost.active().protos();
		return Throughput.stack(p, p.itemId("yard-crate"), p.baseQuality, n);
	}

	/** Into place {@code slot} of the bag, whatever was there. */
	private void put(int slot, String item, int n) {
		run(s -> one(s).getInventory().setItem(slot, stack(item, n)));
	}

	private void hold(int slot, String name, int n) {
		run(s -> {
			ItemStack stack = name.isEmpty() || n == 0 ? ItemStack.EMPTY : new ItemStack(Throughput.ITEM, n);

			if (!stack.isEmpty()) {
				stack.set(Throughput.SIM_ITEM, name);
			}

			one(s).getInventory().setItem(slot, stack);
		});
	}

	/** As if it had lain on the floor. */
	private void pickUp(String item, int n) {
		run(s -> {
			ItemEntity e = new ItemEntity(s.overworld(), one(s).getX(), one(s).getY(), one(s).getZ(), stack(item, n));
			e.setNoPickUpDelay();
			s.overworld().addFreshEntity(e);
		});
		this.context.waitTicks(8);
	}

	private static String name(ItemStack i) {
		String sim = i.get(Throughput.SIM_ITEM);
		return sim != null ? sim : i.getItem().toString().replace("minecraft:", "");
	}

	/** What the server has there; the client must have the same. */
	private String at(int slot) {
		String told = host(s -> {
			ItemStack i = one(s).getInventory().getItem(slot);
			return i.isEmpty() ? "" : i.getCount() + " " + name(i);
		});
		String seen = this.context.computeOnClient(mc -> {
			ItemStack i = mc.player.getInventory().getItem(slot);
			return i.isEmpty() ? "" : i.getCount() + " " + name(i);
		});
		same(told, seen, "both sides agree on place " + slot);
		return told;
	}

	private int find(String what) {
		for (int i = 0; i < 36; i++) {
			if (at(i).equals(what)) {
				return i;
			}
		}

		return -1;
	}

	/** What the bar writes on a slot instead of the number of the stack there. */
	private String onSlot(int slot) {
		return this.context.computeOnClient(mc -> String.valueOf(Bar.number(slot)));
	}

	/** All a player has with them, by name; what lies about counts too. */
	private Map<String, Integer> all() {
		return host(s -> {
			Map<String, Integer> out = new TreeMap<>();
			ServerPlayer p = one(s);

			for (ItemStack i : p.getInventory()) {
				out.merge(i.getItem().toString(), i.getCount(), Integer::sum);
			}

			for (ItemEntity e : p.level().getEntitiesOfClass(ItemEntity.class, p.getBoundingBox().inflate(48))) {
				out.merge(e.getItem().getItem().toString(), e.getItem().getCount(), Integer::sum);
			}

			out.remove("minecraft:air");
			return out;
		});
	}

	private Rows rows() {
		Rows told = host(s -> Toolbar.of(one(s)));
		same(told, this.context.computeOnClient(mc -> Bar.rows()), "both sides know the same rows");
		return told;
	}

	private int hand() {
		return rows().hand();
	}

	private int above() {
		return rows().above();
	}

	private int selected() {
		int told = host(s -> one(s).getInventory().getSelectedSlot());
		same(told, this.context.computeOnClient(mc -> mc.player.getInventory().getSelectedSlot()), "both sides agree on the slot in hand");
		return told;
	}

	private void press(KeyMapping key) {
		press(key, 1);
	}

	private void press(KeyMapping key, int times) {
		for (int i = 0; i < times; i++) {
			this.input.pressKey(key);
		}

		settle();
	}

	private void number(int slot) {
		this.input.pressKey(o -> o.keyHotbarSlots[slot]);
		settle();
	}

	private void ask(int what, int at) {
		this.context.runOnClient(mc -> Bar.ask(what, at));
		settle();
	}

	private void look(float down) {
		this.input.lookAt(0, down);
		this.context.waitTicks(2);
	}

	private void lookAt(int x, int y, int z) {
		this.input.lookAt(new BlockPos(x, y, z));
		this.context.waitTicks(2);
	}

	private void build(int tx, int tz) {
		run(s -> {
			Protos p = SimHost.active().protos();
			int crate = -1;

			for (int i = 0; i < p.entities.size(); i++) {
				crate = p.entities.get(i).name().equals("crate") ? i : crate;
			}

			SimHost.active().place(one(s), new PlacePayload(this.y, crate, tx * 256 + 128, tz * 256 + 128, (byte) 0, (byte) p.baseQuality));
		});
	}

	/** How many crates there are. */
	private int standing() {
		return host(s -> {
			int n = 0;

			for (int cz = -1; cz < 2; cz++) {
				for (int cx = -1; cx < 2; cx++) {
					var chunk = SimHost.active().protos().surfaces.isEmpty() ? null : SimHost.active().chunk(0, cx, cz);
					n += chunk == null || chunk.data() == null ? 0 : chunk.data().entities.length;
				}
			}

			return n;
		});
	}

	// ---- the screen ----

	private void shot(String name) {
		this.context.runOnClient(mc -> mc.gui.toastManager().clear());
		this.context.waitTicks(3);
		this.context.takeScreenshot(TestScreenshotOptions.of("bar-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private void size(int w, int h, int scale) {
		this.input.resizeWindow(w, h);
		this.context.runOnClient(mc -> {
			mc.options.guiScale().set(scale);
			mc.resizeGui();
		});
		this.context.waitTicks(5);
	}

	/** The mouse to a place given in pixels of the interface. */
	private void point(int[] at) {
		double k = this.context.computeOnClient(mc -> (double) mc.getWindow().getScreenWidth() / mc.getWindow().getGuiScaledWidth());
		this.input.setCursorPos(at[0] * k, at[1] * k);
		this.context.waitTicks(2);
	}

	private void click(Function<RowsScreen, int[]> where, int button) {
		point(this.context.computeOnClient(mc -> where.apply((RowsScreen) mc.gui.screen())));
		this.input.pressMouse(button);
		settle();
	}

	/** A click with Shift on a slot of the open menu. The test framework's mouse never carries modifiers, so it goes to the screen itself. */
	private void shift(int index) {
		over(index);
		this.context.runOnClient(mc -> {
			MouseButtonEvent e = new MouseButtonEvent(mc.mouseHandler.getScaledXPos(mc.getWindow()), mc.mouseHandler.getScaledYPos(mc.getWindow()), new MouseButtonInfo(LEFT, InputConstants.MOD_SHIFT));
			mc.gui.screen().mouseClicked(e, false);
			mc.gui.screen().mouseReleased(e);
		});
		settle();
	}

	/** Where place {@code slot} of the bag is in the menu of the inventory. */
	private static int menu(int slot) {
		return slot < 9 ? 36 + slot : slot;
	}

	/** The mouse over a slot of the open menu. */
	private void over(int index) {
		point(this.context.computeOnClient(mc -> {
			AbstractContainerScreen<?> screen = (AbstractContainerScreen<?>) mc.gui.screen();
			var slot = screen.getMenu().slots.get(index);

			try {
				var left = AbstractContainerScreen.class.getDeclaredField("leftPos");
				var top = AbstractContainerScreen.class.getDeclaredField("topPos");
				left.setAccessible(true);
				top.setAccessible(true);
				return new int[] {left.getInt(screen) + slot.x + 8, top.getInt(screen) + slot.y + 8};
			} catch (ReflectiveOperationException e) {
				throw new IllegalStateException(e);
			}
		}));
	}
}
