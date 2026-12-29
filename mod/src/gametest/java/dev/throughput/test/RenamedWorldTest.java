package dev.throughput.test;

import dev.throughput.OldName;
import dev.throughput.Throughput;
import dev.throughput.bar.Rows;
import dev.throughput.bar.Toolbar;
import dev.throughput.client.Hands;
import dev.throughput.client.bar.Bar;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimHost;
import dev.throughput.world.PartBlock;
import dev.throughput.world.WorldKind;
import java.io.ByteArrayInputStream;
import java.io.DataInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;
import java.util.function.BooleanSupplier;
import java.util.function.Function;
import java.util.stream.Collectors;
import java.util.stream.Stream;
import java.util.zip.InflaterInputStream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.gui.screens.AlertScreen;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.ListTag;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.nbt.NbtOps;
import net.minecraft.nbt.StringTag;
import net.minecraft.nbt.Tag;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.LevelChunk;
import net.minecraft.world.level.storage.LevelStorageSource;

/**
 * Worlds from the time when the mod had another name. {@code -Prenamed=<folder>}: before the mod is renamed this leaves a world there,
 * with something of everything that is stored under the name; afterwards it opens copies of all in {@code worlds}, with the rules in
 * {@code rules}, and holds what the running game has against what the files of the old one say: every block and biome of every
 * chunk, what is in chests, bag and toolbar, machines, clocks and settings.
 */
public final class RenamedWorldTest implements FabricClientGameTest {
	private static final boolean RENAMED = !OldName.ID.equals(Throughput.MOD_ID);
	private ClientGameTestContext context;
	private TestSingleplayerContext game;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		String left = System.getProperty("throughput.test.renamed");

		if (left == null || !Which.runs(this, false)) {
			return;
		}

		this.context = context;
		context.getInput().resizeWindow(1280, 800);

		try {
			if (RENAMED) {
				all(Path.of(left));
			} else {
				leave(Path.of(left));
			}
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}

	// ---- before ----

	private void leave(Path to) throws IOException {
		Path yard = Path.of("renamed-yard.tps").toAbsolutePath();

		try (InputStream in = RenamedWorldTest.class.getResourceAsStream("/yard.tps")) {
			Files.write(yard, in.readAllBytes());
		}

		TestWorldSave save;

		try (TestSingleplayerContext g = this.context.worldBuilder().adjustSettings(Which::fields).create()) {
			this.game = g;
			save = g.getWorldSave();
			g.getServer().runCommand("throughput open " + yard);
			g.getServer().runCommand("gamemode creative @a");
			String thing = "throughput:item[throughput:sim_item=\"ratchet\"]";

			// Every fifth land, each with a block of the ground, one that nobody made, and a chest.
			for (String land : List.of("throughput:surface_0", "throughput:surface_5", "throughput:space_10", "throughput:gallery", "minecraft:the_nether")) {
				String in = "execute in " + land + " run ";
				g.getServer().runCommand(in + "forceload add 0 0 31 31");
				g.getServer().runCommand(in + "fill 1 90 1 5 90 5 throughput:ground_rock");
				g.getServer().runCommand(in + "setblock 2 91 2 minecraft:chest");
				g.getServer().runCommand(in + "item replace block 2 91 2 container.3 with " + thing + " 17");
				g.getServer().runCommand(in + "fillbiome 0 88 0 15 96 15 throughput:ash");
			}

			g.getServer().runCommand("give @a " + thing + " 11");
			g.getServer().runCommand("give @a throughput:item[throughput:sim_item=\"crate\",throughput:sim_quality=\"fine\",minecraft:custom_name=\"Mine\"] 3");
			g.getServer().runCommand("give @a minecraft:shulker_box[minecraft:container=[{slot:0,item:{id:\"throughput:item\",count:5,components:{\"throughput:sim_item\":\"ratchet\"}}}]]");
			g.getServer().runCommand("execute at @p run summon minecraft:item_frame ~2 ~2 ~ {Invulnerable:1b,Fixed:1b,Item:{id:\"throughput:item\",count:1,components:{\"throughput:sim_item\":\"ratchet\"}}}");
			g.getServer().runCommand("item replace entity @a enderchest.4 with " + thing + " 9");
			this.context.waitTicks(20);
			// A place of the toolbar that the player keeps for the thing in it.
			this.context.getInput().pressKey(Bar.KEEP);
			until("the slot to be kept", () -> this.context.computeOnClient(mc -> {
				Rows rows = Toolbar.of(mc.player);
				return rows.place(rows.hand(), 0) != null && rows.place(rows.hand(), 0).set();
			}));
			this.context.waitTicks(60);
			g.getServer().runOnServer(s -> s.saveEverything(true, true, false));
		}

		Path world = to.resolve("worlds").resolve("before");
		copy(save.getSaveDirectory(), world);
		copy(FabricLoader.getInstance().getGameDir().resolve(OldName.ID).resolve("rules"), to.resolve("rules"));
		Throughput.LOG.info("RENAMED left {} for later: {} names in chunks", world, new Stored(world).names.size());
	}

