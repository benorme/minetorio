package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.Flooring;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.HeldModel;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.Tiles;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;
import java.util.function.IntConsumer;
import java.util.function.IntFunction;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.TestInput;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;

/**
 * Ground made in a lake by hand, paved, turned, picked and taken up again, and the lake's bed beside it. All of it on the yard's second surface, which is one lake.
 * {@code -Pordinary=<file.tps>}: with that factory instead, at the edge of its first platform.
 */
public final class FloorsClientTest implements FabricClientGameTest {
	private static final String FILL = "yard-fill";
	private static final String PAVING = "yard-paving";
	private static final String STRIPES = "yard-stripes";
	private static final int LAKE = 1;

	/** The row that is laid and dug in one go: as far to either side of whoever stands in the middle as one reaches, which is 5 tiles in Creative. */
	private static final int FROM = 4;
	private static final int TO = 12;

	private int surface = LAKE;
	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private TestInput input;
	private final AtomicInteger refused = new AtomicInteger();

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static void same(String what, Object want, Object got) {
		check(want.equals(got), what + ": expected " + want + ", got " + got);
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		this.input = context.getInput();
		String file = System.getProperty("throughput.test.ordinary");

		if (file != null) {
			try (TestSingleplayerContext g = context.worldBuilder().create()) {
				this.game = g;
				edge(file);
			}

			return;
		}

		Path yard = Path.of("floors-yard.tps").toAbsolutePath();

		try (InputStream in = FloorsClientTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			command("gamemode creative @a");
			command("throughput open " + yard);
			command("execute as @a run throughput goto surface-" + LAKE);
			context.waitFor(mc -> Surfaces.of(mc.level) == LAKE && ThroughputClient.sim() != null);
			Consumer<SimEvent> count = e -> this.refused.addAndGet(e instanceof SimEvent.Rejected ? 1 : 0);
			g.getServer().runOnServer(s -> SimHost.active().addListener(count));
			fill();
			drag();
			pave();
			turn();
			takeUp();
			pick();
			dig();
			same("nothing the outline offered was refused", 0, this.refused.get());
			hand();
		}
	}

