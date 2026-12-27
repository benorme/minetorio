package dev.throughput.sim;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.util.function.Consumer;

/** Decoded side effects of the sim. */
public sealed interface SimEvent {
	record SurfaceCreated(int surface) implements SimEvent {
	}

	/** All tiles of one 32x32 sim chunk. */
	record TilesChanged(int surface, int cx, int cz) implements SimEvent {
	}

	/** Position as built, which need not lie on the tile grid. */
	record Built(int surface, ChunkData.Entity entity) implements SimEvent {
	}

	/** As it was, position as built. */
	record Removed(int surface, ChunkData.Entity entity) implements SimEvent {
	}

	/** Direction, recipe or another setting; {@code oldDir} differs only if it was turned. */
	record Changed(int entity, int oldDir) implements SimEvent {
	}

	/** {@code seq} is that of the action it answers, or -1 if none asked for it. */
	record GiveItems(int player, int seq, int item, int quality, int count) implements SimEvent {
	}

	/** The action had no effect; {@code reason} is a {@code Layout.REJECT_*}. */
	record Rejected(int player, int seq, int reason) implements SimEvent {
	}

	/** An item lost its place on a belt that changed. Position in 1/256 tile. */
	record ItemSpilled(int surface, int x, int z, int item, int quality, int count) implements SimEvent {
	}

	record ResearchFinished(int force, int tech, int level) implements SimEvent {
	}

	/** Tile coordinates. */
	record OreGone(int surface, int x, int z) implements SimEvent {
	}

	/** A speaker started or stopped, or its value changed. */
	record Speaker(int entity, boolean playing, int value) implements SimEvent {
	}

	/** Something to be built by robots; {@code entity} has the ghost's own number. */
	record GhostPlaced(int surface, ChunkData.Entity entity) implements SimEvent {
	}

	/** {@code built} is what stands there now, or -1 if it was cancelled. */
	record GhostRemoved(int ghost, int built) implements SimEvent {
	}

	record DeconstructMarked(int entity, boolean on) implements SimEvent {
	}

	/** {@code cargoCount} is 0 if it carried nothing. */
	record RobotLost(int item, int quality, int count, int cargo, int cargoQuality, int cargoCount) implements SimEvent {
	}

	/** {@code state} is a {@code Layout.SIGNAL_*}. */
	record SignalChanged(int entity, int state) implements SimEvent {
	}

	/** Trains go by their first carriage; {@code stop} is -1 at a bare piece of track. */
	record TrainArrived(int train, int stop) implements SimEvent {
	}

	record TrainDeparted(int train, int stop) implements SimEvent {
	}

	/** Two trains overlap. */
	record TrainsMet(int a, int b) implements SimEvent {
	}

	/**
	 * Not on the wire: {@link SimHost} sends this after each of the three entity
	 * events, with the footprint whose tiles need a refresh.
	 */
	record EntityEvent(byte kind, int surface, ChunkData.Entity entity) implements SimEvent {
	}

	private static int u16(MemorySegment s, long o) {
		return Short.toUnsignedInt(s.get(Layout.U16, o));
	}

	private static int u8(MemorySegment s, long o) {
		return Byte.toUnsignedInt(s.get(ValueLayout.JAVA_BYTE, o));
	}

