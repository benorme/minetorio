package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.client.screen.StatisticsScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.PlacePayload;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.SimHost;
import dev.throughput.world.FieldBlock;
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
import java.util.function.Consumer;
import java.util.function.Function;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.TestInput;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.fabricmc.fabric.api.client.creativetab.v1.FabricCreativeModeInventoryScreen;
import net.minecraft.client.gui.screens.inventory.CreativeModeInventoryScreen;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.CreativeModeTab;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;

/**
 * The player's blocks in a factory world, and machines in the player's world.
 * {@code -Pordinary=<file.tps>} adds the machines of that file, on real hills, with a drill on ore.
 */
public final class OrdinaryClientTest implements FabricClientGameTest {
	/** No force named, which is the sender's own. A number would be a force of this world: 0 is the enemy's. */
	private static final int OWN_FORCE = 255;

	/** What the machines of a file are called; {@code drill} is empty where there is no ore to be had. */
	private record Kit(String drill, String belt, String arm, String chest, String furnace, String solar, String pole, String ore, String fuel, String made) {
	}

	private static final Kit YARD = new Kit("", "slatway", "claw", "crate", "kiln", "sunplate", "mast", "murk-lump", "peat-brick", "plate-blank");
	private static final Kit REAL = new Kit("electric-mining-drill", "transport-belt", "inserter", "iron-chest", "stone-furnace", "solar-panel",
			"medium-electric-pole", "iron-ore", "coal", "iron-plate");
	private static final int EAST = 4;
	/** An arm that takes from the west and puts to the east. */
	private static final int EASTWARD = 12;

	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private TestInput input;
	/** The lowest tile of what is built, and the height it stands on. */
	private int ox;
	private int oz;
	private int y;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	/** In the world the player is in. */
	private void here(String c) {
		command("execute at @a run " + c);
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("ordinary-" + name).withSize(1600, 900).disableCounterPrefix()
				.withDestinationDir(Path.of("../../../run/screenshots")));
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		this.input = context.getInput();
		Path yard = Path.of("ordinary-yard.tps").toAbsolutePath();

		try (InputStream in = OrdinaryClientTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		factory(yard);
		TestWorldSave save;

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			save = g.getWorldSave();
			this.y = host(s -> s.overworld().getHeight(Heightmap.Types.MOTION_BLOCKING, 8, 8));
			begin(yard);
			line(YARD);
			shot("flat");
			statistics();
			byHand(YARD);
			afar(YARD);
			away(YARD);
			command("throughput start " + yard);
			check(at(12, 1) != null, "beginning again must not throw away what stands");
		}

		again(save, YARD);
		String file = System.getProperty("throughput.test.ordinary");

