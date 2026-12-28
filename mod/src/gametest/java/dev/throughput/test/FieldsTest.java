package dev.throughput.test;

import dev.throughput.Throughput;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Land;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.PlacePayload;
import dev.throughput.sim.SimHost;
import dev.throughput.world.FieldBlock;
import dev.throughput.world.Obstacles;
import dev.throughput.world.Scale;
import dev.throughput.world.Sites;
import dev.throughput.world.Surfaces;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.function.BooleanSupplier;
import java.util.function.Function;
import jdk.jfr.Recording;
import jdk.jfr.consumer.RecordedEvent;
import jdk.jfr.consumer.RecordingFile;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.screenshot.TestScreenshotOptions;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.commands.CommandSource;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.core.BlockPos;
import net.minecraft.core.SectionPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.permissions.PermissionSet;
import net.minecraft.tags.BlockTags;
import net.minecraft.world.entity.item.ItemEntity;
import net.minecraft.world.item.Items;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.status.ChunkStatus;
import net.minecraft.world.level.levelgen.Heightmap;

/**
 * Fields of ore in a world as the game makes them. {@code -Pordinary=<file.tps>} adds drills, a pump
 * and a pickaxe on them.
 */
public final class FieldsTest implements FabricClientGameTest {
	private static final int DISTANCE = 20;
	private final List<String> wrong = new ArrayList<>();
	private ClientGameTestContext context;
	private TestSingleplayerContext game;

	private static void check(boolean ok, String what) {
		if (!ok) {
			throw new AssertionError(what);
		}
	}

	private void command(String c) {
		this.game.getServer().runCommand(c);
	}

	private <T> T host(Function<MinecraftServer, T> f) {
		return this.game.getServer().computeOnServer(f::apply);
	}

	private static ServerPlayer player(MinecraftServer s) {
		return s.getPlayerList().getPlayers().getFirst();
	}

	private void shot(String name) {
		this.context.takeScreenshot(TestScreenshotOptions.of("fields-" + name).withSize(1600, 900).disableCounterPrefix().withDestinationDir(Path.of("../../../run/screenshots")));
	}

	private void stand(double x, double y, double z, double atX, double atY, double atZ) {
		command(String.format(Locale.ROOT, "execute as @a anchored eyes run teleport @s %.2f %.2f %.2f facing %.2f %.2f %.2f", x, y, z, atX, atY, atZ));
		this.context.waitTicks(20);
		// Not waitForChunksRender: it wants the corners of the square too, which are never sent. And not a count: after a jump that is the land left behind.
		this.context.waitFor(mc -> there(mc.level, SectionPos.blockToSectionCoord(x), SectionPos.blockToSectionCoord(z)), 6000);
		this.context.waitTicks(3);
		this.context.waitFor(mc -> mc.levelRenderer.hasRenderedAllSections(), 6000);
	}

	/** Whether the land is there as far as one sees, round a chunk. */
	private static boolean there(ClientLevel level, int cx, int cz) {
		int far = DISTANCE - 2;

		for (int z = -far; z <= far; z++) {
			for (int x = -far; x <= far; x++) {
				if (x * x + z * z <= far * far && !level.getChunkSource().hasChunk(cx + x, cz + z)) {
					return false;
				}
			}
		}

		return true;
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

		throw new AssertionError("not in " + seconds + " s: " + what);
	}

