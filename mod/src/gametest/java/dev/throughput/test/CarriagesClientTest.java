package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.Interaction;
import dev.throughput.client.Placing;
import dev.throughput.client.ThroughputClient;
import dev.throughput.client.Tracks;
import dev.throughput.client.Trains;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.SectionFrame;
import dev.throughput.sim.Action;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.TrackGrid;
import dev.throughput.world.TrackPath;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;

/**
 * Puts a carriage of each kind onto track of each kind, straight, slanting and bent, from either side and pointing at either half of it; and
 * where none can stand the player is told why.
 */
public final class CarriagesClientTest implements FabricClientGameTest {
	private static final List<String> KINDS = List.of("hauler", "tub", "bowser");
	private static final String NO_TRACK = "It needs track here, and enough of it";

	/** Where on the line of the test's world there is a piece of a kind with enough track to either side of it, in tiles. */
	private record Spot(String name, int kind, boolean slants, double x, double z) {
	}

	private static final List<Spot> SPOTS = List.of(new Spot("straight", Layout.RAIL_STRAIGHT, false, -21, 20), new Spot("ease", Layout.RAIL_CURVE_A, false, -20.7, 11.5),
			new Spot("slant", Layout.RAIL_SLANT, false, -16, 1), new Spot("bend", Layout.RAIL_CURVE_B, false, -10.6, -8.8), new Spot("diagonal", Layout.RAIL_STRAIGHT, true, -1, -19));

	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private final List<String> wrong = new ArrayList<>();

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	/** Stands on the ground and looks at a place on it, all in tiles. */
	private void look(double x, double z, double atX, double atZ) {
		command(String.format(Locale.ROOT, "execute as @a at @s anchored eyes run teleport @s %.3f %d %.3f facing %.3f %d %.3f", Scale.blocks(x), Surfaces.PART_Y, Scale.blocks(z),
				Scale.blocks(atX), Surfaces.PART_Y, Scale.blocks(atZ)));
		this.context.waitTicks(6);
	}

	private Placing.Ghost ghost() {
		return this.context.computeOnClient(Interaction::ghost);
	}

	private String told() {
		return this.context.computeOnClient(PlacingClientTest::told);
	}

	/** What was said before is not taken for the answer to the next click. */
	private void click() {
		this.context.runOnClient(mc -> mc.gui.hud.setOverlayMessage(net.minecraft.network.chat.Component.empty(), false));
		this.context.getInput().pressKey(o -> o.keyUse);
		this.context.waitTicks(10);
	}

	private void hold(String kind) {
		this.context.runOnClient(mc -> mc.player.getInventory().setSelectedSlot(KINDS.indexOf(kind)));
		this.context.waitTicks(2);
	}

	private List<SectionFrame.Carriage> carriages() {
		return this.context.computeOnClient(mc -> {
			List<SectionFrame.Carriage> all = new ArrayList<>();
			SectionFrame f = Trains.near(ThroughputClient.view(mc.level));

			for (SectionFrame.Section s : f == null ? new SectionFrame.Section[0] : f.sections) {
				for (int i = 0; i < s.count(Layout.KIND_CARRIAGES); i++) {
					all.add(s.carriage(i));
				}
			}

			return all;
		});
	}

