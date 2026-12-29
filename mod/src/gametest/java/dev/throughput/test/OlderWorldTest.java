package dev.throughput.test;

import com.google.gson.Gson;
import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import dev.throughput.Throughput;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.sim.PlacePayload;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.BooleanSupplier;
import java.util.function.Function;
import java.util.stream.IntStream;
import java.util.stream.Stream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.fabricmc.fabric.api.client.message.v1.ClientReceiveMessageEvents;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.storage.LevelResource;

/**
 * A world that the fourth demo saved is opened, played, saved and opened again. Then worlds that do not open: too old,
 * of a newer version, damaged. Of those no file changes. {@code -Polder=<folder>} instead takes what an older version
 * really left: its worlds in {@code worlds}, and the rules it kept in {@code rules}.
 */
public final class OlderWorldTest implements FabricClientGameTest {
	private static final Path STORED = Path.of("../../../../crates/tp-ffi/older/survival/yard.tps");
	private static final String ABSENT = "00000000-0000-4000-8000-00000000beef";
	private static final String GOES_ON = "is from an earlier version of Throughput and goes on in this one";

	private final List<String> chat = new CopyOnWriteArrayList<>();
	private ClientGameTestContext context;
	private TestSingleplayerContext game;
	private Path folder;
	private int y;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, true)) {
			return;
		}

		this.context = context;
		ClientReceiveMessageEvents.GAME.register((text, overlay) -> this.chat.add(text.getString()));
		Path yard = Path.of("older-yard.tps").toAbsolutePath();
		String left = System.getProperty("throughput.test.older");

		if (left != null) {
			try {
				real(Path.of(left));
			} catch (IOException e) {
				throw new UncheckedIOException(e);
			}

			return;
		}

		try (InputStream in = OlderWorldTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
			TestWorldSave save = begun(yard);
			opened(save);
			damagedPlayers(save);
			refused(save, yard);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		Throughput.LOG.info("OLDER worlds: all well");
	}

	/** A world with a player who has something of the factory in the bag. */
	private TestWorldSave begun(Path yard) {
		try (TestSingleplayerContext g = this.context.worldBuilder().create()) {
			begin(g);
			this.y = g.getServer().computeOnServer(s -> s.overworld().getHeight(Heightmap.Types.MOTION_BLOCKING, 8, 8));
			g.getServer().runCommand("throughput open " + yard);
			g.getServer().runOnServer(s -> {
				Protos p = SimHost.active().protos();
				player(s).getInventory().add(Throughput.stack(p, p.itemId("ratchet"), p.baseQuality, 11));
			});
			save();
			return g.getWorldSave();
		}
	}

	private void opened(TestWorldSave save) throws IOException {
		// What the fourth demo left there: this player is still owed something, and so is one who is not here.
		Path players = this.folder.resolve("players.json");
		int ratchet = this.item("ratchet");
		JsonObject o = json(players);
		check(o.getAsJsonArray("ids").size() == 1, "one player so far: " + o);
		o.getAsJsonArray("ids").add(ABSENT);
		JsonArray owed = new JsonArray();
		owed.add(debt(0, ratchet, 5));
		owed.add(debt(1, ratchet, 7));
		o.add("owed", owed);
		Files.writeString(players, new Gson().toJson(o));
		Files.copy(STORED, core(), StandardCopyOption.REPLACE_EXISTING);
		check(Files.readAllBytes(core())[4] == 50, "it is of the fourth demo");
		Map<String, byte[]> was = files();
		Path kept = this.folder.resolve("form-50");
		this.chat.clear();

		try (TestSingleplayerContext g = save.open()) {
			begin(g);
			until("the player is told", () -> said(GOES_ON));
			check(said("throughput/form-50") && said("you may delete that"), "where it is kept, and for how long: " + this.chat);
			shot("told");
			check(has("ratchet") == 16, "what was in the bag and what was owed, not " + has("ratchet"));
			check(host(s -> SimHost.active().at(0, -19, -4) != null && SimHost.active().at(0, -19, 6) != null), "what stood there stands");
			check(!Files.exists(kept), "nothing is kept before something is saved");
			build(2);
			save();
			check(Files.readAllBytes(core())[4] != 50, "it is saved in today's form");
			check(same(was, kept), "and kept as it was");
			build(4);
			save();
			check(same(was, kept), "once");
		}

		check(same(was, kept), "also when it is left");
		this.chat.clear();

		try (TestSingleplayerContext g = save.open()) {
			begin(g);
			check(at(2) && at(4), "what was built since stands");
			check(has("ratchet") == 16, "nothing is owed twice: " + has("ratchet"));
			check(!said(GOES_ON), "nobody is told again: " + this.chat);
		}

		JsonObject after = json(players);
		check(after.getAsJsonArray("ids").get(1).getAsString().equals(ABSENT), "who was not there is still known: " + after);
		check(after.getAsJsonArray("owed").equals(only(debt(1, ratchet, 7))), "and still owed theirs: " + after);
	}

	private void damagedPlayers(TestWorldSave save) throws IOException {
		Path players = this.folder.resolve("players.json");
		String half = Files.readString(players).substring(0, 20);
		Files.writeString(players, half);
		this.chat.clear();

		try (TestSingleplayerContext g = save.open()) {
			begin(g);
			until("the player is told", () -> said("throughput/players.json.damaged"));
			check(at(2) && at(4), "the factory is there");
			save();
		}

		check(Files.readString(this.folder.resolve("players.json.damaged")).equals(half), "it is kept as it was");
		check(json(players).has("ids"), "and there is a whole one again");
	}

	private void refused(TestWorldSave save, Path yard) throws IOException {
		byte[] good = Files.readAllBytes(core());

		try (InputStream in = OlderWorldTest.class.getResourceAsStream("/older.tps")) {
			byte[] older = in.readAllBytes();
			byte[] newer = good.clone();
			newer[4]++;
			byte[] hurt = good.clone();
			hurt[good.length / 2] ^= 1;
			stays(save, yard, older, "too old for this one to open", "too-old");
			stays(save, yard, newer, "put the newer mod file back", "newer");
			stays(save, yard, hurt, "is damaged", "hurt");
			stays(save, yard, Arrays.copyOf(good, 5), "is damaged", null);
		}

		Files.write(core(), good);
		this.chat.clear();

		try (TestSingleplayerContext g = save.open()) {
			begin(g);
			check(at(2) && at(4), "the good file opens as before");
		}
	}

	/** It is not opened, the player hears why, and whatever they do no file of it changes. */
	private void stays(TestWorldSave save, Path yard, byte[] core, String why, String picture) throws IOException {
		Files.write(core(), core);
		Map<String, byte[]> was = files();
		this.chat.clear();

		try (TestSingleplayerContext g = save.open()) {
			begin(g);
			until("one is told that it is " + why, () -> said(why) && said("Its save is left as it is"));
			check(this.chat.stream().noneMatch(t -> t.contains(this.folder.toString()) || t.contains("Invalid") || t.contains("Truncated")),
					"in plain words, without the folders of this computer: " + this.chat);

			if (picture != null) {
				shot(picture);
			}

			check(host(s -> SimHost.active() == null), "nothing runs");
			g.getServer().runCommand("throughput open " + yard);
			g.getServer().runCommand("throughput start " + yard);
			this.context.waitTicks(20);
			check(host(s -> SimHost.active() == null), "nor is another one put in its place");
			save();
		}

		check(same(was, this.folder), "no file has changed: " + files().keySet());
	}

	// ---- what an older version really left ----

	private void real(Path left) throws IOException {
		Path rules = FabricLoader.getInstance().getGameDir().resolve("throughput").resolve("rules");
		put(left.resolve("rules"), rules);

		try (Stream<Path> all = Files.list(left.resolve("worlds"))) {
			for (Path world : all.filter(Files::isDirectory).sorted().toList()) {
				real(world, world.getFileName().toString());
			}
		}

		check(Files.readAllBytes(rules.resolve("core.tps"))[4] != 50, "the rules on this computer were made anew from the export");
		Throughput.LOG.info("OLDER worlds that were really left: all well");
	}

	private void real(Path world, String name) throws IOException {
		TestWorldSave save;

		try (TestSingleplayerContext g = this.context.worldBuilder().create()) {
			save = g.getWorldSave();
		}

		put(world, save.getSaveDirectory());
		this.chat.clear();
		Map<String, byte[]> was;
		String bag;

		try (TestSingleplayerContext g = save.open()) {
			begin(g);
			was = files();
			until("the player is told", () -> said(GOES_ON));
			this.context.waitTicks(60);
			shot("real-" + name);
			bag = bag();
			Throughput.LOG.info("OLDER {}: {} things stand, the player has {}", name, host(s -> SimHost.active().stats().entities()), bag);
			save();
			check(same(was, this.folder.resolve("form-50")), "kept as it was");
		}

		this.chat.clear();

		try (TestSingleplayerContext g = save.open()) {
			begin(g);
			this.context.waitTicks(60);
			check(!said(GOES_ON), "nobody is told again: " + this.chat);
			check(bag().equals(bag), "the player has the same: " + bag());
		}
	}

	private String bag() {
		return host(s -> IntStream.range(0, player(s).getInventory().getContainerSize()).mapToObj(player(s).getInventory()::getItem).filter(i -> !i.isEmpty())
				.map(i -> i.getCount() + " " + i.getOrDefault(Throughput.SIM_ITEM, i.getItem().toString())).sorted().toList().toString());
	}

	private static void put(Path from, Path to) throws IOException {
		if (Files.isDirectory(to)) {
			try (Stream<Path> all = Files.walk(to)) {
				for (Path p : all.sorted(Comparator.reverseOrder()).toList()) {
					Files.delete(p);
				}
			}
		}

		try (Stream<Path> all = Files.walk(from)) {
			for (Path p : all.toList()) {
				Path q = to.resolve(from.relativize(p).toString());
				Files.createDirectories(q.getParent());
				Files.copy(p, q);
			}
		}
	}

	// ---- helpers ----

	private void begin(TestSingleplayerContext g) {
		this.game = g;
		this.folder = host(s -> s.getWorldPath(LevelResource.ROOT).resolve("throughput").toAbsolutePath().normalize());
		this.context.waitTicks(10);
	}

	private Path core() {
		return this.folder.resolve("core.tps");
	}

	private static JsonObject json(Path file) throws IOException {
		return new Gson().fromJson(Files.readString(file), JsonObject.class);
	}

	private static JsonObject debt(int player, int item, int count) {
		return new Gson().fromJson("{\"player\":" + player + ",\"stack\":{\"item\":" + item + ",\"quality\":1,\"count\":" + count + "}}", JsonObject.class);
	}

	private static JsonArray only(JsonObject o) {
		JsonArray a = new JsonArray();
		a.add(o);
		return a;
	}

	/** The files beside the factory, without the folders. */
	private Map<String, byte[]> files() throws IOException {
		Map<String, byte[]> all = new HashMap<>();

		try (Stream<Path> list = Files.list(this.folder)) {
			for (Path f : list.filter(Files::isRegularFile).toList()) {
				all.put(f.getFileName().toString(), Files.readAllBytes(f));
			}
		}

		return all;
	}

	private static boolean same(Map<String, byte[]> was, Path folder) throws IOException {
		try (Stream<Path> list = Files.list(folder)) {
			List<Path> now = list.filter(Files::isRegularFile).toList();

			for (Path f : now) {
				if (!Arrays.equals(was.get(f.getFileName().toString()), Files.readAllBytes(f))) {
					return false;
				}
			}

			return now.size() == was.size();
		}
	}

	private <T> T host(Function<MinecraftServer, T> f) {
		return this.game.getServer().computeOnServer(f::apply);
	}

	private static ServerPlayer player(MinecraftServer s) {
		return s.getPlayerList().getPlayers().getFirst();
	}

	/** Of the yard's rules, whether or not a world is open. */
	private int item(String name) throws IOException {
		try (NativeWorld w = NativeWorld.load(core())) {
			return new Protos(w).itemId(name);
		}
	}

	private int has(String name) {
		return host(s -> IntStream.range(0, player(s).getInventory().getContainerSize()).mapToObj(player(s).getInventory()::getItem)
				.filter(i -> name.equals(i.get(Throughput.SIM_ITEM))).mapToInt(ItemStack::getCount).sum());
	}

	private void save() {
		this.game.getServer().runOnServer(s -> s.saveEverything(true, true, false));
	}

	private boolean said(String what) {
		return this.chat.stream().anyMatch(t -> t.contains(what));
	}

	private void build(int tx) {
		this.game.getServer().runCommand("teleport @a 9 " + this.y + " 11");
		this.context.waitTicks(5);
		this.game.getServer().runOnServer(s -> {
			ServerPlayer p = player(s);
			p.setGameMode(GameType.CREATIVE);
			Protos protos = SimHost.active().protos();
			int crate = IntStream.range(0, protos.entities.size()).filter(i -> protos.entity(i).name().equals("crate")).findFirst().orElseThrow();
			SimHost.active().place(p, new PlacePayload(this.y, crate, tx * 256 + 128, 2 * 256 + 128, (byte) 0, (byte) protos.qualityId(null)));
		});
		until("a crate at " + tx, () -> at(tx));
	}

	private boolean at(int tx) {
		return host(s -> Surfaces.in(s.overworld()).stream().filter(h -> h.y() == this.y).findFirst().map(h -> SimHost.active().at(h.surface(), tx, 2)).isPresent());
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("older-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private void until(String what, BooleanSupplier done) {
		for (int i = 0; i < 100; i++) {
			if (done.getAsBoolean()) {
				return;
			}

			this.context.waitTicks(2);

			try {
				Thread.sleep(40);
			} catch (InterruptedException e) {
				throw new AssertionError(e);
			}
		}

		throw new AssertionError(what + " never happened; the chat says " + this.chat);
	}
}