	// ---- after ----

	private void all(Path left) throws IOException {
		beside();
		keys();

		if (Files.exists(left.resolve("rules"))) {
			copy(left.resolve("rules"), FabricLoader.getInstance().getGameDir().resolve(Throughput.MOD_ID).resolve("rules"));
		}

		int n = 0;

		try (Stream<Path> worlds = Files.list(left.resolve("worlds"))) {
			for (Path world : worlds.filter(Files::isDirectory).sorted().toList()) {
				one(world, world.getFileName().toString(), n++ == 0);
			}
		}

		if (Files.exists(left.resolve("too-old"))) {
			try (Stream<Path> worlds = Files.list(left.resolve("too-old"))) {
				for (Path world : worlds.filter(Files::isDirectory).sorted().toList()) {
					old(world);
				}
			}
		}

		check(n > 0, "there are worlds in " + left);
		Throughput.LOG.info("RENAMED all well");
	}

	/** If the game was started in a folder in which the earlier version has been played: what lies there beside the worlds. */
	private void beside() throws IOException {
		Path game = FabricLoader.getInstance().getGameDir();
		Path old = game.resolve(OldName.ID);

		if (Files.notExists(old)) {
			return;
		}

		int n = 0;

		try (Stream<Path> all = Files.walk(old)) {
			for (Path p : all.filter(Files::isRegularFile).filter(p -> !p.startsWith(old.resolve("copying"))).toList()) {
				Path now = game.resolve(Throughput.MOD_ID).resolve(old.relativize(p).toString());
				check(Files.exists(now), "taken over: " + now);
				// Rules of an older form are made anew from the export beside them.
				check(p.endsWith("core.tps") || Files.mismatch(p, now) == -1, "unchanged: " + now);
				n++;
			}
		}

		for (String end : List.of(".properties", "-map.properties")) {
			Path was = game.resolve("config").resolve(OldName.ID + end);
			check(Files.notExists(was) || Files.exists(game.resolve("config").resolve(Throughput.MOD_ID + end)), "taken over: " + was);
			n += Files.exists(was) ? 1 : 0;
		}

		this.context.runOnClient(mc -> mc.options.save());
		List<String> lines = Files.readAllLines(game.resolve("options.txt"));
		List<String> was = lines.stream().filter(l -> l.startsWith("key_key." + OldName.ID + ".")).toList();
		was.forEach(l -> check(lines.contains(l.replace(OldName.ID, Throughput.MOD_ID)), "a key as before: " + l));
		Throughput.LOG.info("RENAMED beside: {} files taken over and still there under the old name, {} keys as before", n, was.size());
	}