	@Override
	public void runTest(ClientGameTestContext context) {
		if (!Which.runs(this, false)) {
			return;
		}

		this.context = context;
		int far = context.computeOnClient(mc -> mc.options.renderDistance().get());
		context.runOnClient(mc -> mc.options.renderDistance().set(DISTANCE));

		try (TestSingleplayerContext g = context.worldBuilder().setUseConsistentSettings(false).adjustSettings(w -> {
			w.setSeed(System.getProperty("throughput.test.seed", "3"));
			Which.fields(w);
		}).create()) {
			this.game = g;
			command("gamerule advance_time false");
			command("gamerule advance_weather false");
			command("time set noon");
			command("weather clear");
			command("gamemode spectator @a");
			Site[] all = new Site[Land.Ore.values().length];

			for (Land.Ore ore : Land.Ore.values()) {
				CompletableFuture<Optional<Sites.Site>> found = host(s -> Sites.nearest(s.overworld(), player(s).blockPosition(), ore));
				until("the nearest " + ore, 60, found::isDone);
				all[ore.ordinal()] = Site.of(found.join().orElseThrow());
				Throughput.LOG.info("FIELDS {} at {}", ore, all[ore.ordinal()]);
			}

			String file = System.getProperty("throughput.test.ordinary");

			if ("oil".equals(System.getProperty("throughput.test.which"))) {
				start(Path.of(file));
				oil(all[Land.Ore.OIL.ordinal()]);
				check(this.wrong.isEmpty(), "the wells are as they should be, but not so: " + this.wrong);
				return;
			}

			asked(all);
			double mx = 0;
			double mz = 0;

			for (int i = 0; i < 4; i++) {
				mx += all[i].x / 4.0;
				mz += all[i].z / 4.0;
			}

			stand(mx, 290, mz + 60, mx, 64, mz);
			this.context.waitTicks(100);
			shot("above");

			for (Land.Ore ore : Land.Ore.values()) {
				Site s = all[ore.ordinal()];
				stand(s.x, s.y + 45, s.z + 50, s.x, s.y, s.z);
				level(s, ore);
				shot(ore.name().toLowerCase(Locale.ROOT));
				// As somebody who walks up to it and comes to the edge of the clearing.
				double wx = s.x - s.reach * 0.9;
				double wz = s.z + s.reach * 0.35;
				stand(wx, 1.62 + host(h -> h.overworld().getHeight(Heightmap.Types.MOTION_BLOCKING_NO_LEAVES, (int) Math.floor(wx), (int) Math.floor(wz))), wz, s.x, s.y, s.z);
				shot(ore.name().toLowerCase(Locale.ROOT) + "-foot");
				stand(s.x - 3, s.y + 2.6, s.z + 5, s.x, s.y, s.z);
				shot(ore.name().toLowerCase(Locale.ROOT) + "-near");
			}

			cost();
			hands(all[Land.Ore.IRON.ordinal()]);

			if (file != null) {
				work(Path.of(file), all);
			}

			check(this.wrong.isEmpty(), "all fields are as they should be, but not so: " + this.wrong);
		} finally {
			context.runOnClient(mc -> mc.options.renderDistance().set(far));
		}

		Throughput.LOG.info("FIELDS all well");
	}

	/** In blocks: the middle, the ground, and how far it goes at most. */
	private record Site(int x, int z, int y, int reach) {
		static Site of(Sites.Site s) {
			return new Site(Scale.block(s.x()), Scale.block(s.z()), s.y(), Scale.block(s.patch().reach()));
		}
	}

	/** Noted, so that one run shows all of them and all the pictures; it fails at the end. */
	private void wants(boolean ok, String what) {
		if (!ok) {
			this.wrong.add(what);
			Throughput.LOG.error("FIELDS not so: {}", what);
		}
	}

