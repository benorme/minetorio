package dev.throughput.test;

import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Names;
import dev.throughput.Throughput;
import dev.throughput.client.Hands;
import dev.throughput.client.Interaction;
import dev.throughput.client.Placing;
import dev.throughput.client.screen.HandScreen;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Land;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Exchange;
import dev.throughput.sim.SimHost;
import dev.throughput.world.FactoryLand;
import dev.throughput.world.FieldBlock;
import dev.throughput.world.Obstacles;
import dev.throughput.world.Scale;
import dev.throughput.world.Shore;
import dev.throughput.world.Sites;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.BooleanSupplier;
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.stream.IntStream;
import java.util.stream.Stream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.TestInput;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.fabricmc.fabric.api.client.message.v1.ClientReceiveMessageEvents;
import net.fabricmc.loader.api.FabricLoader;
import net.minecraft.client.gui.screens.worldselection.WorldCreationUiState;
import net.minecraft.client.input.MouseButtonEvent;
import net.minecraft.client.input.MouseButtonInfo;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.tags.BlockTags;
import net.minecraft.tags.ItemTags;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.ContainerInput;
import net.minecraft.world.inventory.CraftingMenu;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.Vec3;

/**
 * The first evening, from bare hands to the first science that a machine makes, with the keys and the mouse a player has and with
 * nothing given but what the land gives. Only the walking is left out: one stands at once where one is going, and the sun stands still.
 * {@code -Pordinary=<file.tps>} says whose rules; {@code -Pwhich=fields} or {@code flat} picks one of the two kinds of land.
 */
public final class FirstEveningTest implements FabricClientGameTest {
	/** Blocks a player reaches, with a little to spare. */
	private static final double REACH = 4.4;
	private static final double EYES = 1.62;
	private final List<String> chat = new CopyOnWriteArrayList<>();
	/** How often what was in hand had to be put away before a machine opened. */
	private int putAway;
	private ClientGameTestContext context;
	private TestInput input;
	private TestSingleplayerContext game;
	private boolean flat;
	private long began;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		String file = System.getProperty("throughput.test.ordinary");

		if (!Which.runs(this, false) || file == null) {
			return;
		}

		this.context = context;
		this.input = context.getInput();
		ClientReceiveMessageEvents.GAME.register((text, overlay) -> this.chat.add(text.getString()));
		String which = System.getProperty("throughput.test.which", "fields,flat");
		this.input.resizeWindow(1600, 900);

		try {
			forget();

			try (TestSingleplayerContext g = world(false)) {
				type("throughput start " + file);
				until("the rules are on this computer", 120, () -> host(s -> SimHost.active() != null));
			}

			for (String kind : which.split(",")) {
				this.flat = kind.equals("flat");
				this.chat.clear();

				try (TestSingleplayerContext g = world(this.flat)) {
					this.began = System.nanoTime();
					evening();
				}
			}
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		Throughput.LOG.info("EVENING all well");
	}

	// ---- helpers ----

	private static void forget() throws IOException {
		Path ours = FabricLoader.getInstance().getGameDir().resolve("throughput");

		if (Files.isDirectory(ours)) {
			try (Stream<Path> all = Files.walk(ours)) {
				for (Path p : all.sorted(Comparator.reverseOrder()).toList()) {
					Files.delete(p);
				}
			}
		}
	}

	private TestSingleplayerContext world(boolean flat) {
		TestSingleplayerContext g = this.context.worldBuilder().setUseConsistentSettings(false).adjustSettings(w -> {
			w.setSeed(System.getProperty("throughput.test.seed", "3"));
			w.setGameMode(WorldCreationUiState.SelectedGameMode.SURVIVAL);
			w.setAllowCommands(false);

			if (flat) {
				w.setWorldType(w.getNormalPresetList().stream().filter(e -> e.preset().is(Throughput.id("factory"))).findFirst().orElseThrow());
			} else {
				Which.fields(w);
			}
		}).create();
		this.game = g;
		return g;
	}

