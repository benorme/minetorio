package dev.throughput.client;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.EntityDetail;
import dev.throughput.nat.Frame;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.sim.SimEvent;
import dev.throughput.sim.SimHost;
import dev.throughput.world.Tiles;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;
import net.minecraft.client.Minecraft;

/** Single-player: a read-only window onto the integrated server's sim. */
final class LocalSimClient implements SimClient {
	private static final int VIEW = 0;
	final SimHost host;
	private final List<Consumer<SimEvent>> relays = new ArrayList<>();
	private final NativeFrame frame = new NativeFrame(new Frame());

	LocalSimClient(SimHost host) {
		this.host = host;
	}

	@Override
	public List<Protos.EntityProto> entities() {
		return this.host.protos().entities;
	}

	@Override
	public List<Protos.ItemProto> items() {
		return this.host.protos().items;
	}

	@Override
	public Protos protos() {
		return this.host.protos();
	}

	@Override
	public EntityDetail detail(int entity) {
		return this.host.entity(entity);
	}

	@Override
	public double simTime() {
		return this.host.simTime();
	}

	@Override
	public void setView(int surface, int cx, int cz, int near, int far) {
		this.host.setView(VIEW, surface, cx, cz, near, far);
	}

	@Override
	public SimFrame frame() {
		this.host.copyFrame(VIEW, this.frame.data);
		return this.frame;
	}

	@Override
	public Statics chunk(int surface, int cx, int cz) {
		ChunkData data = this.host.chunk(surface, cx, cz);
		return new Statics(data.entities, data.coverage(this.host.protos()), Tiles.ore(data));
	}

	@Override
	public NativeWorld.Stats stats() {
		return this.host.stats();
	}

	@Override
	public void onEvent(Consumer<SimEvent> listener) {
		Consumer<SimEvent> relay = e -> Minecraft.getInstance().execute(() -> listener.accept(e));
		this.relays.add(relay);
		this.host.addListener(relay);
	}

	/** Lets go of the host. */
	void close() {
		this.relays.forEach(this.host::removeListener);
		this.relays.clear();
	}

	private record NativeFrame(Frame data) implements SimFrame {
		@Override
		public long tick() {
			return this.data.tick;
		}

		@Override
		public int items() {
			return this.data.items;
		}

		@Override
		public int arms() {
			return this.data.arms;
		}

		@Override
		public int anims() {
			return this.data.anims;
		}

		@Override
		public int itemX(int i) {
			return this.data.itemX(i);
		}

		@Override
		public int itemZ(int i) {
			return this.data.itemZ(i);
		}

		@Override
		public int itemY(int i) {
			return this.data.itemY(i);
		}

		@Override
		public int itemId(int i) {
			return this.data.itemId(i);
		}

		@Override
		public int itemVx(int i) {
			return this.data.itemVx(i);
		}

		@Override
		public int itemVz(int i) {
			return this.data.itemVz(i);
		}

		@Override
		public int armEntity(int i) {
			return this.data.armEntity(i);
		}

		@Override
		public int armRot(int i) {
			return this.data.armRot(i);
		}

		@Override
		public int armExt(int i) {
			return this.data.armExt(i);
		}

		@Override
		public int armItem(int i) {
			return this.data.armItem(i);
		}

		@Override
		public int animEntity(int i) {
			return this.data.animEntity(i);
		}

		@Override
		public int animState(int i) {
			return this.data.animState(i);
		}

		@Override
		public int animProgress(int i) {
			return this.data.animProgress(i);
		}

		@Override
		public int animPower(int i) {
			return this.data.animPower(i);
		}

		@Override
		public int armState(int i) {
			return this.data.armState(i);
		}
	}
}