	/** Somebody who may not cheat is told the way to the ores of the start, and not to the others. */
	private void asked(Site[] all) {
		List<String> told = new CopyOnWriteArrayList<>();
		host(s -> {
			CommandSource hears = new CommandSource() {
				@Override
				public void sendSystemMessage(Component text) {
					told.add(text.getString());
				}

				@Override
				public boolean acceptsSuccess() {
					return true;
				}

				@Override
				public boolean acceptsFailure() {
					return true;
				}

				@Override
				public boolean shouldInformAdmins() {
					return false;
				}
			};
			CommandSourceStack who = player(s).createCommandSourceStack().withSource(hears).withPermission(PermissionSet.NO_PERMISSIONS);
			// Refused at once, while the rest is still being looked for.
			s.getCommands().performPrefixedCommand(who, "throughput field oil");
			s.getCommands().performPrefixedCommand(who, "throughput field");
			return null;
		});
		until("the way to four ores", 60, () -> told.stream().filter(t -> t.contains(" blocks ")).count() == 4);
		int refused = told.size() - 4;
		Throughput.LOG.info("FIELDS told {}", told);
		wants(refused > 0 && told.stream().noneMatch(t -> t.startsWith("Oil")), "oil is to be found: " + told);
		double[] at = host(s -> new double[] {player(s).getX(), player(s).getZ()});

		for (int i = 0; i < 4; i++) {
			double dx = all[i].x - at[0];
			double dz = all[i].z - at[1];
			String name = Land.Ore.values()[i].name();
			wants(told.get(refused + i).equals(name.charAt(0) + name.substring(1).toLowerCase(Locale.ROOT) + ": " + (int) Math.hypot(dx, dz) + " blocks " + Sites.way(dx, dz)), "the way to " + name + ": " + told);
		}
	}

	/** Every block of a field lies at one height, with nothing solid on it, and each tile has all four. */
	private void level(Site f, Land.Ore ore) {
		int[] found = host(s -> {
			ServerLevel level = s.overworld();
			int[] n = new int[4];

			for (int z = f.z - f.reach & ~1; z <= f.z + f.reach; z += 2) {
				for (int x = f.x - f.reach & ~1; x <= f.x + f.reach; x += 2) {
					int here = 0;

					for (int k = 0; k < 4; k++) {
						BlockPos p = new BlockPos(x + k % 2, f.y, z + k / 2);
						here += field(level, p, ore) ? 1 : 0;
						n[2] += field(level, p, ore) && level.getBlockState(p.above()).isSolidRender() ? 1 : 0;

						for (int up = -6; up <= 6; up++) {
							n[3] += up != 0 && field(level, p.above(up), ore) ? 1 : 0;
						}
					}

					n[0] += here;
					n[1] += here % 4 != 0 ? 1 : 0;
				}
			}

			return n;
		});
		Throughput.LOG.info("FIELDS {}: {} blocks, {} tiles not whole, {} covered, {} at another height", ore, found[0], found[1], found[2], found[3]);
		wants(found[0] >= (ore == Land.Ore.OIL ? 4 : 100), "there is a field of " + ore);
		wants(found[1] == 0 && found[3] == 0, "tiles of " + ore + " are whole and all at one height");
		// A tree may stand at its edge and let a leaf hang down, but no hill lies on it.
		wants(found[2] <= Math.max(2, found[0] / 50), "nothing lies on " + ore);
	}

	private static boolean field(ServerLevel level, BlockPos p, Land.Ore ore) {
		return level.getBlockState(p).getBlock() instanceof FieldBlock f && f.ore == ore;
	}

	// ---- by hand ----

	private int pieces() {
		return host(s -> player(s).getInventory().countItem(Items.RAW_IRON)
				+ s.overworld().getEntitiesOfClass(ItemEntity.class, player(s).getBoundingBox().inflate(12), e -> e.getItem().is(Items.RAW_IRON)).stream().mapToInt(e -> e.getItem().getCount()).sum());
	}

