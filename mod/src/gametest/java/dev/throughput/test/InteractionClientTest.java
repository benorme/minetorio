package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.Facts;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.client.screen.StatisticsScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.TestInput;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.client.Minecraft;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.client.input.MouseButtonInfo;
import net.minecraft.core.BlockPos;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.phys.BlockHitResult;

/**
 * Plays in a real world ({@code yard.tps}, written by tp-ffi's tests) with real
 * mouse and key input, counting items all the way.
 */
public final class InteractionClientTest implements FabricClientGameTest {
	private static final String SUFFIX = System.getProperty("throughput.test.suffix", "");
	private static final BlockPos CRATE = tile(1, -4);
	private static final BlockPos BENCH = tile(1, -6);
	private static final BlockPos KILN = tile(1, 3);
	private static final BlockPos VAULT = tile(1, 6);

	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private TestInput input;

	/** The first block of a tile, on the ground. */
	private static BlockPos tile(int x, int z) {
		return new BlockPos(Scale.block(x), Surfaces.PART_Y, Scale.block(z));
	}

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private void shot(String name) {
		this.context.takeScreenshot(
				TestScreenshotOptions.of("play-" + name + SUFFIX).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		this.input = context.getInput();
		Path yard = Path.of("yard.tps").toAbsolutePath();

		try (InputStream in = InteractionClientTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			command("gamemode survival @a");
			command("throughput open " + yard);
			check(g.getServer().computeOnServer(s -> SimHost.active() != null), "the snapshot must open");
			command("execute as @a run throughput goto surface-0");
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);
			picking();
			chest();
			dragging();
			vault();
			machine();
			kiln();
			building();
			mining();
			sight();
			surfaces();
			line();
			failure();
		}
	}

	// ---- helpers ----

	/** Stands somewhere, given in tiles, and looks at the middle of a tile, half a block up. */
	private void face(double x, double z, BlockPos at) {
		command(String.format(Locale.ROOT, "execute in throughput:surface_0 anchored eyes run teleport @a %.2f 65 %.2f facing %.2f %.2f %.2f", Scale.blocks(x),
				Scale.blocks(z), at.getX() + Scale.blocks(0.5), at.getY() + 0.5, at.getZ() + Scale.blocks(0.5)));
		this.context.waitTicks(5);
		this.game.getConnection().waitForChunksRender();
	}

	private static EntityDetail detail(Minecraft mc, BlockPos at) {
		ChunkData.Entity e = ThroughputClient.view(mc.level).statics().at(0, Scale.tile(at.getX()), Scale.tile(at.getZ()));
		return e == null ? null : SimHost.active().entity(e.id());
	}

	private void open(BlockPos at) {
		this.context.waitFor(mc -> Interaction.target() != null && Interaction.target().entity().equals(detail(mc, at).entity()));
		this.input.pressKey(o -> o.keyUse);
		this.context.waitFor(mc -> mc.gui.screen() instanceof SimScreen);
		this.context.waitTicks(2);
	}

	private void close() {
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitFor(mc -> mc.gui.screen() == null);
		settle();
	}

	/** Long enough for client, server and sim to have answered each other. */
	private void settle() {
		this.context.waitTicks(6);
	}

	private void point(double[] at) {
		check(at != null, "nothing to click there");
		double scale = this.context.computeOnClient(mc -> (double) mc.getWindow().getGuiScale());
		this.input.setCursorPos(at[0] * scale, at[1] * scale);
	}