	/** As the file is that the earlier version left: only its own lines. */
	private void keys() throws IOException {
		Path file = FabricLoader.getInstance().getGameDir().resolve("options.txt");
		String was = this.context.computeOnClient(mc -> {
			mc.options.save();
			return Hands.OPEN.saveString();
		});
		String old = "key_key." + OldName.ID + ".hands:key.keyboard.j";
		List<String> lines = new ArrayList<>(Files.readAllLines(file).stream().filter(l -> !l.startsWith("key_key." + Throughput.MOD_ID)).toList());
		lines.add(old);
		Files.write(file, lines);
		String now = this.context.computeOnClient(mc -> {
			mc.options.load();
			mc.options.save();
			return Hands.OPEN.saveString();
		});
		check(now.equals("key.keyboard.j"), "a key set under the old name is still set: " + now);
		List<String> after = Files.readAllLines(file);
		check(after.contains(old), "and stays as it was for the earlier version");
		check(after.contains("key_key." + Throughput.MOD_ID + ".hands:key.keyboard.j"), "and is kept under today's name");
		Files.write(file, after.stream().map(l -> l.startsWith("key_key." + Throughput.MOD_ID + ".hands") ? "key_key." + Throughput.MOD_ID + ".hands:" + was : l)
				.filter(l -> !l.equals(old)).toList());
		String again = this.context.computeOnClient(mc -> {
			mc.options.load();
			return Hands.OPEN.saveString();
		});
		check(again.equals(was), "one set since counts: " + again);
		Throughput.LOG.info("RENAMED keys: passed");
	}

	private void one(Path world, String name, boolean first) throws IOException {
		TestWorldSave save;

		try (TestSingleplayerContext g = this.context.worldBuilder().create()) {
			save = g.getWorldSave();
		}

		Path here = save.getSaveDirectory();
		copy(world, here);
		Stored old = new Stored(world);
		WorldKind kind = WorldKind.read(here);

		if (first) {
			refused(save);
			stuck(save);
			// Killed after the first folder: that is what then lies there.
			Path lands = here.resolve("dimensions");
			Files.move(lands.resolve(OldName.ID), lands.resolve(Throughput.MOD_ID));
		}

		for (int time = 1; time <= 2; time++) {
			try (TestSingleplayerContext g = save.open()) {
				this.game = g;
				this.context.waitTicks(40);
				check(WorldKind.now().equals(kind), "the kind of world: " + WorldKind.now() + ", in the list " + kind);
				int chunks = lands(old);
				frames(old);
				shot(name + "-" + time);
				g.getServer().runOnServer(s -> s.saveEverything(true, true, false));
				Throughput.LOG.info("RENAMED {}, time {}: {} chunks as they were, blocks and biomes of ours {}", name, time, chunks, old.names);
			}

			folders(here);
			player(old, new Stored(here), name);
			machines(world.resolve(OldName.ID), here.resolve(Throughput.MOD_ID), name);
		}
	}

	/** Tries to open a world that does not open, as a player does from the list of worlds. Every folder and every byte of it stays. */
	private void shut(TestWorldSave save, String why, String picture) throws IOException {
		Path world = save.getSaveDirectory();
		// Minecraft makes this one itself whenever it looks at a world. Git leaves empty folders out.
		Files.createDirectories(world.resolve("datapacks"));
		Map<String, String> was = bytes(world);
		String id = world.getFileName().toString();
		this.context.runOnClient(mc -> mc.createWorldOpenFlows().openWorld(id, () -> mc.gui.setScreen(new TitleScreen())));
		until("one is told that it stays shut", () -> this.context.computeOnClient(mc -> mc.gui.screen() instanceof AlertScreen));
		String told = this.context.computeOnClient(mc -> mc.gui.screen().getNarrationMessage().getString());
		check(told.contains(why), "one is told why, " + why + ": " + told);

		if (picture != null) {
			shot(picture);
		}

		check(this.context.computeOnClient(mc -> mc.level == null && !mc.hasSingleplayerServer()), "nothing runs");
		Map<String, String> is = bytes(world);
		was.forEach((f, sum) -> check(sum.equals(is.get(f)), f + " is as it was"));
		is.keySet().removeAll(was.keySet());
		check(is.isEmpty(), "and nothing new is there: " + is.keySet());
		this.context.setScreen(TitleScreen::new);
	}

	/**
	 * The step of a server without a game of its own, with a world that is locked and not yet written to. Only that step:
	 * a whole server starts when somebody has agreed to Minecraft's licence.
	 */
	private static void server(Path world, String why) throws IOException {
		Map<String, String> was = bytes(world);

		try {
			Method step = Stream.of(net.minecraft.server.Main.class.getDeclaredMethods()).filter(m -> m.getName().contains("renamed")).findFirst().orElseThrow();
			step.setAccessible(true);
			step.invoke(null, LevelStorageSource.createDefault(world.getParent()).validateAndCreateAccess(world.getFileName().toString()));
			throw new AssertionError("a server goes on with a world that is " + why);
		} catch (InvocationTargetException e) {
			check(e.getCause() instanceof UncheckedIOException && e.getCause().getMessage().contains(why), "a server does not start, and why: " + e.getCause());
		} catch (ReflectiveOperationException | net.minecraft.world.level.validation.ContentValidationException e) {
			throw new AssertionError(e);
		}

		check(was.equals(bytes(world)), "nor does a server touch it");
		Throughput.LOG.info("RENAMED refused on a server: passed");
	}