	/** Digs so many pieces out of a block as a player does, with the button held down. */
	private void digs(int ground, int tx, int tz, int many) {
		BlockPos p = new BlockPos(Scale.block(tx), ground, Scale.block(tz));
		command("gamemode survival @a");
		command("clear @a");
		command("kill @e[type=item]");
		command("give @a iron_pickaxe");
		command(String.format(Locale.ROOT, "execute as @a anchored eyes run teleport @s %.1f %d %.1f facing %.1f %.1f %.1f", p.getX() - 1.5, ground + 1, p.getZ() + 0.5, p.getX() + 0.5, ground + 1.0, p.getZ() + 0.5));
		this.context.waitTicks(15);
		BlockState was = host(s -> s.overworld().getBlockState(p));
		// Land that has not arrived yet is air as well.
		this.context.waitFor(mc -> mc.level.getBlockState(p).getBlock() == was.getBlock() && mc.level.getBlockState(p.above()).isAir(), 600);
		this.context.waitTicks(5);
		this.context.getInput().holdKey(o -> o.keyAttack);
		Set<String> seen = new TreeSet<>();
		until(many + " pieces are dug", 30, () -> {
			seen.add(this.context.computeOnClient(mc -> mc.level.getBlockState(p).getBlock().toString()));
			return pieces() >= many;
		});
		this.context.getInput().releaseKey(o -> o.keyAttack);
		this.context.waitTicks(5);
		check(pieces() == many, "a piece at a time: " + pieces());
		check(seen.size() == 1, "the block is never seen to go: " + seen);
		check(host(s -> s.overworld().getBlockState(p)).getBlock() == was.getBlock(), "and it stays");
		check(host(s -> player(s).getMainHandItem().getDamageValue()) == many, "the pickaxe wears as ever");
	}

	private void hands(Site iron) {
		int tx = Scale.tile(iron.x) + 4;
		int tz = Scale.tile(iron.z);
		digs(iron.y, tx, tz, 3);
		shot("by-hand");
		BlockPos p = new BlockPos(Scale.block(tx), iron.y, Scale.block(tz));
		int[] took = host(s -> {
			ServerLevel level = s.overworld();
			BlockState poor = level.getBlockState(p).setValue(FieldBlock.RICH, 0);
			check(poor.is(BlockTags.WITHER_IMMUNE) && poor.is(BlockTags.DRAGON_IMMUNE) && !poor.is(BlockTags.ENDERMAN_HOLDABLE), "nothing else takes a field away");

			for (int k = 0; k < 4; k++) {
				level.setBlock(p.offset(k % 2, 0, k / 2), poor, 2);
			}

			int n = 0;

			while (field(level, p, Land.Ore.IRON) && n < 1000) {
				player(s).gameMode.destroyBlock(p);
				n++;
			}

			int bare = 0;

			for (int k = 0; k < 4; k++) {
				BlockState b = level.getBlockState(p.offset(k % 2, 0, k / 2));
				bare += !(b.getBlock() instanceof FieldBlock) && b.isSolidRender() ? 1 : 0;
			}

			return new int[] {n, bare};
		});
		Throughput.LOG.info("FIELDS a tile of 20 gave {} pieces by hand", took[0]);
		check(took[0] < 1000 && took[1] == 4, "used up, all of the tile is bare ground: " + took[1] + " blocks after " + took[0]);
		BlockPos next = p.offset(0, 0, 2);
		command("clear @a");
		command("kill @e[type=item]");
		this.context.waitTicks(3);
		host(s -> {
			player(s).gameMode.destroyBlock(next);
			check(field(s.overworld(), next, Land.Ore.IRON), "with bare hands it stays too");
			return null;
		});
		check(pieces() == 0, "and gives nothing");
		command("gamemode creative @a");
		this.context.waitTicks(3);
		host(s -> {
			player(s).gameMode.destroyBlock(next);
			check(s.overworld().getBlockState(next).isAir(), "who builds in Creative clears it away");
			return null;
		});
		command("gamemode spectator @a");
	}

	// ---- with a factory ----

	private static int proto(String name) {
		return SimHost.active().protos().entities.stream().map(Protos.EntityProto::name).toList().indexOf(name);
	}

	private int surface(int y) {
		return host(s -> Surfaces.in(s.overworld()).stream().filter(h -> h.y() == y).mapToInt(Surfaces.Sheet::surface).findFirst().orElse(-1));
	}

