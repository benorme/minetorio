package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.PlacePayload;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.function.Supplier;
import java.util.stream.IntStream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.TestInput;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.client.input.MouseButtonInfo;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.BlockTags;
import net.minecraft.util.LightCoordsUtil;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.levelgen.Heightmap;

/**
 * Puts robots and repair kits into a roboport that was only just built, and takes them out again, with the mouse as a player does:
 * in survival and in creative. A new one has nothing in it, and shows its places all the same. And lets robots go in a land with hills.
 */
public final class RoboportClientTest implements FabricClientGameTest {
	private static final String ROBOT = "zz-porter";
	/** Where in the menu the first two places of the bar are. */
	private static final int BAR = 27;

	private static final int OWN_FORCE = 255;
	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private TestInput input;
	private int port;
	/** How often one was seen that waits at the roboport's door. */
	private int atDoors;
	/** How many were let go for machines at the height that is drawn. */
	private int looked;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private void same(String what, Object want, Supplier<Object> got) {
		for (int i = 0; i < 100 && !want.equals(got.get()); i++) {
			this.context.waitTick();
		}

		check(want.equals(got.get()), what + ": expected " + want + ", got " + got.get());
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private void shot(String name) {
		this.input.setCursorPos(2, 2);
		this.context.waitTicks(3);
		this.context.takeScreenshot(TestScreenshotOptions.of("roboport-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		this.input = context.getInput();
		// Without this nothing is drawn of it, and nothing that is looked at below would say anything.
		context.runOnClient(mc -> DynamicRenderer.INSTANCE.drawsAsRobot(ROBOT));
		String world = Path.of("../../../src/test/resources/robots.tps").toAbsolutePath().normalize().toString();

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			command("throughput open " + world);
			command("execute as @a run throughput goto surface-0");
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);

			for (String mode : List.of("survival", "creative")) {
				command("gamemode creative @a");
				// Out of reach of the one that stands in that world.
				built(120, 6);
				command("gamemode " + mode + " @a");
				empty(mode);
				robots(mode);
				kits();
				this.input.pressKey(InputConstants.KEY_ESCAPE);
				context.waitFor(mc -> mc.gui.screen() == null);
				letGo(mode);
				Throughput.LOG.info("ROBOPORT in {}: all well", mode);
			}
		}

		hills(world);
	}

	// ---- in one of the game's own worlds ----

	/** Robots let go in a land with hills, from ground lower and higher than the roboport stands on and over water: each flies home. */
	private void hills(String rules) {
		try (TestSingleplayerContext g = this.context.worldBuilder().setUseConsistentSettings(false).adjustSettings(w -> w.setSeed("throughput")).create()) {
			this.game = g;
			command("time set noon");
			command("difficulty peaceful");
			command("gamemode creative @a");
			command("throughput start " + rules);
			this.context.waitFor(mc -> ThroughputClient.any() != null);
			// The lowest and the highest ground about, and what is one block above and below most of it.
			int[][] spots = this.game.getServer().computeOnServer(s -> spots(s.overworld(), player(s.getPlayerList().getPlayers()).blockPosition()));
			int[] home = spots[0];
			command("clear @a");
			command("item replace entity @a hotbar.0 with throughput:item[throughput:sim_item=\"" + ROBOT + "\"] 20");
			this.context.runOnClient(mc -> mc.player.getInventory().setSelectedSlot(0));
			command("gamemode survival @a");
			down(home);
			check(!this.context.computeOnClient(mc -> Interaction.ghost(mc).clear()), "the outline tells that no robot can fly where nothing stands");
			this.input.pressKey(o -> o.keyUse);
			same("and a click says why", "No robot can fly here before something of your factory stands in this world", this::message);
			same("and keeps the robot", 20, () -> inBar(0));

			// One waits in the air by a chest higher up, until there is a roboport.
			int[] by = spots[spots.length - 1];
			stands("crate", by[0] + 2, by[1], by[2]);
			down(by);
			letGo(1, by[1], "by a chest, with no roboport anywhere");
			this.context.waitTicks(40);
			// Beside where the roboport comes there is level ground for what gives it power: without any it is in no network.
			command(String.format(Locale.ROOT, "fill %d %d %d %d %d %d minecraft:air", home[0] + 4, home[1], home[2] - 4, home[0] + 20, home[1] + 9, home[2] + 5));
			command(String.format(Locale.ROOT, "fill %d %d %d %d %d %d minecraft:dirt", home[0] + 4, home[1] - 1, home[2] - 4, home[0] + 20, home[1] - 1, home[2] + 5));
			this.port = stands("zz-nest", home[0], home[1], home[2]);
			stands("mast", home[0] + 4, home[1], home[2]);
			stands("sunplate", home[0] + 8, home[1], home[2]);
			home(1, "where it waited");

			int n = 1;

			for (int i = 1; i < spots.length; i++) {
				down(spots[i]);
				String where = spots[i][1] - home[1] + " blocks above the roboport's ground";
				BlockPos under = new BlockPos(spots[i][0], home[1], spots[i][2]);
				check(spots[i][1] <= home[1] || this.context.computeOnClient(mc -> LightCoordsUtil.getLightCoords(mc.level, under)) == 0, "in the hill it is dark " + where);
				letGo(++n, home[1], where);
				home(n, where);

				// NOT PROVEN HERE, FOR IT IS NOT SO YET: that robots are seen whatever height one stands at. What moves is drawn only for the
				// height with machines that is nearest to the player's feet. There are two here, the chest's and the roboport's, so from the
				// chest's height the roboport's robots are not seen. One block up at the same place they are.
				if (shown() != home[1]) {
					command(String.format(Locale.ROOT, "setblock %d %d %d minecraft:dirt", spots[i][0], home[1] - 1, spots[i][2]));
					down(new int[] {spots[i][0], home[1], spots[i][2]});
					letGo(++n, home[1], "from a block there, at the roboport's height");
					home(n, "from a block there, at the roboport's height");
				}
			}

			// A pool of two blocks in the ground beside the last place.
			int[] last = spots[1];
			command(String.format(Locale.ROOT, "fill %d %d %d %d %d %d minecraft:water", last[0] + 2, last[1] - 1, last[2], last[0] + 3, last[1] - 1, last[2]));
			command(String.format(Locale.ROOT, "execute as @a in minecraft:overworld anchored eyes run teleport @s %.1f %d %.1f facing %.1f %.1f %.1f", last[0] + 0.5, last[1],
					last[2] + 0.5, last[0] + 3.0, last[1] - 0.1, last[2] + 0.5));
			this.context.waitTicks(5);
			check(this.context.computeOnClient(mc -> !mc.level.getFluidState(new BlockPos(last[0] + 2, last[1] - 1, last[2])).isEmpty()), "there is water");
			letGo(++n, home[1], "over water");
			home(n, "over water");
			shot("hills");
			Throughput.LOG.info("ROBOPORT seen {} times at the door", this.atDoors);
			check(this.atDoors > 0, "they wait at the door");
			check(this.looked >= 5, "only " + this.looked + " were let go at the height that is drawn");
			check(this.game.getServer().computeOnServer(s -> Surfaces.in(s.overworld()).size()) == 2, "and no level was opened for any of them");
			Throughput.LOG.info("ROBOPORT in a land with hills: all well");
		}
	}

	/** Stands on a block and looks at it. */
	private void down(int[] at) {
		command(String.format(Locale.ROOT, "execute as @a in minecraft:overworld run teleport @s %.1f %d %.1f 0 90", at[0] + 0.5, at[1], at[2] + 0.5));
		this.context.waitTicks(10);
		this.game.getConnection().waitForChunksRender();
		this.context.waitFor(mc -> Interaction.ghost(mc) != null, 200);
	}

	/** A thing by its name, put up in creative from eight blocks beside it, by the block of its middle. */
	private int stands(String name, int x, int y, int z) {
		command("gamemode creative @a");
		command(String.format(Locale.ROOT, "execute as @a in minecraft:overworld run teleport @s %d %d %d", x + 8, y + 3, z));
		this.context.waitTicks(5);
		int tx = Scale.tile(x);
		int tz = Scale.tile(z);
		this.game.getServer().runOnServer(s -> {
			Protos p = SimHost.active().protos();
			int proto = IntStream.range(0, p.entities.size()).filter(i -> p.entity(i).name().equals(name)).findFirst().orElseThrow();
			int half = p.entity(proto).w() % 2 * 128;
			SimHost.active().place(player(s.getPlayerList().getPlayers()), new PlacePayload(y, proto, tx * 256 + half, tz * 256 + half, (byte) 0, (byte) p.baseQuality));
		});
		Supplier<Object> id = () -> this.game.getServer().computeOnServer(s -> Surfaces.in(s.overworld()).stream().filter(h -> h.y() == y)
				.map(h -> SimHost.active().at(h.surface(), tx, tz)).filter(e -> e != null).findFirst().map(ChunkData.Entity::id).orElse(-1));
		same(name + " stands there", false, () -> id.get().equals(-1));
		command("gamemode survival @a");
		return (int) id.get();
	}

	/** The height of the machines whose moving parts are drawn: the one nearest to the player's feet, and no other yet. */
	private int shown() {
		return this.context.computeOnClient(mc -> ThroughputClient.view(mc.level).y());
	}

	/** One click, and the {@code n}th robot is out of the hand. It flies to machines at the height {@code floor}. */
	private void letGo(int n, int floor, String where) {
		check(this.context.computeOnClient(mc -> Interaction.ghost(mc) != null && Interaction.ghost(mc).clear()), "an outline " + where);
		this.input.pressKey(o -> o.keyUse);
		same("it leaves the hand " + where, 20 - n, () -> inBar(0));

		// It rises over what stands higher than the machines' ground, and has its colours there too: it is noon.
		int seen = 0;

		for (int i = 0; i < 30; i++) {
			this.context.waitTick();
			int[] now = this.context.computeOnClient(mc -> DynamicRenderer.INSTANCE.robotCounts());
			seen += now[0];
			check(now[3] == 0, "light falls on a robot let go " + where);
		}

		int shown = shown();
		check(shown != floor || seen > 0, "a robot let go is seen " + where);
		this.looked += shown == floor ? 1 : 0;
		Throughput.LOG.info("ROBOPORT let go {}: drawn in {} of 30 pictures, never black; it flies over machines at height {}, drawn is what moves at {}", where, seen, floor, shown);
	}

	/** So many robots are home some time after. */
	private void home(int n, String where) {
		// The sim keeps real time, the test does not.
		for (int i = 0; i < 600 && !holds(Layout.ROLE_ROBOTS).startsWith(ROBOT + ":" + n + " "); i++) {
			this.context.waitTicks(2);
			int[] now = this.context.computeOnClient(mc -> DynamicRenderer.INSTANCE.robotsAtDoors());
			this.atDoors += now[0];
			check(now[0] == now[1], "one that waits at the door sinks meanwhile " + where);

			try {
				Thread.sleep(80);
			} catch (InterruptedException e) {
				throw new AssertionError(e);
			}
		}

		check(holds(Layout.ROLE_ROBOTS).startsWith(ROBOT + ":" + n + " "), "it flies home from " + where + ": " + holds(Layout.ROLE_ROBOTS));
		Throughput.LOG.info("ROBOPORT a robot let go {} is home", where);
	}

	/** The line over the bar that says why something was not done. */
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

	/** Where a roboport can stand, and then open ground one block higher, one lower, the highest and the lowest about: x, the height above the ground, z. */
	private static int[][] spots(ServerLevel level, BlockPos near) {
		int cx = near.getX() >> 4;
		int cz = near.getZ() >> 4;
		int[] home = null;

		for (int i = 0; i < 17 * 17; i++) {
			level.getChunk(cx - 8 + i % 17, cz - 8 + i / 17);
		}

		for (int r = 0; r < 96 && home == null; r += 2) {
			for (int i = 0; i < (r + 1) * (r + 1) && home == null; i++) {
				int x = (near.getX() - r + i % (r + 1) * 2) & ~1;
				int z = (near.getZ() - r + i / (r + 1) * 2) & ~1;
				int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING, x, z);
				boolean flat = true;

				for (int j = 0; j < 144 && flat; j++) {
					flat = open(level, x - 6 + j % 12, z - 6 + j / 12) == y;
				}

				home = flat ? new int[] {x, y, z} : null;
			}
		}

		check(home != null, "no flat ground near");
		int[][] all = {home, null, null, home, home};

		for (int i = 0; i < 97 * 97; i++) {
			int x = home[0] - 48 + i % 97;
			int z = home[2] - 48 + i / 97;
			int y = open(level, x, z);

			// The highest hill that robots still fly over: they keep 10 blocks above the machines, whatever is there. NOT SO YET that they rise
			// over a higher one. They go through it, and in there it is dark and nobody sees them.
			if (y > all[3][1] && y < home[1] + 9 && (Math.abs(x - home[0]) >= 26 || Math.abs(z - home[2]) >= 12)) {
				all[3] = new int[] {x, y, z};
			}

			// Not under the roboport, and level all round, so that a pool stays one.
			for (int j = 0; j < 25 && y > 0; j++) {
				y = open(level, x - 1 + j % 5, z - 2 + j / 5) == y ? y : 0;
			}

			if (y <= 0 || Math.abs(x - home[0]) < 26 && Math.abs(z - home[2]) < 12) {
				continue;
			}

			int[] at = {x, y, z};
			all[1] = y == home[1] + 1 ? at : all[1];
			all[2] = y == home[1] - 1 ? at : all[2];
			all[4] = y < all[4][1] ? at : all[4];
		}

		Throughput.LOG.info("ROBOPORT the ground about: {}", Arrays.deepToString(all));
		int[][] found = Arrays.stream(all).filter(a -> a != null).distinct().toArray(int[][]::new);
		check(all[3][1] > home[1] + 1 && found.length >= 4, "no hills near: " + Arrays.deepToString(all));
		return found;
	}

