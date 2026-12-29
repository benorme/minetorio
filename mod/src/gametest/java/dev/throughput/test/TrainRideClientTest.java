package dev.throughput.test;

import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.Trains;
import dev.throughput.client.render.DynamicRenderer;
import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.SectionFrame;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Carriage;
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
import net.minecraft.client.CameraType;
import net.minecraft.client.Minecraft;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.phys.Vec3;

/**
 * An engine with two wagons on a closed loop, which stops at either side of it. Somebody falls
 * onto one, walks and crouches on its roof, walks against it from all sides, gets out of its inside,
 * rides it all the way round, and walks against it while it leaves.
 */
public final class TrainRideClientTest implements FabricClientGameTest {
	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	/** The wagon in the middle. */
	private int wagon = -1;
	private float top;
	/** Where the eye was over the wagon as drawn, picture by picture: to its own east and south, in blocks. */
	private volatile List<double[]> seen;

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

	private static SectionFrame.Carriage find(SectionFrame f, int wagon) {
		for (SectionFrame.Section s : f.sections) {
			for (int i = 0; i < s.count(Layout.KIND_CARRIAGES); i++) {
				if (wagon < 0 ? s.carriage(i).entity() != s.carriage(i).train() : s.carriage(i).entity() == wagon) {
					return s.carriage(i);
				}
			}
		}

		return null;
	}

	/** The wagon as the core has it, for whom the player is near enough. */
	private SectionFrame.Carriage wagon() {
		return this.context.computeOnClient(mc -> {
			SectionFrame f = Trains.near(ThroughputClient.view(mc.level));
			return f == null ? null : find(f, this.wagon);
		});
	}

	private Carriage.Place place() {
		SectionFrame.Carriage c = wagon();
		check(c != null, "the wagon is out of sight");
		return Trains.place(c, Surfaces.PART_Y, 0);
	}

	/** Somewhere over the wagon, in blocks in its own frame, looking along {@code turns} from its front. */
	private void put(double east, double up, double south, double turns) {
		Carriage.Place at = place();
		double yaw = Math.toDegrees(Math.atan2(at.sin(), at.cos())) + 180 + turns * 360;
		command(String.format(Locale.ROOT, "execute as @a at @s run teleport @s %.3f %.3f %.3f %.2f 20", at.x() + east * at.cos() - south * at.sin(), at.y() + up,
				at.z() + east * at.sin() + south * at.cos(), yaw));
		this.context.waitTicks(3);
	}

	/** East, up and south of the wagon's middle, in its own frame. */
	private double[] over() {
		Vec3 p = this.context.computeOnClient(mc -> mc.player.position());
		Carriage.Place at = place();
		double dx = p.x - at.x();
		double dz = p.z - at.z();
		return new double[] {dx * at.cos() + dz * at.sin(), p.y - at.y(), dz * at.cos() - dx * at.sin()};
	}

