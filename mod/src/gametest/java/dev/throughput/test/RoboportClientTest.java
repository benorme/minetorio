package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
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
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;

/**
 * Puts robots and repair kits into a roboport that was only just built, and takes them out again, with the mouse as a player does:
 * in survival and in creative. A new one has nothing in it, and shows its places all the same.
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