	/** The height above ground one can stand on with nothing over it, or 0: no water, no tree, no bush. */
	private static int open(ServerLevel level, int x, int z) {
		int y = level.getHeight(Heightmap.Types.MOTION_BLOCKING, x, z);
		BlockPos at = new BlockPos(x, y - 1, z);
		return level.getBlockState(at).isCollisionShapeFullBlock(level, at) && !level.getBlockState(at).is(BlockTags.LEAVES) && !level.getBlockState(at).is(BlockTags.LOGS) ? y : 0;
	}

	// ---- what is looked at ----

	private void built(int tx, int tz) {
		this.game.getServer().runOnServer(s -> {
			ChunkData.Entity old = SimHost.active().at(0, tx, tz);

			if (old != null) {
				SimHost.active().tell(Action.mine(old.id()));
			}
		});
		same("nothing stands there", true, () -> this.game.getServer().computeOnServer(s -> SimHost.active().at(0, tx, tz) == null));
		this.game.getServer().runOnServer(s -> {
			Protos p = SimHost.active().protos();
			int proto = IntStream.range(0, p.entities.size()).filter(i -> p.entity(i).entityClass() == Layout.CLASS_ROBOPORT).findFirst().orElseThrow();
			// Where nobody has surveyed the land there are hills.
			int turf = IntStream.range(0, p.tiles.size()).filter(i -> p.tiles.get(i).name().equals("turf")).findFirst().orElseThrow();
			int[] laid = new int[Layout.CHUNK * Layout.CHUNK];
			Arrays.fill(laid, turf);

			for (int cx = (tx >> 5) - 1; cx <= (tx >> 5) + 1; cx++) {
				for (int cz = -1; cz <= 1; cz++) {
					SimHost.active().tell(Action.setTiles(0, cx, cz, laid));
				}
			}

			SimHost.active().tell(Action.build(0, proto, tx * 256, tz * 256, 0, p.baseQuality, OWN_FORCE));
		});
		same("it is built", true, () -> this.game.getServer().computeOnServer(s -> SimHost.active().at(0, tx, tz) != null));
		this.port = this.game.getServer().computeOnServer(s -> SimHost.active().at(0, tx, tz).id());
	}

