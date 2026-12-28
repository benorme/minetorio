package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.Placing;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.rendering.v1.level.LevelRenderEvents;
import net.minecraft.client.Minecraft;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;

/**
 * Stands on a belt that runs straight, over a splitter, round a bend and off its end, and is
 * taken along at its speed, without the server pulling anybody back.
 */
public final class BeltRideClientTest implements FabricClientGameTest {
	private static final int EAST = 4;
	private static final int SOUTH = 8;
	/** Tiles a tick of the sim: 8 of 256. */
	private static final double SPEED = 8 / 256.0;
	private static final double Z = 50.5;

	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	/** What {@link #look} finds goes here while it is wanted. */
	private volatile List<int[]> seen;

	/** Where the player is, in tiles, and when, in ticks of the sim. */
	private record Seen(double x, double z, double up, double at, boolean ground) {
		static Seen of(Minecraft mc) {
			Vec3 p = mc.player.position();
			return new Seen(p.x / Scale.BLOCKS_PER_TILE, p.z / Scale.BLOCKS_PER_TILE, p.y - Surfaces.PART_Y, ThroughputClient.sim().simTime(), mc.player.onGround());
		}
	}

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static void near(String what, double want, double got, double by) {
		check(Math.abs(want - got) <= by, String.format(Locale.ROOT, "%s: expected %.3f, got %.3f", what, want, got));
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private Seen here() {
		return this.context.computeOnClient(Seen::of);
	}

	private void build(String name, double x, double z, int dir) {
		this.context.runOnClient(mc -> {
			Protos p = ThroughputClient.sim().protos();
			int proto = 0;

			while (!p.entities.get(proto).name().equals(name)) {
				proto++;
			}

			ThroughputClient.sim().push(Action.build(0, proto, (int) (x * Layout.FX), (int) (z * Layout.FX), dir, p.baseQuality, 0));
		});
	}

	/** On the belt or beside it, looking east. */
	private void stand(double x, double z) {
		command(String.format(Locale.ROOT, "execute as @a at @s run teleport @s %.2f %.2f %.2f -90 40", Scale.blocks(x), Surfaces.PART_Y + 0.5, Scale.blocks(z)));
		this.context.waitTicks(4);
	}

	/** Speed along the belt over some ticks, in its own. */
	private double pace(double x, Runnable then) {
		stand(x, Z);
		then.run();
		this.context.waitTicks(4);
		Seen a = here();
		this.context.waitTicks(16);
		Seen b = here();
		check(b.up > 0.4 && a.up > 0.4, "still on the belt, at " + b);
		return (b.x - a.x) / (b.at - a.at) / SPEED;
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		Path yard = Path.of("ride-yard.tps").toAbsolutePath();

		try (InputStream in = BeltRideClientTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		LevelRenderEvents.COLLECT_SUBMITS.register(c -> look(Minecraft.getInstance()));

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			command("gamemode creative @a");
			command("throughput open " + yard);
			command("execute as @a run throughput goto surface-0");
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);
			// Whoever builds must not stand there, and creative players fall out of the air only by themselves.
			context.runOnClient(mc -> mc.player.getAbilities().flying = false);
			stand(44, 47);

			for (int x = 38; x <= 45; x++) {
				build("slatway", x + 0.5, Z, EAST);
			}

			build("slat-fork", 46.5, 51, EAST);

			for (int x = 47; x <= 50; x++) {
				build("slatway", x + 0.5, Z, EAST);
			}

			for (int z = 50; z <= 54; z++) {
				build("slatway", 51.5, z + 0.5, SOUTH);
			}

			context.waitTicks(20);
			int shape = g.getServer().computeOnServer(s -> SimHost.active().at(0, 51, 50).shape());
			check(shape == Layout.SHAPE_BELT_RIGHT, "there is a bend, shape " + shape);
			ride();
			walking();
			notCarried();
			pointing();
			bus();
		}
	}

