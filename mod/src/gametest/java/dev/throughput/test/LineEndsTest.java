package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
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

/**
 * Comes back to lines of track that lie there, with rails in hand, and goes on with them: from their free ends, and in the middle to
 * either side. From two, five and eleven blocks off, along the line, from the side and from ahead.
 */
public final class LineEndsTest implements FabricClientGameTest {
	private static final int T = Layout.FX;
	/** How far off one stands, in tiles. */
	private static final double[] OFF = {1, 2.5, 5.5};
	/** One stands on the track, half a block over the ground. */
	private static final double UP = 0.5;

	private final List<String> wrong = new ArrayList<>();
	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private TestInput input;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private void shot(String name) {
		this.context.runOnClient(mc -> mc.gui.hud.getChat().clearMessages(true));
		this.context.takeScreenshot(TestScreenshotOptions.of("line-ends-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	/** Stands somewhere, on track or on the ground, and looks at a place on the ground, in tiles. */
	private void look(double[] from, boolean onTrack, double[] at) {
		command(String.format(Locale.ROOT, "execute as @a at @s anchored eyes run teleport @s %.3f %.2f %.3f facing %.3f %d %.3f", Scale.blocks(from[0]), Surfaces.PART_Y + (onTrack ? UP : 0), Scale.blocks(from[1]),
				Scale.blocks(at[0]), Surfaces.PART_Y, Scale.blocks(at[1])));
		this.context.waitTicks(4);
		this.game.getConnection().waitForChunksRender();
		this.context.waitTicks(8);
	}

	/** Lays a line as the server does, each piece the one that turns so much against the one before. */
	private List<TrackPlan.Piece> line(TrackPlan.End from, int... turns) {
		List<TrackPlan.Piece> out = new ArrayList<>();
		TrackPlan.End at = from;

		for (int turn : turns) {
			TrackPlan.End e = at;
			out.add(TrackPlan.after(e).stream().filter(p -> (p.to().dir() - e.dir() + 24 & 15) - 8 == turn).findFirst().orElseThrow());
			at = out.getLast().to();
		}

		this.game.getServer().runOnServer(s -> {
			SimHost host = SimHost.active();
			List<Protos.EntityProto> all = host.protos().entities;

			for (TrackPlan.Piece p : out) {
				for (int i = 0; i < all.size(); i++) {
					if (all.get(i).entityClass() == Layout.CLASS_TRACK && all.get(i).variant() == p.kind() && !all.get(i).is(Layout.PF_HIGH)) {
						host.tell(Action.build(0, i, p.x(), p.z(), p.dir(), host.protos().baseQuality, 255));
						break;
					}
				}
			}
		});
		return out;
	}

	private List<TrackPlan.Piece> planned() {
		return this.context.computeOnClient(Interaction::track);
	}

	/** A place so far before the free end of a line, on it, in tiles; below 0 beyond it, straight on. And so far to the right of it. */
	private static double[] before(List<TrackPlan.Piece> line, double far, double right) {
		TrackPlan.End e = line.getLast().to();
		double way = TrackPath.heading(e.dir());
		double x = e.x() / (double) T - Math.sin(way) * far;
		double z = e.z() / (double) T + Math.cos(way) * far;

		for (int i = line.size() - 1; i >= 0 && far > 0; i--) {
			TrackPath path = new TrackPath(line.get(i).rail());

			if (far <= path.length() || i == 0) {
				TrackPath.At p = path.at(path.length() - far);
				x = p.x();
				z = p.z();
				way = p.angle();
				break;
			}

			far -= path.length();
		}

		return new double[] {x + Math.cos(way) * right, z + Math.sin(way) * right};
	}

	private void goesOn(String name, double[] from, boolean onTrack, double[] at, double[] then, TrackPlan.End want, boolean straight) {
		goesOn(name, from, onTrack, at, from, onTrack, then, want, straight);
	}

	/** Clicks on a place, and looks at another then, from where one stands by that time: from where does the track lead on, and straight for five tiles at least? */
	private void goesOn(String name, double[] from, boolean onTrack, double[] at, double[] later, boolean laterOnTrack, double[] then, TrackPlan.End want, boolean straight) {
		look(from, onTrack, at);
		int entities = this.game.getServer().computeOnServer(s -> SimHost.active().stats().entities());

		if (name.endsWith("!")) {
			shot(name.replace("!", "").replace(' ', '-'));
		}

		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(4);
		String screen = this.context.computeOnClient(mc -> mc.gui.screen() == null ? "" : mc.gui.screen().getClass().getSimpleName());
		look(later, laterOnTrack, then);
		List<TrackPlan.Piece> way = planned();
		TrackPlan.End got = way.isEmpty() ? null : way.getFirst().from();
		int now = this.game.getServer().computeOnServer(s -> SimHost.active().stats().entities());
		boolean right = screen.isEmpty() && want.equals(got) && now == entities && (!straight || way.stream().allMatch(p -> p.kind() == Layout.RAIL_STRAIGHT) && way.stream().mapToDouble(p -> new TrackPath(p.rail()).length()).sum() >= 5);
		String said = String.format(Locale.ROOT, "%s, from %.2f %.2f at %.2f %.2f: want %s, got %s over %s%s%s", name, from[0], from[1], at[0], at[1], want, got, way.stream().map(TrackPlan.Piece::kind).toList(),
				screen.isEmpty() ? "" : ", opened " + screen, now == entities ? "" : ", laid something");
		Throughput.LOG.info("LINE {} {}", right ? "right" : "WRONG", said);

		if (!right) {
			this.wrong.add(said);
			shot("wrong-" + this.wrong.size());

			if (!screen.isEmpty()) {
				this.context.runOnClient(mc -> mc.player.closeContainer());
			}
		}

		this.input.pressKey(o -> o.keyAttack);
		this.context.waitTicks(4);
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		this.input = context.getInput();
		Path file = Path.of("line-ends.tps").toAbsolutePath();

		try (InputStream in = LineEndsTest.class.getResourceAsStream("/track.tps")) {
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
			List<TrackPlan.Piece> north = line(new TrackPlan.End(41 * T, 40 * T, 0), 0, 0, 0, 0, 0, 0, 0, 0);
			List<TrackPlan.Piece> east = line(new TrackPlan.End(-60 * T, 41 * T, 4), 0, 0, 0, 0, 0);
			List<TrackPlan.Piece> right = line(new TrackPlan.End(61 * T, 60 * T, 0), 0, 0, 0, 1, 1);
			List<TrackPlan.Piece> left = line(new TrackPlan.End(21 * T, 60 * T, 0), 0, 0, 0, -1, -1);
			check(right.getLast().to().dir() == 2 && left.getLast().to().dir() == 14, "bends that end slanting: " + right.getLast() + ", " + left.getLast());
			look(before(north, 8, 0), true, before(north, 6, 0));
			context.waitTicks(20);

			for (double off : OFF) {
				String from = " from " + Math.round(off * 2) + " blocks";
				lastPiece("north" + from, north, off);
				lastPiece("east" + from, east, off);
				lastPiece("right" + from, right, off);
				lastPiece("left" + from, left, off);
			}

			middle(north);
			check(this.wrong.isEmpty(), this.wrong.size() + " wrong: " + String.join("; ", this.wrong));
		}
	}

	// ---- scenes ----

	/** Whichever way one looks at the last piece of a line, and at the ground right behind it: it goes straight on. */
	private void lastPiece(String name, List<TrackPlan.Piece> line, double off) {
		TrackPlan.End end = line.getLast().to();
		double[] on = before(line, -7, 0);
		// In a bend one does not look along its end from further back, so one steps up to it before looking on.
		double[] near = before(line, 1, 0);
		goesOn(name + " along!", before(line, off, 0), true, before(line, 0.4, 0), near, true, on, end, true);
		goesOn(name + " along, further back on the piece", before(line, off, 0), true, before(line, Math.min(1.2, off - 0.3), 0), near, true, on, end, true);
		goesOn(name + " behind the end", before(line, off, 0), true, before(line, -0.5, 0), near, true, on, end, true);
		goesOn(name + " beside the end", before(line, 0.8, off + 0.6), false, before(line, 0.8, 0.2), near, true, on, end, true);

		if (off == 2.5) {
			// Turning what one holds makes no difference to it.
			this.input.pressKey(Interaction.ROTATE);
			this.context.waitTicks(3);
			goesOn(name + " along, turned", before(line, off, 0), true, before(line, 0.4, 0), near, true, on, end, true);
		}

		goesOn(name + " ahead of the end", before(line, -off - 0.6, 0), false, before(line, 0.4, 0), before(line, -off - 7, 0), end, true);
	}

	/** Further back a line branches off, to the side of it one looks at then. */
	private void middle(List<TrackPlan.Piece> line) {
		TrackPlan.End two = line.get(line.size() - 2).to();
		TrackPlan.End four = line.get(line.size() - 3).to();
		double[] ahead = before(line, -4, -8);
		goesOn("branch along from 11 blocks!", before(line, 5.5, 0), true, before(line, 2.9, 0), ahead, four, false);
		goesOn("branch along from 5 blocks", before(line, 4.5, 0), true, before(line, 2.1, 0), ahead, two, false);
		goesOn("branch looking back from 2 blocks", before(line, 1, 0), true, before(line, 2.6, 0), before(line, 12, 6), two.back(), false);

		for (double side : new double[] {-1, 1}) {
			for (double off : OFF) {
				TrackPlan.End joint = line.get(line.size() - 5).to();
				String name = "branch from the side, " + side * Math.round(off * 2) + " blocks";
				double[] from = before(line, 8.1, side * (off + 0.6));
				goesOn(name + ", ahead" + (off == 2.5 ? "!" : ""), from, false, before(line, 8.1, 0), before(line, 0, -side * 6), joint, false);
				goesOn(name + ", back", from, false, before(line, 8.1, 0), before(line, 16, -side * 6), joint.back(), false);
			}
		}
	}
}