	private static ServerPlayer player(List<ServerPlayer> all) {
		return all.getFirst();
	}

	/** Item and count of every place there is. */
	private String holds(int role) {
		EntityDetail.Inventory inv = SimHost.active().entity(this.port).inventory(role);
		StringBuilder all = new StringBuilder();

		for (EntityDetail.Slot s : inv.slots()) {
			all.append(all.isEmpty() ? "" : " ").append(s.count() == 0 ? "-" : SimHost.active().protos().item(s.item()).name() + ":" + s.count());
		}

		return all.toString();
	}

	private int inHand() {
		return this.context.computeOnClient(mc -> mc.player.containerMenu.getCarried().getCount());
	}

	private int inBar(int slot) {
		return this.game.getServer().computeOnServer(s -> player(s.getPlayerList().getPlayers()).getInventory().getItem(slot).getCount());
	}

	private int inBag() {
		return this.game.getServer().computeOnServer(s -> player(s.getPlayerList().getPlayers()).getInventory().getNonEquipmentItems().stream().mapToInt(ItemStack::getCount).sum());
	}

	// ---- what is done ----

	private double[] aim(double[] at, String what) {
		check(at != null, "not on the screen: " + what);
		double scale = this.context.computeOnClient(mc -> (double) mc.getWindow().getGuiScale());
		this.input.setCursorPos(at[0] * scale, at[1] * scale);
		this.context.waitTicks(2);
		return at;
	}

