package dev.throughput.sim;

import dev.throughput.nat.Bytes;
import dev.throughput.nat.Circuit;
import dev.throughput.nat.Land;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Requests;
import dev.throughput.nat.Schedule;
import it.unimi.dsi.fastutil.longs.LongCollection;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.function.Consumer;
import net.minecraft.world.level.ChunkPos;

/**
 * What a player asks the sim to do, without the header: the server stamps
 * player and sequence, so a client can never act as someone else.
 */
public record Action(byte kind, byte[] payload) {
	/** What a client may send. Whole-chunk tiles do not fit, by intent. */
	public static final int MAX_PAYLOAD = 256;
	/** The same for settings that are lists, such as schedules; Minecraft itself stops at 32 KiB. */
	public static final int MAX_SETTINGS = 30_000;

	private static ByteBuffer buf(int n) {
		return ByteBuffer.allocate(n).order(ByteOrder.LITTLE_ENDIAN);
	}

	/** Shaping the world itself is up to the server; players may do the rest. */
	public boolean allowedForPlayers() {
		return switch (this.kind) {
		case Layout.AC_CREATE_SURFACE, Layout.AC_SET_TILES, Layout.AC_SET_DAY, Layout.AC_SET_ORE, Layout.AC_SET_OBSTACLES,
				Layout.AC_OPEN_SURFACE, Layout.AC_OPEN_LAND, Layout.AC_OPEN_CHUNKS, Layout.AC_SEE, Layout.AC_GATHER -> false;
		default -> true;
		};
	}

	/** The most its payload may take. */
	public int limit() {
		return switch (this.kind) {
		case Layout.AC_SET_CONTROL, Layout.AC_SET_COMBINATOR, Layout.AC_SET_DEVICE, Layout.AC_SET_REQUESTS, Layout.AC_SET_STOP,
				Layout.AC_SET_SCHEDULE, Layout.AC_LAY_FLOOR, Layout.AC_TAKE_FLOOR -> MAX_SETTINGS;
		default -> MAX_PAYLOAD;
		};
	}

	public static Action createSurface() {
		return new Action(Layout.AC_CREATE_SURFACE, new byte[0]);
	}

	/** 1024 tile ids, row by row. */
	public static Action setTiles(int surface, int cx, int cz, int[] tiles) {
		ByteBuffer b = buf(14 + tiles.length * 2).putShort((short) surface).putInt(cx).putInt(cz).putInt(tiles.length);

		for (int t : tiles) {
			b.putShort((short) t);
		}

		return new Action(Layout.AC_SET_TILES, b.array());
	}

	/** Position is the footprint centre in 1/256 tile. */
	public static Action build(int surface, int proto, int x, int z, int dir, int quality, int force) {
		return new Action(Layout.AC_BUILD, buf(15).putShort((short) surface).putShort((short) proto).putInt(x).putInt(z)
				.put((byte) dir).put((byte) quality).put((byte) force).array());
	}

	public static Action mine(int entity) {
		return new Action(Layout.AC_MINE, buf(4).putInt(entity).array());
	}

	public static Action rotate(int entity, int dir) {
		return new Action(Layout.AC_ROTATE, buf(5).putInt(entity).put((byte) dir).array());
	}

	/** A recipe of -1 clears it. */
	public static Action setRecipe(int entity, int recipe, int quality) {
		return new Action(Layout.AC_SET_RECIPE, buf(7).putInt(entity).putShort((short) recipe).put((byte) quality).array());
	}

	/** {@code role} is a {@code Layout.ROLE_*}; {@code slot} may be {@code ANY_SLOT}. */
	public static Action putStack(int entity, int role, int slot, int item, int quality, int count) {
		return new Action(Layout.AC_PUT_STACK, buf(14).putInt(entity).put((byte) role).putShort((short) slot).putShort((short) item)
				.put((byte) quality).putInt(count).array());
	}