	/** What the core has in a tile, or -1. */
	private int left(int y, int tx, int tz) {
		int surface = surface(y);
		return surface < 0 ? -1 : host(s -> {
			for (ChunkData.Ore o : SimHost.active().read(surface, tx >> 5, tz >> 5).data().ore) {
				if (o.tile() == ChunkData.index(tx, tz)) {
					return o.amount();
				}
			}

			return -1;
		});
	}

	private ChunkData.Entity place(String name, int y, int tx, int tz, int dir) {
		this.game.getServer().runOnServer(s -> {
			Protos.EntityProto p = SimHost.active().protos().entity(proto(name));
			SimHost.active().place(player(s), new PlacePayload(y, proto(name), tx * 256 + p.w() * 128, tz * 256 + p.h() * 128, (byte) dir, (byte) SimHost.active().protos().qualityId(null)));
		});
		until(name + " is built", 10, () -> surface(y) >= 0 && entity(y, tx, tz) != null);
		return entity(y, tx, tz);
	}

	private ChunkData.Entity entity(int y, int tx, int tz) {
		int surface = surface(y);
		return host(s -> SimHost.active().at(surface, tx, tz));
	}

	private int inside(int y, int tx, int tz, String item) {
		int id = entity(y, tx, tz).id();
		return host(s -> SimHost.active().entity(id).inventories().stream().flatMap(i -> i.slots().stream()).filter(i -> i.item() == SimHost.active().protos().itemId(item))
				.mapToInt(EntityDetail.Slot::count).sum());
	}

	private void start(Path file) {
		command("gamemode creative @a");
		command("throughput start " + file);
		this.context.waitFor(mc -> ThroughputClient.any() != null);
	}

	private void work(Path file, Site[] all) {
		start(file);
		Site iron = all[Land.Ore.IRON.ordinal()];
		int y = iron.y + 1;
		int tx = Scale.tile(iron.x);
		int tz = Scale.tile(iron.z);
		stand(iron.x - 4, y + 3, iron.z + 8, iron.x, y, iron.z);
		int[] blocks = new int[25];

		for (int i = 0; i < 25; i++) {
			BlockPos p = new BlockPos(Scale.block(tx - 1 + i % 5), iron.y, Scale.block(tz - 1 + i / 5));
			blocks[i] = host(s -> field(s.overworld(), p, Land.Ore.IRON) ? FieldBlock.amount(s.overworld().getBlockState(p)) : 0);
		}

		place("electric-mining-drill", y, tx, tz, 4);
		place("iron-chest", y, tx + 3, tz + 1, 0);

		for (int i = 0; i < 25; i++) {
			int has = left(y, tx - 1 + i % 5, tz - 1 + i / 5);
			check(Math.max(0, has) <= blocks[i] && has >= blocks[i] - 5 || blocks[i] == 0, "the core has " + has + " where the blocks have " + blocks[i]);
		}

		// Sun enough for one drill.
		for (int i = 0; i < 3; i++) {
			place("solar-panel", y, tx - 4, tz + 5 + 3 * i - 3, 0);
		}

		place("medium-electric-pole", y, tx - 1, tz + 3, 0);
		until("a drill mines the field", 60, () -> inside(y, tx + 3, tz + 1, "iron-ore") >= 2);
		shot("drill");

		// By hand it is a piece at a time, for the sim too; the drill may have taken one meanwhile.
		int full = left(y, tx - 1, tz + 1);
		digs(iron.y, tx - 1, tz + 1, 2);
		int then = left(y, tx - 1, tz + 1);
		check(then == full - 2 || then == full - 3, "two pieces by hand: " + full + " and then " + then);
		command("gamemode creative @a");

		// A quarter of a tile cleared away is a quarter less for the drill.
		BlockPos dug = new BlockPos(Scale.block(tx - 1), iron.y, Scale.block(tz - 1));
		int before = left(y, tx - 1, tz - 1);
		command("setblock " + dug.getX() + " " + dug.getY() + " " + dug.getZ() + " air destroy");
		this.context.waitTicks(10);
		int after = left(y, tx - 1, tz - 1);
		check(before > 4 && Math.abs(after - before * 3 / 4) <= 3, "dug by hand: " + before + " and then " + after);

		// The last of the ore near by, and then where nobody is.
		int surface = surface(y);
		int resource = host(s -> SimHost.active().protos().resources.stream().map(Protos.ResourceProto::name).toList().indexOf("iron-ore"));

		for (int turn = 0; turn < 2; turn++) {
			int row = turn;

			if (turn == 1) {
				command("execute as @a run teleport @s 6000 150 6000");
				until("it is unloaded", 40, () -> host(s -> s.overworld().getChunkSource().getChunkNow(Scale.gameChunk(tx), Scale.gameChunk(tz)) == null));
			}

			this.game.getServer().runOnServer(s -> {
				List<Action.OreTile> tiles = new ArrayList<>();

				for (int i = 0; i < 25; i++) {
					// The rest is taken away without a word, so that the drill comes to these.
					tiles.add(new Action.OreTile(tx - 1 + i % 5, tz - 1 + i / 5, resource, i == 6 + row ? 1 : 0));
				}

				SimHost.active().tell(Action.setOre(surface, tiles));
			});
			until("the tile is used up", 40, () -> left(y, tx + row, tz) < 0);

			if (turn == 1) {
				stand(iron.x - 4, y + 3, iron.z + 8, iron.x, y, iron.z);
			}

			BlockPos p = new BlockPos(Scale.block(tx + row), iron.y, Scale.block(tz));
			until("a tile used up is bare ground" + (turn == 1 ? ", also if nobody was there" : ""), 20, () -> {
				BlockState is = host(s -> s.overworld().getBlockState(p));
				return !(is.getBlock() instanceof FieldBlock) && !is.isAir();
			});
		}

		shot("spent");
		oil(all[Land.Ore.OIL.ordinal()]);
	}