	private double[] slot(int role, int index) {
		return this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).slotCentre(role, index));
	}

	private double[] mine(int index) {
		return this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).playerSlotCentre(index));
	}

	private void click(double[] at, int button) {
		point(at);
		this.input.pressMouse(button);
		settle();
	}

	/** The test framework's mouse never carries modifiers, so this goes to the screen itself. */
	private void shiftClick(double[] at) {
		point(at);
		this.context.runOnClient(mc -> {
			MouseButtonEvent e = new MouseButtonEvent(at[0], at[1], new MouseButtonInfo(InputConstants.MOUSE_BUTTON_LEFT, InputConstants.MOD_SHIFT));
			mc.gui.screen().mouseClicked(e, false);
			mc.gui.screen().mouseReleased(e);
		});
		settle();
	}

	private static int count(ItemStack s, String item) {
		return item.equals(s.get(Throughput.SIM_ITEM)) ? s.getCount() : 0;
	}

	/** On the server, inventory and cursor together. */
	private int held(String item) {
		return this.game.getServer().computeOnServer(s -> {
			ServerPlayer p = s.getPlayerList().getPlayers().getFirst();
			int n = count(p.containerMenu.getCarried(), item);

			for (int i = 0; i < p.getInventory().getContainerSize(); i++) {
				n += count(p.getInventory().getItem(i), item);
			}

			return n;
		});
	}

	private int carried() {
		return this.context.computeOnClient(mc -> mc.player.containerMenu.getCarried().getCount());
	}

	private int inside(BlockPos at, int role, String item) {
		return this.context.computeOnClient(mc -> {
			int id = ThroughputClient.sim().protos().itemId(item);
			EntityDetail.Inventory inv = detail(mc, at).inventory(role);
			return inv.slots().stream().filter(s -> s.item() == id).mapToInt(EntityDetail.Slot::count).sum();
		});
	}

	private void same(String what, int want, int got) {
		check(want == got, what + ": expected " + want + ", got " + got);
	}

	// ---- scenes ----

	private void chest() {
		face(1.5, -1.5, CRATE);
		this.context.waitFor(mc -> Interaction.target() != null);
		shot("target-line");
		same("crate to begin with", 60, inside(CRATE, Layout.ROLE_MAIN, "ratchet"));
		open(CRATE);
		shot("chest");
		click(slot(Layout.ROLE_MAIN, 0), InputConstants.MOUSE_BUTTON_LEFT);
		same("on the cursor", 50, carried());
		same("left in the crate", 10, inside(CRATE, Layout.ROLE_MAIN, "ratchet"));
		shot("chest-taken");
		// One back with the right button, the rest into the inventory.
		click(slot(Layout.ROLE_MAIN, 2), InputConstants.MOUSE_BUTTON_RIGHT);
		same("one put back", 11, inside(CRATE, Layout.ROLE_MAIN, "ratchet"));
		click(mine(0), InputConstants.MOUSE_BUTTON_LEFT);
		same("cursor emptied", 0, carried());
		same("with the player", 49, held("ratchet"));
		shiftClick(mine(0));
		same("shift-click puts all of it in", 60, inside(CRATE, Layout.ROLE_MAIN, "ratchet"));
		same("and none is left", 0, held("ratchet"));
		// The core tops up part-filled slots first, so slot 0 stayed empty.
		shiftClick(slot(Layout.ROLE_MAIN, 1));
		same("shift-click takes to the inventory", 60, held("ratchet") + inside(CRATE, Layout.ROLE_MAIN, "ratchet"));
		check(held("ratchet") > 0 && carried() == 0, "shift-click must not use the cursor");
		close();
	}

	private void dragging() {
		open(CRATE);
		int before = held("ratchet");
		int at = this.context.computeOnClient(mc -> {
			for (int i = 0; i < 36; i++) {
				if (count(mc.player.containerMenu.getSlot(i).getItem(), "ratchet") >= 30) {
					return i;
				}
			}

			throw new AssertionError("no stack to drag");
		});
		click(mine(at), InputConstants.MOUSE_BUTTON_LEFT);
		int stack = carried();
		int inside = inside(CRATE, Layout.ROLE_MAIN, "ratchet");
		point(slot(Layout.ROLE_MAIN, 1));
		this.input.holdMouse(InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTick();
		point(slot(Layout.ROLE_MAIN, 2));
		this.context.waitTick();
		point(slot(Layout.ROLE_MAIN, 3));
		this.context.waitTick();
		shot("chest-drag");
		this.input.releaseMouse(InputConstants.MOUSE_BUTTON_LEFT);
		settle();
		same("dragging shares the stack out", inside + stack / 3 * 3, inside(CRATE, Layout.ROLE_MAIN, "ratchet"));
		same("the remainder stays on the cursor", stack % 3, carried());
		close();
		same("closing keeps what was carried", before - stack / 3 * 3, held("ratchet"));
		same("none made or lost", 60, held("ratchet") + inside(CRATE, Layout.ROLE_MAIN, "ratchet"));
	}

	private void vault() {
		face(1.5, 9.5, VAULT);
		open(VAULT);
		same("vault to begin with", 900, inside(VAULT, Layout.ROLE_MAIN, "plate-blank"));
		shiftClick(slot(Layout.ROLE_MAIN, 0));
		same("a slot of a hundred comes as two stacks", 100, held("plate-blank"));
		same("vault after", 800, inside(VAULT, Layout.ROLE_MAIN, "plate-blank"));
		shot("vault");
		close();
	}

	private void machine() {
		// The bench at x = 0..2 makes beads; the player stands north of it.
		face(1.5, -10.5, tile(1, -8));
		open(BENCH);
		shot("machine");
		click(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).slotCentre(Layout.ROLE_OUTPUT, 0)), InputConstants.MOUSE_BUTTON_LEFT);
		point(new double[] {0, 0});
		int plates = held("plate-blank") + inside(BENCH, Layout.ROLE_INPUT, "plate-blank");
		double[] recipe = this.context.computeOnClient(mc -> {
			SimScreen s = (SimScreen) mc.gui.screen();
			int r = detail(mc, BENCH).recipe();
			double[] at = s.buttonCentre("Choose");
			return at != null ? at : s.buttonCentre(dev.throughput.Names.of(dev.throughput.Names.Kind.RECIPE, ThroughputClient.sim().protos().recipes.get(r).name()).getString());
		});
		click(recipe, InputConstants.MOUSE_BUTTON_LEFT);
		shot("recipe-picker");
		click(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).buttonCentre("Sift Ash")), InputConstants.MOUSE_BUTTON_LEFT);
		check("sift-ash".equals(this.context.computeOnClient(mc -> ThroughputClient.sim().protos().recipes.get(detail(mc, BENCH).recipe()).name())),
				"the recipe must change");
		check(held("plate-blank") >= plates - 6, "what the old recipe held must come back");
		// Nothing here wants plates now, so all of them must come home.
		int before = held("plate-blank");
		int at = this.context.computeOnClient(mc -> {
			for (int i = 0; i < 36; i++) {
				if (count(mc.player.containerMenu.getSlot(i).getItem(), "plate-blank") > 0) {
					return i;
				}
			}

			throw new AssertionError("no plates");
		});
		shiftClick(mine(at));
		same("what does not fit comes back", before, held("plate-blank"));
		shot("machine-new-recipe");
		close();
	}

	private void kiln() {
		face(1.5, 0.5, tile(1, 2));
		open(KILN);
		shot("kiln");
		int fuel = inside(KILN, Layout.ROLE_FUEL, "peat-brick");
		click(slot(Layout.ROLE_FUEL, 0), InputConstants.MOUSE_BUTTON_RIGHT);
		int got = carried();
		check(got > 0 && got <= fuel, "half the fuel on the cursor, got " + got + " of " + fuel);
		click(slot(Layout.ROLE_FUEL, 0), InputConstants.MOUSE_BUTTON_LEFT);
		same("fuel put back", 0, carried());
		close();
	}

	private void building() {
		command("give @a throughput:item[throughput:sim_item=\"yard-bench-mid\"] 3");
		BlockPos ground = tile(23, 20).below();
		this.context.runOnClient(mc -> {
			for (int i = 0; i < 9; i++) {
				if (count(mc.player.getInventory().getItem(i), "yard-bench-mid") > 0) {
					mc.player.getInventory().setSelectedSlot(i);
				}
			}
		});
		face(23.5, 23.5, ground);
		same("benches in the bag", 3, held("yard-bench-mid"));
		this.context.runOnClient(mc -> {
			for (int i = 0; i < 9; i++) {
				if (count(mc.player.getInventory().getItem(i), "yard-bench-mid") > 0) {
					mc.player.getInventory().setSelectedSlot(i);
				}
			}
		});
		this.context.waitFor(mc -> Interaction.ghost(mc) != null && Interaction.ghost(mc).clear());
		shot("ghost");
		this.input.pressKey(o -> o.keyUse);
		this.context.waitFor(mc -> mc.level.getBlockState(ground.above()).is(Throughput.PART), 100);
		settle();
		same("one bench used", 2, held("yard-bench-mid"));
		shot("built");

		// Overlapping what stands there, aimed at the ground: a click on the bench would open it.
		double edge = this.context.computeOnClient(mc -> detail(mc, ground.above()).entity().z() / 256.0 + 1.5);
		command(String.format(Locale.ROOT, "execute in throughput:surface_0 anchored eyes run teleport @a %.2f 65 %.2f facing %.2f 65 %.2f", Scale.blocks(23.5), Scale.blocks(edge + 2),
				Scale.blocks(23.5), Scale.blocks(edge + 0.5)));
		this.context.waitTicks(5);
		this.context.waitFor(mc -> Interaction.ghost(mc) != null && !Interaction.ghost(mc).clear() && Interaction.target() == null);
		shot("ghost-blocked");
		AtomicInteger refused = new AtomicInteger();
		Consumer<SimEvent> count = e -> refused.addAndGet(e instanceof SimEvent.Rejected ? 1 : 0);
		this.game.getServer().runOnServer(s -> SimHost.active().addListener(count));
		this.input.pressKey(o -> o.keyUse);
		settle();
		this.game.getServer().runOnServer(s -> SimHost.active().removeListener(count));
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "building must not open a screen");
		same("the core refused once", 1, refused.get());
		same("a refused build costs nothing", 2, held("yard-bench-mid"));
		shot("refused");

		snapping();

		// Turn it with an empty hand.
		command("clear @a throughput:item[throughput:sim_item=\"yard-bench-mid\"]");
		face(23.5, 23.5, ground.above());
		this.context.waitFor(mc -> Interaction.target() != null);
		int dir = this.context.computeOnClient(mc -> Interaction.target().entity().dir());
		this.input.pressKey(Interaction.ROTATE);
		settle();
		same("the rotate key turns it", dir + 4 & 15, this.context.computeOnClient(mc -> Interaction.target().entity().dir()));
	}

	/** Whichever of a tile's blocks is aimed at, the same tile is meant; from far enough off for something wide not to give way to the player. */
	private void snapping() {
		for (int i = 0; i < Scale.BLOCKS_PER_TILE * Scale.BLOCKS_PER_TILE; i++) {
			double x = Scale.block(26) + i % Scale.BLOCKS_PER_TILE + 0.5;
			double z = Scale.block(20) + i / Scale.BLOCKS_PER_TILE + 0.5;
			command(String.format(Locale.ROOT, "execute in throughput:surface_0 anchored eyes run teleport @a %.2f 65 %.2f facing %.2f 65 %.2f", x,
					z + 6, x, z));
			this.context.waitTicks(5);
			this.context.waitFor(mc -> Interaction.ghost(mc) != null);
			int[] at = this.context.computeOnClient(mc -> new int[] {Interaction.ghost(mc).x(), Interaction.ghost(mc).z(), Interaction.ghost(mc).w()});
			check(at[2] % 2 == 1, "an odd machine is wanted here");
			same("snapped across", 26 * 256 + 128, at[0]);
			same("snapped along", 20 * 256 + 128, at[1]);
		}
	}

	/** The middle button gives what builds the machine, from any of its blocks. */
	private void picking() {
		command("gamemode creative @a");
		command("clear @a");
		face(1.5, -1.5, CRATE);
		this.context.waitFor(mc -> Interaction.target() != null);
		this.input.pressKey(o -> o.keyPickItem);
		settle();
		check(this.context.computeOnClient(mc -> count(mc.player.getMainHandItem(), "yard-crate")) == 1, "picking must give a crate");
		shot("picked");
		command("clear @a");
		command("gamemode survival @a");
	}

	private void mining() {
		face(1.5, -1.5, CRATE);
		this.context.waitFor(mc -> Interaction.target() != null);
		int ratchets = held("ratchet") + inside(CRATE, Layout.ROLE_MAIN, "ratchet");
		this.input.holdKey(o -> o.keyAttack);
		this.context.waitFor(mc -> mc.level.getBlockState(CRATE).isAir(), 200);
		this.input.releaseKey(o -> o.keyAttack);
		settle();
		same("the crate itself", 1, held("yard-crate"));
		same("and all it held", ratchets, held("ratchet"));
		shot("mined");
	}

	private boolean seen(int cx, int cz) {
		return this.game.getServer().computeOnServer(s -> SimHost.active().seen(s.getPlayerList().getPlayers().getFirst(), 0).has(cx, cz));
	}

	/** The server tells the core where players are, whatever a client says, and so their side knows the land round them. */
	private void sight() {
		check(seen(0, 0) && seen(-2, 2) && !seen(20, 0), "the land round the yard is known, and none far off");
		command(String.format(Locale.ROOT, "execute in throughput:surface_0 run teleport @a %.1f %d %.1f", Scale.blocks(20 * Layout.CHUNK + 1), Surfaces.PART_Y + 20, Scale.blocks(1)));
		this.context.waitTicks(20);
		check(seen(20, 0) && seen(18, -2) && seen(22, 2) && !seen(17, 0) && !seen(23, 0), "two chunks each way are known where one comes to");
		command("gamemode spectator @a");
		command(String.format(Locale.ROOT, "execute in throughput:surface_0 run teleport @a %.1f %d %.1f", Scale.blocks(40 * Layout.CHUNK + 1), Surfaces.PART_Y + 20, Scale.blocks(1)));
		this.context.waitTicks(20);
		check(!seen(40, 0), "whoever only watches finds out nothing for their side");
		command("gamemode survival @a");
	}

	private void surfaces() {
		face(4.5, -1.5, CRATE);
		command("execute as @a run throughput goto surface-1");
		this.context.waitFor(mc -> Surfaces.of(mc.level) == 1 && ThroughputClient.view(mc.level) != null);
		this.context.waitTicks(10);
		this.game.getConnection().waitForChunksRender();
		shot("surface-1");
		command("execute as @a run throughput goto surface-0");
		this.context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.view(mc.level) != null);
		this.context.waitTicks(10);
		this.game.getConnection().waitForChunksRender();
		check(this.context.computeOnClient(mc -> Math.abs(mc.player.getX() - Scale.blocks(4.5)) < 0.6 && Math.abs(mc.player.getZ() + Scale.blocks(1.5)) < 0.6),
				"a surface must remember where the player stood");
		shot("surface-0-again");
	}

	/** A powered line, from the bridge's own tests: every other class there is. */
	private void line() {
		Path file = Path.of("../../../src/test/resources/line.tps").toAbsolutePath().normalize();
		command("throughput open " + file);
		this.context.waitTicks(10);
		look(0.4, 65, 8.5, 1.5, 65.5, 8.5);
		inspect("drill", Layout.CLASS_DRILL, "Left in reach");
		look(12.5, 65.3, 11.4, 12.5, 65.5, 9.5);
		inspect("inserter", Layout.CLASS_INSERTER, "Takes from");
		look(22.6, 65, 13.5, 24.5, 65.5, 13.5);
		inspect("lab", Layout.CLASS_LAB, "Research");
		look(5.5, 65, 12.2, 5.5, 65.5, 9.5);
		inspect("pole", Layout.CLASS_POLE, "Satisfied");
		look(3.5, 65, 12.2, 3.5, 65.1, 10.5);
		inspect("belt", Layout.CLASS_BELT, "Items on it");

		// The top of the bench is as much the bench as its foot.
		look(12.5, 68, 3.4, 12.5, 67.5, 6.2);
		this.context.waitFor(mc -> Interaction.target() != null && Interaction.target().entityClass() == Layout.CLASS_CRAFTER);
		int up = this.context.computeOnClient(mc -> ((BlockHitResult) mc.hitResult).getBlockPos().getY());
		check(up > Surfaces.PART_Y, "aimed at an upper block, got y " + up);
		shot("line-upper");

		look(9.5, 72, 19, 9.5, 65, 9);
		command("gamemode spectator @a");
		look(9.5, 74, 20, 11, 65, 10);
		shot("line-view-a");
		this.context.waitTicks(7);
		shot("line-view-b");
		check(this.context.computeOnClient(mc -> ThroughputClient.sim().stats().beltItems()) > 0, "items must ride the belts");
		command("gamemode survival @a");
	}

	/** All in tiles, heights too, counted from 65. */
	private void look(double x, double y, double z, double atX, double atY, double atZ) {
		command(String.format(Locale.ROOT, "execute in throughput:surface_0 anchored eyes run teleport @a %.2f %.2f %.2f facing %.2f %.2f %.2f", Scale.blocks(x),
				up(y), Scale.blocks(z), Scale.blocks(atX), up(atY), Scale.blocks(atZ)));
		this.context.waitTicks(5);
		this.game.getConnection().waitForChunksRender();
	}

	private static double up(double y) {
		return Surfaces.PART_Y + Scale.blocks(y - Surfaces.PART_Y);
	}

	private void inspect(String name, int entityClass, String label) {
		String seen = this.context.computeOnClient(mc -> mc.player.position() + " sees " + mc.hitResult.getLocation() + ", "
				+ (Interaction.target() == null ? null : Interaction.target().entityClass()));
		check(this.context.computeOnClient(mc -> Interaction.target() != null && Interaction.target().entityClass() == entityClass), name + ": " + seen);
		shot("line-" + name + "-target");
		this.input.pressKey(o -> o.keyUse);
		// A pole opens the statistics of its network.
		this.context.waitFor(mc -> entityClass == Layout.CLASS_POLE ? mc.gui.screen() instanceof StatisticsScreen : mc.gui.screen() instanceof SimScreen);
		this.context.waitTicks(3);
		String facts = this.context.computeOnClient(mc -> dev.throughput.client.screen.State.of(Interaction.target()).text() + " " + Facts.lines(Interaction.target(),
				ThroughputClient.sim(), ThroughputClient.sim().protos()));
		Throughput.LOG.info("TEST {}: {}", name, facts);
		check(facts.contains(label), name + " must report \"" + label + "\": " + facts);
		shot("line-" + name);

		if (entityClass == Layout.CLASS_INSERTER) {
			// A right click clears a filter; nothing is taken or given.
			int role = this.context.computeOnClient(mc -> Interaction.target().inventories().stream().filter(i -> i.is(Layout.INV_FILTERS)).findFirst()
					.orElseThrow().role());
			click(slot(role, 1), InputConstants.MOUSE_BUTTON_RIGHT);
			same("the filter is cleared", -1, this.context.computeOnClient(mc -> Interaction.target().inventory(role).slots().get(1).filter()));
		}

		close();
	}

	private void failure() {
		command("throughput open demo#panic=200");
		this.game.getServer().computeOnServer(s -> SimHost.active().failure());
		this.context.waitFor(mc -> SimHost.active() != null && SimHost.active().failure() != null, 400);
		this.context.waitTicks(5);
		long a = this.context.computeOnClient(mc -> (long) SimHost.active().simTime());
		this.context.waitTicks(20);
		long b = this.context.computeOnClient(mc -> (long) SimHost.active().simTime());
		check(a == b, "the clock must stop");
		shot("core-failed");
	}
}