	/** An item of -1 takes the first stack found. */
	public static Action takeStack(int entity, int role, int slot, int item, int count) {
		return new Action(Layout.AC_TAKE_STACK, buf(13).putInt(entity).put((byte) role).putShort((short) slot).putShort((short) item)
				.putInt(count).array());
	}

	/** An item of -1 clears the filter. */
	public static Action setFilter(int entity, int role, int slot, int item) {
		return new Action(Layout.AC_SET_FILTER, buf(9).putInt(entity).put((byte) role).putShort((short) slot).putShort((short) item).array());
	}

	/** Slots at or past the bar take nothing from machines. */
	public static Action setBar(int entity, int role, int bar) {
		return new Action(Layout.AC_SET_BAR, buf(7).putInt(entity).put((byte) role).putShort((short) bar).array());
	}

	/** Turns an underground entrance into an exit or back, or a loader round. */
	public static Action flip(int entity) {
		return new Action(Layout.AC_FLIP, buf(4).putInt(entity).array());
	}

	/** Sides are 0 left, 1 right, 2 none. A filter item of -1 clears it, else it goes to {@code outSide}. */
	public static Action setSplitter(int entity, int inSide, int outSide, int filter) {
		return new Action(Layout.AC_SET_SPLITTER, buf(8).putInt(entity).put((byte) inSide).put((byte) outSide).putShort((short) filter).array());
	}

	/** A {@code limit} of 0 is none; {@code lanes} is a bit per lane it may take from. */
	public static Action setInserter(int entity, int limit, boolean leaveListed, int lanes) {
		return new Action(Layout.AC_SET_INSERTER, buf(7).putInt(entity).put((byte) limit).put((byte) (leaveListed ? 1 : 0)).put((byte) lanes)
				.array());
	}

	/** Adds or cuts the wire between two poles. */
	public static Action wire(int a, int b, boolean on) {
		return new Action(Layout.AC_WIRE, buf(9).putInt(a).putInt(b).put((byte) (on ? 1 : 0)).array());
	}

	/** Now, or after what is queued. A tech of -1 stops research. */
	public static Action setResearch(int force, int tech, boolean queue) {
		return new Action(Layout.AC_SET_RESEARCH, buf(4).put((byte) force).putShort((short) tech).put((byte) (queue ? 1 : 0)).array());
	}

	/** Off the queue; what is being researched gives way to the next. */
	public static Action dropResearch(int force, int tech) {
		return new Action(Layout.AC_DROP_RESEARCH, buf(3).put((byte) force).putShort((short) tech).array());
	}

	/** Told by the server for a player who has made something by hand; {@code surface} -1 for none. */
	public static Action handmade(int surface, int recipe, int quality, int times) {
		return new Action(Layout.AC_HANDMADE, buf(9).putShort((short) surface).putShort((short) recipe).put((byte) quality).putInt(times).array());
	}

	/** The player this is sent for gets all that lies on belts within {@code reach} of a place, all in 1/256 tile. */
	public static Action gather(int surface, int x, int z, int reach) {
		return new Action(Layout.AC_GATHER, buf(14).putShort((short) surface).putInt(x).putInt(z).putInt(reach).array());
	}

	/** {@code length} in ticks, {@code strength} in 1/65536, the rest in 1/2^24 day. */
	public record Day(int phase, int length, int dusk, int evening, int morning, int dawn, int strength) {
	}

	public static Action setDay(int surface, Day d) {
		return new Action(Layout.AC_SET_DAY, buf(30).putShort((short) surface).putInt(d.phase).putInt(d.length).putInt(d.dusk)
				.putInt(d.evening).putInt(d.morning).putInt(d.dawn).putInt(d.strength).array());
	}

	/** One tile; an amount of 0 clears it. */
	public record OreTile(int x, int z, int resource, int amount) {
	}

