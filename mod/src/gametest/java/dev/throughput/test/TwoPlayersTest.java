package dev.throughput.test;

import com.mojang.authlib.GameProfile;
import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.PlacePayload;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Surfaces;
import io.netty.channel.embedded.EmbeddedChannel;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.UUID;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.stream.IntStream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.minecraft.network.Connection;
import net.minecraft.network.DisconnectionDetails;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.PacketFlow;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.server.players.NameAndId;
import net.minecraft.util.ProblemReporter;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.storage.TagValueInput;

/**
 * Two players on one server: whatever they do in the same tick, and whoever leaves in the middle of it,
 * nothing is built twice and no item is lost or made. The second has no client, so this says nothing
 * about what a second player sees.
 */
public final class TwoPlayersTest implements FabricClientGameTest {
	private static final UUID GUEST = new UUID(0x7470, 2);

	private ClientGameTestContext context;
	private TestSingleplayerContext game;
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
		Path yard = Path.of("two-yard.tps").toAbsolutePath();

		try (InputStream in = TwoPlayersTest.class.getResourceAsStream("/yard.tps")) {
			Files.copy(in, yard, StandardCopyOption.REPLACE_EXISTING);
		} catch (IOException e) {
			throw new UncheckedIOException(e);
		}

		try (TestSingleplayerContext g = context.worldBuilder().create()) {
			this.game = g;
			this.y = host(s -> s.overworld().getHeight(Heightmap.Types.MOTION_BLOCKING, 8, 8));
			g.getServer().runCommand("throughput start " + yard);
			g.getServer().runCommand("teleport @a 9 " + this.y + " 11");
			run(s -> join(s));
			this.context.waitTicks(5);
			check(host(s -> s.getPlayerList().getPlayerCount()) == 2, "two players are there");

			run(s -> {
				for (ServerPlayer p : s.getPlayerList().getPlayers()) {
					p.setGameMode(GameType.SURVIVAL);
					p.getInventory().clearContent();
					give(p, "yard-crate", 3);
					give(p, "plate-blank", 10);
				}
			});

			// The same place in the same tick: one gets it, the other keeps the item.
			run(s -> {
				build(one(s), 2, 2);
				build(two(s), 2, 2);
			});
			until("one crate for two who want it", () -> at(2, 2) != null);
			this.context.waitTicks(5);
			check(both("yard-crate") == 5, "only one of two paid, and not twice: " + both("yard-crate"));

			// Side by side.
			run(s -> {
				build(one(s), 4, 2);
				build(two(s), 5, 2);
			});
			until("both build at once", () -> at(4, 2) != null && at(5, 2) != null);
			check(both("yard-crate") == 3, "each paid for their own");

			// One crate, four hands.
			int crate = at(2, 2).id();
			run(s -> {
				put(one(s), crate, 10);
				put(two(s), crate, 10);
			});
			until("both fill one crate", () -> inside(crate) == 20);
			check(both("plate-blank") == 0, "and have nothing left");
			run(s -> {
				take(one(s), crate, 15);
				take(two(s), crate, 15);
			});
			until("both empty it", () -> inside(crate) == 0);
			this.context.waitTicks(5);
			check(both("plate-blank") == 20, "what was in it is in their hands: " + both("plate-blank"));

			// Leaves before the core has answered: it is owed, and paid on coming back.
			int others = host(s -> count(one(s), "plate-blank"));
			run(s -> put(two(s), crate, 20 - others));
			until("the guest puts theirs back", () -> inside(crate) == 20 - others);
			run(s -> {
				take(two(s), crate, 20 - others);
				build(two(s), 2, 2);
				leave(s);
			});
			until("taken by somebody who is gone", () -> inside(crate) == 0);
			this.context.waitTicks(10);
			check(host(s -> s.getPlayerList().getPlayerCount()) == 1, "one is gone");
			check(host(s -> count(one(s), "plate-blank")) == others, "the other does not get it");
			int crates = host(s -> count(one(s), "yard-crate"));
			run(s -> join(s));
			until("paid on coming back", () -> host(s -> count(two(s), "plate-blank")) == 20 - others);
			check(host(s -> count(two(s), "yard-crate")) == 3 - crates, "and the crate that did not fit came back too");

			// Not from afar, and what one built the other may take away.
			run(s -> {
				two(s).teleportTo(400, this.y, 400);
				SimHost.active().push(two(s), Action.mine(crate), false);
			});
			this.context.waitTicks(10);
			check(at(2, 2) != null, "nobody takes down what they cannot reach");
			run(s -> {
				two(s).teleportTo(9, this.y, 11);
				SimHost.active().push(two(s), Action.mine(crate), false);
				SimHost.active().push(one(s), Action.mine(crate), false);
			});
			until("taken down", () -> at(2, 2) == null);
			this.context.waitTicks(5);
			check(both("yard-crate") == 4, "and given to one of them only: " + both("yard-crate"));
			run(TwoPlayersTest::leave);
			this.context.waitTicks(5);
		}

