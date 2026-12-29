package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Land;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.FactoryLand;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Locale;
import java.util.function.BooleanSupplier;
import java.util.function.Function;
import java.util.stream.IntStream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.server.MinecraftServer;
import net.minecraft.world.entity.player.ChatVisiblity;

/**
 * {@code -Ponly=BeforeBuildingPictures -Pflat=<file.tps>}: what is shown before one builds and of what one looks at, with the machines of
 * that file: where an arm takes from and puts down, what a pole supplies, what goes on under the ground, what ore it is. Pictures for the owner.
 * With {@code -Pcost} what all of it takes of a tick instead, in the middle of the factory of that file.
 */
public final class BeforeBuildingPictures implements FabricClientGameTest {
	private static final String FILE = System.getProperty("throughput.test.flat");
	private static final int OWN_FORCE = 255;
	private static final int NORTH = 0;
	private static final int EAST = 4;
	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	/** The middle of a piece of land on which nothing stands. */
	private int bx;
	private int bz;

	@Override
	public void runTest(ClientGameTestContext context) {
		if (FILE == null || !Which.runs(this, false)) {
			return;
		}

		this.context = context;
		context.getInput().resizeWindow(1600, 900);
		context.runOnClient(mc -> {
			mc.options.renderDistance().set(12);
			mc.options.chatVisibility().set(ChatVisiblity.HIDDEN);
		});

		try (TestSingleplayerContext g = context.worldBuilder().adjustSettings(w -> {
			w.setGameMode(WorldCreationUiState.SelectedGameMode.CREATIVE);
			w.setSeed("77000");
			w.setWorldType(w.getNormalPresetList().stream().filter(e -> e.preset().is(Throughput.id("factory"))).findFirst().orElseThrow());
		}).create()) {
			this.game = g;

			if (Boolean.getBoolean("throughput.test.cost")) {
				cost();
				return;
			}

			command("throughput start " + Path.of(FILE).toAbsolutePath());
			until("the land is there", () -> host(s -> {
				SimHost h = SimHost.active();
				return h != null && Surfaces.of(s.overworld()) == FactoryLand.SURFACE && h.stats().entities() > 0;
			}));
			command("gamerule advance_time false");
			free();
			arms();
			poles();
			beacons();
			turrets();
			under();
			drills();
			robots();
		}

		Throughput.LOG.info("BEFORE all pictures are taken");
	}

	/** In the densest part of the factory: what is done every tick with an empty hand and with a pole, and once whenever something near is built or one goes on. */
	private void cost() {
		command("throughput open " + Path.of(FILE).toAbsolutePath());
		command("execute as @a run throughput goto surface-0");
		this.context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.view(mc.level) != null, 20 * 120);
		int[] at = host(s -> {
			int[] best = {0, 0, 0};

			for (int cz = -20; cz <= 20; cz++) {
				for (int cx = -20; cx <= 20; cx++) {
					int n = SimHost.active().read(0, cx, cz).data().entities.length;

					if (n > best[2]) {
						best = new int[] {cx, cz, n};
					}
				}
			}

			return best;
		});
		Throughput.LOG.info("COST in chunk {}, {} with {} machines", at[0], at[1], at[2]);
		this.bx = at[0] * 32;
		this.bz = at[1] * 32;
		command("gamemode spectator @a");
		command(String.format(Locale.ROOT, "execute as @a at @s run teleport @s %.1f %d %.1f 0 60", Scale.blocks(this.bx + 16), Surfaces.PART_Y + 6, Scale.blocks(this.bz + 16)));
		this.context.waitTicks(200);
		this.context.waitFor(mc -> mc.levelRenderer.hasRenderedAllSections(), 20 * 300);
		command("gamemode creative @a");
		this.context.runOnClient(mc -> mc.player.getAbilities().flying = true);

