package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.CopySettings;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Part;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;

/**
 * Settings carried from one machine to others with key and mouse as a player has them, in {@code copying.tps}: a machine with a recipe,
 * three without, an arm, a chest that asks for things, a lamp and a pole, all in a row.
 */
public final class CopySettingsClientTest implements FabricClientGameTest {
	private static final int SOURCE = 0;
	private static final int ARM = 4;
	private static final int CHEST = 5;
	private static final int POLE = 7;
	/** The middle of each, in tiles from the west. */
	private static final double[] AT = {1.5, 5.5, 9.5, 13.5, 16.5, 18.5, 20.5, 22.5};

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
			command("throughput open " + Path.of("../../../src/test/resources/copying.tps").toAbsolutePath().normalize());
			command("execute as @a run throughput goto " + g.getServer().computeOnServer(s -> SimHost.active().protos().surfaces.getFirst().name()));
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null, 1200);
			command("execute as @a run attribute @s minecraft:gravity base set 0");
			command("gamerule minecraft:send_command_feedback false");
			context.runOnClient(mc -> mc.gui.hud.getChat().clearMessages(true));
			one();
			many();
			others();
			letGo();
			nothing();
		}
	}

	private void one() {
		int recipe = recipe(SOURCE);
		check(recipe >= 0 && recipe(1) != recipe, "only the first has the recipe");
		covered();
		at(0);
		this.context.getInput().holdKey(CopySettings.KEY);
		this.context.waitTicks(5);
		this.context.getInput().pressKey(o -> o.keyUse);
		this.context.waitTicks(5);
		check(this.context.computeOnClient(mc -> CopySettings.from() != null && CopySettings.from().entity().id() == SOURCE && mc.gui.screen() == null), "taken, and no menu opened");
		picture("taken");
		at(1);
		this.context.getInput().pressKey(o -> o.keyAttack);
		this.context.waitTicks(15);
		check(recipe(1) == recipe, "the second has it now");
		check(recipe(2) != recipe, "and the third has not");
		picture("given");
	}

	/** What lies in the slot is nobody's while the key is held, as behind a wire. */
	private void covered() {
		command("item replace entity @a hotbar.4 with throughput:item[throughput:sim_item=\"yard-pole\"] 5");
		this.context.getInput().pressKey(o -> o.keyHotbarSlots[4]);
		// On open ground north of them.
		look(9.5, -3.5, 0);
		check(this.context.computeOnClient(Interaction::ghost) != null, "a pole in hand has its shape");
		this.context.getInput().holdKey(CopySettings.KEY);
		this.context.waitTicks(5);
		check(this.context.computeOnClient(Interaction::ghost) == null, "and none while settings are carried");
		this.context.getInput().releaseKey(CopySettings.KEY);
		this.context.waitTicks(5);
		check(this.context.computeOnClient(Interaction::ghost) != null, "then it has again");
		this.context.getInput().holdKey(CopySettings.KEY);
		this.context.waitTicks(5);
		this.context.getInput().holdKey(o -> o.keyUse);
		this.context.waitTicks(5);
		this.context.getInput().releaseKey(CopySettings.KEY);
		this.context.waitTicks(20);
		check(this.context.computeOnClient(Interaction::ghost) != null && !machine(), "a button still down from copying builds nothing");
		this.context.getInput().releaseKey(o -> o.keyUse);
		this.context.waitTicks(5);
		command("clear @a");
	}

	/** With the button down, over two more; they stay where they are, though that button breaks things otherwise. */
	private void many() {
		int recipe = recipe(SOURCE);
		at(1);
		this.context.getInput().holdKey(o -> o.keyAttack);
		at(2);
		at(3);
		this.context.waitTicks(10);
		this.context.getInput().releaseKey(o -> o.keyAttack);
		check(recipe(2) == recipe && recipe(3) == recipe, "all that the crosshair went over");
		check(this.context.computeOnClient(mc -> CopySettings.given().size()) == 3, "the one that has got them twice is one machine");
		picture("many");
	}

	/** An arm takes what the machine needs, and the chest asks for as much as it uses up in half a minute. */
	private void others() {
		int blank = this.context.computeOnClient(mc -> ThroughputClient.sim().protos().itemId("plate-blank"));
		check(!listed().contains(blank) && asked().isEmpty(), "neither is set yet");

		for (int i : new int[] {ARM, CHEST}) {
			at(i);
			this.context.getInput().holdKey(o -> o.keyAttack);
			this.context.getInput().releaseKey(o -> o.keyAttack);

			if (i == ARM) {
				// The key goes up in the same tick as the button.
				this.context.getInput().releaseKey(CopySettings.KEY);
				this.context.waitTicks(15);
				check(machine(), "that click breaks nothing");
				this.context.getInput().holdKey(CopySettings.KEY);
			}

			this.context.waitTicks(15);
		}

		check(listed().equals(List.of(blank)), "the arm takes nothing but that: " + listed());
		// Two for each, in half a second at three quarters of the speed.
		check(asked().equals(List.of(blank + " x 90")), "the chest asks for it: " + asked());
		picture("others");
	}

	/** The key is let go of before the button: that breaks nothing, wherever it goes, and is the game's again once it has been up. */
	private void letGo() {
		at(2);
		this.context.getInput().holdKey(o -> o.keyAttack);
		this.context.waitTicks(5);
		this.context.getInput().releaseKey(CopySettings.KEY);
		this.context.waitTicks(20);
		check(machine(), "what was given to stands");
		at(3);
		this.context.waitTicks(20);
		check(machine(), "and so does the next one");
		this.context.getInput().releaseKey(o -> o.keyAttack);
		this.context.waitTicks(5);
		this.context.getInput().pressKey(o -> o.keyAttack);
		this.context.waitTicks(20);
		check(!machine(), "a new click breaks as ever");
		this.context.getInput().holdKey(CopySettings.KEY);
		this.context.waitTicks(5);
	}

	/** Whether the crosshair is on a machine. */
	private boolean machine() {
		return this.context.computeOnClient(mc -> mc.hitResult instanceof BlockHitResult hit && hit.getType() == HitResult.Type.BLOCK
				&& mc.level.getBlockState(hit.getBlockPos()).is(Throughput.PART));
	}

	/** What the arm is set to take. */
	private List<Integer> listed() {
		List<Integer> all = new ArrayList<>();

		for (EntityDetail.Inventory i : detail(ARM).inventories()) {
			for (EntityDetail.Slot slot : i.slots()) {
				if (slot.filter() >= 0) {
					all.add(slot.filter());
				}
			}
		}

		return all;
	}

	/** What the chest asks robots for. */
	private List<String> asked() {
		return detail(CHEST).part(Part.LOGISTIC_CHEST).sections().stream().flatMap(x -> x.filters.stream()).map(f -> f.item + " x " + f.min).toList();
	}

	private void nothing() {
		at(POLE);
		check(this.context.computeOnClient(mc -> CopySettings.takes()) != null, "it is known that nothing goes to a pole");
		picture("none");
		this.context.getInput().releaseKey(CopySettings.KEY);
		this.context.waitTicks(5);
		check(!this.context.computeOnClient(mc -> CopySettings.holding()), "the mouse is the game's again");
	}

	private int recipe(int id) {
		return detail(id).recipe();
	}

	/** Asked for until it has come, and once more after a while, as the first answer can be an old one. */
	private EntityDetail detail(int id) {
		this.context.waitFor(mc -> ThroughputClient.sim().detail(id) != null, 200);
		this.context.waitTicks(10);
		return this.context.computeOnClient(mc -> ThroughputClient.sim().detail(id));
	}

	private void check(boolean good, String what) {
		if (!good) {
			picture("wrong");
			throw new AssertionError(what);
		}
	}

	private void picture(String name) {
		this.context.waitTicks(5);
		this.context.takeScreenshot(TestScreenshotOptions.of("copying-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	/** Hovers south of one of them and looks at its foot. */
	private void at(int i) {
		look(AT[i], i < 4 ? 2.6 : 0.6, 0.6);
	}

	/** From two tiles south of there, in tiles, at a height in blocks. */
	private void look(double x, double z, double up) {
		command(String.format(Locale.ROOT, "execute as @a at @s anchored eyes run teleport @s %.2f %.2f %.2f facing %.3f %.3f %.3f", Scale.blocks(x), Surfaces.PART_Y + 2.6,
				Scale.blocks(z + 1.7), Scale.blocks(x), Surfaces.PART_Y + up, Scale.blocks(z)));
		this.context.waitTicks(10);
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}
}