		if (file != null) {
			steam(Path.of(file));
			elsewhere(Path.of(file));
			hills(Path.of(file));
		}
	}

	private <T> T host(Function<net.minecraft.server.MinecraftServer, T> f) {
		return this.game.getServer().computeOnServer(f::apply);
	}

	private static ServerPlayer player(net.minecraft.server.MinecraftServer s) {
		return s.getPlayerList().getPlayers().getFirst();
	}

	private void begin(Path file) {
		check(host(s -> Surfaces.in(s.overworld()).isEmpty()), "an ordinary world has nothing of ours");
		command("gamemode creative @a");
		command("time set noon");
		command("throughput start " + file);
		check(host(s -> SimHost.active() != null), "/throughput start must start a sim");
		this.context.waitFor(mc -> ThroughputClient.any() != null);
		check(host(s -> Surfaces.in(s.overworld()).isEmpty()), "nothing is there before anybody builds");
	}

	/** What stands in one of the game's own worlds is listed there by the name that a player knows. */
	private void statistics() {
		this.input.pressKey(InputConstants.KEY_P);
		this.context.waitFor(mc -> mc.gui.screen() instanceof StatisticsScreen, 40);
		this.context.runOnClient(mc -> ((StatisticsScreen) mc.gui.screen()).open(StatisticsScreen.Tab.IDLE));
		this.context.waitTicks(10);
		this.context.waitFor(mc -> ((StatisticsScreen) mc.gui.screen()).ready(), 400);
		List<String> places = this.context.computeOnClient(mc -> ((StatisticsScreen) mc.gui.screen()).places());
		check(places.equals(List.of("All planets", "Overworld")), "worlds must have the names a player knows: " + places);
		shot("statistics");
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitFor(mc -> mc.gui.screen() == null, 40);
	}

	// ---- helpers ----

	/** Stands somewhere, in tiles from the corner of what is built and blocks above its ground, and looks at a place. */
	private void stand(double x, double up, double z, double atX, double atUp, double atZ) {
		command(String.format(Locale.ROOT, "execute as @a in %s anchored eyes run teleport @s %.2f %.2f %.2f facing %.2f %.2f %.2f",
				host(s -> player(s).level().dimension().identifier().toString()), Scale.blocks(this.ox + x), this.y + up, Scale.blocks(this.oz + z),
				Scale.blocks(this.ox + atX), this.y + atUp, Scale.blocks(this.oz + atZ)));
		this.context.waitTicks(5);
		this.game.getConnection().waitForChunksRender();
	}

	private BlockPos block(int tx, int up, int tz) {
		return new BlockPos(Scale.block(this.ox + tx), this.y + up, Scale.block(this.oz + tz));
	}

	/** Of the surface machines stand on here, or -1. */
	private int surface() {
		return host(s -> {
			int own = Surfaces.of(player(s).level());
			return own >= 0 ? own : Surfaces.in(player(s).level()).stream().filter(h -> h.y() == this.y).mapToInt(Surfaces.Sheet::surface).findFirst().orElse(-1);
		});
	}

	private ChunkData.Entity at(int tx, int tz) {
		int surface = surface();
		return surface < 0 ? null : host(s -> SimHost.active().at(surface, this.ox + tx, this.oz + tz));
	}

	private static int proto(String name) {
		List<Protos.EntityProto> all = SimHost.active().protos().entities;

		for (int i = 0; i < all.size(); i++) {
			if (all.get(i).name().equals(name)) {
				return i;
			}
		}

		throw new AssertionError("no " + name);
	}

	/** The quality of what has no other. In real tables that is not the first. */
	private static int plain() {
		return SimHost.active().protos().qualityId(null);
	}

	/** Asks for a machine as a click does. {@code tx, tz} is its lowest tile. */
	private void ask(String name, int tx, int tz, int dir) {
		this.game.getServer().runOnServer(s -> {
			int proto = proto(name);
			Protos.EntityProto p = SimHost.active().protos().entity(proto);
			int x = (this.ox + tx) * 256 + p.w() * 128;
			int z = (this.oz + tz) * 256 + p.h() * 128;
			int own = Surfaces.of(player(s).level());

			if (own < 0) {
				SimHost.active().place(player(s), new PlacePayload(this.y, proto, x, z, (byte) dir, (byte) plain()));
			} else {
				SimHost.active().push(player(s), Action.build(own, proto, x, z, dir, plain(), 0), false);
			}
		});
	}

	private void place(String name, int tx, int tz, int dir) {
		ask(name, tx, tz, dir);

		for (int i = 0; i < 40 && at(tx, tz) == null; i++) {
			this.context.waitTick();
		}

		check(at(tx, tz) != null, name + " must be built at " + tx + ", " + tz);
	}

	private void put(int tx, int tz, int role, String item, int count) {
		command("give @a throughput:item[throughput:sim_item=\"" + item + "\"] " + count);
		this.context.waitTicks(2);
		int entity = at(tx, tz).id();
		this.game.getServer().runOnServer(s -> SimHost.active().push(player(s), Action.putStack(entity, role, Layout.ANY_SLOT, SimHost.active().protos().itemId(item), plain(), count), false));
		this.context.waitTicks(4);
	}

	private int inside(int tx, int tz, String item) {
		int entity = at(tx, tz).id();
		return host(s -> SimHost.active().entity(entity).inventories().stream().flatMap(i -> i.slots().stream())
				.filter(i -> i.item() == SimHost.active().protos().itemId(item)).mapToInt(EntityDetail.Slot::count).sum());
	}

	/** Real time, as the sim keeps its own. */
	private void until(String what, int seconds, java.util.function.BooleanSupplier done) {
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

		throw new AssertionError("not in " + seconds + " s: " + what);
	}

	private boolean is(BlockPos pos, Block block) {
		return host(s -> player(s).level().getBlockState(pos).is(block));
	}

	/** Builds in the core past all that the server asks first, as a robot would: whether it was refused as blocked. */
	private boolean refused(String name, int tx, int tz) {
		int surface = surface();
		List<Integer> reasons = new ArrayList<>();
		Consumer<SimEvent> listen = e -> {
			if (e instanceof SimEvent.Rejected r) {
				reasons.add(r.reason());
			}
		};
		this.game.getServer().runOnServer(s -> {
			SimHost.active().addListener(listen);
			SimHost.active().tell(Action.build(surface, proto(name), (this.ox + tx) * 256 + 128, (this.oz + tz) * 256 + 128, 0, plain(), OWN_FORCE));
		});
		this.context.waitTicks(5);
		this.game.getServer().runOnServer(s -> SimHost.active().removeListener(listen));
		check(reasons.isEmpty() || reasons.equals(List.of(Layout.REJECT_BLOCKED)), "refused for another reason: " + reasons);
		return !reasons.isEmpty();
	}

	private void hold(String item, int count) {
		command("clear @a");
		command("give @a " + (item.contains(":") ? item : "throughput:item[throughput:sim_item=\"" + item + "\"]") + " " + count);
		this.context.waitTicks(3);
		this.context.runOnClient(mc -> mc.player.getInventory().setSelectedSlot(0));
		this.context.waitTicks(3);
	}

	private int inHand() {
		return host(s -> {
			ItemStack i = player(s).getMainHandItem();
			return i.getCount();
		});
	}

	private void click() {
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(6);
	}

	// ---- scenes ----

	/** The player's own blocks in a factory world, before and after it has been closed. */
	private void factory(Path yard) {
		TestWorldSave save;
		this.ox = 20;
		this.oz = 16;
		this.y = Surfaces.PART_Y;

		try (TestSingleplayerContext g = this.context.worldBuilder().create()) {
			this.game = g;
			save = g.getWorldSave();
			command("gamemode survival @a");
			command("throughput open " + yard);
			command("execute as @a run throughput goto surface-0");
			this.context.waitFor(mc -> mc.level != null && Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);

			// A block of the game's, put down and broken again by hand, keeps machines out while it stands.
			// From where the game itself reaches: its own blocks are no nearer for standing in a factory.
			hold("minecraft:cobblestone", 9);
			stand(0.75, 0, 2.2, 0.75, -0.1, 0.25);
			click();
			check(is(block(0, 0, 0).east(), Blocks.COBBLESTONE) || is(block(0, 0, 0), Blocks.COBBLESTONE), "a block can be put on the ground");
			check(inHand() == 8, "and costs one");
			check(refused("crate", 0, 0), "the core knows of the block");
			hold("yard-crate", 3);
			this.context.waitFor(mc -> Interaction.ghost(mc) != null);
			ask("crate", 0, 0, 0);
			this.context.waitTicks(4);
			check(at(0, 0) == null, "nothing is built through a block");
			here("fill " + at(block(0, 0, 0)) + " " + at(block(0, 0, 0).offset(1, 0, 1)) + " air");
			this.context.waitTicks(3);
			check(!refused("crate", 0, 0), "and knows when it is gone");

			// A roof over a machine, and a hole below one that is not built yet.
			here("setblock " + at(block(3, 2, 0)) + " minecraft:oak_planks");
			here("setblock " + at(block(3, -1, 0)) + " air");
			stand(3.5, 0, 3, 3.5, -0.4, 0.5);
			hold("yard-crate", 3);
			this.context.waitFor(mc -> Interaction.ghost(mc) != null && Interaction.ghost(mc).clear());
			click();
			until("a crate by hand", 5, () -> at(3, 0) != null && is(block(3, 0, 0), Throughput.PART));
			check(inHand() == 2, "a crate costs a crate");
			check(is(block(3, 2, 0), Blocks.OAK_PLANKS), "the roof stays");
			check(!is(block(3, -1, 0), Blocks.AIR), "a machine closes the hole it stands over");

			// Whatever takes a machine's place without the core's leave goes.
			here("setblock " + at(block(3, 0, 0)) + " air");
			until("the machine comes back", 5, () -> is(block(3, 0, 0), Throughput.PART));

			here("fill " + at(block(6, 0, 0)) + " " + at(block(6, 2, 2)) + " minecraft:stone_bricks");
			here("setblock " + at(block(7, -1, 0)) + " air");
			this.context.waitTicks(4);
			stand(5, 1, 6, 4.5, 1, 0);
			shot("factory");
		}

		try (TestSingleplayerContext g = save.open()) {
			this.game = g;
			this.context.waitFor(mc -> mc.level != null && Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);
			check(is(block(6, 1, 1), Blocks.STONE_BRICKS) && is(block(3, 2, 0), Blocks.OAK_PLANKS), "what was built is still there");
			check(is(block(7, -1, 0), Blocks.AIR), "and what was dug");
			check(is(block(3, 0, 0), Throughput.PART) && is(block(0, 0, 0), Throughput.PART), "and the machines");
			check(refused("crate", 6, 1), "the core still knows of the wall");
		}

		Throughput.LOG.info("ORDINARY blocks in a factory world: all well");
	}

	private static String at(BlockPos p) {
		return p.getX() + " " + p.getY() + " " + p.getZ();
	}

	/** Ore or a chest, belt, arm, furnace, arm, chest; sun and poles. */
	private void line(Kit k) {
		check(arrow(k.arm, EASTWARD) == EAST, "the arrow of an arm points to where it puts things");
		check(arrow(k.belt, EAST) == EAST && (k.drill.isEmpty() || arrow(k.drill, EAST) == EAST), "that of a belt and of a drill as well");
		check(arrow(k.chest, 0) == -1, "and a chest has none");
		stand(6, 0, 3, 6, 0, -4);

		if (k.drill.isEmpty()) {
			place(k.chest, 1, 1, 0);
			place(k.arm, 2, 1, EASTWARD);
		} else {
			// A lode under the drill, as somebody would find one.
			here("fill " + at(block(-1, -8, -1)) + " " + at(block(3, -7, 3).offset(1, 0, 1)) + " minecraft:iron_ore");
			place(k.drill, 0, 0, EAST);
		}

		for (int x = 3; x < 8; x++) {
			place(k.belt, x, 1, EAST);
		}

		place(k.arm, 8, 1, EASTWARD);
		place(k.furnace, 9, 1, 0);
		place(k.arm, 11, 1, EASTWARD);
		place(k.chest, 12, 1, 0);

		for (int x = 0; x < 9; x += 3) {
			place(k.solar, x, 4, 0);
		}

		place(k.pole, 4, 3, 0);
		place(k.pole, 9, 3, 0);
		check(host(s -> Surfaces.in(player(s).level()).size()) == 1, "all of it is on one surface");
		// Enough for all the scenes: a brick is gone in seconds.
		put(9, 1, Layout.ROLE_FUEL, k.fuel, 40);

		if (k.drill.isEmpty()) {
			put(1, 1, Layout.ROLE_MAIN, k.ore, 40);
		}

		until("the line runs from end to end", 90, () -> inside(12, 1, k.made) >= 2);
		stand(7, 7, 13, 6.5, 0, 2);
	}

	/** By hand, with what a player has: a chest on grass, on a wall's top, through a wall. */
	private void byHand(Kit k) {
		command("gamemode survival @a");
		hold("yard-crate", 5);
		stand(16.5, 0, 4, 16.5, 0, 1.5);
		this.context.waitFor(mc -> Interaction.ghost(mc) != null && Interaction.ghost(mc).clear());
		shot("ghost");
		click();
		until("a crate on grass", 5, () -> at(16, 1) != null && is(block(16, 0, 1), Throughput.PART));
		check(inHand() == 4, "a crate costs a crate, got " + inHand());

		// One tile over, a block higher: another level, another surface of the core.
		here("fill " + at(block(18, 0, 1)) + " " + at(block(18, 0, 1).offset(1, 0, 1)) + " minecraft:dirt");
		stand(18.5, 0, 4, 18.5, 1, 1.5);
		this.context.waitFor(mc -> Interaction.ghost(mc) != null && Interaction.ghost(mc).y() == this.y + 1 && Interaction.ghost(mc).clear());
		click();
		until("a crate on a block", 5, () -> is(block(18, 1, 1), Throughput.PART));
		check(host(s -> Surfaces.in(player(s).level()).size()) == 2, "each level is a surface");
		check(refused(k.chest, 18, 1), "the core knows of the ground that is higher");

		// Somebody's wall.
		here("fill " + at(block(20, 0, 1)) + " " + at(block(20, 1, 1).offset(1, 0, 1)) + " minecraft:stone_bricks");
		ask(k.chest, 20, 1, 0);
		this.context.waitTicks(4);
		check(at(20, 1) == null && is(block(20, 0, 1), Blocks.STONE_BRICKS), "nothing is built through a wall");
		stand(17, 2, 6, 18.5, 0.5, 1);
		shot("levels");

		// And back into the bag.
		hold("yard-crate", 1);
		command("clear @a");
		stand(16.5, 0, 4, 16.5, 0.6, 1.5);
		this.context.waitFor(mc -> Interaction.target() != null);
		this.input.holdKey(o -> o.keyAttack);
		until("a crate broken by hand", 15, () -> at(16, 1) == null && is(block(16, 0, 1), Blocks.AIR));
		this.input.releaseKey(o -> o.keyAttack);
		this.context.waitTicks(4);
		check(inHand() == 1, "a broken crate is a crate again");
		check(is(block(16, -1, 1), Blocks.GRASS_BLOCK), "and the ground is as it was");
		command("gamemode creative @a");
	}

	private int arrow(String name, int dir) {
		return host(s -> SimHost.active().protos().entity(proto(name)).arrow(dir));
	}

	/** The rotate key until what is in hand faces this way: it keeps the way the last one stood. */
	private void turnTo(int dir) {
		for (int i = 0; i < 4 && this.context.computeOnClient(mc -> Interaction.ghost(mc).dir()) != dir; i++) {
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(2);
		}

		check(this.context.computeOnClient(mc -> Interaction.ghost(mc).dir()) == dir, "it turns to " + dir);
	}

	/** The blocks of the crosshair's place, or null when nothing is in reach. */
	private BlockPos pointed() {
		return this.context.computeOnClient(mc -> mc.hitResult instanceof BlockHitResult h && h.getType() == HitResult.Type.BLOCK ? h.getBlockPos() : null);
	}

	private boolean named() {
		return this.context.computeOnClient(mc -> Interaction.target() != null);
	}

	/** A machine is in reach from wherever one could build it, whatever is in hand; what is the game's is not. */
	private void afar(Kit k) {
		// Eleven blocks off; the game itself reaches four and a half, and a machine is reached three times as far.
		double z = 8 + 6;
		place(k.belt, 20, 8, EAST);
		here("setblock " + at(block(24, 0, 8)) + " minecraft:stone");
		command("gamemode survival @a");
		command("clear @a");

		for (String item : new String[] {"", "minecraft:stone", "minecraft:iron_pickaxe"}) {
			String with = item.isEmpty() ? " with nothing in hand" : " with " + item + " in hand";

			if (!item.isEmpty()) {
				hold(item, 1);
			}

			stand(24.25, 0, z, 24.25, 0.5, 8.5);
			check(pointed() == null, "a stone is as far off as ever" + with);
			this.input.holdKeyFor(o -> o.keyAttack, 30);
			check(is(block(24, 0, 8), Blocks.STONE), "and cannot be mined from there" + with);
			stand(20.5, 0, z, 20.5, 0.4, 8.5);
			check(named(), "a machine has its name" + with);
			click();
			check(this.context.computeOnClient(mc -> mc.gui.screen() instanceof SimScreen), "and opens" + with);
			this.context.runOnClient(mc -> mc.gui.screen().onClose());
			this.context.waitTicks(4);
			this.input.pressKey(Interaction.ROTATE);
			until("it turns" + with, 5, () -> at(20, 8).dir() == 8);

			for (int i = 0; i < 3; i++) {
				this.input.pressKey(Interaction.ROTATE);
				this.context.waitTicks(6);
			}

			until("and back" + with, 5, () -> at(20, 8).dir() == EAST);
		}

		// Crouching, a block of the game's would go against it.
		hold("minecraft:stone", 5);
		stand(20.5, 0, z, 20.5, 0.4, 8.5);
		this.input.holdKey(o -> o.keyShift);
		this.context.waitTicks(3);
		click();
		this.input.releaseKey(o -> o.keyShift);
		this.context.waitTicks(3);
		check(inHand() == 5, "no stone is put against a machine from there: " + inHand() + " of 5 left");

		command("give @a throughput:item[throughput:sim_item=\"yard-slatway\"] 3");
		this.context.waitTicks(3);
		this.input.pressKey(o -> o.keyPickItem);
		this.context.waitTicks(6);
		check(host(s -> "yard-slatway".equals(player(s).getMainHandItem().get(Throughput.SIM_ITEM))), "it is picked");

		stand(20.5, 0, z + 3, 20.5, 0.4, 8.5);
		check(!named(), "further off than one builds it is out of reach");

		hold("yard-crate", 3);
		stand(22.5, 0, z, 22.5, 0, 8.5);
		this.context.waitFor(mc -> Interaction.ghost(mc) != null && Interaction.ghost(mc).clear());
		click();
		until("a crate built from there", 5, () -> at(22, 8) != null);
		command("clear @a");
		stand(20.5, 0, z, 20.5, 0.4, 8.5);
		this.input.holdKey(o -> o.keyAttack);
		until("a belt taken down from there", 15, () -> at(20, 8) == null);
		this.input.releaseKey(o -> o.keyAttack);
		command("gamemode creative @a");
	}

	/** Nobody near and nothing loaded: it goes on all the same. */
	private void away(Kit k) {
		command("execute as @a run teleport @s 6000 100 6000");
		this.context.waitTicks(40);
		until("it is unloaded", 20, () -> host(s -> s.overworld().getChunkSource().getChunkNow(Scale.gameChunk(this.ox), Scale.gameChunk(this.oz)) == null));
		int then = inside(12, 1, k.made);
		until("it runs while nobody is there", 40, () -> inside(12, 1, k.made) > then + 1);
		stand(6, 0, 3, 6, 0, -4);
		check(is(block(12, 0, 1), Throughput.PART) && is(block(4, 0, 1), Throughput.PART), "and stands there when somebody comes back");
	}

	private void again(TestWorldSave save, Kit k) {
		try (TestSingleplayerContext g = save.open()) {
			this.game = g;
			this.context.waitFor(mc -> mc.level != null && ThroughputClient.any() != null);
			check(host(s -> Surfaces.in(s.overworld()).size()) == 2, "the levels are known again");
			int before = inside(12, 1, k.made);
			check(before > 0 && is(block(12, 0, 1), Throughput.PART), "and all that stood on them");
			until("and it goes on", 40, () -> inside(12, 1, k.made) > before);
			stand(7, 7, 13, 6.5, 0, 2);
			shot("again");
		}

		Throughput.LOG.info("ORDINARY machines in an ordinary world: all well");
	}

	/** Opens the creative inventory and says what its tab of the factory holds. */
	private List<String> tab() {
		this.context.waitTicks(5);
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitForScreen(CreativeModeInventoryScreen.class);
		List<String> names = this.context.computeOnClient(mc -> {
			CreativeModeTab tab = BuiltInRegistries.CREATIVE_MODE_TAB.getValue(Throughput.id("items"));

			if (!tab.getDisplayItems().isEmpty()) {
				((FabricCreativeModeInventoryScreen) mc.gui.screen()).setSelectedTab(tab);
			}

			return tab.getDisplayItems().stream().map(i -> i.get(Throughput.SIM_ITEM)).toList();
		});
		this.context.waitTicks(3);
		shot(names.isEmpty() ? "tab-none" : "tab");
		this.context.setScreen(() -> null);
		this.context.waitTicks(3);
		return names;
	}

	/** The same with the machines of a real file, in a world as the game makes them. */
	private void hills(Path file) {
		TestWorldSave save;

		try (TestSingleplayerContext g = this.context.worldBuilder().setUseConsistentSettings(false).adjustSettings(w -> w.setSeed("throughput")).create()) {
			this.game = g;
			save = g.getWorldSave();
			int[] flat = host(s -> flattest(s.overworld(), player(s).blockPosition()));
			this.ox = flat[0];
			this.oz = flat[1];
			this.y = flat[2];
			Throughput.LOG.info("ORDINARY the flattest is at {} {} {}, {} blocks from flat", Scale.block(this.ox), this.y, Scale.block(this.oz), flat[3]);
			command("execute as @a run teleport @s " + at(block(6, 1, 3)));
			this.context.waitTicks(20);
			// The game fills its tabs the first time somebody looks, here before there is a factory.
			command("gamemode creative @a");
			check(tab().isEmpty(), "without a factory there is nothing of it in the creative inventory");
			begin(file);
			List<String> all = tab();
			Throughput.LOG.info("ORDINARY {} things in the creative inventory", all.size());
			check(all.contains("electric-mining-drill") && all.indexOf("coal") > all.indexOf("electric-mining-drill"), "what can be placed comes first");
			line(REAL);
			shot("hills");
			stand(4, 1, 8, 5, 0.5, 0);
			shot("hills-near");
			stand(3, 1.5, -5, 6, 0.5, 2);
			shot("hills-behind");

			// The last of the ore: one more from every tile, and then it is stone.
			int surface = surface();
			this.game.getServer().runOnServer(s -> {
				List<Action.OreTile> last = new ArrayList<>();
				int ore = SimHost.active().protos().resources.stream().map(Protos.ResourceProto::name).toList().indexOf("iron-ore");

				for (int i = 0; i < 25; i++) {
					last.add(new Action.OreTile(this.ox - 1 + i % 5, this.oz - 1 + i / 5, ore, 1));
				}

				SimHost.active().tell(Action.setOre(surface, last));
			});
			until("ore that is worked out is stone", 60, () -> host(s -> {
				for (int i = 0; i < 100; i++) {
					if (s.overworld().getBlockState(block(-1, -7, -1).offset(i % 10, 0, i / 10)).is(Blocks.STONE)) {
						return true;
					}
				}

				return false;
			}));
			away(REAL);
		}

		try (TestSingleplayerContext g = save.open()) {
			this.game = g;
			this.context.waitFor(mc -> mc.level != null && ThroughputClient.any() != null);
			check(inside(12, 1, "iron-plate") > 0 && is(block(12, 0, 1), Throughput.PART), "all is there again");
			stand(7, 7, 13, 6.5, 0, 2);
			shot("hills-again");
		}

		Throughput.LOG.info("ORDINARY a line on ore in a world with hills: all well");
	}

	/** Minecraft's own water through a pump into a boiler, and its steam into an engine that runs a drill. */
	private void steam(Path file) {
		TestWorldSave save;
		this.ox = 10;
		this.oz = 20;

		try (TestSingleplayerContext g = this.context.worldBuilder().create()) {
			this.game = g;
			save = g.getWorldSave();
			this.y = host(s -> s.overworld().getHeight(Heightmap.Types.MOTION_BLOCKING, 8, 8));
			begin(file);
			here("fill " + at(block(-3, -2, -6)) + " " + at(block(8, -1, -1).offset(1, 0, 1)) + " minecraft:water");
			here("fill " + at(block(4, -3, 2)) + " " + at(block(8, -2, 6).offset(1, 0, 1)) + " minecraft:iron_ore");
			this.context.waitTicks(4);

			// The outline tells beforehand, facing the water and away from it.
			hold("offshore-pump", 2);
			stand(0.5, 0, 4, 0.5, -0.1, 0.6);
			this.context.waitFor(mc -> Interaction.ghost(mc) != null);
			turnTo(0);
			check(this.context.computeOnClient(mc -> Interaction.ghost(mc).clear()), "a pump can stand at the shore: " + this.context.computeOnClient(mc -> Interaction.ghost(mc)));
			stand(0.5, 0, -0.1 + 0.3, 0.5, -0.1, 3.5);
			this.context.waitFor(mc -> Interaction.ghost(mc) != null);
			check(!this.context.computeOnClient(mc -> Interaction.ghost(mc).clear()), "but not inland");
			ask("offshore-pump", 0, 3, 0);
			this.context.waitTicks(10);
			check(at(0, 3) == null, "nor is it built there");

			// Two at once, as two players might: neither takes the other's water.
			ask("offshore-pump", 0, 0, 0);
			ask("offshore-pump", 6, 0, 0);
			until("both pumps", 5, () -> at(0, 0) != null && at(6, 0) != null);
			int surface = surface();
			this.context.waitTicks(4);

			for (int x = 0; x <= 6; x += 6) {
				int tx = this.ox + x;
				int tz = this.oz - 1;
				check(host(s -> SimHost.active().read(surface, tx >> 5, tz >> 5).data().tile(tx, tz)) != Layout.TILE_NONE, "the sim knows of the water of each");
			}

			for (int z = 1; z < 10; z++) {
				place("pipe", 0, z, 0);
			}

			place("boiler", 1, 8, 0);
			place("steam-engine", 1, 3, 0);
			place("medium-electric-pole", 4, 7, 0);
			place("electric-mining-drill", 5, 3, EAST);
			place("iron-chest", 8, 4, 0);
			put(1, 8, Layout.ROLE_FUEL, "coal", 20);
			until("steam runs a drill", 60, () -> inside(8, 4, "iron-ore") >= 2);
			stand(-5, 5, 12, 2.5, 0, 3);
			shot("steam");
			stand(3.5, 1, -4, 0.5, 0, 0.5);
			shot("steam-pump");
			robots();
		}

		try (TestSingleplayerContext g = save.open()) {
			this.game = g;
			this.context.waitFor(mc -> mc.level != null && ThroughputClient.any() != null);
			int had = inside(8, 4, "iron-ore");
			until("and still does in the world opened again", 60, () -> inside(8, 4, "iron-ore") > had);
		}

		Throughput.LOG.info("ORDINARY a pump at Minecraft's own water: all well");
	}

	/** Robots build where Minecraft lets them, and wait where one of its blocks stands. Beside the steam engine. */
	private void robots() {
		stand(8, 0, 11, 11, 0, 9);
		place("medium-electric-pole", 9, 7, 0);
		place("roboport", 10, 8, 0);
		place("passive-provider-chest", 9, 9, 0);
		put(9, 9, Layout.ROLE_MAIN, "stone-wall", 5);
		put(10, 8, Layout.ROLE_ROBOTS, "construction-robot", 5);
		here("setblock " + at(block(17, 0, 9)) + " minecraft:cobblestone");
		this.context.waitTicks(4);
		int surface = surface();
		this.game.getServer().runOnServer(s -> {
			for (int x = 15; x <= 17; x += 2) {
				SimHost.active().tell(Action.placeGhost(surface, proto("stone-wall"), (this.ox + x) * 256 + 128, (this.oz + 9) * 256 + 128, 0, plain(), 0));
			}
		});
		until("a robot builds in an ordinary world", 60, () -> at(15, 9) != null && is(block(15, 0, 9), Throughput.PART));
		check(at(17, 9) == null, "not where a block stands");
		stand(20, 5, 16, 14, 0, 9);
		shot("robots");
		here("setblock " + at(block(17, 0, 9)) + " air");
		until("and there too once it is gone", 60, () -> at(17, 9) != null);
		Throughput.LOG.info("ORDINARY robots: all well");
	}

	/** The nether and the end: no sun, no level ground, no grass; a line that burns coal, and the way back. */
	private void elsewhere(Path file) {
		TestWorldSave save;
		int[] had = new int[2];
		String[] worlds = {"the_nether", "the_end"};
		this.ox = 20;
		this.oz = 20;
		this.y = 70;

		try (TestSingleplayerContext g = this.context.worldBuilder().create()) {
			this.game = g;
			save = g.getWorldSave();
			begin(file);

			for (int i = 0; i < 2; i++) {
				command("execute in minecraft:" + worlds[i] + " run teleport @a " + at(block(7, 0, -2)));
				this.context.waitTicks(60);
				here("fill " + at(block(-3, 0, -4)) + " " + at(block(14, 8, 10)) + " air");
				here("fill " + at(block(-3, -1, -4)) + " " + at(block(14, -1, 10)) + " " + (i == 0 ? "netherrack" : "end_stone"));
				here("fill " + at(block(0, -4, 0)) + " " + at(block(3, -3, 3)) + " iron_ore");
				command("execute in minecraft:" + worlds[i] + " run teleport @a " + at(block(7, 0, -2)));
				this.context.waitTicks(10);
				place("burner-mining-drill", 1, 1, EAST);
				put(1, 1, Layout.ROLE_FUEL, "coal", 5);

				for (int x = 3; x < 8; x++) {
					place("transport-belt", x, 1, EAST);
				}

				place("burner-inserter", 8, 1, EASTWARD);
				put(8, 1, Layout.ROLE_FUEL, "coal", 2);
				place("stone-furnace", 9, 1, 0);
				put(9, 1, Layout.ROLE_FUEL, "coal", 10);
				place("burner-inserter", 11, 1, EASTWARD);
				put(11, 1, Layout.ROLE_FUEL, "coal", 2);
				place("iron-chest", 12, 1, 0);
				place("solar-panel", 4, 4, 0);
				place("medium-electric-pole", 7, 4, 0);
				place("inserter", 8, 4, 0);
				until("a line in " + worlds[i], 120, () -> inside(12, 1, "iron-plate") >= 2);
				had[i] = inside(12, 1, "iron-plate");
				int panel = at(4, 4).id();
				check(host(s -> SimHost.active().entity(panel).fact(Layout.FACT_NET_DEMAND, -1)) > 0, "somebody wants the sun's power in " + worlds[i]);
				check(host(s -> SimHost.active().entity(panel).fact(Layout.FACT_NET_SUPPLY, -1)) == 0, "there is no sun in " + worlds[i]);
				stand(7, 6, 10, 6.5, 0, 2);
				shot(worlds[i]);
			}

			// Both at once, and nobody near the first.
			check(host(s -> SimHost.active().protos().surfaces.stream().filter(x -> x.name().contains("@")).count()) == 2, "each world has a surface of its own");
			command("execute in minecraft:the_nether run teleport @a " + at(block(7, 0, -2)));
			this.context.waitTicks(40);
			check(inside(12, 1, "iron-plate") > had[0], "the nether worked on while nobody was there");
		}

		try (TestSingleplayerContext g = save.open()) {
			this.game = g;
			this.context.waitFor(mc -> mc.level != null && ThroughputClient.any() != null);
			check(is(block(12, 0, 1), Throughput.PART) && inside(12, 1, "iron-plate") > had[0], "and all is there again");
		}

		Throughput.LOG.info("ORDINARY the nether and the end: all well");
	}

	/** Lowest tile, height to stand on and unevenness of the flattest dry 14 by 8 tiles near a place. */
	private static int[] flattest(ServerLevel level, BlockPos near) {
		int[] best = {0, 0, 0, Integer.MAX_VALUE};
		int cx = near.getX() >> 4;
		int cz = near.getZ() >> 4;

		for (int z = cz - 8; z <= cz + 8; z++) {
			for (int x = cx - 8; x <= cx + 8; x++) {
				level.getChunk(x, z);
			}
		}

		for (int z = (cz - 7) * 16; z < (cz + 6) * 16; z += 4) {
			for (int x = (cx - 7) * 16; x < (cx + 6) * 16; x += 4) {
				int low = Integer.MAX_VALUE;
				int high = Integer.MIN_VALUE;
				boolean dry = true;

				for (int i = 0; i < 28 * 16 && dry && high - low < best[3]; i++) {
					int h = level.getHeight(Heightmap.Types.MOTION_BLOCKING, x + i % 28, z + i / 28);
					low = Math.min(low, h);
					high = Math.max(high, h);
					BlockState ground = level.getBlockState(new BlockPos(x + i % 28, h - 1, z + i / 28));
					// A drill on a field would not mine what is put below it.
					dry = ground.getFluidState().isEmpty() && !(ground.getBlock() instanceof FieldBlock);
				}

				if (dry && high - low < best[3]) {
					best = new int[] {Scale.tile(x), Scale.tile(z), high, high - low};
				}
			}
		}

		check(best[3] < 6, "no flat ground near");
		return best;
	}
}
