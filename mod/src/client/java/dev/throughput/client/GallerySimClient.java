package dev.throughput.client;

import dev.throughput.Throughput;
import dev.throughput.client.render.Models;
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
import org.jspecify.annotations.Nullable;

/** Stands in for a sim in the gallery: invented motion for every model. */
final class GallerySimClient implements SimClient {
	private static final int BELT_SPEED = 8;
	private static final int BELT_SPAN = Gallery.BELT_LENGTH * Layout.FX;
	private static final int LANE = 60;
	/** Made-up robots: how many, the ticks of their round, how far they go and in a tick, in 1/256 tiles. */
	private static final int ROBOTS = 6;
	private static final int ROUND = 1500;
	private static final int AWAY = 9 * Layout.FX;
	private static final double ROBOT_SPEED = 13;
	/** How long the core has one wait at a roboport's shut door, out as in. */
	private static final int DOOR = 34;

	private final Gallery gallery = Gallery.get();
	private final List<Protos.ItemProto> items;
	private final int[] arms = moving(Layout.PF_ARM);
	private final int[] anims = moving(Layout.PF_ANIMATED);
	/** Round which made-up robots fly, and what they are. */
	private final ChunkData.@Nullable Entity port;
	private final int robot;
	private final long start = System.nanoTime();
	private final Motion motion = new Motion();

	GallerySimClient() {
		this.items = Minecraft.getInstance().getResourceManager()
				.listResources("textures/item", id -> id.getNamespace().equals(Throughput.MOD_ID) && id.getPath().endsWith(".png")).keySet().stream()
				.map(id -> id.getPath().substring("textures/item/".length(), id.getPath().length() - ".png".length())).sorted()
				.map(n -> new Protos.ItemProto(n, 64, -1, 0)).toList();
		this.port = this.gallery.entities.stream().filter(e -> e.dir() == 0 && entity(e.proto()).entityClass() == Layout.CLASS_ROBOPORT).findFirst().orElse(null);
		this.robot = IntStream.range(0, this.items.size()).filter(i -> this.items.get(i).name().equals("logistic-robot")).findFirst().orElse(-1);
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

		if (this.port != null) {
			for (int k = 0; k < 9; k++) {
				part(out, this.port.x() + (k % 3 - 1) * AWAY >> 13, this.port.z() + (k / 3 - 1) * AWAY >> 13);
			}
		}

		// Sections also carry wires and standing models, so every chunk in use needs one.
		for (int id = 0; id < this.gallery.entities.size(); id++) {
			ChunkData.Entity e = this.gallery.entities.get(id);
			Part p = at(out, id);

			SectionFrame.Creature c = Models.current().shown(id, entity(e.proto()), e);

			if (c != null) {
				p.creatures.add(c);
			}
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

	/** Robots that go round a roboport, each through all that robots do there, one some time after the other. */
	private void robots(List<Part> parts, long tick) {
		for (int i = 0; this.port != null && this.robot >= 0 && i < ROBOTS; i++) {
			SectionFrame.Robot r = robot(i, (int) ((tick + (long) i * ROUND / ROBOTS) % ROUND));

			for (Part p : parts) {
				if (r != null && p.cx == r.x() >> 13 && p.cz == r.z() >> 13) {
					p.robots.add(r);
				}
			}
		}
	}

	/** Through the door and out, back with little charge, a wait, down on a coil, up and away, and home; nothing for the rest of the round. */
	private SectionFrame.@Nullable Robot robot(int i, int t) {
		double a = Math.PI / 4 + i * 2.4;
		int side = (i & 1) == 0 ? 1 : -1;
		int[] padAt = {side * 384, (i & 2) == 0 ? 256 : -256};
		int[][] legs = {{0, 0, Layout.ROBOT_FLYING, DOOR}, {(int) (AWAY * 0.9 * Math.cos(a)), (int) (AWAY * 0.9 * Math.sin(a)), Layout.ROBOT_FLYING, 0},
				{side * 1100, padAt[1] * 2, Layout.ROBOT_TO_CHARGE, 0}, {side * 1100, padAt[1] * 2, Layout.ROBOT_WAITING, 90}, {padAt[0], padAt[1], Layout.ROBOT_TO_PAD, 0},
				{padAt[0], padAt[1], Layout.ROBOT_CHARGING, 260}, {(int) (-1500 * Math.cos(a)), (int) (1500 * Math.sin(a)), Layout.ROBOT_FLYING, 0}, {0, 0, Layout.ROBOT_TO_DOCK, 0},
				{0, 0, Layout.ROBOT_TO_DOCK, DOOR}};
		double x = 0;
		double z = 0;

		for (int[] leg : legs) {
			double way = Math.hypot(leg[0] - x, leg[1] - z);
			int ticks = leg[3] > 0 ? leg[3] : (int) Math.ceil(way / ROBOT_SPEED);

			if (t < ticks) {
				double on = leg[3] > 0 ? 1 : Math.min(1, t * ROBOT_SPEED / way);
				double vx = leg[3] > 0 ? 0 : (leg[0] - x) / way * ROBOT_SPEED;
				double vz = leg[3] > 0 ? 0 : (leg[1] - z) / way * ROBOT_SPEED;
				return new SectionFrame.Robot(1 + i, this.port.x() + (int) (x + (leg[0] - x) * on), this.port.z() + (int) (z + (leg[1] - z) * on), this.port.x() + leg[0],
						this.port.z() + leg[1], (int) Math.round(vx), (int) Math.round(vz), this.robot, Layout.NO_ITEM, 0, 0, Layout.ROBOT_LOGISTIC, leg[2]);
			}

			t -= ticks;
			x = leg[0];
			z = leg[1];
		}

		return null;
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
			this.parts.forEach(p -> {
				p.items.clear();
				p.robots.clear();
			});
			robots(this.parts, tick);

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
		private final List<SectionFrame.Robot> robots = new ArrayList<>(0);
		private final List<SectionFrame.Creature> creatures = new ArrayList<>(0);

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
			if (kind == Layout.KIND_CREATURES) {
				return this.creatures.isEmpty() ? 0 : 1;
			}

			return count(kind) == 0 && kind != Layout.KIND_ITEMS && kind != Layout.KIND_ROBOTS ? 0 : (int) tick();
		}

		@Override
		public int count(int kind) {
			return switch (kind) {
			case Layout.KIND_ITEMS -> this.items.size();
			case Layout.KIND_ARMS -> this.arms.size();
			case Layout.KIND_ANIMS -> this.anims.size();
			case Layout.KIND_ROBOTS -> this.robots.size();
			case Layout.KIND_CREATURES -> this.creatures.size();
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
			return this.robots.get(i);
		}

		@Override
		public SectionFrame.Carriage carriage(int i) {
			throw new IndexOutOfBoundsException(i);
		}

		@Override
		public SectionFrame.Creature creature(int i) {
			return this.creatures.get(i);
		}

		@Override
		public int creatureProto(int i) {
			return this.creatures.get(i).proto();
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