	/** Every folder, and every file with what it holds. Minecraft's own lock is taken and given back whenever somebody looks. */
	private static Map<String, String> bytes(Path in) throws IOException {
		Map<String, String> all = new TreeMap<>();

		try (Stream<Path> walk = Files.walk(in)) {
			for (Path p : walk.filter(p -> !p.endsWith("session.lock")).toList()) {
				try {
					all.put(in.relativize(p).toString(), Files.isDirectory(p) ? "a folder"
							: HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(p))));
				} catch (NoSuchAlgorithmException e) {
					throw new AssertionError(e);
				}
			}
		}

		return all;
	}

	/** The version that made such a world must still find all of it. */
	private void refused(TestWorldSave save) throws IOException {
		Path core = save.getSaveDirectory().resolve(OldName.ID).resolve("core.tps");
		byte[] good = Files.readAllBytes(core);
		byte[] newer = good.clone();
		newer[4] = 127;

		try (InputStream in = RenamedWorldTest.class.getResourceAsStream("/older.tps")) {
			Files.write(core, in.readAllBytes());
			shut(save, "too old for this one to open", "refused-too-old");
			server(save.getSaveDirectory(), "too old for this one to open");
			Files.write(core, newer);
			shut(save, "put the newer mod file back", null);
			Files.write(core, Arrays.copyOf(good, good.length / 2));
			shut(save, "is damaged", null);
		} finally {
			Files.write(core, good);
		}

		Throughput.LOG.info("RENAMED refused: passed");
	}

	/** Worlds that an earlier version really left and that are too old. */
	private void old(Path world) throws IOException {
		TestWorldSave save;

		try (TestSingleplayerContext g = this.context.worldBuilder().create()) {
			save = g.getWorldSave();
		}

		copy(world, save.getSaveDirectory());
		shut(save, "too old for this one to open", null);
		Throughput.LOG.info("RENAMED {}: too old, and all of its {} files and folders are as they were", world.getFileName(), bytes(save.getSaveDirectory()).size());
	}

	/** A folder that cannot be renamed: the world stays shut, one is told, and it opens when that has been put right. */
	private void stuck(TestWorldSave save) throws IOException {
		Path lands = save.getSaveDirectory().resolve("dimensions");

		if (!lands.toFile().setWritable(false) || Files.isWritable(lands)) {
			lands.toFile().setWritable(true);
			Throughput.LOG.info("RENAMED stuck: left out, nothing can be forbidden here");
			return;
		}

		try {
			shut(save, "could not be renamed", "stuck");
		} finally {
			lands.toFile().setWritable(true);
		}

		Throughput.LOG.info("RENAMED stuck: passed");
	}

	/** Every chunk that was finished, block by block, whether or not the game has written it anew. */
	private int lands(Stored old) {
		int n = 0;

		for (Map.Entry<String, CompoundTag> e : old.chunks.entrySet()) {
			String[] at = e.getKey().split(" ");
			CompoundTag was = e.getValue();

			if (!was.getStringOr("status", "").equals("minecraft:full")) {
				continue;
			}

			String wrong = host(s -> {
				ServerLevel level = s.getLevel(ResourceKey.create(Registries.DIMENSION, Identifier.parse(at[0])));

				if (level == null) {
					return "there is no land " + at[0];
				}

				return differs(level, level.getChunk(Integer.parseInt(at[1]), Integer.parseInt(at[2])), was);
			});
			check(wrong == null, e.getKey() + ": " + wrong);
			n++;
		}

		check(n > 0, "there are finished chunks to compare");
		Throughput.LOG.info("RENAMED parts of machines that are drawn otherwise now: {}", redrawn);
		redrawn.clear();
		check(wrong.isEmpty(), "blocks of machines whose drawing is the same: " + wrong);
		return n;
	}

	private static boolean part(String block) {
		return block.startsWith(Throughput.MOD_ID + ":part[");
	}

	/** The only machine that has another drawing than in the fourth build. */
	private static final String REDRAWN = "roboport";
	/** Blocks that came or went at any other. */
	private static final Map<String, Integer> wrong = new TreeMap<>();

	/** Parts that look different now, and how many of each. */
	private static final Map<String, Integer> redrawn = new TreeMap<>();

	private static String differs(ServerLevel level, LevelChunk chunk, CompoundTag was) {
		for (Tag t : was.getListOrEmpty("sections")) {
			CompoundTag section = (CompoundTag) t;
			int y0 = section.getByteOr("Y", (byte) 0) * 16;
			String[] blocks = cells(section.getCompoundOrEmpty("block_states"), 4, n -> block(BlockState.CODEC.parse(NbtOps.INSTANCE, n).getOrThrow()));
			String[] biomes = cells(section.getCompoundOrEmpty("biomes"), 1, n -> n.asString().orElseThrow());

			for (int i = 0; i < blocks.length; i++) {
				// The game goes on with its own meanwhile: grass grows, water flows. What was ours or is ours has to be the same.
				BlockPos p = at(chunk, y0, i);
				String now = block(chunk.getBlockState(p));

				// Where a machine stands is a part of it. How high that is and its colour from afar come with the art, and
				// a redrawn machine has others. Which machine it is, the core is asked further down.
				if (!now.equals(blocks[i]) && chunk.getBlockState(p).getBlock() instanceof PartBlock && blocks[i].startsWith(now.substring(0, now.indexOf('[') + 1))) {
					redrawn.merge(blocks[i] + " -> " + now.substring(now.indexOf('[')), 1, Integer::sum);
				} else if (!now.equals(blocks[i]) && (part(now) || part(blocks[i])) && (part(now) ? blocks[i] : now).equals("minecraft:air")) {
					// One that is drawn otherwise is also higher or lower in places.
					ChunkData.Entity e = SimHost.active().at(level, p);
					String machine = e == null ? "nothing" : SimHost.active().protos().entity(e.proto()).name();
					(machine.equals(REDRAWN) ? redrawn : wrong).merge(machine + (part(now) ? " is higher" : " is lower"), 1, Integer::sum);
				} else if (!now.equals(blocks[i]) && (now + blocks[i]).contains(Throughput.MOD_ID)) {
					return "at " + p.toShortString() + " was " + blocks[i] + ", is " + now;
				}
			}

			for (int i = 0; i < biomes.length; i++) {
				BlockPos p = at(chunk, y0, i);
				String now = chunk.getBiome(p).getRegisteredName();

				if (!now.equals(biomes[i])) {
					return "biome at " + p.toShortString() + " was " + biomes[i] + ", is " + now;
				}
			}
		}

		for (Tag t : was.getListOrEmpty("block_entities")) {
			CompoundTag old = (CompoundTag) t;
			BlockEntity now = chunk.getBlockEntity(new BlockPos(old.getIntOr("x", 0), old.getIntOr("y", 0), old.getIntOr("z", 0)));

			if (old.contains("Items") && (now == null || !old.get("Items").equals(now.saveWithFullMetadata(level.registryAccess()).get("Items")))) {
				return "in " + old + " is now " + (now == null ? null : now.saveWithFullMetadata(level.registryAccess()));
			}
		}

		return null;
	}

	private static BlockPos at(LevelChunk chunk, int y0, int i) {
		return new BlockPos(chunk.getPos().getMinBlockX() + (i & 15), y0 + (i >> 8), chunk.getPos().getMinBlockZ() + (i >> 4 & 15));
	}

	private static String block(BlockState s) {
		String name = BuiltInRegistries.BLOCK.getKey(s.getBlock()).toString();
		return s.getProperties().isEmpty() ? name : name + s.getValues().map(v -> v.property().getName() + "=" + v.valueName()).sorted().toList();
	}

	/** The palette and the numbers of a section, spread out. */
	private static String[] cells(CompoundTag of, int least, Function<Tag, String> name) {
		List<String> names = of.getListOrEmpty("palette").stream().map(name).toList();

		if (names.isEmpty()) {
			return new String[0];
		}

		String[] out = new String[4096];
		long[] data = of.getLongArray("data").orElse(new long[0]);
		int bits = Math.max(least, 32 - Integer.numberOfLeadingZeros(names.size() - 1));

		for (int i = 0; i < out.length; i++) {
			out[i] = data.length == 0 ? names.getFirst() : names.get((int) (data[i / (64 / bits)] >>> i % (64 / bits) * bits & (1 << bits) - 1));
		}

		return out;
	}

	private void frames(Stored old) {
		for (CompoundTag e : old.frames) {
			String item = host(s -> {
				for (ServerLevel l : s.getAllLevels()) {
					for (var f : l.getEntities(net.minecraft.world.entity.EntityTypes.ITEM_FRAME, f -> true)) {
						if (f.getItem().has(Throughput.SIM_ITEM)) {
							return f.getItem().get(Throughput.SIM_ITEM);
						}
					}
				}

				return null;
			});
			check(e.toString().contains("\"" + item + "\""), "what hangs in the frame: " + item + " of " + e);
		}
	}

	private static void folders(Path world) throws IOException {
		try (Stream<Path> all = Files.walk(world)) {
			check(all.filter(Files::isDirectory).noneMatch(p -> p.getFileName().toString().equals(OldName.ID)), "no folder has the old name");
		}

		Tag level = NbtIo.readCompressed(world.resolve("level.dat"), NbtAccounter.unlimitedHeap());
		check(!level.toString().contains(OldName.ID) && level.toString().contains("\"" + Throughput.MOD_ID + "\""), "nor what is written of the world as a whole");
	}

	/** Bag, chest of the end, toolbar, recipes known and what has been reached. Whoever was owed something has it now, so there may be more. */
	private static void player(Stored old, Stored now, String name) {
		// Whoever plays the test may be somebody else than the one who left the world.
		check(now.players.keySet().containsAll(old.players.keySet()), "the players: " + now.players.keySet());
		old.players.forEach((id, was) -> {
			CompoundTag is = now.players.get(id);
			Map<String, Integer> had = counts(was);
			Map<String, Integer> has = counts(is);
			Throughput.LOG.info("RENAMED {}: in the bag was {} and is {}", name, had, has);
			had.forEach((thing, n) -> check(has.getOrDefault(thing, 0) >= n, thing + " in the bag: was " + n + ", is " + has.get(thing)));
			check(!old.owed.isEmpty() || had.equals(has), "and nothing came to it: " + has);

			for (String what : List.of("EnderItems", "Dimension")) {
				check(java.util.Objects.equals(was.get(what), is.get(what)), what + " was " + was.get(what) + ", is " + is.get(what));
			}

			// The game keeps these in no order.
			check(recipes(is).containsAll(recipes(was)), "recipes were " + recipes(was) + ", are " + recipes(is));

			CompoundTag kept = was.getCompoundOrEmpty("fabric:attachments");
			kept.keySet().forEach(k -> check(is.getCompoundOrEmpty("fabric:attachments").contains(k), "the player still has " + k));
			Tag rows = kept.get(Throughput.MOD_ID + ":toolbar");
			check(rows == null || rows.equals(is.getCompoundOrEmpty("fabric:attachments").get(Throughput.MOD_ID + ":toolbar")), "the toolbar was " + rows);
			Throughput.LOG.info("RENAMED {}: the same chest of the end, {} recipes, {}", name, recipes(was).size(), kept.keySet());
		});
		old.reached.forEach((id, was) -> check(now.reached.getOrDefault(id, Set.of()).containsAll(was), "what the player has reached: " + was));
		old.clocks.forEach((clock, ticks) -> check(now.clocks.getOrDefault(clock, -1L) >= ticks, clock + " goes on: " + ticks + ", " + now.clocks.get(clock)));
		check(old.lands.equals(now.lands), "how the lands are made: " + now.lands);
	}

	private static Set<String> recipes(CompoundTag player) {
		return player.getCompoundOrEmpty("recipeBook").getListOrEmpty("recipes").stream().map(Tag::toString).collect(Collectors.toCollection(TreeSet::new));
	}

	private static Map<String, Integer> counts(CompoundTag player) {
		Map<String, Integer> all = new TreeMap<>();

		for (Tag t : player.getListOrEmpty("Inventory")) {
			CompoundTag c = (CompoundTag) t;
			all.merge(c.getStringOr("id", "") + c.getCompoundOrEmpty("components"), c.getIntOr("count", 1), Integer::sum);
		}

		return all;
	}

	private static void machines(Path old, Path now, String name) throws IOException {
		if (Files.notExists(old.resolve("core.tps"))) {
			return;
		}

		try (NativeWorld was = NativeWorld.load(old.resolve("core.tps")); NativeWorld is = NativeWorld.load(now.resolve("core.tps"))) {
			Set<String> stood = stand(was);
			Set<String> stands = stand(is);
			check(stood.equals(stands), "machines: " + stood.size() + ", now " + stands.size());
			check(is.stats().tick() >= was.stats().tick(), "it went on: " + is.stats());

			if (is.stats().entities() != was.stats().entities()) {
				// The original's biters found new nests far away while it runs. Nothing else may have come or gone.
				Map<String, Integer> before = kinds(was);
				Map<String, Integer> after = kinds(is);
				Throughput.LOG.info("RENAMED {}: {} things were there and {} are; without nests and worms {} and {}", name, was.stats().entities(), is.stats().entities(), sum(before), sum(after));
				check(before.equals(after), "of each kind as many as before: " + before + ", now " + after);
			}

			Throughput.LOG.info("RENAMED {}: {} things of the factory stand as they did, {} of them looked at one by one", name, was.stats().entities(), stood.size());
		}
	}

	private static int sum(Map<String, Integer> kinds) {
		return kinds.values().stream().mapToInt(n -> n).sum();
	}

	/** How many of each kind stand on the whole map; what lies in two chunks counts twice. */
	private static Map<String, Integer> kinds(NativeWorld w) {
		Protos p = new Protos(w);
		Map<String, Integer> all = new TreeMap<>();

		for (int s = 0; s < p.surfaces.size(); s++) {
			for (int x = -400; x < 400; x++) {
				for (int z = -400; z < 400; z++) {
					for (ChunkData.Entity e : w.queryChunk(s, x, z).entities) {
						String kind = p.entity(e.proto()).name();

						if (!kind.endsWith("-spawner") && !kind.endsWith("-worm-turret")) {
							all.merge(kind, 1, Integer::sum);
						}
					}
				}
			}
		}

		return all;
	}

	private static Set<String> stand(NativeWorld w) {
		Protos p = new Protos(w);
		Set<String> all = new HashSet<>();

		for (int s = 0; s < p.surfaces.size(); s++) {
			for (int x = -8; x < 8; x++) {
				for (int z = -8; z < 8; z++) {
					for (ChunkData.Entity e : w.queryChunk(s, x, z).entities) {
						all.add(s + " " + p.entity(e.proto()).name() + " " + e.x() + " " + e.z() + " " + e.dir() + " " + e.quality());
					}
				}
			}
		}

		return all;
	}

	/** All that the files of a world say, with names as they are today. */
	private static final class Stored {
		/** By land and place. */
		final Map<String, CompoundTag> chunks = new TreeMap<>();
		final List<CompoundTag> frames = new ArrayList<>();
		final Map<String, CompoundTag> players = new HashMap<>();
		final Map<String, Set<String>> reached = new HashMap<>();
		final Map<String, Long> clocks = new TreeMap<>();
		/** Blocks and biomes of ours that lie somewhere in a chunk, and in how many sections. */
		final Map<String, Integer> names = new TreeMap<>();
		String owed = "";
		Tag lands;

		Stored(Path world) throws IOException {
			for (Path space : folders(world.resolve("dimensions"))) {
				for (Path land : folders(space)) {
					String name = today(space.getFileName().toString()) + ":" + land.getFileName();

					for (Path f : files(land.resolve("region"))) {
						region(f, c -> this.chunks.put(name + " " + c.getIntOr("xPos", 0) + " " + c.getIntOr("zPos", 0), c));
					}

					for (Path f : files(land.resolve("entities"))) {
						region(f, c -> c.getListOrEmpty("Entities").forEach(e -> {
							if (e.toString().contains("item_frame") && e.toString().contains("sim_item")) {
								this.frames.add((CompoundTag) e);
							}
						}));
					}
				}
			}

			this.chunks.values().forEach(c -> c.getListOrEmpty("sections").forEach(s -> Stream.of("block_states", "biomes").forEach(k -> ((CompoundTag) s).getCompoundOrEmpty(k)
					.getListOrEmpty("palette").forEach(n -> {
						String id = n instanceof CompoundTag b ? b.getStringOr("id", "") : n.asString().orElse("");

						if (id.startsWith(Throughput.MOD_ID + ":")) {
							this.names.merge(id.substring(Throughput.MOD_ID.length() + 1), 1, Integer::sum);
						}
					}))));

			for (Path f : files(world.resolve("players/data"))) {
				if (f.toString().endsWith(".dat")) {
					this.players.put(f.getFileName().toString(), (CompoundTag) today(NbtIo.readCompressed(f, NbtAccounter.unlimitedHeap())));
				}
			}

			for (Path f : files(world.resolve("players/advancements"))) {
				this.reached.put(f.getFileName().toString(), Stream.of(today(Files.readString(f)).split("\"")).filter(w -> w.startsWith(Throughput.MOD_ID + ":")).collect(Collectors.toCollection(TreeSet::new)));
			}

			CompoundTag clocks = ((CompoundTag) today(NbtIo.readCompressed(world.resolve("data/minecraft/world_clocks.dat"), NbtAccounter.unlimitedHeap()))).getCompoundOrEmpty("data");
			clocks.keySet().forEach(k -> this.clocks.put(k, clocks.getCompoundOrEmpty(k).getLongOr("total_ticks", 0)));
			this.lands = ((CompoundTag) today(NbtIo.readCompressed(world.resolve("data/minecraft/world_gen_settings.dat"), NbtAccounter.unlimitedHeap()))).getCompoundOrEmpty("data").get("dimensions");
			Path players = OldName.in(world).resolve("players.json");
			String told = Files.exists(players) ? Files.readString(players) : "";
			this.owed = told.contains("\"owed\":[{") ? told : "";
		}

		private static String today(String s) {
			return s.replace(OldName.ID, Throughput.MOD_ID);
		}

		private static Tag today(Tag t) {
			return switch (t) {
				case StringTag s -> StringTag.valueOf(today(s.value()));
				case ListTag l -> {
					ListTag out = new ListTag();
					l.forEach(x -> out.add(today(x)));
					yield out;
				}
				case CompoundTag c -> {
					CompoundTag out = new CompoundTag();
					c.keySet().forEach(k -> out.put(today(k), today(c.get(k))));
					yield out;
				}
				default -> t;
			};
		}

		private static List<Path> folders(Path in) throws IOException {
			return list(in).stream().filter(Files::isDirectory).toList();
		}

		private static List<Path> files(Path in) throws IOException {
			return list(in).stream().filter(Files::isRegularFile).toList();
		}

		private static List<Path> list(Path in) throws IOException {
			if (!Files.isDirectory(in)) {
				return List.of();
			}

			try (Stream<Path> all = Files.list(in)) {
				return all.sorted().toList();
			}
		}

		private static void region(Path file, java.util.function.Consumer<CompoundTag> each) throws IOException {
			ByteBuffer b = ByteBuffer.wrap(Files.readAllBytes(file));

			for (int i = 0; i < 1024 && b.capacity() >= 8192; i++) {
				int at = (b.getInt(4 * i) >>> 8) * 4096;

				if (at != 0) {
					check(b.get(at + 4) == 2, "packed as usual: " + file);

					try (DataInputStream in = new DataInputStream(new InflaterInputStream(new ByteArrayInputStream(b.array(), at + 5, b.getInt(at) - 1)))) {
						each.accept((CompoundTag) today(NbtIo.read(in, NbtAccounter.unlimitedHeap())));
					}
				}
			}
		}
	}

	// ---- helpers ----

	private static void copy(Path from, Path to) throws IOException {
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

	private <T> T host(Function<MinecraftServer, T> f) {
		return this.game.getServer().computeOnServer(f::apply);
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("renamed-" + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private void until(String what, BooleanSupplier done) {
		for (int i = 0; i < 200; i++) {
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

		throw new AssertionError("waited in vain: " + what);
	}
}