	public static Action setOre(int surface, List<OreTile> tiles) {
		ByteBuffer b = buf(6 + tiles.size() * 13).putShort((short) surface).putInt(tiles.size());

		for (OreTile t : tiles) {
			b.putInt(t.x).putInt(t.z).put((byte) t.resource).putInt(t.amount);
		}

		return new Action(Layout.AC_SET_ORE, b.array());
	}

	/** A tile, and whether something the core knows nothing of stands on it. */
	public record Obstacle(int x, int z, boolean on) {
	}

	public static Action setObstacles(int surface, List<Obstacle> tiles) {
		ByteBuffer b = buf(6 + tiles.size() * 9).putShort((short) surface).putInt(tiles.size());

		for (Obstacle t : tiles) {
			b.putInt(t.x).putInt(t.z).put((byte) (t.on ? 1 : 0));
		}

		return new Action(Layout.AC_SET_OBSTACLES, b.array());
	}

	/** A side sees the sim chunks up to {@code reach} round one. */
	public static Action see(int surface, int force, int cx, int cz, int reach) {
		return new Action(Layout.AC_SEE, buf(12).putShort((short) surface).put((byte) force).putInt(cx).putInt(cz).put((byte) reach).array());
	}

	/** A surface by name, made if there is none. */
	public static Action openSurface(String name) {
		byte[] utf = name.getBytes(StandardCharsets.UTF_8);
		return new Action(Layout.AC_OPEN_SURFACE, buf(4 + utf.length).putInt(utf.length).put(utf).array());
	}

	/** Puts the stacks of a chest or cargo wagon in order. {@code role} is a {@code Layout.ROLE_*}. */
	public static Action sort(int entity, int role) {
		return new Action(Layout.AC_SORT, buf(5).putInt(entity).put((byte) role).array());
	}

	/** A tile of the ground. */
	public record Spot(int x, int z) {
	}

	/** Lays an item's floor, turned so many times: one item to a tile. */
	public static Action layFloor(int surface, int item, int quality, int turns, List<Spot> tiles) {
		ByteBuffer b = buf(10 + tiles.size() * 8).putShort((short) surface).putShort((short) item).put((byte) quality).put((byte) turns);
		return new Action(Layout.AC_LAY_FLOOR, spots(b, tiles));
	}

	/** Takes up what has been laid, down to what is under it. */
	public static Action takeFloor(int surface, List<Spot> tiles) {
		return new Action(Layout.AC_TAKE_FLOOR, spots(buf(6 + tiles.size() * 8).putShort((short) surface), tiles));
	}

	private static byte[] spots(ByteBuffer b, List<Spot> tiles) {
		b.putInt(tiles.size());
		tiles.forEach(t -> b.putInt(t.x).putInt(t.z));
		return b.array();
	}

	/** A new surface whose land is made up, chunk by chunk as they are opened. */
	public static Action openLand(String name, Land.Settings land) {
		byte[] utf = name.getBytes(StandardCharsets.UTF_8);
		byte[] s = land.bytes();
		return new Action(Layout.AC_OPEN_LAND, buf(4 + utf.length + s.length).putInt(utf.length).put(utf).put(s).array());
	}

	/** Somebody is about to look at chunks of such a surface; at most 1024 at once. */
	public static Action openChunks(int surface, LongCollection chunks) {
		ByteBuffer b = buf(6 + chunks.size() * 8).putShort((short) surface).putInt(chunks.size());
		chunks.forEach(c -> b.putInt(ChunkPos.getX(c)).putInt(ChunkPos.getZ(c)));
		return new Action(Layout.AC_OPEN_CHUNKS, b.array());
	}

	private static Action settings(byte kind, int entity, Consumer<Bytes.Out> rest) {
		Bytes.Out out = new Bytes.Out().i32(entity);
		rest.accept(out);
		return new Action(kind, out.done());
	}

	private static Action toggle(byte kind, int entity, boolean on) {
		return settings(kind, entity, o -> o.bool(on));
	}

	// ---- circuits ----

	/** An end of a wire. Side 1 is a combinator's output or the right of a power switch, else 0. */
	public record WireEnd(int entity, int side) {
	}

