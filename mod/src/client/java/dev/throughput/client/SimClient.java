package dev.throughput.client;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Frame;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.sim.Action;
import dev.throughput.sim.ActionPayload;
import dev.throughput.sim.SimEvent;
import java.util.function.Consumer;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;

/**
 * All that rendering and screens may know about the sim. Single-player reads
 * the server's world in place ({@link LocalSimClient}); multiplayer will read a
 * local replica fed by the action stream, behind this same interface.
 */
public interface SimClient {
	Protos protos();

	/** Fractional sim time now; minus a frame's tick, how far to extrapolate. */
	double simTime();

	/** Centre and radius in 32x32 sim chunks. */
	void setView(int surface, int cx, int cz, int near, int far);

	/** Render thread only. */
	void copyFrame(Frame into);

	/** Any thread; chunk meshing calls this. */
	ChunkData chunk(int surface, int cx, int cz);

	NativeWorld.Stats stats();

	/** Events arrive on the client thread, after the change is readable. */
	void onEvent(Consumer<SimEvent> listener);

	/** Asks the server to queue an action; nothing changes until it is ticked. */
	default void push(Action action) {
		ClientPlayNetworking.send(new ActionPayload(action));
	}
}