		for (String item : new String[] {null, "medium-electric-pole", "roboport", "gun-turret", "assembling-machine-3", "inserter"}) {
			hold(item);
			this.context.waitTicks(20);
			Throughput.LOG.info("COST {}: {}", item, this.context.computeOnClient(Interaction::cost));
		}
	}

	private <T> T host(Function<MinecraftServer, T> f) {
		return this.game.getServer().computeOnServer(f::apply);
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private void until(String what, BooleanSupplier done) {
		for (int i = 0; i < 900; i++) {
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

		throw new AssertionError("in vain: " + what);
	}

	private void free() {
		int[] at = host(s -> {
			SimHost h = SimHost.active();

			for (int r = 0; r < 12; r++) {
				for (int cz = -r; cz <= r; cz++) {
					for (int cx = -r; cx <= r; cx++) {
						if (Math.max(Math.abs(cx), Math.abs(cz)) == r) {
							ChunkData c = h.read(FactoryLand.SURFACE, cx, cz).data();

							if (c.entities.length == 0 && c.ore.length == 0) {
								return new int[] {cx * 32 + 16, cz * 32 + 16};
							}
						}
					}
				}
			}

			return null;
		});
		this.bx = at[0];
		this.bz = at[1];
		Throughput.LOG.info("BEFORE builds round {}, {}", this.bx, this.bz);
	}

	/** Built as robots do it: nobody asks. In tiles from the middle; {@code x, z} is the north-west corner. */
	private void put(String name, int x, int z, int dir) {
		host(s -> {
			SimHost h = SimHost.active();
			int proto = IntStream.range(0, h.protos().entities.size()).filter(i -> h.protos().entity(i).name().equals(name)).findFirst().orElseThrow();
			var p = h.protos().entity(proto);
			boolean sideways = (dir & 7) == 4;
			int w = sideways ? p.h() : p.w();
			int d = sideways ? p.w() : p.h();
			h.tell(Action.build(FactoryLand.SURFACE, proto, (this.bx + x) * 256 + w * 128, (this.bz + z) * 256 + d * 128, dir, h.protos().baseQuality, OWN_FORCE));
			return null;
		});
	}

	private void hold(String item) {
		command("clear @a");

		if (item != null) {
			command("item replace entity @a hotbar.0 with throughput:item[throughput:sim_item=\"" + item + "\"] 20");
		}

		this.context.runOnClient(mc -> mc.player.getInventory().setSelectedSlot(0));
		this.context.waitTicks(4);
	}

	/** Stands at a place and looks at another, in tiles from the middle; {@code up} in blocks above the ground. */
	private void look(double x, double z, double up, double atX, double atZ, double atUp) {
		command(up > 0 ? "gamemode spectator @a" : "gamemode creative @a");
		command(String.format(Locale.ROOT, "execute as @a in minecraft:overworld anchored eyes run teleport @s %.2f %.2f %.2f facing %.2f %.2f %.2f", Scale.blocks(this.bx + x), Surfaces.PART_Y + up,
				Scale.blocks(this.bz + z), Scale.blocks(this.bx + atX), Surfaces.PART_Y + atUp, Scale.blocks(this.bz + atZ)));
		this.context.waitTicks(30);
	}

	/** Until what is in hand faces a way. */
	private void face(int dir) {
		for (int i = 0; i < 4 && this.context.computeOnClient(mc -> Interaction.ghost(mc) != null && Interaction.ghost(mc).dir() != dir); i++) {
			this.context.getInput().pressKey(Interaction.ROTATE);
			this.context.waitTicks(3);
		}
	}

	private void faces(int dir, String what) {
		check(this.context.computeOnClient(mc -> Interaction.ghost(mc) != null && Interaction.ghost(mc).dir() == dir), what);
	}

	private void shot(String name) {
		command("time set noon");
		this.context.waitTicks(20);
		this.context.waitFor(mc -> mc.levelRenderer.hasRenderedAllSections(), 20 * 60);
		this.context.takeScreenshot(TestScreenshotOptions.of("before-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
		int[] areas = this.context.computeOnClient(mc -> Interaction.areas());
		String ore = this.context.computeOnClient(mc -> Interaction.ore());
		Throughput.LOG.info("BEFORE {}: tiles shown {}, ore {}", name, Arrays.toString(areas), ore);
	}

	private void arms() {
		put("stone-furnace", -8, -6, NORTH);
		put("wooden-chest", -5, -6, NORTH);
		this.context.waitTicks(20);
		hold("inserter");
		look(-5.5, -2, 0, -5.5, -5.5, 0);
		face(EAST);
		shot("arm-in-hand");
		look(-3, -3.2, 0, -5.5, -5.5, 0);
		shot("arm-in-hand-side");
		put("inserter", -6, -6, EAST);
		put("long-handed-inserter", -6, -9, EAST);
		hold(null);
		look(-5.5, -2, 0, -5.5, -5.5, 1);
		shot("arm-stands");
		hold("long-handed-inserter");
		look(2.5, -2, 0, 2.5, -5.5, 0);
		face(NORTH);
		shot("arm-long-in-hand");
		hold(null);
		look(-10, -2.5, 0, -7, -5, 1);
		shot("box");
	}

	private void poles() {
		put("medium-electric-pole", -4, 6, NORTH);
		put("small-electric-pole", 4, 6, NORTH);
		this.context.waitTicks(20);
		hold("medium-electric-pole");
		look(0.5, 11, 0, 0.5, 7, 0);
		shot("pole-in-hand");
		hold("assembling-machine-1");
		look(0.5, 12, 0, 0.5, 8.5, 0);
		shot("machine-near-poles");
		hold(null);
		look(-3.5, 9.5, 0, -3.5, 6.5, 1);
		shot("pole-stands");
		hold("small-electric-pole");
		look(-9, 14, 0, -6, 11, 0);
		shot("poles-from-afar");
	}

	private void beacons() {
		put("assembling-machine-2", -14, 6, NORTH);
		put("beacon", -14, 2, NORTH);
		this.context.waitTicks(20);
		hold("beacon");
		look(-12, 14, 0, -12, 10, 0);
		shot("beacon-in-hand");
	}

	private void turrets() {
		put("gun-turret", 8, -12, NORTH);
		this.context.waitTicks(20);
		hold("gun-turret");
		look(12, -5, 0, 12, -8.5, 0);
		shot("turret-in-hand");
	}

	private void under() {
		put("underground-belt", 8, 4, EAST);
		put("transport-belt", 7, 4, EAST);
		put("transport-belt", 10, 3, NORTH);
		put("transport-belt", 10, 4, NORTH);
		put("transport-belt", 10, 5, NORTH);
		this.context.waitTicks(20);
		hold("underground-belt");
		look(9.5, 9, 0, 12.5, 4.5, 0);
		face(EAST);
		shot("under-joined");
		look(10.5, 9.5, 0, 14.5, 4.5, 0);
		shot("under-too-far");
		put("pipe-to-ground", 8, 10, 12);
		this.context.waitTicks(20);
		hold("pipe-to-ground");
		look(9.5, 15, 0, 13.5, 10.5, 0);
		faces(EAST, "the other end of a pipe turns to the first by itself");
		shot("under-pipe");
		this.context.getInput().pressKey(Interaction.ROTATE);
		this.context.waitTicks(3);
		faces(EAST + 4, "and by hand from there");
		shot("under-pipe-turned");
	}

	private void drills() {
		Land.Patch p = host(s -> FactoryLand.nearest(SimHost.active(), FactoryLand.land(s), 0, 0, Land.Ore.IRON)).orElseThrow();
		int[] was = {this.bx, this.bz};
		this.bx = p.x();
		this.bz = p.z();
		hold(null);
		look(0.5, 4, 0, 0.5, 0.5, 0);
		until("the ore is told", () -> this.context.computeOnClient(mc -> Interaction.ore()) != null);
		shot("ore");
		hold("electric-mining-drill");
		look(0.5, 6, 0, 0.5, 1.5, 0);
		shot("drill-in-hand");
		command("gamemode survival @a");
		this.context.getInput().holdKey(o -> o.keyAttack);
		this.context.waitTicks(8);
		this.context.takeScreenshot(TestScreenshotOptions.of("before-drill-while-digging").disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
		this.context.getInput().releaseKey(o -> o.keyAttack);
		this.context.waitTicks(40);
		this.context.getInput().holdKey(o -> o.keyDown);
		this.context.waitTicks(10);
		this.context.takeScreenshot(TestScreenshotOptions.of("before-drill-while-walking").disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
		this.context.getInput().releaseKey(o -> o.keyDown);
		this.bx = was[0];
		this.bz = was[1];
	}

	private void robots() {
		put("roboport", -4, -16, NORTH);
		this.context.waitTicks(20);
		hold("roboport");
		look(6, -5, 0, 6, -9, 0);
		shot("roboport-in-hand");
		check(this.context.computeOnClient(mc -> ThroughputClient.view(mc.level)) != null, "the land is still there");
	}

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}
}