	private void oil(Site oil) {
		stand(oil.x - 4, oil.y + 5, oil.z + 8, oil.x, oil.y, oil.z);
		int[] well = host(s -> {
			for (int z = oil.z - oil.reach & ~1; z <= oil.z + oil.reach; z += 2) {
				for (int x = oil.x - oil.reach & ~1; x <= oil.x + oil.reach; x += 2) {
					BlockPos p = new BlockPos(x, oil.y, z);

					if (field(s.overworld(), p, Land.Ore.OIL)) {
						return new int[] {Scale.tile(x), Scale.tile(z), FieldBlock.amount(s.overworld().getBlockState(p))};
					}
				}
			}

			throw new AssertionError("no well");
		});
		int[] room = host(s -> {
			int[] n = new int[2];
			Protos.EntityProto p = SimHost.active().protos().entity(proto("pumpjack"));

			for (int z = oil.z - oil.reach & ~1; z <= oil.z + oil.reach; z += 2) {
				for (int x = oil.x - oil.reach & ~1; x <= oil.x + oil.reach; x += 2) {
					if (field(s.overworld(), new BlockPos(x, oil.y, z), Land.Ore.OIL)) {
						ChunkData.Entity e = new ChunkData.Entity(-1, proto("pumpjack"), Scale.tile(x) * 256 + 128, Scale.tile(z) * 256 + 128, 0, 0, 0);
						n[Obstacles.clear(s.overworld(), oil.y + 1, e, p, (a, b) -> false) ? 0 : 1]++;
					}
				}
			}

			return n;
		});
		Throughput.LOG.info("FIELDS a pumpjack has room at {} wells and none at {}", room[0], room[1]);
		wants(room[1] == 0, "there is room for a pumpjack at every well");
		// Who builds must not be a spectator, and is to stay in the air.
		this.context.runOnClient(mc -> {
			mc.player.getAbilities().flying = true;
			mc.player.onUpdateAbilities();
		});
		beside(oil, well);
		long built = System.nanoTime();
		int id = place("pumpjack", oil.y + 1, well[0] - 1, well[1] - 1, 0).id();
		int normal = host(s -> SimHost.active().protos().resources.stream().filter(r -> r.name().equals("crude-oil")).findFirst().orElseThrow().normal());
		int has = left(oil.y + 1, well[0], well[1]);
		Throughput.LOG.info("FIELDS a well of {} percent: the core has {}, and {} is usual; pumpjack {}", well[2], has, normal, id);
		check(Math.abs(has - (long) well[2] * normal / 100) <= 1, "a pumpjack finds what the well says");
		// What moves of it is drawn each frame, but its body is part of the land around it, which has to be drawn anew first.
		this.context.waitFor(mc -> parts(mc.level, oil.y + 1, well) == 36, 200);
		long told = System.nanoTime();
		shot("pumpjack-at-once");
		this.context.waitFor(mc -> mc.levelRenderer.hasRenderedAllSections(), 600);
		Throughput.LOG.info("FIELDS a pumpjack: its blocks here after {} ms, the land drawn anew {} ms later", (told - built) / 1_000_000, (System.nanoTime() - told) / 1_000_000);
		this.context.waitTicks(100);
		shot("pumpjack");
		command("execute as @a run teleport @s 6000 150 6000");
		until("the wells are unloaded", 40, () -> host(s -> s.overworld().getChunkSource().getChunkNow(Scale.gameChunk(well[0]), Scale.gameChunk(well[1])) == null));
		beside(oil, well);
		shot("pumpjack-again");
	}

