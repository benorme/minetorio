package dev.throughput.client;

import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.NativeWorld;
import dev.throughput.nat.Protos;
import dev.throughput.nat.SectionFrame;
import dev.throughput.sim.SimEvent;
import dev.throughput.world.Gallery;
import it.unimi.dsi.fastutil.ints.IntArrayList;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;
import java.util.stream.IntStream;
import net.minecraft.client.Minecraft;

/** Stands in for a sim in the gallery: invented motion for every model. */
final class GallerySimClient implements SimClient {
	private static final int BELT_SPEED = 8;
	private static final int BELT_SPAN = Gallery.BELT_LENGTH * Layout.FX;
	private static final int LANE = 60;

	private final Gallery gallery = Gallery.get();
	private final List<Protos.ItemProto> items;
	private final int[] arms = moving(Layout.PF_ARM);
	private final int[] anims = moving(Layout.PF_ANIMATED);
	private final long start = System.nanoTime();
	private final Motion motion = new Motion();

	GallerySimClient() {
		this.items = Minecraft.getInstance().getResourceManager()
				.listResources("textures/item", id -> id.getNamespace().equals(Throughput.MOD_ID) && id.getPath().endsWith(".png")).keySet().stream()
				.map(id -> id.getPath().substring("textures/item/".length(), id.getPath().length() - ".png".length())).sorted()
				.map(n -> new Protos.ItemProto(n, 64, -1, 0)).toList();
	}

	private int[] moving(int flag) {
		return IntStream.range(0, this.gallery.entities.size())
				.filter(i -> entity(this.gallery.entities.get(i).proto()).is(flag)).toArray();
	}

	@Override
	public List<Protos.EntityProto> entities() {
		return this.gallery.protos;
	}

	@Override
	public List<Protos.ItemProto> items() {
		return this.items;
	}

	@Override
	public double simTime() {
		return (System.nanoTime() - this.start) * 60e-9;
	}

	@Override
	public void setView(int surface, int cx, int cz, int near, int items) {
	}

	@Override
	public SimFrame frame() {
		this.motion.at((long) simTime());
		return this.motion;
	}

	@Override
	public Statics fresh(int surface, int cx, int cz) {
		return chunk(surface, cx, cz);
	}

	@Override
	public Statics chunk(int surface, int cx, int cz) {
		List<ChunkData.Entity> found = new ArrayList<>();
		short[] coverage = new short[Layout.CHUNK * Layout.CHUNK];

		for (int z = cz * 32; z < cz * 32 + 32; z++) {
			for (int x = cx * 32; x < cx * 32 + 32; x++) {
				int id = this.gallery.at(x, z);

				if (id >= 0) {
					ChunkData.Entity e = this.gallery.entities.get(id);
					int i = found.indexOf(e);

					if (i < 0) {
						i = found.size();
						found.add(e);
					}

					coverage[ChunkData.index(x, z)] = (short) (i + 1);
				}
			}
		}

		return new Statics(found.toArray(ChunkData.Entity[]::new), coverage, new short[coverage.length], null, new ChunkData.Wire[0], new ChunkData.Rail[0], null);
	}

	@Override
	public NativeWorld.Stats stats() {
		return new NativeWorld.Stats(this.motion.tick, this.gallery.entities.size(), this.items.size(), 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, new long[0]);
	}

	@Override
	public void onEvent(Consumer<SimEvent> listener) {
	}

	private List<Part> sections() {
		Map<Long, Part> out = new LinkedHashMap<>();
		// The belt has a section on either side of the origin even while no item is on it.
		part(out, -1, 0);
		part(out, 0, 0);

		for (int id : this.arms) {
			at(out, id).arms.add(id);
		}

		for (int id : this.anims) {
			at(out, id).anims.add(id);
		}

		// Sections also carry wires and standing models, so every chunk in use needs one.
		for (int id = 0; id < this.gallery.entities.size(); id++) {
			at(out, id);
		}

		return List.copyOf(out.values());
	}

	private Part at(Map<Long, Part> out, int id) {
		ChunkData.Entity e = this.gallery.entities.get(id);
		Protos.EntityProto p = entity(e.proto());
		return part(out, e.minX(p) >> 5, e.minZ(p) >> 5);
	}

	private Part part(Map<Long, Part> out, int cx, int cz) {
		return out.computeIfAbsent((long) cx << 32 | cz & 0xFFFFFFFFL, k -> new Part(cx, cz));
	}

	private int beltX(int i) {
		long along = (long) (i / 2) * BELT_SPAN / ((this.items.size() + 1) / 2) + this.motion.tick * BELT_SPEED;
		return (int) (along % BELT_SPAN) - BELT_SPAN / 2;
	}

	private final class Motion implements SimFrame {
		private long tick;
		private List<Part> parts = List.of();

