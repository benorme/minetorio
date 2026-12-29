package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.Placing;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.Wiring;
import dev.throughput.nat.Layout;
import dev.throughput.nat.WirePlaces;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import org.jspecify.annotations.Nullable;

/**
 * Wires by hand, with keys and clicks as a player has them, in {@code wires.tps}: a row of circuit devices three tiles apart, each wired in
 * red to the one before it, two poles south of it and a chest far off.
 */
public final class WiresClientTest implements FabricClientGameTest {
	private static final int RECKONER = 1;
	private static final int JUDGE = 2;
	private static final int SWITCH = 5;
	private static final int WEST_POLE = 7;
	private static final int EAST_POLE = 8;
	private static final int CHEST = 9;

	private ClientGameTestContext context;
	private TestSingleplayerContext game;

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			command("gamemode creative @a");
			command("time set noon");
			command("throughput open " + Path.of("../../../src/test/resources/wires.tps").toAbsolutePath().normalize());
			command("execute as @a run throughput goto " + g.getServer().computeOnServer(s -> SimHost.active().protos().surfaces.getFirst().name()));
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null, 1200);
			// To stay where it is put: the game ends a flight that begins on the ground.
			command("execute as @a run attribute @s minecraft:gravity base set 0");
			// What the mod says to a new world would lie over the pictures.
			command("gamerule minecraft:send_command_feedback false");
			context.runOnClient(mc -> mc.gui.hud.getChat().clearMessages(true));
			sideBySide();
			lays();
			cuts();
			refuses();
			sides();
			away();
			covers();
			circuit();
		}
	}

	/** Copper, red and green between two of every kind of pole, from ten blocks away and from right below. */
	private void sideBySide() {
		three("small", 3.5, -9.5, 6);
		three("medium", 17.5, -9.5, 8);
		three("big", 5, -23, 12);
		three("substation", 21, -23, 5);
		// Along the other way: north to south.
		stand(15.5, -12.5, 0, 20.5, -12.5, 8);
		picture("three-across");
	}

	private void three(String name, double x, double z, double up) {
		stand(x, z + 5, 0, x, z, up);
		picture("three-" + name);
		stand(x + 0.5, z + 0.3, 0, x - 1, z, up);
		picture("three-" + name + "-below");
	}

	/** On the ground, looking up at something; places in tiles and heights in blocks. */
	private void stand(double x, double z, double y, double toX, double toZ, double up) {
		command(String.format(Locale.ROOT, "execute as @a at @s anchored eyes run teleport @s %.2f %.2f %.2f facing %.3f %.3f %.3f", Scale.blocks(x), Surfaces.PART_Y + y,
				Scale.blocks(z), Scale.blocks(toX), Surfaces.PART_Y + up, Scale.blocks(toZ)));
		this.context.waitTicks(20);
	}

	private void begun(String when, boolean want) {
		check(this.context.computeOnClient(mc -> Wiring.from() != null) == want, when);
	}

	/** Out of the front of one combinator into the back of the next. */
	private void lays() {
		press();
		is("the first wire", Wiring.Kind.COPPER);
		press();
		press();
		is("two further", Wiring.Kind.GREEN);
		at(3.5, 0.5);
		does("nothing chosen yet", Wiring.Deed.BEGIN);
		click();
		check(this.context.computeOnClient(mc -> Wiring.from() != null && Wiring.from().entity().id() == RECKONER && Wiring.from().side() == 1), "the wire begins at the output");
		at(6.5, 1.5);
		does("the other end", Wiring.Deed.LAY);
		picture("laying");
		wired("before the second click", Layout.WIRE_GREEN, RECKONER, 1, JUDGE, 0, Layout.WIRING_FREE);
		click();
		wired("after it", Layout.WIRE_GREEN, RECKONER, 1, JUDGE, 0, Layout.WIRING_THERE);
		wired("and nowhere else", Layout.WIRE_GREEN, RECKONER, 0, JUDGE, 0, Layout.WIRING_FREE);
		does("where it goes on from", Wiring.Deed.SAME);
		click();
		begun("the same end again changes nothing", true);
		this.context.getInput().pressKey(o -> o.keyDrop);
		this.context.waitTicks(3);
		begun("Q lets go of the end", false);
		is("and not of the wire", Wiring.Kind.GREEN);
		at(5, 1.2);
		picture("laid");
	}

	/** The same two ends again. */
	private void cuts() {
		at(6.5, 1.5);
		click();
		at(3.5, 0.5);
		does("a wire that is there", Wiring.Deed.CUT);
		picture("cutting");
		click();
		wired("cut", Layout.WIRE_GREEN, RECKONER, 1, JUDGE, 0, Layout.WIRING_FREE);
		begun("a cut wire is let go of", false);
	}

	private void refuses() {
		at(3.5, 0.5);
		does("from here", Wiring.Deed.BEGIN);
		click();
		at(25.5, 0.5);
		does("22 tiles on", Wiring.Deed.TOO_FAR);
		picture("far");
		click();
		wired("too far", Layout.WIRE_GREEN, RECKONER, 1, CHEST, 0, Layout.WIRING_FAR);
		begun("too far, and still in hand", true);
		// Empty ground.
		at(22.5, 6.5);
		click();
		begun("a click on the ground changes nothing", true);

		// Q lets go of the end and then of the wire, and nothing falls to the ground.
		for (int i = 0; i < 2; i++) {
			this.context.getInput().pressKey(o -> o.keyDrop);
			this.context.waitTicks(3);
		}

		is("put away", null);
	}

	/** Copper at a switch: which half one clicks. A lamp takes none. */
	private void sides() {
		press();
		is("the kind used last", Wiring.Kind.GREEN);
		press();
		is("round again", Wiring.Kind.COPPER);
		at(12.5, 0.5);
		does("copper at a lamp", Wiring.Deed.REFUSED);

		for (int side = 0; side < 2; side++) {
			before(15.4 + side * 1.2, 1.9);
			int there = side;
			does("copper at a switch", Wiring.Deed.BEGIN);
			check(this.context.computeOnClient(mc -> Wiring.place().side() == there), "the half " + side + " of the switch");
		}

		picture("switch");
	}

	/** Another slot, and the wire is gone. */
	private void away() {
		this.context.getInput().pressKey(o -> o.keyHotbarSlots[4]);
		this.context.waitTicks(3);
		is("another slot", null);
	}

	/** A wire in hand lies over a pole in the same slot: nothing is shown, turned or built of that until the wire is gone. */
	private void covers() {
		command("item replace entity @a hotbar.4 with throughput:item[throughput:sim_item=\"yard-pole\"] 5");
		this.context.waitTicks(5);
		// Between the two poles, where another may stand, and seen from beside it, as nothing is built where one is oneself.
		before(15.5, 5.5);
		check(ghost() != null && ghost().clear() && supplied() > 0, "a pole in hand could be built there, and what others supply is shown");
		picture("pole-in-hand");
		press();
		check(ghost() == null && supplied() == 0, "with a wire in hand neither is");
		picture("over-a-pole");
		click();
		check(this.context.computeOnClient(mc -> {
			ThroughputClient.View v = ThroughputClient.view(mc.level);
			return v.statics().peekAt(v.surface(), 15, 5) == null;
		}), "and a click builds none");
		this.context.getInput().pressKey(o -> o.keyDrop);
		this.context.waitTicks(3);
		is("Q puts the wire away", null);
		check(poles() == 5, "and drops nothing");
		check(ghost() != null && ghost().clear() && supplied() > 0, "the pole is in hand again");

		// The key that picks: what is picked is in the hand, and no wire before it.
		press();
		command("clear @a");
		at(13.5, 4.5);
		check(this.context.computeOnClient(mc -> Wiring.kind() != null && mc.player.getMainHandItem().isEmpty()), "a wire in hand, and nothing behind it");
		this.context.getInput().pressKey(o -> o.keyPickItem);
		this.context.waitTicks(15);
		is("what is picked takes the wire's place", null);
		check(this.context.computeOnClient(mc -> "yard-pole".equals(mc.player.getMainHandItem().get(Throughput.SIM_ITEM))), "and is in the hand");
		command("clear @a");
		this.context.waitTicks(5);
	}

	private Placing.@Nullable Ghost ghost() {
		return this.context.computeOnClient(Interaction::ghost);
	}

	/** Tiles shown as supplied by the poles that stand. */
	private int supplied() {
		this.context.waitTicks(4);
		this.context.waitFor(mc -> Interaction.settled());
		return this.context.computeOnClient(mc -> Interaction.areas()[Layout.AREA_POWER]);
	}

	private int poles() {
		return this.context.computeOnClient(mc -> mc.player.getInventory().getItem(4).getCount());
	}

	/** All of it as a player would: the poles on both sides of the switch, and a green wire on past what stands between. */
	private void circuit() {
		press();
		is("copper again", Wiring.Kind.COPPER);
		before(13.5, 4.5);
		click();
		before(15.4, 1.9);
		does("the switch's left", Wiring.Deed.LAY);
		picture("copper");
		click();
		wired("copper on the left", Layout.WIRE_COPPER, WEST_POLE, 0, SWITCH, 0, Layout.WIRING_THERE);
		begun("copper ends at a switch", false);
		before(18.5, 4.5);
		click();
		before(16.6, 1.9);
		click();
		wired("copper on the right", Layout.WIRE_COPPER, EAST_POLE, 0, SWITCH, 1, Layout.WIRING_THERE);
		press();
		press();
		is("green", Wiring.Kind.GREEN);

		for (double[] end : new double[][] {{3.5, 0.5}, {6.5, 1.5}}) {
			at(end[0], end[1]);
			click();
		}

		wired("green as well", Layout.WIRE_GREEN, RECKONER, 1, JUDGE, 0, Layout.WIRING_THERE);
		this.context.getInput().pressKey(o -> o.keyDrop);
		this.context.waitTicks(3);
		this.context.getInput().pressKey(o -> o.keyDrop);
		// From the north, with the poles behind it all.
		stand(10.5, -4.5, 4.5, 11.5, 1, 1.5);
		picture("finished");
	}

	private void press() {
		this.context.getInput().pressKey(Wiring.KEY);
		this.context.waitTicks(3);
	}

	private void click() {
		this.context.getInput().pressKey(o -> o.keyUse);
		this.context.waitTicks(15);
	}

	private void is(String when, Wiring.Kind want) {
		Wiring.Kind got = this.context.computeOnClient(mc -> Wiring.kind());
		check(got == want, when + ": in the hand is " + got + ", not " + want);
	}

	private void does(String when, Wiring.Deed want) {
		Wiring.Deed got = this.context.computeOnClient(mc -> Wiring.deed());
		check(got == want, when + ": a click would be " + got + ", not " + want + "; pointing at " + this.context.computeOnClient(mc -> Wiring.at()));
	}

	/** What the server says of two ends. */
	private void wired(String when, int kind, int a, int sideA, int b, int sideB, int want) {
		int got = this.game.getServer().computeOnServer(s -> {
			WirePlaces p = SimHost.active().wiring(kind, a, b);
			return p.side(sideB).from(sideA);
		});
		check(got == want, when + ": expected " + want + ", got " + got);
	}

	private void check(boolean good, String what) {
		if (!good) {
			picture("wrong");
			throw new AssertionError(what);
		}
	}

	private void picture(String name) {
		this.context.waitTicks(5);
		this.context.takeScreenshot(TestScreenshotOptions.of("wires-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	/** Hovers over a place, in tiles, and looks at what is low there. */
	private void at(double x, double z) {
		look(x, z, 2.4, 0.6, 1);
	}

	/** Stands south of something tall and looks at its foot. */
	private void before(double x, double z) {
		look(x, z, 0.5, 2.5, 0.2);
	}

	private void look(double x, double z, double up, double south, double height) {
		command(String.format(Locale.ROOT, "execute as @a at @s anchored eyes run teleport @s %.2f %.2f %.2f facing %.3f %.3f %.3f", Scale.blocks(x), Surfaces.PART_Y + up,
				Scale.blocks(z) + south, Scale.blocks(x), Surfaces.PART_Y + height, Scale.blocks(z)));
		this.context.waitTicks(10);
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}
}