	private void ride() {
		stand(38.3, Z);
		Seen start = here();
		Seen fork = null;
		Seen last = start;
		double jump = 0;

		for (int i = 0; i < 600; i++) {
			this.context.waitTick();
			Seen now = here();
			// A pull by the server is a step back, or a jump.
			jump = Math.max(jump, Math.hypot(now.x - last.x, now.z - last.z));
			check(now.x > last.x - 0.02 && now.z > last.z - 0.02, "never back: from " + last + " to " + now);
			fork = fork == null && now.x > 47 ? now : fork;

			if (now.x < 50.9) {
				near("in the middle of the belt at " + now, Z, now.z, 0.05);
			}

			if (now.up < 0.1) {
				break;
			}

			last = now;
		}

		check(fork != null, "over the splitter: got as far as " + last);
		near("the speed of the belt, over the splitter", SPEED, (fork.x - start.x) / (fork.at - start.at), SPEED * 0.12);
		near("round the bend, in the middle of the belt", 51.5, last.x, 0.1);
		near("off its end", 55, last.z, 0.2);
		check(jump < 0.3, "smoothly, the longest step was " + jump);
		this.context.waitTicks(10);
		Seen end = here();
		double off = this.game.getServer().computeOnServer(s -> {
			Vec3 p = s.getPlayerList().getPlayers().getFirst().position();
			return Math.hypot(p.x / Scale.BLOCKS_PER_TILE - end.x, p.z / Scale.BLOCKS_PER_TILE - end.z);
		});
		near("the server has the player at the same place", 0, off, 0.02);
		near("and there one stands", end.z, last.z, 0.3);
	}

	/** On foot in this game one does 4.3 blocks a second, which is 1.15 of this belt. */
	private void walking() {
		near("standing still", 1, pace(39, () -> {
		}), 0.12);
		near("walking with it", 2.15, pace(39, () -> this.context.getInput().holdKey(o -> o.keyUp)), 0.25);
		this.context.getInput().releaseKey(o -> o.keyUp);
		near("walking against it", -0.15, pace(43, () -> this.context.getInput().holdKey(o -> o.keyDown)), 0.25);
		this.context.getInput().releaseKey(o -> o.keyDown);
	}

	private void stays(String what) {
		Seen a = here();
		this.context.waitTicks(20);
		Seen b = here();
		near(what + ", one stays", 0, Math.hypot(b.x - a.x, b.z - a.z), 0.01);
	}

	private void notCarried() {
		stand(42, 49.2);
		stays("beside the belt");
		stand(42, Z);
		// Whoever touches the ground flies no longer: first up, and flying only once one is there.
		String to = "execute as @a at @s run teleport @s %.2f %.2f %.2f -90 40";
		command(String.format(Locale.ROOT, to, Scale.blocks(42.5), Surfaces.PART_Y + 6.0, Scale.blocks(Z)));
		this.context.waitFor(mc -> mc.player.getY() > Surfaces.PART_Y + 3);
		this.context.runOnClient(mc -> mc.player.getAbilities().flying = true);
		command(String.format(Locale.ROOT, to, Scale.blocks(42.5), Surfaces.PART_Y + 1.2, Scale.blocks(Z)));
		this.context.waitTicks(4);
		check(this.context.computeOnClient(mc -> mc.player.getAbilities().flying && !mc.player.onGround()), "in the air, at " + here());
		stays("flying low over it");
		this.context.runOnClient(mc -> mc.player.getAbilities().flying = false);
		command(String.format(Locale.ROOT, "execute as @a at @s run setblock %d %d %d minecraft:stone", (int) Scale.blocks(42), Surfaces.PART_Y + 1, (int) Scale.blocks(50)));
		command(String.format(Locale.ROOT, "execute as @a at @s run teleport @s %.2f %d %.2f -90 40", Scale.blocks(42) + 0.5, Surfaces.PART_Y + 2, Scale.blocks(50) + 0.5));
		this.context.waitTicks(4);
		check(here().up > 1.9, "on the stone, at " + here());
		stays("on a block above it");
		command(String.format(Locale.ROOT, "execute as @a at @s run setblock %d %d %d minecraft:air", (int) Scale.blocks(42), Surfaces.PART_Y + 1, (int) Scale.blocks(50)));
		build("crate", 42.5, 49.5, 0);
		this.context.waitTicks(8);
		command(String.format(Locale.ROOT, "execute as @a at @s run teleport @s %.2f %d %.2f -90 40", Scale.blocks(42.5), Surfaces.PART_Y + 3, Scale.blocks(49.5)));
		this.context.waitTicks(20);
		check(here().up > 0.9, "on the crate, at " + here());
		stays("on a machine beside it");
	}

	/** In each picture: the tile of the shape and the one that the eye it is drawn from looks at. Empty without a shape. */
	private void look(Minecraft mc) {
		List<int[]> to = this.seen;

		if (to != null && mc.player != null) {
			Placing.Ghost g = Interaction.ghost(mc);
			float partial = mc.getDeltaTracker().getGameTimeDeltaPartialTick(true);
			Vec3 eye = mc.player.getEyePosition(partial);
			Vec3 look = mc.player.getViewVector(partial);
			Vec3 hit = eye.add(look.scale((Surfaces.PART_Y - eye.y) / look.y));
			to.add(g == null ? new int[0] : new int[] {g.x() >> 8, g.z() >> 8, Scale.tile((int) Math.floor(hit.x)), Scale.tile((int) Math.floor(hit.z))});
		}
	}