	private <T> T host(Function<MinecraftServer, T> f) {
		return this.game.getServer().computeOnServer(f::apply);
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private static ServerPlayer player(MinecraftServer s) {
		return s.getPlayerList().getPlayers().getFirst();
	}

	private void type(String command) {
		this.context.runOnClient(mc -> mc.player.connection.sendCommand(command));
	}

	private void until(String what, int seconds, BooleanSupplier done) {
		for (int i = 0; i < seconds * 10; i++) {
			if (done.getAsBoolean()) {
				return;
			}

			this.context.waitTicks(2);

			try {
				Thread.sleep(80);
			} catch (InterruptedException e) {
				throw new AssertionError(e);
			}
		}

		shot("stuck");
		throw new AssertionError("not in " + seconds + " s: " + what + "; the chat says " + this.chat + "; in the bag " + bag());
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("evening-" + (this.flat ? "flat-" : "") + name).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private void says(String what) {
		Throughput.LOG.info("EVENING {} {} s: {}; in the bag {}", this.flat ? "flat" : "fields", (System.nanoTime() - this.began) / 1_000_000_000, what, bag());
	}

	private String bag() {
		return host(s -> IntStream.range(0, player(s).getInventory().getContainerSize()).mapToObj(player(s).getInventory()::getItem).filter(i -> !i.isEmpty())
				.map(i -> i.getCount() + " " + i.getOrDefault(Throughput.SIM_ITEM, i.getItem().toString())).toList().toString());
	}

	private static Predicate<ItemStack> named(String name) {
		return i -> name.equals(Exchange.name(i));
	}

	private int has(Predicate<ItemStack> what) {
		return host(s -> IntStream.range(0, player(s).getInventory().getContainerSize()).mapToObj(player(s).getInventory()::getItem).filter(what).mapToInt(ItemStack::getCount).sum());
	}

	private int has(String name) {
		return has(named(name));
	}

	// ---- standing and looking ----

	private void stand(double x, double y, double z, double atX, double atY, double atZ) {
		command(String.format(Locale.ROOT, "execute as @a anchored eyes run teleport @s %.2f %.2f %.2f facing %.2f %.2f %.2f", x, y, z, atX, atY, atZ));
		this.context.waitTicks(2);
		this.context.waitFor(mc -> mc.player.distanceToSqr(x, y, z) < 4 && mc.level.getChunkSource().hasChunk((int) Math.floor(atX) >> 4, (int) Math.floor(atZ) >> 4), 1200);
		this.context.waitTicks(6);
	}

	/** Whether a player can stand with the feet in this block. */
	private static boolean free(ServerLevel level, BlockPos p) {
		return level.getBlockState(p).getCollisionShape(level, p).isEmpty() && level.getBlockState(p.above()).getCollisionShape(level, p.above()).isEmpty()
				&& level.getFluidState(p).isEmpty() && !level.getBlockState(p.below()).getCollisionShape(level, p.below()).isEmpty();
	}

	/** Places round a point from which one reaches it with the eyes, the nearest first. */
	private List<BlockPos> round(double x, double y, double z, double least) {
		return round(x, y, z, least, 0);
	}

	/** @param wide how far beside it one may aim, each way */
	private List<BlockPos> round(double x, double y, double z, double least, double wide) {
		return host(s -> {
			List<BlockPos> out = new ArrayList<>();
			int by = (int) Math.floor(y);

			for (BlockPos p : BlockPos.betweenClosed((int) Math.floor(x) - 5, by - 3, (int) Math.floor(z) - 5, (int) Math.floor(x) + 5, by + 2, (int) Math.floor(z) + 5)) {
				double flat = Math.hypot(p.getX() + 0.5 - x, p.getZ() + 0.5 - z);

				double off = Math.hypot(Math.max(0, Math.abs(p.getX() + 0.5 - x) - wide), Math.max(0, Math.abs(p.getZ() + 0.5 - z) - wide));

				if (flat >= least && Math.hypot(off, p.getY() + EYES - y) <= REACH && free(s.overworld(), p)) {
					out.add(p.immutable());
				}
			}

			out.sort(Comparator.comparingDouble(p -> Math.abs(p.getY() - y) * 0.1 + Math.hypot(p.getX() + 0.5 - x, p.getZ() + 0.5 - z)));
			return out;
		});
	}

	/** Stands where one has this block under the crosshair. */
	private void face(BlockPos at) {
		for (BlockPos p : round(at.getX() + 0.5, at.getY() + 0.5, at.getZ() + 0.5, 0.9)) {
			stand(p.getX() + 0.5, p.getY(), p.getZ() + 0.5, at.getX() + 0.5, at.getY() + 0.5, at.getZ() + 0.5);

			if (this.context.computeOnClient(mc -> mc.hitResult instanceof BlockHitResult hit && (hit.getBlockPos().equals(at)
					|| mc.level.getBlockState(at).is(Throughput.PART) && mc.level.getBlockState(hit.getBlockPos()).is(Throughput.PART) && Scale.tile(hit.getBlockPos().getX()) == Scale.tile(at.getX())
					&& Scale.tile(hit.getBlockPos().getZ()) == Scale.tile(at.getZ())))) {
				return;
			}
		}

		throw new AssertionError("nowhere to stand for " + at + " " + host(s -> s.overworld().getBlockState(at)));
	}

	// ---- by Minecraft's rules ----

	/** Holds the button until something is so. */
	private void digs(String what, int seconds, BooleanSupplier done) {
		this.input.holdKey(o -> o.keyAttack);

		// As fast as the game goes: digging is counted in its ticks, and the factory has no part in it.
		for (int i = 0; i < seconds * 5 && !done.getAsBoolean(); i++) {
			this.context.waitTicks(4);
		}

		until(what, 2, done);
		this.input.releaseKey(o -> o.keyAttack);
		this.context.waitTicks(3);
	}

	/** Takes something into the hand, out of the bag if it has to. */
	private void hold(Predicate<ItemStack> what) {
		int slot = this.context.computeOnClient(mc -> IntStream.range(0, 36).filter(i -> what.test(mc.player.getInventory().getItem(i))).findFirst().orElse(-1));
		check(slot >= 0, "it is in the bag: " + bag());
		this.context.runOnClient(mc -> {
			if (slot >= 9) {
				mc.gameMode.handleContainerInput(mc.player.inventoryMenu.containerId, slot, 8, ContainerInput.SWAP, mc.player);
			}

			mc.player.getInventory().setSelectedSlot(Math.min(slot, 8));
		});
		this.context.waitTicks(4);
	}

	private void wood(int many) {
		while (has("wood") < many) {
			int before = has("wood");
			BlockPos tree = host(s -> this.flat ? standing(s, "tree") : trunk(s));

			if (this.flat) {
				face(tree);
				digs("a tree falls", 60, () -> has("wood") > before);
				continue;
			}

			for (int up = 0; up < 4 && host(s -> logs(s.overworld(), tree)); up++) {
				BlockPos log = tree.above(up);

				if (!host(s -> logs(s.overworld(), log))) {
					break;
				}

				face(log);
				digs("a log breaks", 20, () -> !host(s -> logs(s.overworld(), log)));
			}

			// What fell lies about.
			stand(tree.getX() + 0.5, tree.getY(), tree.getZ() + 0.5, tree.getX() + 3, tree.getY(), tree.getZ());
			this.context.waitTicks(20);
			check(has("wood") > before, "a tree gives wood");
		}
	}

	private static boolean logs(ServerLevel level, BlockPos p) {
		return level.getBlockState(p).is(BlockTags.LOGS);
	}

	/** The lowest log of the nearest tree one can stand beside. */
	private static BlockPos trunk(MinecraftServer s) {
		ServerLevel level = s.overworld();
		BlockPos me = player(s).blockPosition();

		for (int r = 1; r < 96; r++) {
			for (int i = -r; i <= r; i++) {
				for (int[] d : new int[][] {{i, -r}, {i, r}, {-r, i}, {r, i}}) {
					int x = me.getX() + d[0];
					int z = me.getZ() + d[1];
					BlockPos p = new BlockPos(x, level.getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, x, z) - 1, z);

					if (!logs(level, p)) {
						continue;
					}

					while (logs(level, p.below())) {
						p = p.below();
					}

					BlockPos foot = p;

					if (level.getBlockState(p.below()).is(BlockTags.DIRT) && Direction.Plane.HORIZONTAL.stream().anyMatch(h -> free(level, foot.relative(h)))) {
						return p;
					}
				}
			}
		}

		throw new AssertionError("no tree within 96 blocks");
	}

	/** Of what stands in the core's own land, the nearest whose name begins so. */
	private static BlockPos standing(MinecraftServer s, String name) {
		SimHost h = SimHost.active();
		int x = Scale.tile(player(s).getBlockX());
		int z = Scale.tile(player(s).getBlockZ());
		ChunkData.Entity best = null;

		for (int cz = (z >> 5) - 6; cz <= (z >> 5) + 6; cz++) {
			for (int cx = (x >> 5) - 6; cx <= (x >> 5) + 6; cx++) {
				for (ChunkData.Entity e : h.read(FactoryLand.SURFACE, cx, cz).data().entities) {
					if (h.protos().entity(e.proto()).name().startsWith(name) && (best == null || Math.hypot(e.x() / 256.0 - x, e.z() / 256.0 - z) < Math.hypot(best.x() / 256.0 - x, best.z() / 256.0 - z))) {
						best = e;
					}
				}
			}
		}

		check(best != null, "there is a " + name + " near");
		return new BlockPos(Scale.block(best.x() >> 8), Surfaces.PART_Y, Scale.block(best.z() >> 8));
	}

	/** Puts one of each into the squares of an open grid, by clicking, and takes what comes of it. */
	private void crafts(String what, int times, Object... grid) {
		boolean table = this.context.computeOnClient(mc -> mc.player.containerMenu instanceof CraftingMenu);
		int first = table ? 10 : 9;

		for (int n = 0; n < times; n++) {
			for (int i = 0; i < grid.length; i++) {
				if (grid[i] == null) {
					continue;
				}

				@SuppressWarnings("unchecked")
				Predicate<ItemStack> wants = (Predicate<ItemStack>) grid[i];
				int square = 1 + i;
				this.context.runOnClient(mc -> {
					AbstractContainerMenu m = mc.player.containerMenu;
					int from = IntStream.range(first, first + 36).filter(k -> wants.test(m.getSlot(k).getItem())).findFirst().orElseThrow(() -> new AssertionError("what " + what + " takes is in the bag"));
					mc.gameMode.handleContainerInput(m.containerId, from, 0, ContainerInput.PICKUP, mc.player);
					mc.gameMode.handleContainerInput(m.containerId, square, 1, ContainerInput.PICKUP, mc.player);
					mc.gameMode.handleContainerInput(m.containerId, from, 0, ContainerInput.PICKUP, mc.player);
				});
			}

			this.context.waitTicks(4);
			check(!this.context.computeOnClient(mc -> mc.player.containerMenu.getSlot(0).getItem().isEmpty()), "the squares make " + what);
			this.context.runOnClient(mc -> mc.gameMode.handleContainerInput(mc.player.containerMenu.containerId, 0, 0, ContainerInput.QUICK_MOVE, mc.player));
			this.context.waitTicks(4);
		}
	}

	private static final Predicate<ItemStack> PLANKS = i -> i.is(ItemTags.PLANKS);
	private static final Predicate<ItemStack> STICK = i -> i.is(Items.STICK);
	private static final Predicate<ItemStack> COBBLE = i -> i.is(Items.COBBLESTONE);

	/** Bare hands, a tree, a table and a first pickaxe. */
	private void begins() {
		wood(5);
		says("wood");
		this.input.pressKey(o -> o.keyInventory);
		this.context.waitTicks(4);
		crafts("planks", 3, (Predicate<ItemStack>) i -> i.is(ItemTags.LOGS), null, null, null);
		crafts("a table", 1, PLANKS, PLANKS, PLANKS, PLANKS);
		crafts("sticks", 2, PLANKS, null, PLANKS, null);
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(4);
		table();
		crafts("a pickaxe of wood", 1, PLANKS, PLANKS, PLANKS, null, STICK, null, null, STICK, null);
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(4);
		says("a first pickaxe");
	}

	private BlockPos table;

	/** Sets down a table where one is, and opens it. */
	private void table() {
		BlockPos at = host(s -> {
			ServerLevel level = s.overworld();
			BlockPos me = player(s).blockPosition();
			return BlockPos.betweenClosedStream(me.offset(-6, -3, -6), me.offset(6, 3, 6)).map(BlockPos::immutable).filter(p -> level.getBlockState(p).isAir() && free(level, p)
					&& level.getBlockState(p.below()).isCollisionShapeFullBlock(level, p.below()) && Direction.Plane.HORIZONTAL.stream().anyMatch(d -> free(level, p.relative(d))))
					.min(Comparator.comparingDouble(p -> p.distSqr(me))).orElseThrow();
		});
		hold(i -> i.is(Items.CRAFTING_TABLE));
		face(at.below());
		this.input.pressKey(o -> o.keyUse);
		this.context.waitTicks(6);
		this.table = this.context.computeOnClient(mc -> BlockPos.betweenClosedStream(at.offset(-2, -2, -2), at.offset(2, 2, 2)).map(BlockPos::immutable)
				.filter(p -> mc.level.getBlockState(p).is(Blocks.CRAFTING_TABLE)).findFirst().orElse(null));
		check(this.table != null, "a table can be set down on " + host(s -> s.overworld().getBlockState(at.below())));
		face(this.table);
		this.input.pressKey(o -> o.keyUse);
		this.context.waitFor(mc -> mc.player.containerMenu instanceof CraftingMenu);
		this.context.waitTicks(3);
	}

	private Sites.Site field(Land.Ore ore) {
		CompletableFuture<Optional<Sites.Site>> found = host(s -> Sites.nearest(s.overworld(), player(s).blockPosition(), ore));
		until("the nearest " + ore, 60, found::isDone);
		return found.join().orElseThrow();
	}

	/** A block of a field with ore in it and room to stand beside it, nearest to its middle. */
	private BlockPos lies(Sites.Site f, Land.Ore ore) {
		return host(s -> {
			ServerLevel level = s.overworld();
			BlockPos middle = new BlockPos(Scale.block(f.x()), f.y(), Scale.block(f.z()));
			return BlockPos.betweenClosedStream(middle.offset(-24, 0, -24), middle.offset(24, 0, 24)).map(BlockPos::immutable).filter(p -> free(level, p.above()) && free(level, p.above().west())
					&& (this.flat ? flat(ore, p) : level.getBlockState(p).getBlock() instanceof FieldBlock b && b.ore == ore)).min(Comparator.comparingDouble(p -> p.distSqr(middle))).orElseThrow();
		});
	}

	private static boolean flat(Land.Ore ore, BlockPos p) {
		int x = Scale.tile(p.getX());
		int z = Scale.tile(p.getZ());
		int is = SimHost.active().chunk(FactoryLand.SURFACE, x >> 5, z >> 5).ore()[ChunkData.index(x, z)];
		return is > 0 && SimHost.active().protos().resources.get(is - 1).name().equals(ore.resource);
	}

	/** Digs until there are so many more in the bag. */
	private void ore(Land.Ore ore, String item, int many) {
		Sites.Site f = field(ore);
		BlockPos p = lies(f, ore);
		int walk = host(s -> (int) Math.sqrt(player(s).distanceToSqr(Vec3.atCenterOf(p))));
		int before = has(item);
		stand(p.getX() - 0.5, p.getY() + 1, p.getZ() + 0.5, p.getX() + 0.5, p.getY() + 1.0, p.getZ() + 0.5);
		this.context.waitFor(mc -> !mc.level.getBlockState(p).isAir(), 600);

		while (has(item) < before + many) {
			// One of stone lasts for 131.
			hold(i -> i.is(ItemTags.PICKAXES));
			digs(many + " " + item, 20 + many * 4, () -> has(item) >= before + many || !host(s -> player(s).getMainHandItem().is(ItemTags.PICKAXES)));
		}

		says("dug " + many + " " + item + " after a walk of " + walk + " blocks");
	}

	// ---- by the factory's ----

	private static String recipeLabel(String name) {
		return Names.of(Names.Kind.RECIPE, name).getString();
	}

	private void point(double[] at) {
		check(at != null, "there is something to click");
		double scale = this.context.computeOnClient(mc -> (double) mc.getWindow().getGuiScale());
		this.input.setCursorPos(at[0] * scale, at[1] * scale);
		this.context.waitTicks(2);
	}

	private void click(double[] at, int button) {
		point(at);
		this.input.pressMouse(button);
		this.context.waitTicks(4);
	}

	private void hands() {
		this.input.pressKey(o -> Hands.OPEN);
		this.context.waitFor(mc -> mc.gui.screen() instanceof HandScreen);
		this.context.waitTicks(4);
	}

	private void closes() {
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitFor(mc -> mc.gui.screen() == null);
		this.context.waitTicks(4);
	}

	/** By hand, what is missing for it made first, as many clicks as it takes. */
	private void makes(String name, int clicks) {
		String label = recipeLabel(name);
		int before = has(name);
		hands();
		turnsTo(label);

		for (int i = 0; i < clicks; i++) {
			click(button(label), InputConstants.MOUSE_BUTTON_LEFT);
		}

		until(label + " is made " + clicks + " times", 30 + clicks * 20, () -> has(name) >= before + clicks && this.context.computeOnClient(mc -> Hands.now().jobs().isEmpty()));
		closes();
		says("made " + (has(name) - before) + " " + name);
	}

	/** What one builds, its middle in tiles, and where it faces. */
	private record Part(String name, double x, double z, int dir) {
		/** Turned by quarters about the corner of all. */
		Part turned(int quarters) {
			Part p = this;

			for (int i = 0; i < quarters; i++) {
				p = new Part(p.name, -p.z, p.x, p.dir + 4 & 15);
			}

			return p;
		}

		/** What has no front stands one way only. */
		Part stands() {
			return proto(this.name).is(Layout.PF_TURNS) ? this : new Part(this.name, this.x, this.z, 0);
		}

		Part moved(int dx, int dz) {
			return new Part(this.name, this.x + dx, this.z + dz, this.dir);
		}
	}

	private static Protos.EntityProto proto(String name) {
		return SimHost.active().protos().entities.stream().filter(p -> p.name().equals(name)).findFirst().orElseThrow();
	}

	private static ChunkData.Entity entity(Part p) {
		Protos protos = SimHost.active().protos();
		return new ChunkData.Entity(-1, protos.entities.indexOf(proto(p.name)), (int) (p.x * 256), (int) (p.z * 256), p.dir, protos.baseQuality, 0);
	}

	/** The core's name for this height of the overworld, or -1 as long as nothing stands on it. */
	private int surface(ServerLevel level, int y) {
		return this.flat ? FactoryLand.SURFACE : Surfaces.in(level).stream().filter(h -> h.y() == y).map(Surfaces.Sheet::surface).findFirst().orElse(-1);
	}

	/** Where all of it has room at once, moved as little as can be; and the drills are on the ore. As a player steps aside from a tree. What is to come yet keeps its place, and a tile round it. */
	private List<Part> beside(int y, List<Part> all, Land.Ore under, List<Part> keep) {
		return host(s -> {
			ServerLevel level = s.overworld();

			for (int r = 0; r <= 12; r++) {
				for (int dz = -r; dz <= r; dz++) {
					for (int dx = -r; dx <= r; dx++) {
						int mx = dx;
						int mz = dz;
						List<Part> here = Math.max(Math.abs(dx), Math.abs(dz)) < r ? List.of() : all.stream().map(p -> p.moved(mx, mz)).toList();

						if (!here.isEmpty() && here.stream().allMatch(p -> room(level, y, p) && keep.stream().noneMatch(k -> Math.abs(k.x - p.x) < 3 && Math.abs(k.z - p.z) < 3) && (!p.name.endsWith("mining-drill") || digs(level, y, p, under)))) {
							return here;
						}
					}
				}
			}

			throw new AssertionError("no room for " + all + " on " + y);
		});
	}

	/** Whether there is ore under every tile of a drill. */
	private boolean digs(ServerLevel level, int y, Part drill, Land.Ore ore) {
		ChunkData.Entity e = entity(drill);
		Protos.EntityProto o = proto(drill.name);

		for (int z = e.minZ(o); z < e.minZ(o) + e.depth(o); z++) {
			for (int x = e.minX(o); x < e.minX(o) + e.width(o); x++) {
				BlockPos p = new BlockPos(Scale.block(x), y - 1, Scale.block(z));

				if (!(this.flat ? flat(ore, p) : level.getBlockState(p).getBlock() instanceof FieldBlock b && b.ore == ore)) {
					return false;
				}
			}
		}

		return true;
	}

	private ChunkData.Entity at(int y, Part p) {
		return host(s -> {
			int surface = surface(s.overworld(), y);
			ChunkData.Entity e = surface < 0 ? null : SimHost.active().at(surface, (int) Math.floor(p.x - 0.01), (int) Math.floor(p.z - 0.01));
			return e != null && SimHost.active().protos().entity(e.proto()).name().equals(p.name) ? e : null;
		});
	}

	/** From its middle one may aim so far off, in blocks, and still set it there. */
	private static final double WIDE = 0.9;

	/** Builds it with the item in hand: aims at the near part of its middle, as what is large keeps off the player, turns it with the key until it faces the right way, clicks. */
	private ChunkData.Entity builds(int y, Part what) {
		hold(named(what.name));
		double x = Scale.blocks(what.x);
		double z = Scale.blocks(what.z);
		int[] half = host(s -> {
			ChunkData.Entity e = entity(what);
			return new int[] {e.width(proto(what.name)), e.depth(proto(what.name))};
		});
		String seen = "";

		for (BlockPos p : round(x, y, z, 0, WIDE)) {
			// Not on the spot itself, though one would be set beside it.
			if (p.getY() != y || Math.abs(p.getX() + 0.5 - x) < half[0] + 0.3 && Math.abs(p.getZ() + 0.5 - z) < half[1] + 0.3) {
				continue;
			}

			stand(p.getX() + 0.5, p.getY(), p.getZ() + 0.5, Math.clamp(p.getX() + 0.5, x - WIDE, x + WIDE), y, Math.clamp(p.getZ() + 0.5, z - WIDE, z + WIDE));

			for (int turn = 0; turn < 4 && !Boolean.TRUE.equals(this.context.computeOnClient(mc -> Interaction.ghost(mc) != null && Interaction.ghost(mc).dir() == what.dir)); turn++) {
				this.input.pressKey(Interaction.ROTATE);
				this.context.waitTicks(3);
			}

			Placing.Ghost g = this.context.computeOnClient(Interaction::ghost);
			seen = "from " + p + " " + g;

			if (g != null && g.x() == (int) (what.x * 256) && g.z() == (int) (what.z * 256) && g.dir() == what.dir && g.y() == y && g.clear()) {
				this.input.pressKey(o -> o.keyUse);
				until(what + " stands", 15, () -> at(y, what) != null);
				this.context.waitTicks(4);
				return at(y, what);
			}
		}

		shot("stuck");
		throw new AssertionError("no place from which to build " + what + " on " + y + ": " + seen);
	}

	/** Opens a machine by looking at it and pressing the button. */
	private void opens(int y, Part what) {
		int id = at(y, what).id();
		int[] size = host(s -> new int[] {entity(what).width(proto(what.name)), entity(what).depth(proto(what.name))});
		double x = Scale.blocks(what.x);
		double z = Scale.blocks(what.z);
		// From any side one can stand at.
		List<BlockPos> stands = host(s -> BlockPos.betweenClosedStream((int) x - size[0] - 3, y, (int) z - size[1] - 3, (int) x + size[0] + 3, y, (int) z + size[1] + 3).map(BlockPos::immutable)
				.filter(p -> free(s.overworld(), p)).sorted(Comparator.comparingDouble(p -> Vec3.atCenterOf(p).distanceToSqr(x, y, z))).toList());

		for (BlockPos p : stands) {
			double ax = Math.clamp(p.getX() + 0.5, x - size[0] + 0.7, x + size[0] - 0.7);
			double az = Math.clamp(p.getZ() + 0.5, z - size[1] + 0.7, z + size[1] - 0.7);

			for (double up : new double[] {0.6, 0.25, 1.2}) {
				stand(p.getX() + 0.5, p.getY(), p.getZ() + 0.5, ax, y + up, az);

				if (this.context.computeOnClient(mc -> Interaction.target() != null && Interaction.target().entity().id() == id)) {
					// With a machine in hand a click would build it against this one, as the outline shows.
					if (this.context.computeOnClient(mc -> Interaction.ghost(mc) != null)) {
						int other = this.context.computeOnClient(mc -> IntStream.range(0, 9).filter(i -> !mc.player.getInventory().getItem(i).has(Throughput.SIM_ITEM)).findFirst().orElse(-1));
						check(other >= 0, "something else to take in hand: " + bag());
						this.input.pressKey(o -> o.keyHotbarSlots[other]);
						this.context.waitTicks(4);
						this.putAway++;
					}

					this.input.pressKey(o -> o.keyUse);
					until("a click opens " + what, 10, () -> this.context.computeOnClient(mc -> mc.gui.screen() instanceof SimScreen));
					this.context.waitTicks(4);
					return;
				}
			}
		}

		shot("stuck");
		throw new AssertionError("nowhere to open " + what);
	}

	private void fuels(int pieces) {
		puts("coal", Layout.ROLE_FUEL, false, pieces);
	}

	/** Out of the open machine's screen: a stack of the player's, or the half of it with the right button, onto a slot. */
	private void puts(String item, int role, boolean half) {
		puts(item, role, half, 0);
	}

	/** @param pieces so many one by one with the right button; 0 for all that is on the cursor */
	private void puts(String item, int role, boolean half, int pieces) {
		int slot = this.context.computeOnClient(mc -> IntStream.range(0, 36).filter(i -> named(item).test(mc.player.containerMenu.getSlot(i).getItem())).findFirst().orElse(-1));
		check(slot >= 0, item + " is in the bag: " + bag());
		click(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).playerSlotCentre(slot)), half ? InputConstants.MOUSE_BUTTON_RIGHT : InputConstants.MOUSE_BUTTON_LEFT);
		double[] to = this.context.computeOnClient(mc -> IntStream.range(0, 4).mapToObj(i -> ((SimScreen) mc.gui.screen()).slotCentre(role, i)).filter(Objects::nonNull).findFirst().orElse(null));
		check(to != null, "there is a slot for " + item);