	// ---- helpers ----

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("floors-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	/** Goes to a place so many blocks over the water and looks at the middle of a tile, all in tiles. */
	private void look(double x, double up, double z, double atX, double atZ) {
		if (up > 0) {
			// First off the ground, where one stops flying.
			command("execute as @a at @s run teleport @s ~ 75 ~");
			this.context.waitTick();
			this.context.runOnClient(mc -> {
				mc.player.getAbilities().flying = true;
				mc.player.onUpdateAbilities();
			});
			this.context.waitTick();
		}

		command(String.format(Locale.ROOT, "execute as @a at @s anchored eyes run teleport @s %.2f %.2f %.2f facing %.3f %d %.3f", Scale.blocks(x), Surfaces.PART_Y + up,
				Scale.blocks(z), Scale.blocks(atX), Surfaces.PART_Y, Scale.blocks(atZ)));
		this.context.waitTicks(5);
		this.game.getConnection().waitForChunksRender();
	}

	/** Without moving, as with the mouse, however fast: to the middle of a tile. */
	private void turnTo(double atX, double atZ) {
		this.context.runOnClient(mc -> {
			double dx = Scale.blocks(atX) - mc.player.getX();
			double dy = Surfaces.PART_Y - mc.player.getEyeY();
			double dz = Scale.blocks(atZ) - mc.player.getZ();
			mc.player.setYRot((float) Math.toDegrees(Math.atan2(-dx, dz)));
			mc.player.setXRot((float) Math.toDegrees(-Math.atan2(dy, Math.hypot(dx, dz))));
		});
	}

	private void hold(String item, int count) {
		command("clear @a");
		command("give @a throughput:item[throughput:sim_item=\"" + item + "\"] " + count);
		this.context.runOnClient(mc -> mc.player.getInventory().setSelectedSlot(0));
		this.context.waitTicks(4);
	}

	/** What lays a floor or ground is seen in the hand as a piece of it. For pictures. */
	private void hand() {
		command("time set noon");

		for (String item : new String[] {"yard-fill", "yard-paving", "yard-stripes"}) {
			hold(item, 5);
			this.context.runOnClient(mc -> mc.player.setXRot(-20));
			this.context.waitTicks(12);
			int faces = this.context.computeOnClient(mc -> HeldModel.faces(item))[0];
			check(faces >= 5, item + " has a top and four sides, not " + faces);
			shot("hand-" + item);
		}
	}

	private String inHand() {
		return this.game.getServer().computeOnServer(s -> {
			ServerPlayer p = s.getPlayerList().getPlayers().getFirst();
			ItemStack stack = p.getMainHandItem();
			return stack.isEmpty() ? "nothing" : stack.getOrDefault(Throughput.SIM_ITEM, "something") + " x" + stack.getCount();
		});
	}

	/** How many of an item the player has, wherever. */
	private int has(String item) {
		return this.game.getServer().computeOnServer(s -> {
			ServerPlayer p = s.getPlayerList().getPlayers().getFirst();
			int n = 0;

			for (int i = 0; i < p.getInventory().getContainerSize(); i++) {
				ItemStack stack = p.getInventory().getItem(i);
				n += item.equals(stack.get(Throughput.SIM_ITEM)) ? stack.getCount() : 0;
			}

			return n;
		});
	}

	private String spot() {
		Flooring.Spot s = this.context.computeOnClient(Flooring::spot);
		return s == null ? "none" : (s.clear() ? "" : "not ") + s.x() + "," + s.z();
	}

	/** The name of a tile as the core has it. */
	private String tile(int x, int z) {
		return this.game.getServer().computeOnServer(s -> {
			Protos protos = SimHost.active().protos();
			int t = SimHost.active().chunk(this.surface, x >> 5, z >> 5).data().tile(x, z);
			return t < protos.tiles.size() ? protos.tiles.get(t).name() : "none";
		});
	}

	private BlockState block(int x, int y, int z) {
		return this.game.getServer().computeOnServer(s -> s.getLevel(Surfaces.dimension(LAKE)).getBlockState(new BlockPos(x, y, z)));
	}

	/** Blocks of water at a block. */
	private int depth(int x, int z) {
		int d = 0;

		while (d < 16 && !block(x, Surfaces.GROUND_Y - d, z).getFluidState().isEmpty()) {
			d++;
		}

		return d;
	}

	private void click() {
		this.input.pressKey(o -> o.keyUse);
		settle();
	}

	private void hit() {
		this.input.pressKey(o -> o.keyAttack);
		settle();
	}

	/** Long enough for client, server and sim to have answered each other, and for the bed to lie. */
	private void settle() {
		this.context.waitTicks(14);
	}

	private void check(String what, String want, int x, int z) {
		same(what, want, tile(x, z));
		same(what + ", in the world", !want.equals("bog"), block((int) Scale.blocks(x), Surfaces.GROUND_Y, (int) Scale.blocks(z)).is(Throughput.LAID));
	}

	// ---- scenes ----

	/** One tile in the middle of the lake, with a barrel on the bed beside it. */
	private void fill() {
		int bx = (int) Scale.blocks(8);
		int bz = (int) Scale.blocks(8);
		hold(FILL, 60);
		look(8.5, 3, 12.5, 8.5, 8.5);
		int before = depth(bx - 1, bz);
		check(before >= 4, "a lake: " + before);
		int barrel = Surfaces.GROUND_Y - depth(bx, bz + 2) + 1;
		this.game.getServer().runOnServer(s -> s.getLevel(Surfaces.dimension(LAKE)).setBlockAndUpdate(new BlockPos(bx, barrel, bz + 2), Blocks.BARREL.defaultBlockState()));
		same("where one points", "8,8", spot());
		shot("outline");
		click();
		check("filled", "landfill", 8, 8);
		same("creative players lay for free", 60, has(FILL));
		int after = depth(bx - 1, bz);
		check(after > 0 && after <= 2, "the bed slopes up to it: " + before + " blocks deep before, " + after + " now");
		check(depth(bx - 24, bz) >= 4, "and further off it is as deep as ever");
		check(block(bx, barrel, bz + 2).is(Blocks.BARREL), "what stood in the lake stays");
		BlockState under = block(bx, Surfaces.GROUND_Y - 1, bz);
		check(!under.isAir() && under.getFluidState().isEmpty(), "it stands on firm ground, not on " + under);
		same("the same place again", "none", spot());
		shot("island");
	}

	/** The button held and the mouse jerked aside: a row without gaps. */
	private void drag() {
		look(8.5, 1, 10.5, FROM + 0.5, 8.5);
		this.input.holdKey(o -> o.keyUse);
		this.context.waitTicks(2);
		turnTo(TO + 0.5, 8.5);
		this.context.waitTicks(3);
		this.input.releaseKey(o -> o.keyUse);
		settle();
		shot("row");

		for (int x = FROM; x <= TO; x++) {
			check("in one go, " + x, "landfill", x, 8);
		}

		check("nothing beside", "bog", 8, 10);
	}

	/** Standing on it, each tile costs one, and paving does not go on water. */
	private void pave() {
		look(6.5, 0, 8.5, 8.5, 8.5);
		command("gamemode survival @a");
		hold(PAVING, 10);
		look(6.5, 0, 8.5, 8.5, 8.5);
		same("on the made ground", "8,8", spot());
		click();
		check("paved", "concrete", 8, 8);
		same("one was paid", PAVING + " x9", inHand());
		same("not twice", "none", spot());
		click();
		same("nor paid twice", PAVING + " x9", inHand());
		look(6.5, 0, 8.5, 8.5, 9.6);
		same("water does not bear it", "not 8,9", spot());
		click();
		check("so it stays water", "bog", 8, 9);
		same("and costs nothing", PAVING + " x9", inHand());
	}

	private void turn() {
		hold(STRIPES, 10);
		look(6.5, 0, 8.5, 9.5, 8.5);
		click();
		String first = tile(9, 8);
		look(6.5, 0, 8.5, 10.5, 8.5);
		this.input.pressKey(Interaction.ROTATE);
		this.context.waitTicks(2);
		shot("stripes");
		click();
		same("the stripes one way and then the other", List.of("hazard-concrete-left", "hazard-concrete-right"), List.of(first, tile(10, 8)));
		look(6.5, 0, 8.5, 8.5, 8.5);
		click();
		check("over the other floor", "hazard-concrete-right", 8, 8);
		same("which comes back", 1, has(PAVING));
		same("three were laid", 7, has(STRIPES));
	}

	private void takeUp() {
		command("clear @a");
		this.context.waitTicks(4);
		look(6.5, 0, 8.5, 8.5, 8.5);
		hit();
		check("not with bare hands", "hazard-concrete-right", 8, 8);
		hold(PAVING, 1);
		look(6.5, 0, 8.5, 8.5, 8.5);
		hit();
		check("with a floor in hand it comes up", "landfill", 8, 8);
		same("into the bag", 1, has(STRIPES));
		command("clear @a");
		command("give @a minecraft:iron_pickaxe");
		this.context.waitTicks(4);
		look(6.5, 0, 8.5, 9.5, 8.5);
		hit();
		check("and with a pickaxe", "landfill", 9, 8);
		same("into the bag too", 1, has(STRIPES));
	}

	private void pick() {
		command("gamemode creative @a");
		command("clear @a");
		this.context.waitTicks(4);
		look(8.5, 0, 8.5, 10.5, 8.5);
		this.input.pressKey(o -> o.keyPickItem);
		settle();
		same("the pick key takes what lays it", STRIPES + " x1", inHand());
	}

	/** Made ground goes the way it came, and the lake is a lake again. */
	private void dig() {
		hold(FILL, 1);
		look(8.5, 1, 10.5, FROM + 0.5, 8.5);
		this.input.holdKey(o -> o.keyAttack);
		this.context.waitTicks(2);
		turnTo(TO + 0.5, 8.5);
		this.context.waitTicks(3);
		this.input.releaseKey(o -> o.keyAttack);
		settle();
		settle();
		shot("dug");
		// The one that is paved gives its paving first.
		check("the ground under the floor", "landfill", 10, 8);

		for (int x = FROM; x <= TO; x++) {
			if (x != 10) {
				check("dug out, " + x, "bog", x, 8);
			}
		}

		int bx = (int) Scale.blocks(4);
		int bz = (int) Scale.blocks(8);
		check(depth(bx, bz) >= 4, "as deep as before: " + depth(bx, bz));
	}

	private void until(String what, int seconds, BooleanSupplier done) {
		for (int i = 0; i < seconds * 20 && !done.getAsBoolean(); i++) {
			this.context.waitTick();

			try {
				Thread.sleep(50);
			} catch (InterruptedException e) {
				throw new AssertionError(e);
			}
		}

		check(done.getAsBoolean(), "not in " + seconds + " s: " + what);
	}

	/** Standing on a platform, out into open space and back. */
	private void edge(String file) {
		command("gamemode creative @a");
		command("throughput open " + file);
		until("the factory", 300, () -> this.game.getServer().computeOnServer(s -> SimHost.active() != null && SimHost.active().stats().entities() > 0));
		this.surface = this.game.getServer().computeOnServer(s -> SimHost.active().protos().surfaces.stream().map(p -> p.name()).toList().indexOf("platform-1"));
		// Two free tiles, beyond which there is nothing: the outer one and the way out.
		int[] at = this.game.getServer().computeOnServer(s -> {
			int deck = 0;

			for (int z = -160; z < 160; z++) {
				for (int x = -160; x < 160; x++) {
					deck += SimHost.active().chunk(this.surface, x >> 5, z >> 5).data().tile(x, z) != Layout.TILE_NONE ? 1 : 0;

					for (Direction to : Direction.Plane.HORIZONTAL) {
						int free = 0;

						for (int i = -1; i <= 5; i++) {
							int tx = x + i * to.getStepX();
							int tz = z + i * to.getStepZ();
							Tiles t = SimHost.active().chunk(this.surface, tx >> 5, tz >> 5);
							free += t.entity(tx, tz) == null && t.data().tile(tx, tz) == Layout.TILE_NONE == i > 0 ? 1 : 0;
						}

						if (free == 7) {
							return new int[] {x, z, to.getStepX(), to.getStepZ()};
						}
					}
				}
			}

			throw new AssertionError("no free edge on surface " + this.surface + " with " + deck + " tiles");
		});
		String ground = tile(at[0], at[1]);
		String item = this.game.getServer().computeOnServer(s -> {
			Protos p = SimHost.active().protos();
			return p.items.get(p.tiles.get(SimHost.active().chunk(this.surface, at[0] >> 5, at[1] >> 5).data().tile(at[0], at[1])).item()).name();
		});
		Throughput.LOG.info("FLOORS a platform of {} from {} ends at {}, {}", ground, item, at[0], at[1]);
		// Tiles are counted from the outer one; the player stands in the middle between the two.
		IntFunction<String> name = i -> tile(at[0] + i * at[2], at[1] + i * at[3]);
		IntConsumer aim = i -> look(at[0] + 0.5 - 0.5 * at[2], 0, at[1] + 0.5 - 0.5 * at[3], at[0] + 0.5 + i * at[2], at[1] + 0.5 + i * at[3]);
		command("execute as @a run throughput goto platform-1");
		until("the platform", 120, () -> this.context.computeOnClient(mc -> Surfaces.of(mc.level) == this.surface && ThroughputClient.sim() != null));
		aim.accept(1);
		command("gamemode survival @a");
		hold(item, 10);
		aim.accept(1);
		until("what one points at out there", 20, () -> spot().equals(at[0] + at[2] + "," + (at[1] + at[3])));
		shot("edge");
		click();
		until("a tile more", 20, () -> name.apply(1).equals(ground));
		same("one was paid", item + " x9", inHand());
		// Not out of nowhere: only what touches the platform.
		aim.accept(3);
		same("nothing that touches nothing", "none", spot());
		aim.accept(2);
		this.input.holdKey(o -> o.keyUse);
		this.context.waitTicks(2);
		turnTo(at[0] + 0.5 + 4 * at[2], at[1] + 0.5 + 4 * at[3]);
		this.context.waitTicks(3);
		this.input.releaseKey(o -> o.keyUse);
		until("three more in one go", 20, () -> name.apply(2).equals(ground) && name.apply(3).equals(ground) && name.apply(4).equals(ground));
		same("each was paid", item + " x6", inHand());
		shot("pier");
		look(at[0] + 0.5 + at[2], 0, at[1] + 0.5 + at[3], at[0] + 0.5 + 4 * at[2], at[1] + 0.5 + 4 * at[3]);
		hit();
		until("the last comes up again", 20, () -> name.apply(4).equals("none"));
		same("into the bag", item + " x7", inHand());
		shot("pier-shorter");
		Throughput.LOG.info("FLOORS the edge of a platform: all well");
	}
}
