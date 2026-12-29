package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.Placing;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.sim.Action;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.TrackPath;
import dev.throughput.world.TrackPlan;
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
import net.fabricmc.fabric.api.client.gametest.v1.TestInput;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.levelgen.Heightmap;

/**
 * Lays track as a player does: a first piece, then what follows the crosshair from its end, straight and in bends; goes on
 * from track that lies there already, round what stands in the way, and stops.
 */
public final class LayingClientTest implements FabricClientGameTest {
	/** The height that track lies at: another in an ordinary world. */
	private int ground = Surfaces.PART_Y;
	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private TestInput input;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private static void same(String what, Object want, Object got) {
		check(want.equals(got), what + ": expected " + want + ", got " + got);
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private void shot(String name) {
		this.context.runOnClient(mc -> mc.gui.hud.getChat().clearMessages(true));
		this.context.takeScreenshot(TestScreenshotOptions.of("laying-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	/** Stands on the ground and looks at a place on it, all in tiles. */
	private void look(double x, double z, double atX, double atZ) {
		command(String.format(Locale.ROOT, "execute as @a at @s anchored eyes run teleport @s %.2f %d %.2f facing %.3f %d %.3f", Scale.blocks(x), this.ground, Scale.blocks(z), Scale.blocks(atX), this.ground,
				Scale.blocks(atZ)));
		this.context.waitTicks(5);
		this.game.getConnection().waitForChunksRender();
		// Long enough for the way to have been looked for to its end.
		this.context.waitTicks(20);
	}

	private int inHand() {
		return this.game.getServer().computeOnServer(s -> s.getPlayerList().getPlayers().getFirst().getInventory().getItem(0).getCount());
	}

	private List<TrackPlan.Piece> planned() {
		return this.context.computeOnClient(Interaction::track);
	}

	private void click() {
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(12);
	}

	/** Track is drawn by the block it lies on, tile by tile: where a tile has none there is a hole in it. */
	private void whole(String where, List<TrackPlan.Piece> way) {
		this.game.getConnection().waitForChunksRender();
		String holes = this.context.computeOnClient(mc -> {
			StringBuilder out = new StringBuilder();

			for (TrackPlan.Piece p : way) {
				int[] under = TrackPath.tiles(p.rail());

				for (int i = 0; i < under.length; i += 2) {
					BlockState s = mc.level.getBlockState(new BlockPos(Scale.block(under[i]), this.ground, Scale.block(under[i + 1])));

					if (!s.is(Throughput.PART) && !s.is(Throughput.ORE)) {
						out.append(" ").append(under[i]).append(",").append(under[i + 1]).append(" ").append(s);
					}
				}
			}

			return out.toString();
		});
		check(holes.isEmpty(), where + ": no tile under the track is without its block:" + holes);
	}

	/** On how many tiles under track there is such a block. */
	private int blocks(List<TrackPlan.Piece> way, Block block) {
		return this.context.computeOnClient(mc -> {
			int n = 0;

			for (TrackPlan.Piece p : way) {
				int[] under = TrackPath.tiles(p.rail());

				for (int i = 0; i < under.length; i += 2) {
					n += mc.level.getBlockState(new BlockPos(Scale.block(under[i]), this.ground, Scale.block(under[i + 1]))).is(block) ? 1 : 0;
				}
			}

			return n;
		});
	}

	/** What one gets for a piece, which is what it costs. */
	private static int price(TrackPlan.Piece p) {
		return p.kind() == Layout.RAIL_STRAIGHT ? 1 : p.kind() == Layout.RAIL_SLANT ? 2 : 3;
	}

	/** Whether the core has just this piece. */
	private boolean lies(TrackPlan.Piece p) {
		return this.context.computeOnClient(mc -> {
			var view = ThroughputClient.view(mc.level);

			for (int i = 0; i < 9; i++) {
				var s = view.statics().peek(view.surface(), (p.x() >> 13) + i % 3 - 1, (p.z() >> 13) + i / 3 - 1);

				for (ChunkData.Rail r : s == null ? new ChunkData.Rail[0] : s.rails()) {
					ChunkData.Rail o = p.rail();

					if (r.kind() == o.kind() && (r.ax() == o.ax() && r.az() == o.az() && r.bx() == o.bx() && r.bz() == o.bz() || r.ax() == o.bx() && r.az() == o.bz() && r.bx() == o.ax() && r.bz() == o.az())) {
						return true;
					}
				}
			}

			return false;
		});
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		this.input = context.getInput();
		Path file = Path.of("laying-track.tps").toAbsolutePath();

		try (InputStream in = LayingClientTest.class.getResourceAsStream("/track.tps")) {
			Files.copy(in, file, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			command("gamemode survival @a");
			command("throughput open " + file);
			command("execute as @a run throughput goto surface-0");
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);
			command("item replace entity @a hotbar.0 with throughput:item[throughput:sim_item=\"tie-stock\"] 60");
			context.runOnClient(mc -> mc.player.getInventory().setSelectedSlot(0));
			TrackPlan.End end = goesOn(first());
			end = bends(end);
			stops();
			forks();
			joins();
			runsOut();
			carriages();
		}

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			ordinary(file);
		}
	}

	// ---- scenes ----

	/** The first piece goes where one points, on the grid, and from then on more is offered. */
	private TrackPlan.End first() {
		// To begin one has to reach the place, as with anything one puts down; only what follows goes further.
		look(1, 21.5, 1, 19);
		check(planned().isEmpty(), "nothing is planned before there is a first piece");
		Placing.Ghost g = this.context.computeOnClient(Interaction::ghost);

		if (g != null && (g.dir() & 7) != 0) {
			// Some test before this one had turned what it held.
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(3);
			g = this.context.computeOnClient(Interaction::ghost);
		}

		shot("first");
		check(g != null && g.clear(), "the first piece can lie where one points: " + g + ", at " + this.context.computeOnClient(mc -> mc.player.position() + " looking at " + mc.hitResult.getLocation()));
		click();
		same("the first costs one", 59, inHand());
		check(this.context.computeOnClient(Interaction::track).size() <= 1, "nothing to lay while one looks at its end");
		return null;
	}

	/** Straight on: what is offered lies in one line from the end one looks past, and a click lays all of it. */
	private TrackPlan.End goesOn(TrackPlan.End none) {
		look(1, 18, 1, 11);
		List<TrackPlan.Piece> way = planned();
		check(way.size() >= 3, "it reaches to where one points: " + way);
		check(way.stream().allMatch(p -> p.kind() == Layout.RAIL_STRAIGHT && p.x() == 256), "straight on: " + way);
		same("it follows on the first piece", 18, way.getFirst().from().z() / 256);
		check(way.stream().noneMatch(this::lies), "none of it lies there yet");
		shot("straight");
		int before = inHand();
		click();
		same("each costs one", before - way.size(), inHand());

		for (TrackPlan.Piece p : way) {
			check(lies(p), "laid: " + p);
		}

		return way.getLast().to();
	}

	/** To the side it bends; bends cost what one gets for them. It keeps off the crate that stands in its way. */
	private TrackPlan.End bends(TrackPlan.End from) {
		look(3, 9, 9.5, 1);
		List<TrackPlan.Piece> way = planned();
		check(way.stream().anyMatch(p -> p.kind() == Layout.RAIL_CURVE_A), "it bends: " + way);
		same("from where the last ended", from, way.getFirst().from());
		check(way.getLast().to().from(9.5 * 256, 256) < 2.5 * 256, "to where one points: " + way.getLast());
		shot("bend");
		int before = inHand();
		int price = way.stream().mapToInt(LayingClientTest::price).sum();
		click();
		same("a bend costs what one gets for it", before - price, inHand());

		for (TrackPlan.Piece p : way) {
			check(lies(p), "laid: " + p);
		}

		whole("in a world of ours", way);

		look(6, -4, 8.5, -13);
		way = planned();
		shot("round");
		int crate = this.game.getServer().computeOnServer(s -> SimHost.active().at(0, 8, -11).proto());
		check(crate >= 0, "the crate stands");

		for (TrackPlan.Piece p : way) {
			int[] under = TrackPath.tiles(p.rail());

			for (int i = 0; i < under.length; i += 2) {
				check(under[i] != 8 || under[i + 1] != -11, "not through the crate: " + way);
			}
		}

		return way.isEmpty() ? from : way.getLast().to();
	}

	/** The attack key ends it and breaks nothing. */
	private void stops() {
		check(!planned().isEmpty(), "something is still planned");
		var hit = this.context.computeOnClient(mc -> mc.level.getBlockState(BlockPos.containing(mc.hitResult.getLocation())));
		this.input.holdKey(o -> o.keyAttack);
		this.context.waitTicks(30);
		this.input.releaseKey(o -> o.keyAttack);
		this.context.waitTicks(3);
		check(planned().isEmpty(), "nothing is planned any more");
		same("and what one looked at is whole", hit, this.context.computeOnClient(mc -> mc.level.getBlockState(BlockPos.containing(mc.hitResult.getLocation()))));
	}

	/** From a joint in the middle of a line one leads a second line off to the side. */
	private void forks() {
		int before = inHand();
		// The track is half a block high, so one meets it before the ground one looks at: here at the joint at 14.
		look(1, 16, 1, 13.25);
		click();
		check(this.context.computeOnClient(mc -> mc.gui.screen() == null), "the track one points at does not open");
		same("beginning in the middle of a line costs nothing", before, inHand());
		look(1, 14, -7, 4);
		List<TrackPlan.Piece> way = planned();
		check(!way.isEmpty(), "it goes on from there");
		same("from the joint", new TrackPlan.End(256, 14 * 256, 0), way.getFirst().from());
		check(way.getFirst().kind() == Layout.RAIL_CURVE_A, "to the side: " + way);
		click();
		check(way.stream().allMatch(this::lies), "laid: " + way);
		shot("fork");
		this.input.holdKeyFor(o -> o.keyAttack, 2);
		this.context.waitTicks(3);
		look(1, 10, -7, 6);
		check(planned().isEmpty(), "and ended");
	}

	/** Goes on from track that lies there, without a piece of its own first. */
	private void joins() {
		int before = inHand();
		look(-19, -11, -21, -11.8);
		shot("end");
		click();
		same("beginning at an end costs nothing", before, inHand());
		look(-18, -13, -21, -19);
		List<TrackPlan.Piece> way = planned();
		check(!way.isEmpty(), "it goes on from there");
		same("from the end of the row", new TrackPlan.End(-21 * 256, -12 * 256, 0), way.getFirst().from());
		check(way.stream().allMatch(p -> p.kind() == Layout.RAIL_STRAIGHT), "straight on: " + way);
		click();
		check(way.stream().allMatch(this::lies), "laid");
	}

	/** With less in the bag than is shown only so much is laid, and it goes on from there. */
	private void runsOut() {
		command("item replace entity @a hotbar.0 with throughput:item[throughput:sim_item=\"tie-stock\"] 2");
		this.context.waitTicks(4);
		TrackPlan.End was = planned().isEmpty() ? null : planned().getFirst().from();
		look(-18, -22, -21, -30);
		List<TrackPlan.Piece> way = planned();
		check(way.size() > 2, "more is shown than there is: " + way);
		same("from the same end", was == null ? way.getFirst().from() : was, way.getFirst().from());
		click();
		same("all is spent", 0, inHand());
		same("two of them lie", 2L, way.stream().filter(this::lies).count());
	}

	/** In a world of Minecraft's own a bend is whole too, over grass and flowers, and goes again without a trace. */
	private void ordinary(Path file) {
		command("gamemode creative @a");
		command("time set noon");
		command("throughput start " + file);
		this.context.waitFor(mc -> ThroughputClient.any() != null);
		this.ground = this.game.getServer().computeOnServer(s -> s.overworld().getHeight(Heightmap.Types.MOTION_BLOCKING, 2, 2));
		command("fill -4 " + this.ground + " -44 60 " + this.ground + " 20 minecraft:short_grass");
		command("item replace entity @a hotbar.0 with throughput:item[throughput:sim_item=\"tie-stock\"] 60");
		this.context.runOnClient(mc -> mc.player.getInventory().setSelectedSlot(0));
		look(1, 6, 1, 3);
		Placing.Ghost g = this.context.computeOnClient(Interaction::ghost);

		if (g != null && (g.dir() & 7) != 0) {
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(3);
		}

		click();
		look(1, 4, 8, -8);
		List<TrackPlan.Piece> way = new ArrayList<>(planned());
		click();
		look(7, -4, 19, -12);
		way.addAll(planned());
		click();
		check(way.stream().anyMatch(p -> p.kind() == Layout.RAIL_CURVE_A), "it bends: " + way);
		check(way.stream().allMatch(this::lies), "laid: " + way);
		look(-3, -3, 6, -5);
		shot("ordinary");
		whole("in an ordinary world", way);
		check(blocks(way, Throughput.ORE) > 0, "some of it lies beside the footprint of its piece, or nothing is tried here: " + way);

		// Taken away as a player would.
		this.game.getServer().runOnServer(s -> {
			int surface = Surfaces.in(s.overworld()).getFirst().surface();

			for (int cz = -2; cz <= 1; cz++) {
				for (int cx = -1; cx <= 1; cx++) {
					for (ChunkData.Entity e : SimHost.active().chunk(surface, cx, cz).data().entities) {
						SimHost.active().tell(Action.mine(e.id()));
					}
				}
			}
		});
		this.context.waitTicks(40);
		same("nothing is left of it once it is taken away", 0, blocks(way, Throughput.ORE) + blocks(way, Throughput.PART));
	}

	private int held(int slot) {
		return this.game.getServer().computeOnServer(s -> s.getPlayerList().getPlayers().getFirst().getInventory().getItem(slot).getCount());
	}

	/** A carriage can be put on track from either side and wherever across it one points; where there is none it is shown all the same, and the player is told. */
	private void carriages() {
		command("item replace entity @a hotbar.1 with throughput:item[throughput:sim_item=\"hauler\"] 1");
		command("item replace entity @a hotbar.2 with throughput:item[throughput:sim_item=\"tub\"] 1");
		this.context.waitTicks(4);
		StringBuilder wrong = new StringBuilder();

		for (int slot = 1; slot <= 2; slot++) {
			int s = slot;
			this.context.runOnClient(mc -> mc.player.getInventory().setSelectedSlot(s));

			for (double side : new double[] {-3, 3}) {
				for (double off : new double[] {-1.2, -0.9, -0.5, -0.1, 0.1, 0.5, 0.9, 1.2}) {
					look(-21 + side, -7, -21 + off, -7);
					Placing.Ghost g = this.context.computeOnClient(Interaction::ghost);

					if (g == null || !g.clear() || g.x() != -21 * 256 || (g.dir() & 7) != 0) {
						wrong.append(String.format(Locale.ROOT, "%n%s from %+.0f at %+.1f: %s", s == 1 ? "engine" : "wagon", side, off, g));
					}
				}
			}
		}

		check(wrong.isEmpty(), "a carriage goes onto the track wherever one points at it:" + wrong);
		look(-18, -7, -18.5, -4);
		Placing.Ghost g = this.context.computeOnClient(Interaction::ghost);
		check(g != null && !g.clear(), "beside the track it is shown, and that it cannot stand there: " + g);
		shot("carriage-off");
		click();
		same("it stays in the bag", 1, held(2));
		same("the player is told", "It needs track here, and enough of it", this.context.computeOnClient(PlacingClientTest::told));
		this.context.runOnClient(mc -> mc.player.getInventory().setSelectedSlot(1));
		look(-18, -7, -20.1, -7);
		shot("carriage");
		click();
		same("it stands there", 0, held(1));
		shot("carriage-there");
	}
}
