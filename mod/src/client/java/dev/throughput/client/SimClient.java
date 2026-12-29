package dev.throughput.client;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.ForceDetail;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Marks;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Planned;
import dev.throughput.nat.Protos;
import dev.throughput.nat.Seen;
import dev.throughput.nat.WirePlaces;
import dev.throughput.sim.Action;
import dev.throughput.sim.ActionPayload;
import dev.throughput.sim.SimEvent;
import java.util.List;
import java.util.function.Consumer;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import org.jspecify.annotations.Nullable;

/**
 * All that rendering and screens may know about the sim. Single-player reads
 * the server's world in place ({@link LocalSimClient}); multiplayer will read a
 * local replica fed by the action stream, behind this same interface. The
 * gallery is a third, with no sim at all.
 */
public interface SimClient {
	/**
	 * Static entities of a sim chunk; per tile 1 + the index of what covers it, or
	 * 0; per tile 1 + the resource lying there, or 0; and how much of it, or null if there is none in all the chunk.
	 */
	record Statics(ChunkData.Entity[] entities, short[] coverage, short[] ore, int @Nullable [] left, ChunkData.Wire[] wires, ChunkData.Rail[] rails,
			@Nullable ChunkData ground) {
		/** The tile lying at a place of this chunk, or {@code Layout.TILE_NONE}. */
		public int tile(int x, int z) {
			return this.ground == null ? Layout.TILE_NONE : this.ground.tile(x, z);
		}
	}

	/** Prototype tables; the row index is the id. */
	List<Protos.EntityProto> entities();

	List<Protos.ItemProto> items();

	/** Null if there is no such machine; less than 0 is none, as while track is laid. */
	default Protos.@Nullable EntityProto entity(int id) {
		return id >= 0 && id < entities().size() ? entities().get(id) : null;
	}

	/** Fractional sim time now; minus a frame's tick, how far to extrapolate. */
	double simTime();

	/** Centre and radii in 32x32 sim chunks: of all that moves, and of items on belts. */
	void setView(int surface, int cx, int cz, int near, int items);

	/** The latest frame, valid until the next call. Render thread only. */
	SimFrame frame();

	/** Any thread; chunk meshing calls this. */
	Statics chunk(int surface, int cx, int cz);

	/**
	 * The same with how much ore is left as of now; the other may be behind in that,
	 * as no event tells of it. A replica has the amounts itself. A client without one
	 * needs them from its server, or fields would never thin out for it.
	 */
	Statics fresh(int surface, int cx, int cz);

	/** The same for a map, which goes through all chunks there are: without what reaches in from those round it, and kept nowhere. */
	default Statics bare(int surface, int cx, int cz) {
		return fresh(surface, cx, cz);
	}

	/** What the player's own side has seen of a surface. May wait for the core: not for the client's own thread. */
	default @Nullable Seen seen(int surface) {
		return null;
	}

	NativeWorld.Stats stats();

	/** Events arrive on the client thread, after the change is readable. */
	void onEvent(Consumer<SimEvent> listener);

	/** Null in the gallery, which has nothing but looks. */
	default @Nullable Protos protos() {
		return null;
	}

	/**
	 * Everything a screen shows about one entity, as last heard; asking keeps it
	 * coming. Never waits, so the first answer is null. See {@link #gone}.
	 */
	default @Nullable EntityDetail detail(int entity) {
		return null;
	}

	/** What a wire in hand can do, as last heard; asking keeps it coming. {@code places} is null once it is known that {@code to} is gone. */
	record WireAnswer(@Nullable WirePlaces places) {
	}

	/**
	 * Where the entity {@code to} takes a wire of a kind ({@code Layout.WIRE_*}) and what a click there would do, if the wire has begun at
	 * {@code from}, -1 if not. Never waits, so the first answer is null.
	 */
	default @Nullable WireAnswer wiring(int kind, int from, int to) {
		return null;
	}

	/** What copying the settings of one machine to another would give; {@code GONE} if one of them is. */
	enum Copies {
		SOMETHING, NOTHING, GONE
	}

	/** Asked of a machine and itself: whether it has anything to give. Never waits, so the first answer is null. */
	default @Nullable Copies copying(int from, int to) {
		return null;
	}

	/** True once it is known that there is no such entity. */
	default boolean gone(int entity) {
		return false;
	}

	/** What a force knows, as last heard; asking keeps it coming. Null before the first answer. */
	default @Nullable ForceDetail force(int force) {
		return null;
	}

	/** What is to be built and taken away in a sim chunk. Waits for the core: not for the client thread. */
	default Planned planned(int surface, int cx, int cz) {
		return Planned.NONE;
	}

	/**
	 * What the Alt view shows in a sim chunk, or null if that still has the sum
	 * {@code known}. Waits for the core: not for the client thread.
	 */
	default @Nullable Marks marks(int surface, int cx, int cz, long known) {
		return null;
	}

	/** The same for entities by id. */
	default @Nullable Marks marks(int[] ids, long known) {
		return null;
	}

	/** Asks the server to queue an action; nothing changes until it is ticked. */
	default void push(Action action) {
		push(action, false);
	}

	/** {@code cursor}: items move from or to the open screen's cursor. */
	default void push(Action action, boolean cursor) {
		ClientPlayNetworking.send(new ActionPayload(action, cursor));
	}
}