		void at(long tick) {
			if (this.parts.isEmpty()) {
				this.parts = GallerySimClient.this.sections();
			} else if (tick == this.tick) {
				return;
			}

			this.tick = tick;
			this.parts.forEach(p -> p.items.clear());

			for (int i = 0; i < GallerySimClient.this.items.size(); i++) {
				int cx = beltX(i) >> 13;

				for (Part p : this.parts) {
					if (p.cx == cx && p.cz == 0) {
						p.items.add(i);
					}
				}
			}
		}

		@Override
		public long tick() {
			return this.tick;
		}

		@Override
		public List<Part> sections() {
			return this.parts;
		}
	}

	/** Every pose is a function of the tick, so little is stored. */
	private final class Part implements SimSection {
		private final int cx;
		private final int cz;
		private final IntArrayList items = new IntArrayList();
		private final IntArrayList arms = new IntArrayList();
		private final IntArrayList anims = new IntArrayList();

		Part(int cx, int cz) {
			this.cx = cx;
			this.cz = cz;
		}

		private long tick() {
			return GallerySimClient.this.motion.tick;
		}

		@Override
		public int cx() {
			return this.cx;
		}

		@Override
		public int cz() {
			return this.cz;
		}

		@Override
		public int version(int kind) {
			return count(kind) == 0 && kind != Layout.KIND_ITEMS ? 0 : (int) tick();
		}

		@Override
		public int count(int kind) {
			return switch (kind) {
			case Layout.KIND_ITEMS -> this.items.size();
			case Layout.KIND_ARMS -> this.arms.size();
			case Layout.KIND_ANIMS -> this.anims.size();
			default -> 0;
			};
		}

		@Override
		public int itemX(int i) {
			return beltX(this.items.getInt(i));
		}

		@Override
		public int itemZ(int i) {
			return Gallery.BELT_Z * Layout.FX + 128 + ((this.items.getInt(i) & 1) == 0 ? -LANE : LANE);
		}

		@Override
		public int itemId(int i) {
			return this.items.getInt(i);
		}

		@Override
		public int itemVx(int i) {
			return BELT_SPEED;
		}

		@Override
		public int itemVz(int i) {
			return 0;
		}

		@Override
		public int armEntity(int i) {
			return this.arms.getInt(i);
		}

		/** A 96-tick cycle: 40 across, 8 at rest, and back. */
		private int phase(int i) {
			return (int) ((tick() + armEntity(i) * 13L) % 96);
		}

		private int swing(int i) {
			int p = phase(i);
			return Math.min(p < 48 ? p : 96 - p, 40);
		}

		@Override
		public int armRot(int i) {
			return GallerySimClient.this.gallery.entities.get(armEntity(i)).dir() * 4096 + swing(i) * 32768 / 40 & 0xFFFF;
		}

		@Override
		public int armExt(int i) {
			// Draws in at mid swing.
			int reach = entity(GallerySimClient.this.gallery.entities.get(armEntity(i)).proto()).name().startsWith("long") ? 2 : 1;
			int in = 20 - Math.abs(swing(i) - 20);
			return reach * Layout.FX - in * reach * 4;
		}

		@Override
		public int armItem(int i) {
			int n = GallerySimClient.this.items.size();
			return phase(i) < 40 && n > 0 ? (int) ((tick() + armEntity(i) * 13L) / 96 + armEntity(i)) % n : Layout.NO_ITEM;
		}

		@Override
		public int armState(int i) {
			return phase(i) < 48 ? Layout.ARM_TO_DROP : Layout.ARM_TO_PICKUP;
		}

		@Override
		public int animEntity(int i) {
			return this.anims.getInt(i);
		}

		@Override
		public int animState(int i) {
			return 1;
		}

		@Override
		public int animProgress(int i) {
			return (int) (tick() * 2 + animEntity(i) * 37L) & 0xFF;
		}

		@Override
		public int animPower(int i) {
			return 255;
		}

		@Override
		public SectionFrame.Robot robot(int i) {
			throw new IndexOutOfBoundsException(i);
		}

		@Override
		public SectionFrame.Carriage carriage(int i) {
			throw new IndexOutOfBoundsException(i);
		}

		@Override
		public SectionFrame.Creature creature(int i) {
			throw new IndexOutOfBoundsException(i);
		}

		@Override
		public int creatureProto(int i) {
			throw new IndexOutOfBoundsException(i);
		}

		@Override
		public SectionFrame.Shot shot(int i) {
			throw new IndexOutOfBoundsException(i);
		}

		@Override
		public SectionFrame.Beam beam(int i) {
			throw new IndexOutOfBoundsException(i);
		}

		@Override
		public int signalEntity(int i) {
			throw new IndexOutOfBoundsException(i);
		}

		@Override
		public int signalState(int i) {
			throw new IndexOutOfBoundsException(i);
		}

		@Override
		public int stallEntity(int i) {
			throw new IndexOutOfBoundsException(i);
		}
	}
}
