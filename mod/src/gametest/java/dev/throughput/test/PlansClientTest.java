package dev.throughput.test;

import dev.throughput.client.Interaction;
import dev.throughput.client.PlanHand;
import dev.throughput.client.Plans;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.render.PlanMesh;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Planned;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.Blocks;
import org.jspecify.annotations.Nullable;

/**
 * What is planned, as a player sees it and works it by key and mouse, in {@code plans.tps}: a row of which all but a machine and a chest
 * was destroyed and is to be built again as it was.
 */
public final class PlansClientTest implements FabricClientGameTest {
	/** The middle of each, in tiles from the west, and how far south its south edge is. */
	private static final double[] MACHINE = {1.5, 3};
	private static final double[] ARM = {4.5, 1};
	private static final double[] LAMP = {8.5, 1};
	private static final double[] POLE = {10.5, 1};
	private static final double[] FAR_POLE = {14.5, 1};
	private static final double[] LAST_LAMP = {16.5, 1};
	private static final double[] STANDING = {19.5, 3};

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
			command("throughput open " + Path.of("../../../src/test/resources/plans.tps").toAbsolutePath().normalize());
			command("execute as @a run throughput goto " + g.getServer().computeOnServer(s -> SimHost.active().protos().surfaces.getFirst().name()));
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null, 1200);
			command("execute as @a run attribute @s minecraft:gravity base set 0");
			command("gamerule minecraft:send_command_feedback false");
			context.runOnClient(mc -> mc.gui.hud.getChat().clearMessages(true));
			seen();
			built();
			swept();
			fromTheBag();
			takenBack();
		}
	}

	private void seen() {
		look(9, 6, 0, 4.5);
		this.context.waitFor(mc -> Plans.settled() && PlanMesh.INSTANCE.drawn() > 0, 400);
		check(planned() == 6, "six are planned: " + planned());
		long asked = this.context.computeOnClient(mc -> Plans.questions());
		picture("all");
		this.context.waitTicks(40);
		check(this.context.computeOnClient(mc -> Plans.questions()) == asked, "nobody asks again while nothing changes");
	}

	/** One click on a machine, with nothing in hand. */
	private void built() {
		at(MACHINE);
		check(this.context.computeOnClient(mc -> PlanHand.aimed() != null), "the machine is pointed at");
		picture("aimed");
		this.context.getInput().pressKey(o -> o.keyUse);
		this.context.waitFor(mc -> entity(MACHINE) != null, 100);
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "no menu opened");
		check(planned() == 5, "it is no longer planned");
		EntityDetail d = detail(MACHINE);
		check(d.recipe() >= 0 && d.recipe() != detail(STANDING).recipe(), "it has the recipe that the lost one had: " + d.recipe());
		picture("built");
	}

	/** The button held down, over a lamp and two poles: their wires come with the second of each two. */
	private void swept() {
		at(LAMP);
		check(wires() == 0, "no wires yet");
		this.context.getInput().holdKey(o -> o.keyUse);
		at(POLE);
		at(FAR_POLE);
		this.context.getInput().releaseKey(o -> o.keyUse);
		this.context.waitFor(mc -> entity(LAMP) != null && entity(POLE) != null && entity(FAR_POLE) != null, 100);
		this.context.waitTicks(10);
		check(wires() == 3, "two green ones and a copper one: " + wires());
		picture("swept");
	}

	private void fromTheBag() {
		command("gamemode survival @a");
		command("clear @a");
		at(ARM);
		this.context.getInput().pressKey(o -> o.keyUse);
		this.context.waitTicks(20);
		check(!there(ARM) && planned() == 2, "there is nothing to build it from");
		picture("without");
		command("item replace entity @a inventory.5 with throughput:item[throughput:sim_item=\"zzzz-fast-inserter\"] 2");
		this.context.waitTicks(10);
		this.context.getInput().pressKey(o -> o.keyPickItem);
		this.context.waitTicks(15);
		check(this.context.computeOnClient(mc -> mc.player.getMainHandItem().getCount()) == 2, "the pick key brings it into the hand");
		check(this.context.computeOnClient(Interaction::ghost) == null, "what is in hand has no shape of its own where it is planned already");
		this.context.getInput().pressKey(o -> o.keyUse);
		this.context.waitFor(mc -> entity(ARM) != null, 100);
		this.context.waitTicks(10);
		check(this.context.computeOnClient(mc -> mc.player.getMainHandItem().getCount()) == 1, "one of them was used");
		command("gamemode creative @a");
	}

	/** The attack key takes the plan back, and digs nothing. */
	private void takenBack() {
		command("clear @a");
		at(LAST_LAMP);
		check(this.context.computeOnClient(mc -> PlanHand.aimed() != null), "the last one is pointed at");
		this.context.getInput().holdKey(o -> o.keyAttack);
		this.context.waitTicks(30);
		this.context.getInput().releaseKey(o -> o.keyAttack);
		this.context.waitTicks(10);
		check(planned() == 0 && !there(LAST_LAMP), "it is gone, and nothing was built");
		check(this.context.computeOnClient(mc -> !mc.level.getBlockState(new BlockPos(33, Surfaces.GROUND_Y, 1)).is(Blocks.AIR)), "the ground is still there");
		look(9, 6, 0, 4.5);
		picture("done");
	}

	private int planned() {
		this.context.waitTicks(5);
		this.context.waitFor(mc -> Plans.settled(), 200);
		return this.context.computeOnClient(mc -> {
			Planned p = ThroughputClient.sim().planned(0, 0, 0);
			return p.ghosts().length;
		});
	}

	/** Those with an end at the lamp or one of the poles. */
	private int wires() {
		return this.context.computeOnClient(mc -> {
			ThroughputClient.View view = ThroughputClient.view(mc.level);
			return (int) Arrays.stream(view.statics().chunk(0, 0, 0).wires()).filter(ChunkData.Wire::own).count();
		});
	}

	private boolean there(double[] at) {
		return this.context.computeOnClient(mc -> entity(at) != null);
	}

	/** What stands there now, or null. On the client's own thread. */
	private static ChunkData.@Nullable Entity entity(double[] at) {
		return ThroughputClient.view(Minecraft.getInstance().level).statics().at(0, (int) at[0], 0);
	}


	/** Asked for until it has come, and once more after a while, as the first answer can be an old one. */
	private EntityDetail detail(double[] at) {
		int id = this.context.computeOnClient(mc -> entity(at).id());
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
		this.context.takeScreenshot(TestScreenshotOptions.of("plans-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	/** Hovers south of one of them and looks at its foot. */
	private void at(double[] it) {
		look(it[0], it[1] - 0.4, 0.3, 1.7);
	}

	/** From so many tiles south of a place, in tiles, at a height in blocks. */
	private void look(double x, double z, double up, double from) {
		command(String.format(Locale.ROOT, "execute as @a at @s anchored eyes run teleport @s %.2f %.2f %.2f facing %.3f %.3f %.3f", Scale.blocks(x), Surfaces.PART_Y + 2.6,
				Scale.blocks(z + from), Scale.blocks(x), Surfaces.PART_Y + up, Scale.blocks(z)));
		this.context.waitTicks(10);
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}
}
