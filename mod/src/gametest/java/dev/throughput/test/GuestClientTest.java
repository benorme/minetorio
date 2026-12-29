package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.CreativeTab;
import dev.throughput.Goods;
import dev.throughput.Throughput;
import dev.throughput.bar.Rows;
import dev.throughput.bar.Toolbar;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.map.BigMap;
import dev.throughput.client.bar.Bar;
import dev.throughput.client.render.HeldModel;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.client.screen.StatisticsScreen;
import dev.throughput.client.screen.StatisticsScreen.Tab;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.sim.OpenPayload;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.function.BooleanSupplier;
import java.util.stream.IntStream;
import net.fabricmc.fabric.api.client.creativetab.v1.FabricCreativeModeInventoryScreen;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.minecraft.client.gui.screens.inventory.CreativeModeInventoryScreen;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.client.gui.screens.ConnectScreen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.client.multiplayer.ServerData;
import net.minecraft.client.multiplayer.resolver.ServerAddress;
import net.minecraft.network.chat.Component;
import net.minecraft.util.HttpUtil;

/**
 * Two games on one machine: what a guest has of somebody else's factory. {@code -Pguest} opens a made-up one to this machine alone,
 * or with {@code -Pworld=<file.tps>} that one, and starts the second game, which joins. They tell each other through files how far
 * they are.
 */
