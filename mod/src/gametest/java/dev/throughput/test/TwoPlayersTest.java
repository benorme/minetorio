package dev.throughput.test;

import com.mojang.authlib.GameProfile;
import com.mojang.blaze3d.platform.InputConstants;
import dev.throughput.Throughput;
import dev.throughput.client.screen.SimScreen;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.HandPayload;
import dev.throughput.sim.OpenPayload;
import dev.throughput.sim.PlacePayload;
import dev.throughput.sim.SimHost;
import dev.throughput.world.SimMenu;
import dev.throughput.world.Surfaces;
import io.netty.channel.embedded.EmbeddedChannel;
import java.io.IOException;
import java.io.InputStream;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.stream.IntStream;
import net.fabricmc.fabric.api.client.gametest.v1.FabricClientGameTest;
import net.fabricmc.fabric.api.client.gametest.v1.context.ClientGameTestContext;
import net.fabricmc.fabric.api.client.gametest.v1.context.TestSingleplayerContext;
import net.fabricmc.fabric.api.client.gametest.v1.world.TestWorldSave;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.minecraft.network.Connection;
import net.minecraft.network.DisconnectionDetails;
import net.minecraft.network.chat.Component;
import net.minecraft.network.protocol.PacketFlow;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.server.network.CommonListenerCookie;
import net.minecraft.server.players.NameAndId;
import net.minecraft.util.ProblemReporter;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EntitySpawnReason;
import net.minecraft.world.entity.EntityTypes;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.animal.cow.Cow;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.GameType;
import net.minecraft.world.level.levelgen.Heightmap;
import net.minecraft.world.level.storage.TagValueInput;
import net.minecraft.world.phys.AABB;
import net.minecraft.world.phys.Vec3;

/**
 * Two players on one server: whatever they do in the same tick, and whoever leaves in the middle of it,
 * nothing is built twice and no item is lost or made. The second has no client, so this says what the first
 * sees of the second, and nothing about what a second player sees.
 */
public final class TwoPlayersTest implements FabricClientGameTest {
	/** No force named, which is the sender's own. A number would be a force of this world: 0 is the enemy's. */
	private static final int OWN_FORCE = 255;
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

		TestWorldSave save;
		int last;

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