	private void stands(String what) {
		check(this.context.computeOnClient(mc -> mc.player.onGround()), what + ": on something solid, at " + java.util.Arrays.toString(over()));
		near(what + ": on the roof", this.top, over()[1], 0.001);
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("train-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		Path yard = Path.of("ride-rail.tps").toAbsolutePath();

		try (InputStream in = TrainRideClientTest.class.getResourceAsStream("/railway.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		LevelRenderEvents.COLLECT_SUBMITS.register(c -> look(Minecraft.getInstance()));

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			command("gamemode survival @a");
			command("throughput open " + yard);
			command("execute as @a run throughput goto surface-0");
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);
			command(String.format(Locale.ROOT, "execute as @a at @s run teleport @s %.1f %d %.1f", Scale.blocks(20), Surfaces.PART_Y + 12, Scale.blocks(10)));
			context.waitFor(mc -> Trains.near(ThroughputClient.view(mc.level)) != null && find(Trains.near(ThroughputClient.view(mc.level)), -1) != null, 200);
			this.wagon = wagon().entity();
			this.top = context.computeOnClient(mc -> Carriage.of(ThroughputClient.sim().entity(find(Trains.near(ThroughputClient.view(mc.level)), this.wagon).proto())).top());
			manual(true);
			context.waitTicks(10);
			context.waitFor(mc -> find(Trains.near(ThroughputClient.view(mc.level)), this.wagon).speed() == 0, 400);
			ground();
			line();
			List<String> wrong = new ArrayList<>();
			scene("standing", this::standing, wrong);
			scene("roof", this::roof, wrong);
			scene("side", this::side, wrong);
			scene("around", this::around, wrong);
			scene("inside", this::inside, wrong);
			scene("leaving", this::leaving, wrong);
			scene("between", this::between, wrong);
			scene("riding", this::riding, wrong);
			scene("jumping", this::jumping, wrong);
			scene("taken", this::taken, wrong);
			check(wrong.isEmpty(), String.join("; ", wrong));
		}
	}

	/** One scene; what is wrong in it does not keep the next ones from being played, for each stands somebody where it needs them. */
	private void scene(String name, Runnable played, List<String> wrong) {
		int middle = this.wagon;

		try {
			played.run();
			Throughput.LOG.info("TEST scene {}: right", name);
		} catch (AssertionError e) {
			Throughput.LOG.info("TEST scene {}: {}", name, e.getMessage());
			wrong.add(name + ": " + e.getMessage());
			shot("wrong-" + name);
		}

		this.wagon = middle;
		this.seen = null;
		this.context.getInput().releaseKey(o -> o.keyUp);
		this.context.getInput().releaseKey(o -> o.keyShift);

		if (!name.equals("taken")) {
			halt();
		}
	}

	/** The train stands, whatever the last scene left it doing. It rolls a long way, and is gone after rather than lost. */
	private void halt() {
		manual(true);
		this.context.waitTicks(3);

		for (int i = 0; i < 200 && wagon() != null && wagon().speed() != 0; i++) {
			if (Math.hypot(over()[0], over()[2]) > 12) {
				put(5, 0.1, 0, 0.75);
			}

			this.context.waitTicks(2);
		}
	}

	/** Firm ground on both sides of the track, for it leads over a lake here. */
	private void ground() {
		Carriage.Place at = place();
		int x = (int) at.x();
		int z = (int) at.z();
		int y = Surfaces.PART_Y - 1;
		command(String.format(Locale.ROOT, "execute as @a at @s run fill %d %d %d %d %d %d minecraft:stone replace #minecraft:replaceable", x - 32, y, z - 32, x + 32, y, z + 32));
		this.context.waitTicks(10);
	}

	/**
	 * The line leads through a hill, whose tunnel is too low for somebody on a roof. All of it is dug away before anything goes: a train
	 * does up to eight blocks a tick, and a server that has fallen behind digs too late.
	 */
	private void line() {
		int dug = this.game.getServer().computeOnServer(s -> {
			var level = s.getPlayerList().getPlayers().getFirst().level();
			int n = 0;

			for (int cx = -3; cx <= 3; cx++) {
				for (int cz = -3; cz <= 3; cz++) {
					for (ChunkData.Rail r : SimHost.active().chunk(0, cx, cz).data().rails) {
						int x = (int) Math.floor(Scale.blocks((r.ax() + r.bx()) / 512.0));
						int z = (int) Math.floor(Scale.blocks((r.az() + r.bz()) / 512.0));

						for (BlockPos p : BlockPos.betweenClosed(x - 5, Surfaces.PART_Y, z - 5, x + 5, Surfaces.PART_Y + 24, z + 5)) {
							var is = level.getBlockState(p);

							if (!is.isAir() && BuiltInRegistries.BLOCK.getKey(is.getBlock()).getNamespace().equals("minecraft")) {
								level.setBlock(p, Blocks.AIR.defaultBlockState(), 2);
								n++;
							}
						}
					}
				}
			}

			return n;
		});
		Throughput.LOG.info("TEST {} blocks dug away along the line", dug);
		check(dug > 0, "the line leads through a hill");
		this.context.waitTicks(40);
	}

	private void manual(boolean on) {
		int entity = this.wagon;
		this.context.runOnClient(mc -> ThroughputClient.sim().push(Action.setTrainManual(entity, on)));
	}

	// ---- scenes ----

	private void standing() {
		put(0.5, this.top + 7, 1, 0);
		this.context.waitTicks(40);
		stands("fallen onto it");
		shot("standing");
		this.context.waitTicks(60);
		stands("and still there");
		Vec3 here = this.context.computeOnClient(mc -> mc.player.position());
		Vec3 there = this.game.getServer().computeOnServer(s -> s.getPlayerList().getPlayers().getFirst().position());
		check(here.distanceTo(there) < 0.01, "the server has them there too: " + here + " and " + there);
	}

	private void roof() {
		put(0, this.top, 3, 0);
		this.context.getInput().holdKeyFor(o -> o.keyUp, 15);
		stands("walked along it");
		check(over()[2] < 1, "forwards, to " + over()[2]);
		// Crouching one gets to its edge and no further.
		put(0, this.top, 0, 0.25);
		this.context.getInput().holdKey(o -> o.keyShift);
		this.context.waitTicks(2);
		this.context.getInput().holdKeyFor(o -> o.keyUp, 80);
		stands("crouching at its edge");
		check(over()[0] > 1.7 && over()[0] < 2.35, "as far as it goes: " + over()[0]);
		shot("edge");
		this.context.getInput().releaseKey(o -> o.keyShift);
		this.context.getInput().holdKeyFor(o -> o.keyUp, 20);
		this.context.waitTicks(20);
		near("over the edge and down", 0, over()[1], 0.6);
	}

	private void side() {
		put(5, 0.1, 1, -0.25);
		this.context.getInput().holdKeyFor(o -> o.keyUp, 40);
		near("against its side", 2.3, over()[0], 0.01);
		shot("side");
	}

	/** Against the engine from every side that is free, straight on and aslant: nobody gets into it, or out on the other side. */
	private void around() {
		int middle = this.wagon;
		this.wagon = this.context.computeOnClient(mc -> find(Trains.near(ThroughputClient.view(mc.level)), middle).train());
		// East and south of its middle, which way one walks, in turns, and on which side one has to stay.
		double[][] from = {{5, -3, 0.75}, {5, 0, 0.75}, {5, 3, 0.75}, {5, 2, 0.875}, {5, -2, 0.625}, {-5, -3, 0.25}, {-5, 0, 0.25}, {-5, 3, 0.25}, {-5, 2, 0.125}, {-5, -2, 0.375},
			{0, -10, 0.5}, {1.5, -10, 0.5}, {-1.5, -10, 0.5}};

		for (double[] f : from) {
			String what = String.format(Locale.ROOT, "from %.1f, %.1f along %.3f", f[0], f[1], f[2]);
			put(f[0], 0.1, f[1], f[2]);
			this.context.getInput().holdKey(o -> o.keyUp);

			for (int i = 0; i < 50; i++) {
				this.context.waitTick();
				outside(what);
			}

			this.context.getInput().releaseKey(o -> o.keyUp);
			double[] at = over();
			Throughput.LOG.info("TEST against the engine {}: got to {}", what, java.util.Arrays.toString(at));
			check(f[1] == -10 ? at[2] < -5.4 && at[2] > -8 : at[0] * Math.signum(f[0]) > (f[2] % 0.25 == 0 ? 2.2 : 0), what + ": on this side of it, at " + java.util.Arrays.toString(at));
		}

		shot("engine");
		this.wagon = middle;
	}

	/** That whoever walks is not in any carriage of the train. */
	private void outside(String what) {
		String in = this.context.computeOnClient(mc -> {
			SectionFrame f = Trains.near(ThroughputClient.view(mc.level));
			Vec3 p = mc.player.position();

			for (SectionFrame.Section s : f == null ? new SectionFrame.Section[0] : f.sections) {
				for (int i = 0; i < s.count(Layout.KIND_CARRIAGES); i++) {
					// Where it is for the player at the end of their tick: the core's own last word is late when the server is.
					Carriage.Place at = Trains.at(s.carriage(i), ThroughputClient.view(mc.level));
					double dx = p.x - at.x();
					double dz = p.z - at.z();
					double east = Math.abs(dx * at.cos() + dz * at.sin());
					double south = Math.abs(dz * at.cos() - dx * at.sin());

					// Half a block into it is what a bend may push it over somebody before they are moved out.
					if (east < 1.5 && south < 5 && p.y - at.y() < 1) {
						return String.format(Locale.ROOT, "%.2f across and %.2f along in carriage %d", east, south, s.carriage(i).entity());
					}
				}
			}

			return null;
		});
		check(in == null, what + ": inside, " + in);
	}

	/** Beside a train that leaves, always walking against it. */
	private void leaving() {
		put(5, 0.1, 1, 0.75);
		this.context.getInput().holdKeyFor(o -> o.keyUp, 30);
		near("against its side", 2.3, over()[0], 0.01);
		manual(false);
		double fastest = 0;

		for (int i = 0; i < 160; i++) {
			this.context.getInput().holdKeyFor(o -> o.keyUp, 1);
			SectionFrame.Carriage c = this.context.computeOnClient(mc -> {
				SectionFrame f = Trains.near(ThroughputClient.view(mc.level));
				return f == null ? null : find(f, this.wagon);
			});

			if (c == null || Math.hypot(over()[0], over()[2]) > 25) {
				Throughput.LOG.info("TEST the train has left after {} ticks, {} a tick", i, fastest);
				break;
			}

			fastest = Math.max(fastest, Math.abs(c.speed()));
			outside("while it leaves, tick " + i);
		}

		check(fastest > 0, "it did leave");
		shot("left");
	}

	/** In the gap between two carriages when it leaves, and on the track before the next one: pushed along and off, and never run over. */
	private void between() {
		for (double side : new double[] {-1, 0.2, 1}) {
			halt();
			// Down onto the track, which is half a block high.
			put(side, 0.7, -7, 0.5);
			this.context.waitTicks(10);
			outside("before it leaves");
			manual(false);
			double[] at = over();

			for (int i = 0; i < 160 && Math.abs(over()[2]) < 25; i++) {
				this.context.waitTick();
				outside(String.format(Locale.ROOT, "between two at %.1f, tick %d", side, i));
				at = Math.abs(over()[2]) < 14 ? over() : at;
			}

			Throughput.LOG.info("TEST between two carriages at {}: pushed off to {}", side, java.util.Arrays.toString(at));
			check(Math.abs(at[0]) > 2.2, "off the track, and not taken along: " + java.util.Arrays.toString(at));
		}

		shot("between");
	}

	/** How many of our items a player has. */
	private int held() {
		return this.game.getServer().computeOnServer(s -> {
			int n = 0;
			var in = s.getPlayerList().getPlayers().getFirst().getInventory();

			for (int i = 0; i < in.getContainerSize(); i++) {
				n += in.getItem(i).get(Throughput.SIM_ITEM) == null ? 0 : in.getItem(i).getCount();
			}

			return n;
		});
	}

	/** What the wagon holds. */
	private int goods(int of) {
		return this.game.getServer().computeOnServer(s -> {
			EntityDetail d = SimHost.active().entity(of);
			return d == null ? -1 : d.inventories().stream().filter(i -> i.role() == Layout.ROLE_MAIN).flatMap(i -> i.slots().stream()).mapToInt(EntityDetail.Slot::count).sum();
		});
	}

	/** Beside it, looking at it. Where the train has stopped a signal may stand between: then a few steps on, or on the other side. */
	private boolean beside() {
		for (double side : new double[] {5, -5}) {
			for (double south : new double[] {0.5, -3, 3}) {
				put(side, 0.1, south, side > 0 ? 0.75 : 0.25);

				if (this.context.computeOnClient(mc -> Interaction.target() != null && Interaction.target().entity().id() == this.wagon)) {
					return true;
				}
			}
		}

		return false;
	}

	/** The wagon in the middle is taken away with the attack key, with what is in it, and the rest of the train stays. */
	private void taken() {
		// The rides have ended somewhere else, over the lake.
		ground();
		int middle = this.wagon;
		int engine = wagon().train();
		this.game.getServer().runOnServer(s -> SimHost.active().tell(Action.putStack(middle, Layout.ROLE_MAIN, Layout.ANY_SLOT, 0, SimHost.active().protos().baseQuality, 7)));
		check(beside(), "it is under the crosshair");
		int goods = goods(middle);
		check(goods >= 7, "there is something in it: " + goods);
		int before = held();
		// A knock is not enough in survival.
		this.context.getInput().holdKeyFor(o -> o.keyAttack, 4);
		this.context.waitTicks(10);
		check(goods(middle) == goods, "still there after a knock");
		this.context.getInput().holdKeyFor(o -> o.keyAttack, 16);
		this.context.waitTicks(10);
		check(goods(middle) < 0, "gone from the core");
		check(this.context.computeOnClient(mc -> find(Trains.near(ThroughputClient.view(mc.level)), middle)) == null, "and from sight");
		// The rules of this world, unlike the original's, name nothing that one gets for a wagon itself.
		near("what was in it is in hand", before + goods, held(), 0);
		check(goods(engine) >= -1 && this.game.getServer().computeOnServer(s -> SimHost.active().entity(engine)) != null, "the engine stays");
		shot("taken");
		// In creative mode at once.
		command("gamemode creative @a");
		this.wagon = engine;
		check(beside(), "the engine is under the crosshair");
		this.context.getInput().holdKeyFor(o -> o.keyAttack, 1);
		this.context.waitTicks(10);
		check(this.game.getServer().computeOnServer(s -> SimHost.active().entity(engine)) == null, "the engine goes at once in creative mode");
	}

	private void inside() {
		put(0, 0.6, 0.5, 0.25);
		this.context.getInput().holdKeyFor(o -> o.keyUp, 40);
		check(over()[0] > 2.3, "out of its inside, to " + over()[0]);
	}

	/** Once round, with a stop on the other side: as if standing still on the wagon, for the eye. */
	private void riding() {
		put(0.5, this.top, 1, 0);
		this.context.waitTicks(5);
		stands("before it goes");
		this.seen = new ArrayList<>();
		manual(false);
		double far = 0;
		double fastest = 0;
		int stopped = 0;
		int missed = 0;
		float walked = 0;
		Vec3 last = this.context.computeOnClient(mc -> mc.player.position());

		for (int i = 0; i < 1200 && far < Scale.blocks(100); i++) {
			this.context.waitTick();
			Vec3 now = this.context.computeOnClient(mc -> mc.player.position());
			double step = now.distanceTo(last);
			check(now.y - Surfaces.PART_Y > this.top - 0.1, "still on it after " + far + " blocks, in tick " + i + ": at " + java.util.Arrays.toString(over()));
			far += step;
			fastest = Math.max(fastest, step);
			stopped += step < 0.001 ? 1 : 0;
			missed += this.context.computeOnClient(mc -> Interaction.target() != null && Interaction.target().entity().id() == this.wagon) ? 0 : 1;
			walked = i < 20 ? 0 : Math.max(walked, this.context.computeOnClient(mc -> mc.player.walkAnimation.speed()));
			// How far in a tick says nothing: after a late one it is a long way for the train too. Whoever is thrown is not where they were on it, see below.
			last = now;

			if (i == 60 || i == 100) {
				CameraType from = i == 60 ? CameraType.FIRST_PERSON : CameraType.THIRD_PERSON_BACK;
				this.context.runOnClient(mc -> mc.options.setCameraType(from));
				shot("ride-" + i);
				this.context.runOnClient(mc -> mc.options.setCameraType(CameraType.FIRST_PERSON));
			}
		}

		check(far >= Scale.blocks(100) && fastest > 0.5, "it goes round: " + far + " blocks, " + fastest + " a tick");
		Throughput.LOG.info(String.format(Locale.ROOT, "TEST ride: %.0f blocks, up to %.2f a tick, %d ticks at rest, %d without the wagon under the crosshair", far, fastest, stopped, missed));
		check(walked < 0.05f, "the legs of whoever stands are still: " + walked);
		check(missed < 5, "looking at its own wagon all the way, but for " + missed + " ticks");
		steady("riding");
		stands("after the ride");
	}

	/** Whether the eye was over one place of the wagon in all the pictures since {@link #seen} was laid out. */
	private void steady(String what) {
		List<double[]> all = this.seen;
		this.seen = null;
		double[] least = {9, 9};
		double[] most = {-9, -9};
		double jump = 0;
		double[] before = null;

		for (double[] o : all) {
			for (int k = 0; k < 2; k++) {
				least[k] = Math.min(least[k], o[k]);
				most[k] = Math.max(most[k], o[k]);
				jump = before == null ? 0 : Math.max(jump, Math.abs(o[k] - before[k]));
			}

			before = o;
		}

		Throughput.LOG.info(String.format(Locale.ROOT, "TEST %s: %d pictures; over the wagon %.3f to %.3f across, %.3f to %.3f along, %.3f at most from one to the next",
				what, all.size(), least[0], most[0], least[1], most[1], jump));
		check(all.size() > 20 && most[0] - least[0] < 0.1 && most[1] - least[1] < 0.1, "in one place on the wagon, as seen: " + (most[0] - least[0]) + " across, " + (most[1] - least[1]) + " along");
	}

	/** On the roof while it goes, always jumping: down again where they went up. */
	private void jumping() {
		put(0.5, this.top, 1, 0);
		stands("before it goes");
		this.seen = new ArrayList<>();
		manual(false);
		double fastest = 0;
		double highest = 0;

		for (int i = 0; i < 240; i++) {
			this.context.getInput().holdKeyFor(o -> o.keyJump, 1);
			double[] at = over();
			SectionFrame.Carriage c = wagon();
			fastest = Math.max(fastest, Math.abs(c.speed()) / 256.0);
			highest = Math.max(highest, at[1] - this.top);
			check(at[1] > this.top - 0.2, "still over the roof in tick " + i + ", " + fastest + " tiles a tick: " + java.util.Arrays.toString(at));
		}

		this.context.waitTicks(20);
		Throughput.LOG.info("TEST jumping: up to {} tiles a tick, {} blocks high, and then at {}", fastest, highest, java.util.Arrays.toString(over()));
		check(fastest > 0.2 && highest > 0.5, "it went and they jumped: " + fastest + ", " + highest);
		stands("after jumping");
		steady("jumping");
	}

	/** In each picture: the eye against the wagon as it is drawn in it. */
	private void look(Minecraft mc) {
		List<double[]> to = this.seen;
		ThroughputClient.View view = to == null || mc.player == null || !mc.options.getCameraType().isFirstPerson() ? null : ThroughputClient.view(mc.level);

		if (view == null) {
			return;
		}

		// Asked after the mod has given what it draws in this frame.
		Carriage.Place at = DynamicRenderer.INSTANCE.drawn(this.wagon);

		if (at != null) {
			Vec3 p = mc.gameRenderer.mainCamera().position();
			double dx = p.x - at.x();
			double dz = p.z - at.z();
			to.add(new double[] {dx * at.cos() + dz * at.sin(), dz * at.cos() - dx * at.sin()});
		}
	}
}