	/** Whoever builds from a running belt is shown the tile they point at, as it goes by. */
	private void pointing() {
		// A flower may have been picked up on the way here.
		command("clear @a");
		command("give @a throughput:item[throughput:sim_item=\"yard-crate\"] 5");
		this.context.runOnClient(mc -> mc.player.getInventory().setSelectedSlot(0));
		command(String.format(Locale.ROOT, "execute as @a at @s run teleport @s %.2f %.2f %.2f 0 50", Scale.blocks(38.5), Surfaces.PART_Y + 0.5, Scale.blocks(Z)));
		this.context.waitTicks(4);
		this.seen = new ArrayList<>();
		this.context.waitTicks(40);
		List<int[]> all = this.seen;
		this.seen = null;
		check(all.size() > 5, "there are pictures: " + all.size());

		for (int[] at : all) {
			if (at.length == 0) {
				this.context.takeScreenshot(TestScreenshotOptions.of("ride-pointing").disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
				String seen = this.context.computeOnClient(mc -> mc.player.getMainHandItem() + " in hand, looking " + mc.player.getYRot() + " " + mc.player.getXRot() + " at "
						+ (mc.hitResult instanceof BlockHitResult h ? h.getBlockPos().toShortString() + " " + mc.level.getBlockState(h.getBlockPos()) : mc.hitResult));
				check(false, "an outline in each picture, at " + here() + ", with " + seen);
			}

			check(at[0] == at[2] && at[1] == at[3], "the outline is on the tile pointed at: " + java.util.Arrays.toString(at));
		}

		int first = all.getFirst()[0];
		int tile = all.getLast()[0];
		check(tile >= first + 2, "the belt went on meanwhile, from " + first + " to " + tile);
		command("clear @a");
	}

	/** Eight of the fastest belts side by side, crossed on foot: one comes out further along, and that is all. */
	private void bus() {
		// Not under the feet of whoever builds, and no more from one place than can be reached from it.
		for (int from = 30; from < 66; from += 12) {
			stand(from + 6, 59);

			for (int z = 60; z < 68; z++) {
				for (int x = from; x < from + 12; x++) {
					build("yard-rush", x + 0.5, z + 0.5, EAST);
				}
			}

			this.context.waitTicks(10);
		}

		this.context.waitTicks(20);
		int missing = this.game.getServer().computeOnServer(s -> {
			int n = 0;

			for (int z = 60; z < 68; z++) {
				for (int x = 30; x < 66; x++) {
					n += SimHost.active().at(0, x, z) == null ? 1 : 0;
				}
			}

			return n;
		});
		check(missing == 0, "all belts of the bus are there but for " + missing);
		command(String.format(Locale.ROOT, "execute as @a at @s run teleport @s %.2f %d %.2f 0 20", Scale.blocks(32), Surfaces.PART_Y, Scale.blocks(59.5)));
		this.context.waitTicks(4);
		Seen start = here();
		Seen last = start;
		double longest = 0;
		double shortest = Double.MAX_VALUE;
		int ticks = 0;
		this.context.getInput().holdKey(o -> o.keyUp);

		for (; ticks < 200 && last.z < 68.4; ticks++) {
			this.context.waitTick();
			Seen now = here();
			check(now.z > last.z - 0.001, "always on across: from " + last + " to " + now);

			if (last.z > 60.5 && now.z < 67.5) {
				if (Math.abs(now.x - last.x - 3 / 8.0) > 0.02) {
					Throughput.LOG.info("TEST an odd step along the bus: from {} to {}", last, now);
				}

				longest = Math.max(longest, now.x - last.x);
				shortest = Math.min(shortest, now.x - last.x);
			}

			last = now;
		}

		this.context.getInput().releaseKey(o -> o.keyUp);
		Throughput.LOG.info("TEST over the bus in {} ticks", ticks);
		check(last.z >= 68.4, "over the bus in " + ticks + " ticks, got to " + last);
		// Three ticks of the sim to one of the game's, each an eighth of a tile.
		near("the longest step along it", 3 / 8.0, longest, 0.02);
		near("and the shortest, so that nothing shakes", 3 / 8.0, shortest, 0.02);
		this.context.waitTicks(10);
		stays("on the far side");
	}
}