	private void clear() {
		List<SectionFrame.Carriage> all = carriages();
		this.context.runOnClient(mc -> all.forEach(c -> ThroughputClient.sim().push(Action.mine(c.entity()))));
		this.context.waitTicks(8);
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("carriages-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		Path file = Path.of("carriages-line.tps").toAbsolutePath();

		try (InputStream in = CarriagesClientTest.class.getResourceAsStream("/carriages.tps")) {
			Files.copy(in, file, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			command("gamemode creative @a");
			command("throughput open " + file);
			command("execute as @a run throughput goto surface-0");
			context.waitFor(mc -> Surfaces.of(mc.level) == 0 && ThroughputClient.sim() != null);

			for (int i = 0; i < KINDS.size(); i++) {
				command("item replace entity @a hotbar." + i + " with throughput:item[throughput:sim_item=\"" + KINDS.get(i) + "\"] 5");
			}

			for (Spot s : SPOTS) {
				everywhere(s);
			}

			told("beside the track", -18.5, 20, -18, 20, NO_TRACK);
			told("on a piece too short", 28, 19, 31, 19, NO_TRACK);
			inTheWay();
			check(this.wrong.isEmpty(), String.join("; ", this.wrong));
		}
	}

	/** From both sides, on both halves of the track. */
	private void everywhere(Spot s) {
		look(s.x + 4, s.z, s.x, s.z);
		this.game.getConnection().waitForChunksRender();
		this.context.waitTicks(20);
		ChunkData.Rail piece = this.context.computeOnClient(mc -> Tracks.near(ThroughputClient.view(mc.level), s.x, s.z).stream()
				.filter(r -> r.kind() == s.kind && (r.aDir() & 1) + (r.bDir() & 1) == (s.kind == Layout.RAIL_STRAIGHT ? 0 : s.kind == Layout.RAIL_SLANT ? 2 : 1) && s.slants == ((r.aDir() & 3) == 2 && r.kind() == Layout.RAIL_STRAIGHT))
				.min(Comparator.comparingDouble(r -> Math.hypot((r.ax() + r.bx()) / 512.0 - s.x, (r.az() + r.bz()) / 512.0 - s.z))).orElse(null));
		check(piece != null, "there is a piece of the kind " + s.name);
		TrackPath path = new TrackPath(piece);
		TrackPath.At middle = path.at(path.length() / 2);
		// To the right of the way it leads.
		double rx = Math.cos(middle.angle());
		double rz = Math.sin(middle.angle());

		for (String kind : KINDS) {
			hold(kind);

			for (int side = -1; side <= 1; side += 2) {
				for (int half = -1; half <= 1; half += 2) {
					String what = kind + " on " + s.name + " track, from the " + (side < 0 ? "left" : "right") + " on its " + (side == half ? "nearer" : "farther") + " half";
					look(middle.x() + 3 * side * rx, middle.z() + 3 * side * rz, middle.x() + 0.6 * half * rx, middle.z() + 0.6 * half * rz);
					Placing.Ghost g = ghost();

					if (g == null || !g.clear()) {
						this.wrong.add(what + ": shown " + g);
						continue;
					}

					double off = off(g.x() / 256.0, g.z() / 256.0);
					double turned = Math.abs(Math.IEEEremainder(g.dir() * Math.PI / 8 - middle.angle(), Math.PI));

					if (off > 0.05 || Math.hypot(g.x() / 256.0 - middle.x(), g.z() / 256.0 - middle.z()) > 1 || turned > 0.4) {
						this.wrong.add(String.format(Locale.ROOT, "%s: %.2f from the middle of the track, %.2f off its way: %s", what, off, turned, g));
					}

					if (kind.equals("hauler") && side == half && side > 0) {
						shot(s.name);
					}

					click();
					List<SectionFrame.Carriage> there = carriages();

					if (there.size() != 1 || off(there.getFirst().x() / 256.0, there.getFirst().z() / 256.0) > 0.4) {
						this.wrong.add(what + ": after the click there are " + there + ", told \"" + told() + "\"");
					}

					clear();
				}
			}
		}

		Throughput.LOG.info("TEST carriages on {} track done, wrong so far: {}", s.name, this.wrong);
	}

	/** How far a place is from the middle of the track nearest to it. */
	private double off(double x, double z) {
		TrackPath.At at = this.context.computeOnClient(mc -> TrackGrid.near(Tracks.near(ThroughputClient.view(mc.level), x, z), x, z));
		return at == null ? 99 : Math.hypot(at.x() - x, at.z() - z);
	}

	/** A click that puts nothing there says why. */
	private void told(String where, double x, double z, double atX, double atZ, String want) {
		look(x, z, atX, atZ);
		this.game.getConnection().waitForChunksRender();
		this.context.waitTicks(10);

		for (String kind : KINDS) {
			hold(kind);
			int before = carriages().size();
			Placing.Ghost g = ghost();
			click();

			if (g == null || carriages().size() != before || !told().equals(want)) {
				this.wrong.add(kind + " " + where + ": shown " + g + ", told \"" + told() + "\"");
			}
		}
	}

	/** Where another stands already. */
	private void inTheWay() {
		hold("tub");
		look(-18, 20, -20.4, 20);
		click();
		check(carriages().size() == 1, "one stands there: " + carriages());
		double there = carriages().getFirst().z() / 256.0;
		// Past its end, but not by as much as the next one needs.
		told("where another stands", -18, there - 3.4, -20.4, there - 3.4, "Something is in the way");
		shot("in-the-way");
		clear();
	}
}