public final class GuestClientTest implements FabricClientGameTest {
	private static final Path MEET = Path.of(System.getProperty("throughput.test.meet", "."));
	/** The folder of the mod. */
	private static final Path HERE = Path.of("../../..").toAbsolutePath().normalize();
	private ClientGameTestContext context;
	private Process other;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static void say(String what, String text) {
		try {
			Path half = MEET.resolve(what + ".half");
			Files.writeString(half, text);
			Files.move(half, MEET.resolve(what), StandardCopyOption.ATOMIC_MOVE);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	private String hear(String what) {
		until(what, 600, () -> Files.exists(MEET.resolve(what)));

		try {
			return Files.readString(MEET.resolve(what));
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	/** By the clock on the wall: the other game keeps its own ticks. */
	private void until(String what, int seconds, BooleanSupplier done) {
		long end = System.nanoTime() + seconds * 1_000_000_000L;

		while (!done.getAsBoolean()) {
			check(System.nanoTime() < end, "waited in vain: " + what);
			check(this.other == null || this.other.isAlive() || this.other.exitValue() == 0, "the other game broke off; waited for: " + what);
			this.context.waitTick();
		}
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("guest-" + name).disableCounterPrefix().withDestinationDir(HERE.resolve("run/screenshots")));
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		String who = System.getProperty("throughput.test.guest");

		if (!Which.runs(this, false) || who == null) {
			return;
		}

		this.context = context;
		context.getInput().resizeWindow(1280, 800);

		if (who.equals("host")) {
			host();
		} else {
			guest();
		}
	}

	private void host() {
		String real = System.getProperty("throughput.test.world");

		try {
			Files.createDirectories(MEET);

			for (String old : new String[] {"port", "placed", "toolbar", "creative", "asks", "machine", "done"}) {
				Files.deleteIfExists(MEET.resolve(old));
			}
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		try (TestSingleplayerContext game = this.context.worldBuilder().create()) {
			game.getServer().runCommand("throughput open " + (real != null ? real : HERE.resolve("src/test/resources/line.tps")));
			String first = game.getServer().computeOnServer(s -> {
				check(SimHost.active() != null, "the world must open");
				return SimHost.active().protos().surfaces.getFirst().name();
			});
			int port = HttpUtil.getAvailablePort();
			game.getServer().runOnServer(s -> {
				// Two games of a test have no accounts; nobody but this machine can reach it.
				s.setUsesAuthentication(false);

				try {
					s.getConnection().startTcpServerListener(InetAddress.getLoopbackAddress(), port);
				} catch (IOException e) {
					throw new UncheckedIOException(e);
				}
			});
			say("port", String.valueOf(port));
			String[] start = {HERE.resolve("gradlew").toString(), "--console=plain", "--offline", "runClientGameTest", "-Pguest=joins"};

			try {
				this.other = new ProcessBuilder(start).directory(HERE.toFile()).inheritIO().start();
			} catch (IOException e) {
				throw new UncheckedIOException(e);
			}

			until("the guest", 600, () -> game.getServer().computeOnServer(s -> s.getPlayerList().getPlayerCount()) == 2);

			for (String c : new String[] {
				"gamerule minecraft:send_command_feedback false",
				"effect give @a minecraft:night_vision infinite 1 true",
				"execute as @a run attribute @s minecraft:gravity base set 0",
				"execute as @a at @s run throughput goto " + first,
				"execute as Host at @s run teleport @s ~ ~30 ~ 0 5",
				"execute as Host at @s run teleport Guest ~ ~ ~3 180 5",
				"item replace entity Host weapon.mainhand with throughput:item[throughput:sim_item=\"oil-refinery\"]",
				"item replace entity Host weapon.offhand with throughput:item[throughput:sim_item=\"transport-belt\"]",
				"item replace entity Guest weapon.mainhand with throughput:item[throughput:sim_item=\"locomotive\"]",
				"item replace entity Guest weapon.offhand with throughput:item[throughput:sim_item=\"inserter\"]"}) {
				game.getServer().runCommand(c);
				this.context.waitTicks(2);
			}

			this.context.waitTicks(100);
			shot("seen-by-host");
			this.context.getInput().pressKey(Bar.KEEP);
			until("the host's slot to be set", 30, () -> set(0));
			say("placed", "");
			hear("toolbar");
			game.getServer().runCommand("gamemode creative Guest");
			say("creative", "");
			hear("asks");
			int machine = beside(game);
			this.context.runOnClient(mc -> ClientPlayNetworking.send(new OpenPayload(machine)));
			until("the host's menu", 30, () -> menu(machine));
			say("machine", String.valueOf(machine));
			hear("done");
			check(menu(machine), "the host's menu stays when a guest is turned away from the same machine");
			this.context.setScreen(() -> null);
			until("the other game's end", 120, () -> !this.other.isAlive());
			check(this.other.exitValue() == 0, "the other game ended with " + this.other.exitValue());
		} finally {
			if (this.other != null) {
				this.other.descendants().forEach(ProcessHandle::destroy);
				this.other.destroy();
			}
		}
	}

	/** Takes both to a machine; which one. */
	private int beside(TestSingleplayerContext game) {
		EntityDetail d = game.getServer().computeOnServer(s -> IntStream.range(0, SimHost.active().stats().entities() * 2).mapToObj(SimHost.active()::entity)
				.filter(e -> e != null && e.surface() == 0 && e.entityClass() == Layout.CLASS_CRAFTER).findFirst().orElseThrow());
		game.getServer().runCommand(String.format(Locale.ROOT, "execute in %s run teleport @a %.2f %.2f %.2f", Surfaces.dimension(d.surface()).identifier(),
				Scale.blocks(d.entity().x() / 256.0), Surfaces.PART_Y + Scale.blocks(3), Scale.blocks(d.entity().z() / 256.0)));
		this.context.waitTicks(20);
		return d.entity().id();
	}

	/** Whether this game shows the menu of that machine, with something in it. */
	private boolean menu(int machine) {
		return this.context.computeOnClient(mc -> mc.gui.screen() instanceof SimScreen s && s.getMenu().entity == machine && s.shown() != null);
	}

	/** A guest who opens a machine is told why it does not stay open. The factory is in the host's game alone. */
	private void machine() {
		say("asks", "");
		int machine = Integer.parseInt(hear("machine").trim());
		this.context.runOnClient(mc -> ClientPlayNetworking.send(new OpenPayload(machine)));
		until("a word about it", 30, () -> message().startsWith("As a guest"));
		this.context.waitTicks(5);
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null && mc.player.containerMenu == mc.player.inventoryMenu), "no empty menu stays open");
		shot("machine");
	}

	/** The line over the bar. */
	private String message() {
		return this.context.computeOnClient(mc -> {
			try {
				java.lang.reflect.Field f = mc.gui.hud.getClass().getDeclaredField("overlayMessageString");
				f.setAccessible(true);
				return f.get(mc.gui.hud) instanceof Component c ? c.getString() : "";
			} catch (ReflectiveOperationException e) {
				return e.toString();
			}
		});
	}

	/** Whether this game knows that the player has set a slot of the row in hand. */
	private boolean set(int slot) {
		return this.context.computeOnClient(mc -> {
			Rows rows = Toolbar.of(mc.player);
			return rows.place(rows.hand(), slot) != null && rows.place(rows.hand(), slot).set();
		});
	}

	private String hand() {
		return this.context.computeOnClient(mc -> Toolbar.of(mc.player).hand() + " " + mc.player.getMainHandItem().getOrDefault(Throughput.SIM_ITEM, "nothing"));
	}

	/** Rows of a player who is far from the server: they ask, it does, and tells nobody else. */
	private void toolbar() {
		check(this.context.computeOnClient(mc -> mc.level.players().stream().filter(p -> p != mc.player).allMatch(p -> Toolbar.of(p).equals(Rows.NONE))), "what the host has set is not told to a guest");
		check(!set(0), "nor is it the guest's");
		this.context.getInput().pressKey(Bar.KEEP);
		until("the guest's slot to be set", 30, () -> set(0));
		this.context.getInput().pressKey(Bar.OTHER);
		until("the next row", 30, () -> hand().equals("1 nothing"));
		// Two presses before the first can have been answered.
		this.context.runOnClient(mc -> {
			Bar.ask(Toolbar.STEP, 1);
			Bar.ask(Toolbar.STEP, -2);
		});
		until("the first row again, with what was in it", 30, () -> hand().equals("0 locomotive"));
		shot("toolbar");
	}

	/** The creative inventory of a game that has no factory: its server says what there is, and what it is called. */
	private void creative() {
		this.context.getInput().pressKey(o -> o.keyInventory);
		this.context.waitForScreen(CreativeModeInventoryScreen.class);
		List<CreativeModeTab> tabs = this.context.computeOnClient(mc -> CreativeTab.tabs());
		check(!tabs.isEmpty(), "the factory's groups are there for a guest");
		String first = this.context.computeOnClient(mc -> {
			((FabricCreativeModeInventoryScreen) mc.gui.screen()).setSelectedTab(tabs.getFirst());
			return tabs.getFirst().getDisplayItems().iterator().next().getOrDefault(Throughput.SIM_ITEM, "nothing");
		});
		this.context.waitTicks(5);
		shot("creative");
		// The first thing, with a number key, into the last slot of the bar.
		double[] at = this.context.computeOnClient(mc -> new double[] {(mc.getWindow().getGuiScaledWidth() - 195) / 2 + 17, (mc.getWindow().getGuiScaledHeight() - 136) / 2 + 26,
				(double) mc.getWindow().getScreenWidth() / mc.getWindow().getGuiScaledWidth()});
		this.context.getInput().setCursorPos(at[0] * at[2], at[1] * at[2]);
		this.context.waitTicks(3);
		this.context.getInput().pressKey(o -> o.keyHotbarSlots[8]);
		until("the first thing of the first group in the bar", 30,
				() -> this.context.computeOnClient(mc -> mc.player.getInventory().getItem(8).getOrDefault(Throughput.SIM_ITEM, "nothing").equals(first)));
		Throughput.LOG.info("GUEST creative: {} groups, {} things, first {}", tabs.size(), Goods.now().all().size(), first);
		this.context.setScreen(() -> null);
		this.context.waitTicks(10);
		check(this.context.computeOnClient(mc -> mc.player.getInventory().getItem(8).getOrDefault(Throughput.SIM_ITEM, "nothing").equals(first)), "and the server leaves it there");
	}

	private void guest() {
		String at = "127.0.0.1:" + hear("port").trim();
		this.context.runOnClient(mc -> ConnectScreen.startConnecting(new TitleScreen(), mc, ServerAddress.parseString(at),
				new ServerData("test", at, ServerData.Type.OTHER), false, null));
		until("the host's world", 120, () -> this.context.computeOnClient(mc -> mc.level != null && mc.player != null && mc.gui.screen() == null));
		hear("placed");
		this.context.waitTicks(20);
		check(this.context.computeOnClient(mc -> !mc.hasSingleplayerServer() && ThroughputClient.any() == null), "this game has no factory of its own");
		String held = this.context.computeOnClient(mc -> mc.level.players().stream().filter(p -> p != mc.player).findFirst()
				.map(p -> p.getMainHandItem().getOrDefault(Throughput.SIM_ITEM, "nothing")).orElse("nobody"));
		check(held.equals("oil-refinery"), "a guest must see what the host holds: " + held);

		for (String item : new String[] {"oil-refinery", "transport-belt", "locomotive", "inserter"}) {
			check(this.context.computeOnClient(mc -> HeldModel.faces(item)[0]) > 0, "a guest sees a small " + item);
		}

		shot("sees-host");
		this.context.getInput().pressKey(InputConstants.KEY_P);
		until("the statistics", 10, () -> this.context.computeOnClient(mc -> mc.gui.screen() instanceof StatisticsScreen));

		for (Tab t : Tab.values()) {
			this.context.runOnClient(mc -> ((StatisticsScreen) mc.gui.screen()).open(t));
			until("an answer for " + t, 30, () -> this.context.computeOnClient(mc -> ((StatisticsScreen) mc.gui.screen()).ready()));

			if (t == Tab.ITEMS) {
				until("the figures of the host's factory", 60, () -> this.context.computeOnClient(mc -> ((StatisticsScreen) mc.gui.screen()).lengths()[0]) > 0);
			}

			this.context.waitTicks(10);
			int[] n = this.context.computeOnClient(mc -> ((StatisticsScreen) mc.gui.screen()).lengths());
			Throughput.LOG.info("GUEST {}: {} lines", t, Arrays.toString(n));
			shot("statistics-" + t.name().toLowerCase(java.util.Locale.ROOT));
		}

		this.context.setScreen(() -> null);
		this.context.waitTicks(10);
		toolbar();
		say("toolbar", "");
		hear("creative");
		until("Creative", 30, () -> this.context.computeOnClient(mc -> mc.player.hasInfiniteMaterials()));
		creative();
		shot("after");
		// No factory to ask: the land a guest has been near, and a sentence that says so.
		this.context.getInput().pressKey(BigMap.KEY);
		until("the big map", 10, () -> this.context.computeOnClient(mc -> mc.gui.screen() instanceof BigMap));
		this.context.waitTicks(200);
		String says = this.context.computeOnClient(mc -> ((BigMap) mc.gui.screen()).says());
		check(says != null && says.startsWith("As a guest"), "a guest is told why there is so little: " + says);
		check(this.context.computeOnClient(mc -> ((BigMap) mc.gui.screen()).colour(Scale.tile(mc.player.getBlockX()), Scale.tile(mc.player.getBlockZ()))) != 0,
				"the land round a guest is on it");
		shot("bigmap");
		this.context.setScreen(() -> null);
		machine();
		say("done", "");
		this.context.runOnClient(mc -> mc.level.disconnect(Component.literal("done")));
		until("away again", 30, () -> this.context.computeOnClient(mc -> mc.level == null));
		this.context.setScreen(TitleScreen::new);
		this.context.waitTicks(5);
		check(Goods.now().groups().isEmpty(), "what the server told is forgotten");
		Throughput.LOG.info("GUEST all well");
	}
}