	private void beside(Site oil, int[] well) {
		stand(Scale.block(well[0]) - 7, oil.y + 5, Scale.block(well[1]) + 11, Scale.block(well[0]) + 1, oil.y + 4, Scale.block(well[1]) + 1);
	}

	/** Of the 3 by 3 tiles round a well, the blocks that are a machine's. */
	private static int parts(BlockGetter level, int y, int[] well) {
		int n = 0;

		for (BlockPos p : BlockPos.betweenClosed(Scale.block(well[0] - 1), y, Scale.block(well[1] - 1), Scale.block(well[0] + 2) - 1, y, Scale.block(well[1] + 2) - 1)) {
			n += level.getBlockState(p).is(Throughput.PART) ? 1 : 0;
		}

		return n;
	}

	// ---- cost ----

	/** Makes land far off and says which share of the work for it goes into fields. */
	private void cost() {
		Path file = Path.of("fields.jfr").toAbsolutePath();

		try (Recording r = new Recording()) {
			r.enable("jdk.ExecutionSample").withPeriod(Duration.ofMillis(5));
			r.start();
			long start = System.nanoTime();
			int side = 48;
			host(s -> {
				for (int i = 0; i < side * side; i++) {
					s.overworld().getChunkSource().getChunk(-600 + i % side, 500 + i / side, ChunkStatus.FULL, true);
				}

				return null;
			});
			long took = System.nanoTime() - start;
			r.stop();
			r.dump(file);
			long all = 0;
			long fields = 0;

			for (RecordedEvent e : RecordingFile.readAllEvents(file)) {
				if (e.getStackTrace() == null || e.getThread("sampledThread") == null || !e.getThread("sampledThread").getJavaName().startsWith("Worker")) {
					continue;
				}

				all++;
				fields += e.getStackTrace().getFrames().stream().anyMatch(f -> f.getMethod().getType().getName().equals("dev.throughput.world.FieldFeature")) ? 1 : 0;
			}

			Throughput.LOG.info(String.format(Locale.ROOT, "FIELDS making %d chunks took %.1f s; of %d samples of the threads that make them %d were in fields, %.2f %%", side * side, took / 1e9, all,
					fields, 100.0 * fields / Math.max(1, all)));
			Files.deleteIfExists(file);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}
	}
}