			hands();
			menus();
			bodies();
			dying();
			run(TwoPlayersTest::leave);
			this.context.waitTicks(5);
			save = g.getWorldSave();
			last = closing();
		}

		closed(save, last);

		Throughput.LOG.info("TWO players on one server: all well");
	}

	/** Both make things with their hands at once: each out of their own, each gets their own, and who leaves in the middle of it gets the rest back. */
	private void hands() {
		run(s -> {
			for (ServerPlayer p : s.getPlayerList().getPlayers()) {
				p.setGameMode(GameType.SURVIVAL);
				p.getInventory().clearContent();
			}

			give(one(s), "plate-blank", 10);
			give(two(s), "plate-blank", 7);
			make(one(s), 4);
			make(two(s), 9);
		});
		// Seven plates are three ratchets, however many one asks for.
		until("both have made theirs", () -> host(s -> count(one(s), "ratchet")) == 4 && host(s -> count(two(s), "ratchet")) == 3);
		this.context.waitTicks(10);
		check(host(s -> count(one(s), "ratchet")) == 4 && host(s -> count(one(s), "plate-blank")) == 2, "the host has their own and no more");
		check(host(s -> count(two(s), "ratchet")) == 3 && host(s -> count(two(s), "plate-blank")) == 1, "and so has the guest");
		run(s -> {
			give(two(s), "plate-blank", 19);
			make(two(s), 10);
			make(one(s), 1);
		});
		until("the guest is at it", () -> host(s -> count(two(s), "ratchet")) >= 5);
		int[] others = host(s -> new int[] {count(one(s), "plate-blank"), count(one(s), "ratchet")});
		run(TwoPlayersTest::leave);
		until("the host goes on alone", () -> host(s -> count(one(s), "ratchet")) == 5);
		this.context.waitTicks(20);
		check(host(s -> count(one(s), "ratchet")) == 5 && host(s -> count(one(s), "plate-blank")) == 0, "and gets nothing of the guest's: " + others[0] + ", " + others[1]);
		run(s -> join(s));
		until("the guest gets back what was in hand", () -> host(s -> count(two(s), "plate-blank") + 2 * count(two(s), "ratchet")) == 26);
		this.context.waitTicks(20);
		int[] theirs = host(s -> new int[] {count(two(s), "plate-blank"), count(two(s), "ratchet")});
		check(theirs[0] + 2 * theirs[1] == 26 && theirs[0] > 0, "and only once: " + theirs[0] + " plates, " + theirs[1] + " ratchets");
	}

	private static void make(ServerPlayer p, int times) {
		int recipe = SimHost.active().protos().recipes.stream().map(Protos.RecipeProto::name).toList().indexOf("press-ratchet");
		SimHost.active().hand(p, new HandPayload(HandPayload.MAKE, recipe, times));
	}

	/** One crate open in front of both. The host looks at a real screen and clicks in it while the guest sorts, empties and takes away. */
	private void menus() {
		int crate = at(4, 2).id();
		run(s -> {
			for (ServerPlayer p : s.getPlayerList().getPlayers()) {
				p.getInventory().clearContent();
			}

			give(two(s), "ratchet", 6);
			give(two(s), "plate-blank", 7);
			into(two(s), crate, 1, "ratchet", 4);
			into(two(s), crate, 2, "plate-blank", 7);
			into(two(s), crate, 3, "ratchet", 2);
		});
		until("three places filled", () -> inside(crate) == 13);
		Map<String, Integer> all = all(crate);
		this.context.runOnClient(mc -> ClientPlayNetworking.send(new OpenPayload(crate)));
		run(s -> OpenPayload.handle(new OpenPayload(crate), two(s)));
		until("the host's menu", () -> seen(crate).stream().mapToInt(EntityDetail.Slot::count).sum() == 13);
		check(host(s -> two(s).containerMenu instanceof SimMenu m && m.entity == crate), "the guest has it open too");
		int places = seen(crate).size();

		run(s -> SimHost.active().push(two(s), Action.sort(crate, Layout.ROLE_MAIN), false));
		until("the guest's order is seen by the host", () -> IntStream.range(1, places).noneMatch(i -> seen(crate).get(i).count() > 0 && seen(crate).get(i - 1).count() == 0));
		same("sorted by the guest", all, crate, places);

		// The host clicks what the guest has just taken: one of them has it.
		run(s -> empty(two(s), crate));
		click(crate, 0);
		until("empty", () -> inside(crate) == 0);
		this.context.waitTicks(10);
		same("emptied by the guest", all, crate, places);
		check(seen(crate).stream().allMatch(i -> i.count() == 0), "and the host sees that it is empty");

		// What the host has on the cursor stays there, whatever the guest does to the place it came from.
		run(s -> {
			s.getPlayerList().getPlayers().forEach(p -> p.getInventory().clearContent());
			one(s).containerMenu.setCarried(ItemStack.EMPTY);
			give(two(s), "ratchet", 6);
			give(two(s), "plate-blank", 7);
			into(two(s), crate, 0, "ratchet", 6);
		});
		until("one place filled", () -> seen(crate).getFirst().count() == 6);
		click(crate, 0);
		until("on the host's cursor", () -> host(s -> one(s).containerMenu.getCarried().getCount()) == 6);
		run(s -> into(two(s), crate, 0, "plate-blank", 7));
		until("something else in its place", () -> seen(crate).getFirst().count() == 7);
		same("the host with a full hand", all, crate, places);
		click(crate, 0);
		this.context.waitTicks(10);
		same("exchanged by the host", all, crate, places);
		check(inside(crate) == 6 && host(s -> one(s).containerMenu.getCarried().getCount()) == 7, "as if nobody else were there");

		// In the same tick both shut places to machines; what was said last holds, for both.
		run(s -> {
			SimHost.active().push(two(s), Action.setBar(crate, Layout.ROLE_MAIN, 2), false);
			SimHost.active().push(one(s), Action.setBar(crate, Layout.ROLE_MAIN, 3), false);
		});
		until("the last word", () -> host(s -> SimHost.active().entity(crate).inventory(Layout.ROLE_MAIN).bar()) == 3);

		run(s -> SimHost.active().push(two(s), Action.mine(crate), false));
		until("the host's menu shuts with the crate gone", () -> this.context.computeOnClient(mc -> mc.gui.screen() == null));
		until("and the guest's", () -> host(s -> !(two(s).containerMenu instanceof SimMenu)));
		this.context.waitTicks(10);
		check(all(-1).equals(all), "nothing is lost with the crate: " + all(-1) + " instead of " + all);
		check(host(s -> one(s).containerMenu.getCarried().isEmpty() && count(one(s), "plate-blank") == 7), "the host has in the bag what was on the cursor");
	}

	private void same(String when, Map<String, Integer> all, int crate, int places) {
		check(all(crate).equals(all), when + ", nothing is lost or made: " + all(crate) + " instead of " + all);
		check(seen(crate).size() == places, when + ", the host still sees every place: " + seen(crate).size() + " of " + places);
	}

	/** The places the host's screen shows; none if it is not open. */
	private List<EntityDetail.Slot> seen(int crate) {
		return this.context.computeOnClient(mc -> {
			if (!(mc.gui.screen() instanceof SimScreen s) || s.getMenu().entity != crate || s.shown() == null) {
				return List.of();
			}

			List<EntityDetail.Slot> slots = s.shown().inventory(Layout.ROLE_MAIN).slots();
			return IntStream.range(0, slots.size()).filter(i -> s.slotCentre(Layout.ROLE_MAIN, i) != null).mapToObj(slots::get).toList();
		});
	}

	private void click(int crate, int place) {
		double[] at = this.context.computeOnClient(mc -> {
			double[] c = ((SimScreen) mc.gui.screen()).slotCentre(Layout.ROLE_MAIN, place);
			double scale = mc.getWindow().getGuiScale();
			return new double[] {c[0] * scale, c[1] * scale};
		});
		this.context.getInput().setCursorPos(at[0], at[1]);
		this.context.getInput().pressMouse(InputConstants.MOUSE_BUTTON_LEFT);
	}

	private static void into(ServerPlayer p, int entity, int place, String item, int n) {
		SimHost.active().push(p, Action.putStack(entity, Layout.ROLE_MAIN, place, SimHost.active().protos().itemId(item), plain(), n), false);
	}

	private static void empty(ServerPlayer p, int entity) {
		SimHost.active().entity(entity).inventory(Layout.ROLE_MAIN).slots().stream().filter(i -> i.count() > 0)
				.forEach(i -> SimHost.active().push(p, Action.takeStack(entity, Layout.ROLE_MAIN, Layout.ANY_SLOT, i.item(), i.count()), false));
	}

	/** What there is of plates and ratchets: carried, on a cursor, or in the crate. */
	private Map<String, Integer> all(int crate) {
		return host(s -> {
			Map<String, Integer> all = new TreeMap<>();

			for (String item : new String[] {"plate-blank", "ratchet"}) {
				int id = SimHost.active().protos().itemId(item);
				int n = s.getPlayerList().getPlayers().stream().mapToInt(p -> count(p, item)
						+ (item.equals(p.containerMenu.getCarried().get(Throughput.SIM_ITEM)) ? p.containerMenu.getCarried().getCount() : 0)).sum();
				all.put(item, n + (crate < 0 ? 0 : SimHost.active().entity(crate).inventory(Layout.ROLE_MAIN).slots().stream()
						.filter(i -> i.count() > 0 && i.item() == id).mapToInt(EntityDetail.Slot::count).sum()));
			}

			return all;
		});
	}

	/** Nobody is built over, whoever builds. The guest stands on tile 4, 5. */
	private void bodies() {
		run(s -> {
			s.getPlayerList().getPlayers().forEach(p -> p.setGameMode(GameType.CREATIVE));
			one(s).teleportTo(13, this.y, 11);
			two(s).teleportTo(9, this.y, 11);
		});
		this.context.waitTicks(3);
		run(s -> build(one(s), 4, 5));
		this.context.waitTicks(10);
		check(at(4, 5) == null, "nobody builds over somebody else");
		run(s -> build(one(s), "slatway", 4, 5));
		until("a belt under somebody's feet", () -> at(4, 5) != null);
		check(host(s -> two(s).position().distanceTo(new Vec3(9, this.y, 11))) < 1, "who stays where they are");

		// The host stands on tile 6, 5.
		run(s -> build(one(s), 6, 5));
		until("one builds where one stands oneself", () -> at(6, 5) != null);
		this.context.waitTicks(10);
		beside("the builder", 6, 5, TwoPlayersTest::one);

		// As robots do it: nobody asks the server.
		int surface = host(s -> Surfaces.in(s.overworld()).getFirst().surface());
		run(s -> {
			two(s).teleportTo(5, this.y, 11);
			Cow cow = EntityTypes.COW.create(s.overworld(), EntitySpawnReason.COMMAND);
			cow.setNoAi(true);
			cow.setPos(5, this.y, 15);
			s.overworld().addFreshEntity(cow);
		});
		this.context.waitTicks(3);
		run(s -> {
			SimHost.active().tell(Action.build(surface, proto("crate"), 2 * 256 + 128, 5 * 256 + 128, 0, plain(), OWN_FORCE));
			SimHost.active().tell(Action.build(surface, proto("crate"), 2 * 256 + 128, 7 * 256 + 128, 0, plain(), OWN_FORCE));
		});
		until("a robot builds where somebody stands", () -> at(2, 5) != null && at(2, 7) != null);
		this.context.waitTicks(10);
		beside("the guest", 2, 5, TwoPlayersTest::two);
		beside("a cow", 2, 7, s -> s.overworld().getEntitiesOfClass(Cow.class, new AABB(-20, this.y - 5, -20, 40, this.y + 9, 40)).getFirst());
	}

	/** Out of a crate, but not far, and on the ground. */
	private void beside(String who, int tx, int tz, Function<MinecraftServer, LivingEntity> of) {
		AABB crate = new AABB(tx * 2, this.y, tz * 2, tx * 2 + 2, this.y + 1, tz * 2 + 2);
		String where = host(s -> of.apply(s).position().toString());
		check(!host(s -> of.apply(s).getBoundingBox().intersects(crate)), who + " is not inside: " + where);
		check(host(s -> of.apply(s).getBoundingBox().intersects(crate.inflate(0.5, 0, 0.5))), who + " is right beside it: " + where);
	}

	/** Dies with a hand in the crate. */
	private void dying() {
		run(s -> {
			two(s).setGameMode(GameType.SURVIVAL);
			two(s).getInventory().clearContent();
			give(two(s), "plate-blank", 7);
		});
		int crate = at(2, 5).id();
		run(s -> put(two(s), crate, 7));
		until("the guest fills it", () -> inside(crate) == 7);
		// Nobody can be hurt for sixty ticks after joining, unless their game says that it is there.
		until("the guest can die", () -> host(s -> two(s).connection.hasClientLoaded()));
		run(s -> {
			take(two(s), crate, 7);
			two(s).kill(s.overworld());
		});
		until("taken by somebody who is dead", () -> inside(crate) == 0);
		this.context.waitTicks(5);
		run(s -> s.getPlayerList().respawn(two(s), false, Entity.RemovalReason.KILLED));
		check(host(s -> count(two(s), "plate-blank")) == 7, "and given to them when they stand again");
	}

	/** The last thing before the game is closed: a hand in the crate. Which crate it was. */
	private int closing() {
		int crate = at(2, 5).id();
		run(s -> {
			one(s).setGameMode(GameType.SURVIVAL);
			one(s).getInventory().clearContent();
			one(s).teleportTo(9, this.y, 11);
			give(one(s), "plate-blank", 9);
		});
		run(s -> put(one(s), crate, 9));
		until("the crate is full again", () -> inside(crate) == 9);
		run(s -> take(one(s), crate, 9));
		return crate;
	}

	private void closed(TestWorldSave save, int crate) {
		try (TestSingleplayerContext g = save.open()) {
			this.game = g;
			this.context.waitTicks(10);
			int left = inside(crate);
			int got = host(s -> count(one(s), "plate-blank"));
			Throughput.LOG.info("TWO closed with a hand in the crate: {} in it, {} in hand", left, got);
			check(left + got == 9, "nothing is lost when the game is closed: " + left + " and " + got);
		}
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
		build(p, "crate", tx, tz);
	}

	private void build(ServerPlayer p, String what, int tx, int tz) {
		SimHost.active().place(p, new PlacePayload(this.y, proto(what), tx * 256 + 128, tz * 256 + 128, (byte) 0, (byte) plain()));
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
