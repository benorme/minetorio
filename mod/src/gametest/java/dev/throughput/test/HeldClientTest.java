package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.HeldModel;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.stream.Stream;
import net.fabricmc.fabric.api.client.creativetab.v1.FabricCreativeModeInventoryScreen;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.CameraType;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.inventory.CreativeModeInventoryScreen;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.CreativeModeTab;

/**
 * Takes every thing that can be put down into both hands, and photographs it as one sees it oneself and as others do; then all of
 * them on the ground and in frames. {@code -Pheld=<file.tps>} says in which factory; {@code -Pitems=} which things, with commas.
 */
public final class HeldClientTest implements FabricClientGameTest {
	private static final int ROW = 14;

	private static void shot(ClientGameTestContext context, String name) {
		context.takeScreenshot(TestScreenshotOptions.of("held-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private static String stack(String item) {
		return item.startsWith("minecraft:") ? item : "throughput:item[throughput:sim_item=\"" + item + "\"]";
	}

	private static String data(String item, int count) {
		if (item.startsWith("minecraft:")) {
			return "{id:\"" + item + "\",count:" + count + "}";
		}

		return "{id:\"throughput:item\",count:" + count + ",components:{\"throughput:sim_item\":\"" + item + "\"}}";
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		String factory = System.getProperty("throughput.test.held");

		if (!Which.runs(this, false) || factory == null) {
			return;
		}

		context.getInput().resizeWindow(1280, 800);
		shaders(context);

		try (TestSingleplayerContext game = context.worldBuilder().create()) {
			game.getServer().runCommand("gamemode creative @a");
			guest(context, game);
			game.getServer().runCommand("throughput open " + Path.of(factory).toAbsolutePath().normalize());

			if (!game.getServer().computeOnServer(s -> SimHost.active() != null)) {
				throw new AssertionError("the world must open");
			}

			game.getServer().runCommand("execute as @a run throughput goto " + game.getServer().computeOnServer(s -> SimHost.active().protos().surfaces.getFirst().name()));
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null, 1200);
			List<String> items = context.computeOnClient(mc -> {
				Protos p = ThroughputClient.sim().protos();
				return p.items.stream().filter(i -> i.places() >= 0 && p.entity(i.places()).entityClass() != Layout.CLASS_TREE && !i.name().endsWith("-seed")).map(Protos.ItemProto::name).toList();
			});
			String only = System.getProperty("throughput.test.items");
			List<String> some = new ArrayList<>(List.of("minecraft:stone", "minecraft:chest", "minecraft:rail"));
			some.addAll(only == null ? items : Arrays.asList(only.split(",")));
			some.addAll(List.of("iron-plate", "yumako-seed"));
			Throughput.LOG.info("HELD {} things", items.size());

			// What the guest had in the hands is lowered first.
			context.waitTicks(40);
			int early = context.computeOnClient(mc -> HeldModel.made());
			menu(context, "for the first time");
			menu(context, "again, before the small ones are made");
			int late = context.computeOnClient(mc -> HeldModel.made());

			if (late != early) {
				throw new AssertionError("menus must not make them: " + early + ", then " + late);
			}

			long[] took = context.computeOnClient(mc -> {
				long[] t = new long[items.size()];

				for (int i = 0; i < t.length; i++) {
					long from = System.nanoTime();
					HeldModel.faces(items.get(i));
					t[i] = System.nanoTime() - from;
				}

				return t;
			});
			Throughput.LOG.info(String.format(Locale.ROOT, "HELD making all %d takes %.1f ms, the slowest %.1f", took.length, Arrays.stream(took).sum() / 1e6, Arrays.stream(took).max().getAsLong() / 1e6));
			menu(context, "with all of them made");

			for (String item : items) {
				int[] faces = context.computeOnClient(mc -> HeldModel.faces(item));
				Throughput.LOG.info("HELD {}: {} faces in the hand, {} on the ground", item, faces[0], faces[1]);

				if (faces[0] == 0) {
					throw new AssertionError(item + " has no small one of itself");
				}
			}

			// High above everything, before the sky.
			game.getServer().runCommand("execute as @a at @s run teleport @s ~ 200 ~ 180 -12");
			// The factory has its own day and night.
			game.getServer().runCommand("effect give @a minecraft:night_vision infinite 1 true");
			game.getServer().runCommand("gamerule minecraft:send_command_feedback false");
			context.runOnClient(mc -> mc.player.getAbilities().flying = true);
			context.waitTicks(20);

			// Until the last message has faded.
			context.waitTicks(220);

			for (String item : some) {
				for (String hand : new String[] {"mainhand", "offhand"}) {
					game.getServer().runCommand("item replace entity @a weapon." + hand + " with " + stack(item));
				}

				String name = item.replace("minecraft:", "mc-");
				context.waitTicks(12);
				shot(context, name);
				context.runOnClient(mc -> mc.options.setCameraType(CameraType.THIRD_PERSON_FRONT));
				context.waitTicks(2);
				shot(context, name + "-outside");
				context.runOnClient(mc -> mc.options.setCameraType(CameraType.FIRST_PERSON));
			}

			game.getServer().runCommand("clear @a");
			String at = "execute as @a at @s run summon ";

			for (int i = 0; i < items.size(); i++) {
				String where = String.format(Locale.ROOT, "~%.2f ~%.2f ~%.2f", (i % ROW - (ROW - 1) / 2.0) * 0.8, 3.2 - i / ROW * 0.6, -5.0);
				game.getServer().runCommand(at + "minecraft:item " + where + " {NoGravity:1b,PickupDelay:32767,Age:-32768,Item:" + data(items.get(i), 1) + "}");
			}

			game.getServer().runCommand("execute as @a at @s run teleport @s ~ ~ ~ 180 0");
			context.waitTicks(20);
			shot(context, "all-dropped");
			game.getServer().runCommand("kill @e[type=minecraft:item]");

			for (int i = 0; i < items.size(); i++) {
				String where = String.format(Locale.ROOT, "~%d ~%d ~%d", i % ROW - ROW / 2, 5 - i / ROW, -7);
				game.getServer().runCommand(at + "minecraft:item_frame " + where + " {Fixed:1b,Facing:3b,Item:" + data(items.get(i), 1) + "}");
			}

			context.waitTicks(20);
			shot(context, "all-framed");
			game.getServer().runCommand("kill @e[type=minecraft:item_frame]");
			context.waitTicks(20);
			heaps(context, game, "nothing", null, 0);
			heaps(context, game, "stone", "minecraft:stone", 0);
			heaps(context, game, "plates", "iron-plate", 0);

			for (int n : new int[] {250, 120, 60, 30}) {
				heaps(context, game, "refineries of " + n, "oil-refinery", n);
			}

			heaps(context, game, "stone again", "minecraft:stone", 0);

			for (int n : new int[] {120, 60, 30}) {
				context.runOnClient(mc -> {
					HeldModel.LYING = n;
					HeldModel.forget();
				});

				for (int i = 0; i < items.size(); i++) {
					String where = String.format(Locale.ROOT, "~%.2f ~%.2f ~%.2f", (i % ROW - (ROW - 1) / 2.0) * 0.45, 2.9 - i / ROW * 0.35, -2.8);
					game.getServer().runCommand("execute as @a at @s run summon minecraft:item " + where + " {NoGravity:1b,PickupDelay:32767,Age:-32768,Item:" + data(items.get(i), 1) + "}");
				}

				context.waitTicks(20);
				shot(context, "close-" + n);
				game.getServer().runCommand("kill @e[type=minecraft:item]");
				context.waitTicks(10);
			}

			heaps(context, game, "nothing again", null, 0);
			framed(context, game, "stone", List.of("minecraft:stone"));
			framed(context, game, "all kinds", items);
			framed(context, game, "refineries", List.of("oil-refinery"));
			framed(context, game, "plates", List.of("iron-plate"));
		}
	}

	/** {@code -Pcompat -Pshaders=<folder>} switches on the shader pack in it. */
	private static void shaders(ClientGameTestContext context) {
		String pack = System.getProperty("throughput.test.shaders");

		if (pack == null) {
			return;
		}

		Path from = Path.of(pack);
		Path to = FabricLoader.getInstance().getGameDir().resolve("shaderpacks").resolve(from.getFileName());

		try (Stream<Path> all = Files.walk(from)) {
			for (Path p : all.toList()) {
				Path there = to.resolve(from.relativize(p).toString());

				if (Files.isDirectory(p)) {
					Files.createDirectories(there);
				} else {
					Files.copy(p, there, StandardCopyOption.REPLACE_EXISTING);
				}
			}
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		context.runOnClient(mc -> {
			try {
				Class<?> iris = Class.forName("net.irisshaders.iris.Iris");
				Object config = iris.getMethod("getIrisConfig").invoke(null);
				config.getClass().getMethod("setShaderPackName", String.class).invoke(config, from.getFileName().toString());
				config.getClass().getMethod("setShadersEnabled", boolean.class).invoke(config, true);
				config.getClass().getMethod("save").invoke(config);
				iris.getMethod("reload").invoke(null);
				Throughput.LOG.info("HELD with the shader pack {}", iris.getMethod("getCurrentPackName").invoke(null));
			} catch (ReflectiveOperationException e) {
				throw new AssertionError("Iris must be there: -Pcompat", e);
			}
		});
	}

	/** Before a factory is opened this game knows as little of one as that of a guest on somebody else's server. */
	private static void guest(ClientGameTestContext context, TestSingleplayerContext game) {
		for (String item : new String[] {"transport-belt", "inserter", "oil-refinery", "locomotive", "rail", "loader", "iron-plate"}) {
			int faces = context.computeOnClient(mc -> ThroughputClient.any() == null ? HeldModel.faces(item)[0] : -1);

			if (faces < 0 || faces == 0 != item.equals("iron-plate")) {
				throw new AssertionError("a guest sees a small " + item + " too: " + faces);
			}
		}

		game.getServer().runCommand("item replace entity @a weapon.mainhand with " + stack("oil-refinery"));
		game.getServer().runCommand("item replace entity @a weapon.offhand with " + stack("inserter"));
		context.waitTicks(20);
		shot(context, "guest");
		game.getServer().runCommand("clear @a");
	}

	private static void heaps(ClientGameTestContext context, TestSingleplayerContext game, String what, String item, int faces) {
		if (faces > 0) {
			context.runOnClient(mc -> {
				HeldModel.LYING = faces;
				HeldModel.forget();
			});
		}

		for (int i = 0; item != null && i < 64; i++) {
			String where = String.format(Locale.ROOT, "~%.2f ~%.2f ~%.2f", (i % 8 - 3.5) * 0.7, 2.6 - i / 8 * 0.5, -5.0);
			game.getServer().runCommand("execute as @a at @s run summon minecraft:item " + where + " {NoGravity:1b,PickupDelay:32767,Age:-32768,Item:" + data(item, 1 + i % 50) + "}");
		}

		context.waitTicks(20);
		shot(context, "heap-" + what.replace(' ', '-'));
		Throughput.LOG.info(String.format(Locale.ROOT, "HELD a frame takes %.2f ms with 64 heaps: %s", frame(context), what));
		game.getServer().runCommand("kill @e[type=minecraft:item]");
		context.waitTicks(10);
	}

	private static void framed(ClientGameTestContext context, TestSingleplayerContext game, String what, List<String> items) {
		for (int i = 0; i < 140; i++) {
			String where = String.format(Locale.ROOT, "~%d ~%d ~%d", i % ROW - ROW / 2, 5 - i / ROW, -7);
			game.getServer().runCommand("execute as @a at @s run summon minecraft:item_frame " + where + " {Fixed:1b,Facing:3b,Item:" + data(items.get(i % items.size()), 1) + "}");
		}

		context.waitTicks(20);
		Throughput.LOG.info(String.format(Locale.ROOT, "HELD a frame takes %.2f ms with 140 item frames: %s", frame(context), what));
		game.getServer().runCommand("kill @e[type=minecraft:item_frame]");
		context.waitTicks(10);
	}

	/** Our page of the creative menu: how long its first pictures take, and one of the later ones. */
	private static void menu(ClientGameTestContext context, String when) {
		context.getInput().pressKey(o -> o.keyInventory);
		context.waitForScreen(CreativeModeInventoryScreen.class);
		int n = context.computeOnClient(mc -> {
			CreativeModeTab tab = BuiltInRegistries.CREATIVE_MODE_TAB.getValue(Throughput.id("items"));
			((FabricCreativeModeInventoryScreen) mc.gui.screen()).setSelectedTab(tab);
			return tab.getDisplayItems().size();
		});
		double worst = 0;

		for (int i = 0; i < 10; i++) {
			context.waitTick();
			worst = Math.max(worst, context.computeOnClient(Minecraft::getFrameTimeNs) / 1e6);
		}

		Throughput.LOG.info(String.format(Locale.ROOT, "HELD the creative menu with %d items, %s: the slowest of the first frames %.2f ms, later %.2f", n, when, worst, frame(context)));
		context.setScreen(() -> null);
		context.waitTicks(3);
	}

	/** The middle one of many, in milliseconds. */
	private static double frame(ClientGameTestContext context) {
		long[] all = new long[101];

		for (int i = 0; i < all.length; i++) {
			context.waitTick();
			all[i] = context.computeOnClient(Minecraft::getFrameTimeNs);
		}

		Arrays.sort(all);
		return all[all.length / 2] / 1e6;
	}
}