		Throughput.LOG.info("TWO players on one server: all well");
	}

	// ---- the second player ----

	/** A player like any other to the server, whose packets end in memory. */
	private void join(MinecraftServer s) {
		CommonListenerCookie cookie = CommonListenerCookie.createInitial(new GameProfile(GUEST, "Guest"), false);
		ServerPlayer p = new ServerPlayer(s, s.overworld(), cookie.gameProfile(), cookie.clientInformation());
		// With what they had when they left, as the game does it.
		s.getPlayerList().loadPlayerData(new NameAndId(cookie.gameProfile()))
				.ifPresent(t -> p.load(TagValueInput.create(ProblemReporter.DISCARDING, s.registryAccess(), t)));
		Connection c = new Connection(PacketFlow.SERVERBOUND);
		new EmbeddedChannel(c);
		s.getPlayerList().placeNewPlayer(c, p, cookie);
		p.teleportTo(9, this.y, 11);
	}

	private static void leave(MinecraftServer s) {
		two(s).connection.onDisconnect(new DisconnectionDetails(Component.literal("gone")));
	}

	private static ServerPlayer one(MinecraftServer s) {
		return s.getPlayerList().getPlayers().stream().filter(p -> !p.getUUID().equals(GUEST)).findFirst().orElseThrow();
	}

	private static ServerPlayer two(MinecraftServer s) {
		ServerPlayer p = s.getPlayerList().getPlayer(GUEST);
		check(p != null, "the guest is there");
		return p;
	}

	// ---- what they do ----

	private void build(ServerPlayer p, int tx, int tz) {
		SimHost.active().place(p, new PlacePayload(this.y, proto("crate"), tx * 256 + 128, tz * 256 + 128, (byte) 0, (byte) plain()));
	}

	private static void put(ServerPlayer p, int entity, int n) {
		SimHost.active().push(p, Action.putStack(entity, Layout.ROLE_MAIN, Layout.ANY_SLOT, SimHost.active().protos().itemId("plate-blank"), plain(), n), false);
	}

	private static void take(ServerPlayer p, int entity, int n) {
		SimHost.active().push(p, Action.takeStack(entity, Layout.ROLE_MAIN, Layout.ANY_SLOT, SimHost.active().protos().itemId("plate-blank"), n), false);
	}

	private static void give(ServerPlayer p, String item, int n) {
		Protos protos = SimHost.active().protos();
		Throughput.give(p, Throughput.stack(protos, protos.itemId(item), plain(), 1), n);
	}

	private static int count(ServerPlayer p, String item) {
		return IntStream.range(0, p.getInventory().getContainerSize()).mapToObj(p.getInventory()::getItem)
				.filter(i -> item.equals(i.get(Throughput.SIM_ITEM))).mapToInt(ItemStack::getCount).sum();
	}

	private int both(String item) {
		return host(s -> s.getPlayerList().getPlayers().stream().mapToInt(p -> count(p, item)).sum());
	}

	// ---- helpers ----

	private static int plain() {
		return SimHost.active().protos().qualityId(null);
	}

	private static int proto(String name) {
		return IntStream.range(0, SimHost.active().protos().entities.size()).filter(i -> SimHost.active().protos().entity(i).name().equals(name)).findFirst()
				.orElseThrow();
	}

	private ChunkData.Entity at(int tx, int tz) {
		return host(s -> Surfaces.in(s.overworld()).stream().filter(h -> h.y() == this.y).findFirst().map(h -> SimHost.active().at(h.surface(), tx, tz)).orElse(null));
	}

	private int inside(int entity) {
		return host(s -> SimHost.active().entity(entity).inventories().stream().flatMap(i -> i.slots().stream()).mapToInt(EntityDetail.Slot::count).sum());
	}

	private <T> T host(Function<MinecraftServer, T> f) {
		return this.game.getServer().computeOnServer(f::apply);
	}

	private void run(Consumer<MinecraftServer> what) {
		this.game.getServer().runOnServer(what::accept);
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

		throw new AssertionError("did not happen: " + what);
	}
}