	/** Adds or cuts a red or green wire. */
	public static Action wireSignal(WireEnd a, WireEnd b, boolean green, boolean on) {
		return settings(Layout.AC_WIRE_SIGNAL, a.entity, o -> o.u8(a.side).i32(b.entity).u8(b.side).bool(green).bool(on));
	}

	/** Adds or cuts a copper wire with a power switch at an end. */
	public static Action wireCopper(WireEnd a, WireEnd b, boolean on) {
		return settings(Layout.AC_WIRE_COPPER, a.entity, o -> o.u8(a.side).i32(b.entity).u8(b.side).bool(on));
	}

	public static Action setControl(int entity, Circuit.Control control) {
		return settings(Layout.AC_SET_CONTROL, entity, control::write);
	}

	/** The kind has to be that of the combinator. */
	public static Action setCombinator(int entity, Circuit.Params params) {
		return settings(Layout.AC_SET_COMBINATOR, entity, params::write);
	}

	public static Action setDevice(int entity, Circuit.Device settings) {
		return settings(Layout.AC_SET_DEVICE, entity, settings::write);
	}

	/** Has an arm filter even while its list is empty, which then lets nothing through. */
	public static Action setFiltering(int entity, boolean on) {
		return toggle(Layout.AC_SET_FILTERING, entity, on);
	}

	/** Gives one what is set on another, as far as it goes over. */
	public static Action copySettings(int from, int to) {
		return settings(Layout.AC_COPY_SETTINGS, from, o -> o.i32(to));
	}

	// ---- fluids ----

	/** A fluid of -1 lets any through. */
	public static Action setPumpFilter(int entity, int fluid) {
		return settings(Layout.AC_SET_PUMP_FILTER, entity, o -> o.u16(fluid));
	}

	// ---- turrets and rockets ----

	/** What it shoots at first, by prototype; with {@code only} it spares all others. */
	public static Action setPriority(int entity, List<Integer> targets, boolean only) {
		return settings(Layout.AC_SET_PRIORITY, entity, o -> o.list(targets, (t, to) -> to.u16(t)).bool(only));
	}

	public static Action launchRocket(int silo, int platform) {
		return settings(Layout.AC_LAUNCH_ROCKET, silo, o -> o.i32(platform));
	}

	/** Whether it asks for what the platforms overhead lack. */
	public static Action setSilo(int entity, boolean automatic) {
		return settings(Layout.AC_SET_SILO, entity, o -> o.bool(automatic));
	}

	/** Replaces all that a hub or landing pad asks for. */
	public static Action setSpaceRequests(int entity, List<Requests.Section> sections) {
		return settings(Layout.AC_SET_SPACE_REQUESTS, entity, o -> o.list(sections, Requests.Section::writeDock));
	}

	/** Asks for a platform over a place. It is there once a rocket brings it a starter pack. */
	public static Action createPlatform(int force, int place, String name) {
		byte[] utf = name.getBytes(StandardCharsets.UTF_8);
		return new Action(Layout.AC_CREATE_PLATFORM, buf(7 + utf.length).put((byte) force).putShort((short) place).putInt(utf.length).put(utf).array());
	}

	/** Down to a landing pad; {@code pad} -1 is the one of the place below; without one nothing is dropped. At most what one pod takes. */
	public static Action dropCargo(int hub, int pad, int item, int quality, int count) {
		return settings(Layout.AC_DROP_CARGO, hub, o -> o.i32(pad).u16(item).u8(quality).i32(count));
	}

	public static Action setPlatformSchedule(int platform, Schedule schedule, int current) {
		return settings(Layout.AC_SET_PLATFORM_SCHEDULE, platform, o -> {
			schedule.writePlatform(o);
			o.i32(current);
		});
	}

	public static Action setPlatformPaused(int platform, boolean paused) {
		return settings(Layout.AC_SET_PLATFORM_PAUSED, platform, o -> o.bool(paused));
	}