		for (int i = 0; i < Math.max(1, pieces); i++) {
			click(to, pieces > 0 ? InputConstants.MOUSE_BUTTON_RIGHT : InputConstants.MOUSE_BUTTON_LEFT);
		}

		this.context.waitTicks(4);

		// What it does not take goes back.
		if (this.context.computeOnClient(mc -> !mc.player.containerMenu.getCarried().isEmpty())) {
			click(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).playerSlotCentre(slot)), InputConstants.MOUSE_BUTTON_LEFT);
		}
	}

	/** With Shift: all that goes where it belongs. */
	private void shiftClick(double[] at) {
		// Minecraft's own slots take it where the mouse rests.
		point(at);
		this.context.runOnClient(mc -> {
			MouseButtonEvent e = new MouseButtonEvent(at[0], at[1], new MouseButtonInfo(InputConstants.MOUSE_BUTTON_LEFT, InputConstants.MOD_SHIFT));
			mc.gui.screen().mouseClicked(e, false);
			mc.gui.screen().mouseReleased(e);
		});
		this.context.waitTicks(4);
	}

	private void quick(String item) {
		int slot = this.context.computeOnClient(mc -> IntStream.range(0, 36).filter(i -> named(item).test(mc.player.containerMenu.getSlot(i).getItem())).findFirst().orElse(-1));
		check(slot >= 0, item + " is in the bag: " + bag());
		shiftClick(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).playerSlotCentre(slot)));
	}

	private void takes(int y, Part from, int role) {
		opens(y, from);
		shiftClick(this.context.computeOnClient(mc -> ((SimScreen) mc.gui.screen()).slotCentre(role, 0)));
		closes();
	}

	private int inside(int y, Part in, int role, String item) {
		ChunkData.Entity e = at(y, in);
		return host(s -> {
			int id = SimHost.active().protos().itemId(item);
			EntityDetail.Inventory inv = SimHost.active().entity(e.id()).inventory(role);
			return inv == null ? 0 : inv.slots().stream().filter(k -> k.item() == id).mapToInt(EntityDetail.Slot::count).sum();
		});
	}

	private boolean known(String tech) {
		return host(s -> {
			List<Protos.TechProto> all = SimHost.active().protos().techs;
			int t = IntStream.range(0, all.size()).filter(i -> all.get(i).name().equals(tech)).findFirst().orElseThrow();
			return SimHost.active().force(0).research().techs().get(t).level() > 0;
		});
	}

	// ---- the evening ----

	private void evening() {
		command("gamerule advance_time false");
		command("time set noon");
		command("gamerule spawn_mobs false");
		until("the land is there", 60, () -> host(s -> SimHost.active() != null && (!this.flat || Surfaces.of(s.overworld()) == FactoryLand.SURFACE && SimHost.active().stats().entities() > 0)));
		this.context.waitTicks(60);
		this.context.waitFor(mc -> mc.levelRenderer.hasRenderedAllSections(), 6000);
		says("begins; the chat says " + this.chat);
		shot("start");
		this.chat.clear();
		type("throughput field");
		until("the way to the ores", 60, () -> this.chat.stream().filter(t -> t.contains(" blocks ")).count() == 4);
		says("told " + this.chat);
		hands();
		shot("hands-empty");
		closes();
		begins();
		// One of wood lasts for 59.
		ore(Land.Ore.STONE, "stone", 58);
		pickaxe();
		ore(Land.Ore.COAL, "coal", 60);
		copper();
		iron();
		power();
		science();
		int food = host(s -> player(s).getFoodData().getFoodLevel());
		says("done; food left " + food);
		check(!this.flat || food >= 19, "nobody gets hungry where there is nothing to eat: " + food);
	}

	private void pickaxe() {
		// The table is where the wood was.
		face(this.table);
		this.input.pressKey(o -> o.keyUse);
		this.context.waitFor(mc -> mc.player.containerMenu instanceof CraftingMenu);
		this.context.waitTicks(3);
		crafts("a pickaxe of stone", 3, COBBLE, COBBLE, COBBLE, null, STICK, null, null, STICK, null);
		this.input.pressKey(InputConstants.KEY_ESCAPE);
		this.context.waitTicks(4);
		check(has(i -> i.is(Items.STONE_PICKAXE)) == 3, "three pickaxes of stone, for what is to be dug");
		this.context.runOnClient(mc -> {
			for (int i = 0; i < 36; i++) {
				// The better one is taken from here on.
				if (mc.player.getInventory().getItem(i).is(Items.WOODEN_PICKAXE)) {
					int slot = i < 9 ? 36 + i : i;
					mc.gameMode.handleContainerInput(mc.player.inventoryMenu.containerId, slot, 0, ContainerInput.THROW, mc.player);
				}
			}
		});
		this.context.waitTicks(4);
	}

	private final List<Part> copperFurnaces = new ArrayList<>();

	/** Ten plates of copper open the first things that work by current; more is needed for the lab. */
	private void copper() {
		if (has("stone-furnace") < 2) {
			makes("stone-furnace", 2);
		}

		shot("hands-first");
		ore(Land.Ore.COPPER, "copper-ore", 44);
		Sites.Site f = field(Land.Ore.COPPER);
		int y = f.y() + 1;

		for (int i = 0; i < 2; i++) {
			Part furnace = beside(y, List.of(new Part("stone-furnace", f.x() + 3 * i, f.z(), 0)), null, List.of()).getFirst();
			builds(y, furnace);
			opens(y, furnace);
			fuels(5);
			puts("copper-ore", Layout.ROLE_INPUT, i == 0);

			if (i == 0) {
				shot("furnace");
			}

			closes();
			this.copperFurnaces.add(furnace);
		}

		says("copper is in the furnaces");
	}

	/** A drill into a furnace, a drill over a belt and an arm into another, and by hand what these are too slow for. */
	private void iron() {
		int furnaces = has("stone-furnace");
		ore(Land.Ore.IRON, "iron-ore", 60);
		Sites.Site f = field(Land.Ore.IRON);
		int y = f.y() + 1;
		// Two that stand by themselves are filled by hand; the line comes where all of it has room.
		List<Part> line = beside(y, List.of(new Part("burner-mining-drill", f.x(), f.z() + 4, 0), new Part("stone-furnace", f.x(), f.z() + 2, 0), new Part("burner-mining-drill", f.x() + 4, f.z() + 4, 0),
				new Part("transport-belt", f.x() + 3.5, f.z() + 2.5, 0), new Part("transport-belt", f.x() + 3.5, f.z() + 1.5, 0), new Part("transport-belt", f.x() + 3.5, f.z() + 0.5, 0),
				new Part("burner-inserter", f.x() + 3.5, f.z() - 0.5, 8), new Part("stone-furnace", f.x() + 4, f.z() - 2, 0)), Land.Ore.IRON, List.of());
		int x = (int) line.getFirst().x;
		int z = (int) line.getFirst().z;
		List<Part> smelts = new ArrayList<>();

		if (furnaces < 4) {
			makes("stone-furnace", 4 - furnaces);
		}

		for (int i = 0; i < 2; i++) {
			Part furnace = beside(y, List.of(new Part("stone-furnace", x - 5, z - 4 * i, 0)), null, line).getFirst();
			builds(y, furnace);
			opens(y, furnace);
			fuels(5);
			puts("iron-ore", Layout.ROLE_INPUT, i == 0);
			closes();
			smelts.add(furnace);
		}

		// Meanwhile the copper is done.
		until("copper is smelted", 90, () -> known("electronics"));
		says("the chat says " + this.chat);
		until("iron is smelted", 120, () -> smelts.stream().mapToInt(p -> inside(y, p, Layout.ROLE_OUTPUT, "iron-plate")).sum() >= 30);
		smelts.forEach(p -> takes(y, p, Layout.ROLE_OUTPUT));

		if (has("burner-mining-drill") < 2) {
			makes("burner-mining-drill", 2);
		}

		Part drill = line.get(0);
		Part furnace = line.get(1);
		builds(y, drill);

		// Those in the bag went into the drills.
		if (has("stone-furnace") < 1) {
			makes("stone-furnace", 1);
		}

		builds(y, furnace);

		for (Part p : List.of(drill, furnace)) {
			opens(y, p);
			fuels(5);
			closes();
		}

		until("the drill feeds the furnace", 60, () -> inside(y, furnace, Layout.ROLE_OUTPUT, "iron-plate") > 0);
		stand(Scale.blocks(x) + 6, y, Scale.blocks(z) + 4, Scale.blocks(x), y + 1, Scale.blocks(z - 1));
		shot("drill");
		says("a drill and a furnace work");

		if (has("transport-belt") < 3) {
			makes("transport-belt", 2);
		}

		if (has("burner-inserter") < 1) {
			makes("burner-inserter", 1);
		}

		if (has("stone-furnace") < 1) {
			makes("stone-furnace", 1);
		}

		Part second = line.get(2);
		Part arm = line.get(6);
		Part end = line.get(7);
		builds(y, second);

		for (int i = 0; i < 3; i++) {
			builds(y, line.get(3 + i));
		}

		builds(y, end);
		builds(y, arm);

		for (Part p : List.of(second, arm)) {
			opens(y, p);
			fuels(5);
			closes();
		}

		// Logs burn as well as coal does.
		opens(y, end);
		puts("wood", Layout.ROLE_FUEL, false, 1);
		closes();
		check(inside(y, end, Layout.ROLE_FUEL, "wood") == 1 || status(y, end) == Layout.STATUS_WORKING, "a log is fuel for a furnace");

		until("drill, belt, arm and furnace make a plate", 90, () -> inside(y, end, Layout.ROLE_OUTPUT, "iron-plate") > 0);
		opens(y, end);
		fuels(4);
		closes();
		stand(Scale.blocks(x) - 1, y, Scale.blocks(z) - 14, Scale.blocks(x + 3), y + 1, Scale.blocks(z - 4));
		shot("line");
		says("a drill, a belt, an arm and a furnace work");
		Throughput.LOG.info("EVENING put away {} times to open a machine", this.putAway);
		// The rest by hand, for a lab wants a lot.
		ore(Land.Ore.IRON, "iron-ore", 100);

		for (int i = 0; i < 2; i++) {
			Part p = smelts.get(i);
			opens(y, p);
			puts("iron-ore", Layout.ROLE_INPUT, i == 0);
			closes();
		}

		for (Part p : List.of(furnace, end)) {
			opens(y, p);
			puts("iron-ore", Layout.ROLE_INPUT, p == furnace);
			closes();
		}

		until("fifty plates open the power", 200, () -> known("steam-power"));
		says("the chat says " + this.chat);
		until("the rest is smelted", 260, () -> Stream.concat(smelts.stream(), Stream.of(furnace, end)).mapToInt(p -> inside(y, p, Layout.ROLE_OUTPUT, "iron-plate")).sum() >= 130);
		smelts.forEach(p -> takes(y, p, Layout.ROLE_OUTPUT));
		takes(y, furnace, Layout.ROLE_OUTPUT);
		takes(y, end, Layout.ROLE_OUTPUT);
		says("iron");
		int cy = field(Land.Ore.COPPER).y() + 1;
		this.copperFurnaces.forEach(p -> takes(cy, p, Layout.ROLE_OUTPUT));
		says("copper");
		hands();
		shot("hands-power");
		closes();
	}

	private static final Part PUMP = new Part("offshore-pump", 0.5, 0.5, 0);
	private static final Part PIPE = new Part("pipe", 0.5, 1.5, 0);
	private static final Part BOILER = new Part("boiler", 1, 3.5, 4);
	private static final Part ENGINE = new Part("steam-engine", 4.5, 3.5, 4);
	private static final Part POLE = new Part("small-electric-pole", 4.5, 5.5, 0);
	private static final Part LAB = new Part("lab", 2.5, 6.5, 0);
	private static final Part MAKER = new Part("assembling-machine-1", 6.5, 6.5, 0);
	private List<Part> plant;
	private int plantY;

	/** Where the whole of it has room by the water, nearest to where one is. As a player looks for it, but quicker. */
	private void shore() {
		List<Part> all = List.of(PUMP, PIPE, BOILER, ENGINE, POLE, LAB, MAKER);
		int[] found = {0};
		long start = System.nanoTime();

		for (int r = 0; r <= 14 && this.plant == null; r++) {
			int ring = r;
			host(s -> {
				ServerLevel level = s.overworld();
				int mx = player(s).getBlockX() >> 4;
				int mz = player(s).getBlockZ() >> 4;

				for (int cz = mz - ring; cz <= mz + ring; cz++) {
					for (int cx = mx - ring; cx <= mx + ring; cx++) {
						if (Math.max(Math.abs(cx - mx), Math.abs(cz - mz)) != ring) {
							continue;
						}

						for (int tz = cz * 8; tz < cz * 8 + 8; tz++) {
							for (int tx = cx * 8; tx < cx * 8 + 8; tx++) {
								BlockPos ground = level.getHeightmapPos(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, new BlockPos(Scale.block(tx), 0, Scale.block(tz)));

								if (!level.getFluidState(ground.below()).isEmpty()) {
									continue;
								}

								for (int q = 0; q < 4; q++) {
									Part pump = PUMP.turned(q);
									int quarters = q;
									int dx = tx - (int) Math.floor(pump.x);
									int dz = tz - (int) Math.floor(pump.z);
									int y = ground.getY();

									if (!Shore.wet(level, y, entity(pump.moved(dx, dz)))) {
										continue;
									}

									found[0]++;
									List<Part> here = all.stream().map(p -> p.turned(quarters).moved(dx, dz).stands()).toList();

									if (this.plant == null && here.stream().allMatch(p -> room(level, y, p))) {
										this.plant = here;
										this.plantY = y;
									}
								}
							}
						}
					}
				}

				return null;
			});
		}

		check(this.plant != null, "there is level ground by water within 220 blocks for a first plant; places for a pump: " + found[0]);
		int far = host(s -> (int) Math.hypot(player(s).getX() - Scale.blocks(this.plant.getFirst().x), player(s).getZ() - Scale.blocks(this.plant.getFirst().z)));
		says("room by the water " + far + " blocks from the iron, at height " + this.plantY + " after " + found[0] + " places for a pump and " + (System.nanoTime() - start) / 1_000_000 + " ms");
	}

	/** Free, and on solid ground. */
	private boolean room(ServerLevel level, int y, Part p) {
		int surface = surface(level, y);
		ChunkData.Entity e = entity(p);
		Protos.EntityProto o = proto(p.name);

		for (int z = e.minZ(o); z < e.minZ(o) + e.depth(o); z++) {
			for (int x = e.minX(o); x < e.minX(o) + e.width(o); x++) {
				if (surface >= 0 && SimHost.active().at(surface, x, z) != null) {
					return false;
				}

				for (int k = 0; k < 4; k++) {
					BlockPos below = new BlockPos(Scale.block(x) + (k & 1), y - 1, Scale.block(z) + (k >> 1));

					if (!level.getBlockState(below).isCollisionShapeFullBlock(level, below)) {
						return false;
					}
				}
			}
		}

		return Obstacles.clear(level, y, e, o, (a, b) -> false);
	}

	private void power() {
		makes("offshore-pump", 1);

		if (has("stone-furnace") < 1) {
			makes("stone-furnace", 1);
		}

		makes("boiler", 1);
		makes("steam-engine", 1);
		// Boiler and engine take what pipes are in the bag.
		makes("pipe", 1);
		wood(1);
		makes("small-electric-pole", 1);
		hands();
		shot("hands-lab");
		closes();
		makes("lab", 1);
		// The factory hears of it a moment after the lab lies in the bag.
		until("a lab opens the first science", 10, () -> known("automation-science-pack"));
		says("the chat says " + this.chat);
		shore();

		for (Part p : this.plant.subList(0, 6)) {
			builds(this.plantY, p);
		}

		opens(this.plantY, this.plant.get(2));
		fuels(10);
		shot("boiler");
		closes();
		until("the lab has power", 60, () -> {
			int is = status(this.plantY, this.plant.get(5));
			return is != Layout.STATUS_NONE && is != Layout.STATUS_NO_POWER && is != Layout.STATUS_LOW_POWER;
		});
		Part engine = this.plant.get(3);
		Part lab = this.plant.get(5);
		stand(Scale.blocks(lab.x) - 8, this.plantY + 7, Scale.blocks(lab.z) + 8, Scale.blocks(engine.x), this.plantY + 1, Scale.blocks(engine.z));
		shot("plant");
		says("there is power");
	}

	private int status(int y, Part p) {
		int id = at(y, p).id();
		return host(s -> SimHost.active().entity(id).status());
	}

	private void science() {
		makes("automation-science-pack", 10);
		Part lab = this.plant.get(5);
		opens(this.plantY, lab);
		shot("lab");
		quick("automation-science-pack");
		click(button("Research"), InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTicks(4);
		shot("lab-research");
		String tech = Names.of(Names.Kind.TECHNOLOGY, "automation").getString();
		until("one can choose " + tech, 10, () -> button(tech) != null);
		click(button(tech), InputConstants.MOUSE_BUTTON_LEFT);
		click(button("Research now"), InputConstants.MOUSE_BUTTON_LEFT);
		shot("lab-chosen");
		closes();
		until("the lab finds out " + tech, 180, () -> known("automation"));
		says("the first research is done");
		int circuits = has("electronic-circuit");
		says("circuits left " + circuits);
		makes("assembling-machine-1", 1);
		Part maker = this.plant.get(6);
		builds(this.plantY, maker);
		makes("iron-gear-wheel", 3);
		opens(this.plantY, maker);
		// It has no recipe yet, so it asks for one.
		turnsTo(recipeLabel("automation-science-pack"));
		shot("assembler-choose");
		click(button(recipeLabel("automation-science-pack")), InputConstants.MOUSE_BUTTON_LEFT);
		this.context.waitTicks(10);
		quick("copper-plate");
		quick("iron-gear-wheel");
		shot("assembler-fed");
		closes();
		until("a machine makes science", 90, () -> inside(this.plantY, maker, Layout.ROLE_OUTPUT, "automation-science-pack") > 0);
		stand(Scale.blocks(maker.x) + 8, this.plantY + 5, Scale.blocks(maker.z) + 8, Scale.blocks(maker.x), this.plantY + 1, Scale.blocks(maker.z));
		shot("end");
		takes(this.plantY, maker, Layout.ROLE_OUTPUT);
	}

	private double[] button(String name) {
		return this.context.computeOnClient(mc -> mc.gui.screen() instanceof SimScreen s ? s.buttonCentre(name)
				: mc.gui.screen() instanceof HandScreen h ? h.buttonCentre(name) : null);
	}

	/** Through the groups of recipes, until this one is there. */
	private void turnsTo(String recipe) {
		until("the recipes are there", 10, () -> button("group 1") != null || button(recipe) != null);

		for (int i = 1; button(recipe) == null && button("group " + i) != null; i++) {
			click(button("group " + i), InputConstants.MOUSE_BUTTON_LEFT);
		}

		check(button(recipe) != null, "one can make " + recipe);
	}
}