	/** Reads whole events until the end of {@code s}. */
	static void decode(MemorySegment s, Consumer<SimEvent> out) {
		for (long o = 0; o < s.byteSize();) {
			byte kind = s.get(ValueLayout.JAVA_BYTE, o++);

			switch (kind) {
			case Layout.EV_SURFACE_CREATED -> {
				out.accept(new SurfaceCreated(u16(s, o)));
				o += 2;
			}
			case Layout.EV_TILES_CHANGED -> {
				out.accept(new TilesChanged(u16(s, o), s.get(Layout.I32, o + 2), s.get(Layout.I32, o + 6)));
				o += 10;
			}
			case Layout.EV_BUILT -> {
				out.accept(new Built(u16(s, o + 4), new ChunkData.Entity(s.get(Layout.I32, o), u16(s, o + 6), s.get(Layout.I32, o + 8),
						s.get(Layout.I32, o + 12), u8(s, o + 16), u8(s, o + 17), 0)));
				o += 18;
			}
			case Layout.EV_REMOVED -> {
				out.accept(new Removed(u16(s, o + 4), new ChunkData.Entity(s.get(Layout.I32, o), u16(s, o + 14), s.get(Layout.I32, o + 6),
						s.get(Layout.I32, o + 10), u8(s, o + 16), u8(s, o + 17), 0)));
				o += 18;
			}
			case Layout.EV_CHANGED -> {
				out.accept(new Changed(s.get(Layout.I32, o), u8(s, o + 4)));
				o += 5;
			}
			case Layout.EV_GIVE_ITEMS -> {
				out.accept(new GiveItems(u16(s, o), s.get(Layout.I32, o + 2), u16(s, o + 6), u8(s, o + 8), s.get(Layout.I32, o + 9)));
				o += 13;
			}
			case Layout.EV_REJECTED -> {
				out.accept(new Rejected(u16(s, o), s.get(Layout.I32, o + 2), u8(s, o + 6)));
				o += 7;
			}
			case Layout.EV_ITEM_SPILLED -> {
				out.accept(new ItemSpilled(u16(s, o), s.get(Layout.I32, o + 2), s.get(Layout.I32, o + 6), u16(s, o + 10), u8(s, o + 12),
						s.get(Layout.I32, o + 13)));
				o += 17;
			}
			case Layout.EV_RESEARCH_FINISHED -> {
				out.accept(new ResearchFinished(u8(s, o), u16(s, o + 1), s.get(Layout.I32, o + 3)));
				o += 7;
			}
			case Layout.EV_ORE_GONE -> {
				out.accept(new OreGone(u16(s, o), s.get(Layout.I32, o + 2), s.get(Layout.I32, o + 6)));
				o += 10;
			}
			case Layout.EV_SPEAKER -> {
				out.accept(new Speaker(s.get(Layout.I32, o), u8(s, o + 4) != 0, s.get(Layout.I32, o + 5)));
				o += 9;
			}
			case Layout.EV_GHOST_PLACED -> {
				out.accept(new GhostPlaced(u16(s, o + 4), new ChunkData.Entity(s.get(Layout.I32, o), u16(s, o + 6), s.get(Layout.I32, o + 8),
						s.get(Layout.I32, o + 12), u8(s, o + 16), u8(s, o + 17), 0)));
				o += 18;
			}
			case Layout.EV_GHOST_REMOVED -> {
				out.accept(new GhostRemoved(s.get(Layout.I32, o), s.get(Layout.I32, o + 4)));
				o += 8;
			}
			case Layout.EV_DECONSTRUCT_MARKED -> {
				out.accept(new DeconstructMarked(s.get(Layout.I32, o), u8(s, o + 4) != 0));
				o += 5;
			}
			case Layout.EV_ROBOT_LOST -> {
				out.accept(new RobotLost(u16(s, o), u8(s, o + 2), s.get(Layout.I32, o + 3), u16(s, o + 7), u8(s, o + 9), s.get(Layout.I32, o + 10)));
				o += 14;
			}
			case Layout.EV_SIGNAL_CHANGED -> {
				out.accept(new SignalChanged(s.get(Layout.I32, o), u8(s, o + 4)));
				o += 5;
			}
			case Layout.EV_TRAIN_ARRIVED -> {
				out.accept(new TrainArrived(s.get(Layout.I32, o), s.get(Layout.I32, o + 4)));
				o += 8;
			}
			case Layout.EV_TRAIN_DEPARTED -> {
				out.accept(new TrainDeparted(s.get(Layout.I32, o), s.get(Layout.I32, o + 4)));
				o += 8;
			}
			case Layout.EV_TRAINS_MET -> {
				out.accept(new TrainsMet(s.get(Layout.I32, o), s.get(Layout.I32, o + 4)));
				o += 8;
			}
			// The ABI version pins the set of kinds, so this is a bug.
			default -> throw new IllegalStateException("Unknown event kind " + kind);
			}
		}
	}
}