	private void click(int role, int index, int button, boolean shift) {
		press(aim(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).slotCentre(role, index)), "place " + index + " of " + SimHost.active().entity(this.port).inventory(role)), button, shift);
	}

	private void clickBar(int slot, boolean shift) {
		press(aim(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).playerSlotCentre(BAR + slot)), "the bar"), InputConstants.MOUSE_BUTTON_LEFT, shift);
	}

	/** The test framework's mouse never carries modifiers, so a click with Shift goes to the screen itself. */
	private void press(double[] at, int button, boolean shift) {
		if (shift) {
			this.context.runOnClient(mc -> {
				MouseButtonEvent e = new MouseButtonEvent(at[0], at[1], new MouseButtonInfo(button, InputConstants.MOD_SHIFT));
				mc.gui.screen().mouseClicked(e, false);
				mc.gui.screen().mouseReleased(e);
			});
		} else {
			this.input.pressMouse(button);
		}

		this.context.waitTicks(4);
	}

	private void empty(String mode) {
		EntityDetail d = SimHost.active().entity(this.port);
		Protos.EntityProto p = SimHost.active().protos().entity(d.entity().proto());
		command("clear @a");
		command("item replace entity @a hotbar.0 with throughput:item[throughput:sim_item=\"" + ROBOT + "\"] 20");
		command("item replace entity @a hotbar.1 with throughput:item[throughput:sim_item=\"" + SimHost.active().protos().item(0).name() + "\"] 5");
		command(String.format(Locale.ROOT, "execute as @a at @s anchored eyes run teleport @s %.2f 65 %.2f facing %.2f %.2f %.2f", Scale.blocks(d.entity().x() / 256.0),
				Scale.blocks(d.entity().z() / 256.0 + p.h() / 2.0 + 1), Scale.blocks(d.entity().x() / 256.0), Surfaces.PART_Y + 0.5, Scale.blocks(d.entity().z() / 256.0 + p.h() / 2.0 - 0.3)));
		this.context.waitTicks(5);
		this.game.getConnection().waitForChunksRender();
		same("it is what the cross is on", this.port, () -> this.context.computeOnClient(mc -> Interaction.target() == null ? "nothing, from " + mc.player.position() + " towards "
				+ mc.player.getLookAngle() + ", " + (mc.hitResult == null ? null : mc.hitResult.getType() + " at " + mc.hitResult.getLocation() + " " + mc.level.getBlockState(BlockPos.containing(mc.hitResult.getLocation())))
				: Interaction.target().entity().id()));
		this.input.pressKey(o -> o.keyUse);
		this.context.waitFor(mc -> mc.gui.screen() instanceof SimScreen s && s.getMenu().entity == this.port && ThroughputClient.sim().detail(this.port) != null, 200);
		this.context.waitTicks(4);
		shot(mode + "-new");
		same("places for robots", "- - - -", () -> holds(Layout.ROLE_ROBOTS));
		same("places for repair kits", "- -", () -> holds(Layout.ROLE_MAIN));

		for (int i = 0; i < 6; i++) {
			int role = i < 4 ? Layout.ROLE_ROBOTS : Layout.ROLE_MAIN;
			int index = i < 4 ? i : i - 4;
			check(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).slotCentre(role, index)) != null, "place " + index + " of role " + role + " is on the screen");
		}
	}

	private void robots(String mode) {
		clickBar(0, true);
		same("Shift-click docks them", ROBOT + ":20 - - -", () -> holds(Layout.ROLE_ROBOTS));
		same("none left behind", 0, () -> inBar(0));
		shot(mode + "-docked");
		click(Layout.ROLE_ROBOTS, 0, InputConstants.MOUSE_BUTTON_LEFT, false);
		same("a click takes them all", "- - - -", () -> holds(Layout.ROLE_ROBOTS));
		same("into the hand", 20, this::inHand);
		click(Layout.ROLE_ROBOTS, 2, InputConstants.MOUSE_BUTTON_LEFT, false);
		same("into any place", ROBOT + ":20 - - -", () -> holds(Layout.ROLE_ROBOTS));
		same("out of the hand", 0, this::inHand);
		click(Layout.ROLE_ROBOTS, 0, InputConstants.MOUSE_BUTTON_RIGHT, false);
		same("the other button takes half", 10, this::inHand);
		click(Layout.ROLE_ROBOTS, 3, InputConstants.MOUSE_BUTTON_RIGHT, false);
		same("and puts one", ROBOT + ":11 - - -", () -> holds(Layout.ROLE_ROBOTS));
		click(Layout.ROLE_MAIN, 0, InputConstants.MOUSE_BUTTON_LEFT, false);
		this.context.waitTicks(20);
		same("a robot is no repair kit", "- -", () -> holds(Layout.ROLE_MAIN));
		same("and comes back into the hand or the bag", 9, () -> inHand() + inBar(0));

		if (inHand() > 0) {
			clickBar(0, false);
		}

		click(Layout.ROLE_ROBOTS, 0, InputConstants.MOUSE_BUTTON_LEFT, true);
		same("Shift-click takes them out", "- - - -", () -> holds(Layout.ROLE_ROBOTS));
		same("into the bag, beside the kits", 25, this::inBag);
	}

	/** With robots in hand a click on the ground lets one go, and it flies into the roboport. */
	private void letGo(String mode) {
		command("clear @a");
		command("item replace entity @a hotbar.0 with throughput:item[throughput:sim_item=\"" + ROBOT + "\"] 20");
		EntityDetail d = SimHost.active().entity(this.port);
		double z = Scale.blocks(d.entity().z() / 256.0 + SimHost.active().protos().entity(d.entity().proto()).h() / 2.0);
		double x = Scale.blocks(d.entity().x() / 256.0);
		command(String.format(Locale.ROOT, "execute as @a at @s anchored eyes run teleport @s %.2f 65 %.2f facing %.2f 64 %.2f", x, z + 3, x, z + 5));
		this.context.waitTicks(5);
		this.context.waitFor(mc -> Interaction.ghost(mc) != null && Interaction.ghost(mc).clear(), 200);
		shot(mode + "-let-go");
		this.input.pressKey(o -> o.keyUse);
		same("one click, one robot", ROBOT + ":1 - - -", () -> holds(Layout.ROLE_ROBOTS));
		same("out of the hand", mode.equals("creative") ? 20 : 19, () -> inBar(0));
	}

	private void kits() {
		clickBar(1, true);
		same("Shift-click puts the kits where kits go", SimHost.active().protos().item(0).name() + ":5 -", () -> holds(Layout.ROLE_MAIN));
		same("and not to the robots", "- - - -", () -> holds(Layout.ROLE_ROBOTS));
		click(Layout.ROLE_MAIN, 0, InputConstants.MOUSE_BUTTON_LEFT, false);
		same("and a click takes them", 5, this::inHand);
		click(Layout.ROLE_ROBOTS, 0, InputConstants.MOUSE_BUTTON_LEFT, false);
		this.context.waitTicks(20);
		same("a kit is no robot", "- - - -", () -> holds(Layout.ROLE_ROBOTS));
	}
}