	/** Leave for a place now. */
	public static Action sendPlatform(int platform, int place) {
		return settings(Layout.AC_SEND_PLATFORM, platform, o -> o.u16(place));
	}

	/** The chunks a collector takes; none for any. */
	public static Action setCollector(int entity, List<Integer> chunks) {
		return settings(Layout.AC_SET_COLLECTOR, entity, o -> o.list(chunks, (c, to) -> to.u16(c)));
	}

	/**
	 * Throws fluid away: of one box, numbered as {@code Part.Tank.box}, or of every
	 * one for {@code Layout.ANY_BOX}; with {@code all}, of what they are joined to as well.
	 */
	public static Action flush(int entity, int box, boolean all) {
		return settings(Layout.AC_FLUSH, entity, o -> o.u8(box).bool(all));
	}

	// ---- robots ----

	/** Replaces all sections; others of the same group follow. */
	public static Action setRequests(int entity, List<Requests.Section> sections) {
		return settings(Layout.AC_SET_REQUESTS, entity, o -> o.list(sections, Requests.Section::write));
	}

	public static Action setRequestRules(int entity, Requests.Rules rules) {
		return settings(Layout.AC_SET_REQUEST_RULES, entity, rules::write);
	}

	/** -1 for any item, and for any quality. */
	public static Action setStorageFilter(int entity, int item, int quality) {
		return settings(Layout.AC_SET_STORAGE_FILTER, entity, o -> o.u16(item).u8(quality));
	}

	/** Plans something for robots to build. Position as in {@link #build}. */
	public static Action placeGhost(int surface, int proto, int x, int z, int dir, int quality, int force) {
		return new Action(Layout.AC_PLACE_GHOST, build(surface, proto, x, z, dir, quality, force).payload);
	}

	public static Action cancelGhost(int ghost) {
		return settings(Layout.AC_CANCEL_GHOST, ghost, o -> {
		});
	}

	/** Has robots take it away, or not. */
	public static Action markDeconstruct(int entity, boolean on) {
		return toggle(Layout.AC_MARK_DECONSTRUCT, entity, on);
	}

	// ---- rail; a train goes by any of its carriages ----

	/** A {@code limit} of -1 is none. */
	public static Action setStop(int entity, String name, int limit, int priority, boolean enabled) {
		return settings(Layout.AC_SET_STOP, entity, o -> o.string(name).i32(limit).u8(priority).bool(enabled));
	}

	public static Action setSchedule(int entity, Schedule schedule, int current) {
		return settings(Layout.AC_SET_SCHEDULE, entity, o -> {
			schedule.write(o);
			o.i32(current);
		});
	}

	public static Action setTrainManual(int entity, boolean manual) {
		return toggle(Layout.AC_SET_TRAIN_MANUAL, entity, manual);
	}

	/** Leaves for a stop of its schedule now. */
	public static Action sendTrain(int entity, int stop) {
		return settings(Layout.AC_SEND_TRAIN, entity, o -> o.i32(stop));
	}

	/** Uncouples behind this carriage. */
	public static Action partTrain(int entity) {
		return settings(Layout.AC_PART_TRAIN, entity, o -> {
		});
	}

	/** Couples with whatever touches the ends of the train. */
	public static Action joinTrain(int entity) {
		return settings(Layout.AC_JOIN_TRAIN, entity, o -> {
		});
	}

	/** Paints a stop or a carriage, 0xRRGGBB; -1 takes the paint off. */
	public static Action setColour(int entity, int colour) {
		return settings(Layout.AC_SET_COLOUR, entity, o -> o.i32(colour));
	}

	/** Tick 0 means the next tick. */
	public byte[] encode(long tick, int player, int seq) {
		return buf(Layout.ACTION_HEADER + this.payload.length).putLong(tick).putShort((short) player).putInt(seq).put(this.kind)
				.put(this.payload).array();
	}
}
