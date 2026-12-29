package dev.throughput.world;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import com.google.gson.JsonParseException;
import dev.throughput.OldName;
import dev.throughput.Throughput;
import dev.throughput.mixin.SettingsAccessor;
import dev.throughput.nat.Layout;
import dev.throughput.sim.SimHost;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import net.minecraft.core.BlockPos;
import net.minecraft.core.registries.Registries;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.nbt.NbtAccounter;
import net.minecraft.nbt.NbtIo;
import net.minecraft.resources.Identifier;
import net.minecraft.server.MinecraftServer;
import net.minecraft.server.dedicated.DedicatedServer;
import net.minecraft.world.level.dimension.LevelStem;
import net.minecraft.world.level.storage.LevelData;
import net.minecraft.world.level.storage.LevelResource;
import org.jspecify.annotations.Nullable;

/**
 * Which of the four kinds a world is. It is settled when the world is made and kept in its folder, where the server reads
 * it before there is any land, and the list of worlds without opening them.
 *
 * @param save of a copy, what the save in Factorio is called
 * @param played of a copy, when it was last played there as it was copied, in milliseconds
 * @param copied of a copy, when that was done, in milliseconds
 * @param land of one with fields of ore, the generation of the land's numbers they are laid with; one that does not say was begun
 *             before there were any, and has 0. Flat land keeps its own with its generator.
 */
public record WorldKind(Kind kind, @Nullable String save, long played, long copied, int land) {
	public enum Kind {
		/** A copy of a factory from Factorio. */
		SAVE,
		/** Flat, with land laid as Factorio lays it. */
		FLAT,
		/** Minecraft's own land with fields of ore lying open in it. */
		FIELDS,
		/** Minecraft's own land and nothing else. */
		PLAIN
	}

	public static final WorldKind PLAIN = new WorldKind(Kind.PLAIN, null, 0, 0, 0);
	private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();

	/** Of the world that is running. */
	private static volatile WorldKind now = PLAIN;
	/** Whether the world that is running has never been played in. */
	private static boolean fresh;
	/** Of the world that is about to be made on this computer. */
	private static volatile @Nullable WorldKind next;

	public static WorldKind of(Kind kind) {
		return new WorldKind(kind, null, 0, 0, kind == Kind.FIELDS ? Layout.LAND_NEWEST : 0);
	}

	/** The list of worlds reads it of those too that have not been opened since the mod got its name. */
	private static Path file(Path world) {
		return OldName.in(world).resolve("world.json");
	}

	/** What a world's folder says of it. A world that says nothing was made without this mod and stays as Minecraft has it. */
	public static WorldKind read(Path world) {
		WorldKind said = said(world);
		return said != null ? said : flat(world) ? of(Kind.FLAT) : PLAIN;
	}

	private static @Nullable WorldKind said(Path world) {
		Path file = file(world);

		try {
			WorldKind k = Files.isRegularFile(file) ? GSON.fromJson(Files.readString(file), WorldKind.class) : null;
			return k == null || k.kind == null ? null : k;
		} catch (IOException | JsonParseException e) {
			Throughput.LOG.warn("Could not read what kind of world {} is", world.getFileName(), e);
			return null;
		}
	}

	public static final String LATER = "This world was made with a later version of Throughput, which this one cannot go on with.";

	/** Whether this version lays fields of ore as they were begun there. If not, they would go on elsewhere. */
	public boolean known() {
		return this.land >= 0 && this.land <= Layout.LAND_NEWEST;
	}

	/** Whether the land of a world is ours, by what Minecraft itself keeps of it. */
	private static boolean flat(Path world) {
		Path file = world.resolve("data").resolve("minecraft").resolve("world_gen_settings.dat");

		if (!Files.isRegularFile(file)) {
			return false;
		}

		try {
			CompoundTag generator = NbtIo.readCompressed(file, NbtAccounter.create(16 << 20)).getCompoundOrEmpty("data").getCompoundOrEmpty("dimensions")
					.getCompoundOrEmpty("minecraft:overworld").getCompoundOrEmpty("generator");
			return Throughput.id("sim").equals(Identifier.tryParse(generator.getStringOr("type", "")));
		} catch (IOException | RuntimeException e) {
			Throughput.LOG.debug("Could not read the land of {}", world.getFileName(), e);
			return false;
		}
	}

	public void write(Path world) throws IOException {
		Path file = file(world);
		Files.createDirectories(file.getParent());
		Files.writeString(file, GSON.toJson(this));
	}

	/** Says what the next world made on this computer is to be; null forgets it. */
	public static void next(@Nullable WorldKind kind) {
		next = kind;
	}

	/** Before a server makes or loads any land. */
	public static void starting(MinecraftServer server) {
		Path world = server.getWorldPath(LevelResource.ROOT);
		WorldKind chosen = next;
		next = null;
		WorldKind said = said(world);
		fresh = !server.getWorldData().overworldData().isInitialized();

		if (said == null && fresh) {
			// New. Whoever sets up a server names the kind in server.properties, as with Minecraft's own.
			boolean flat = server.registryAccess().lookupOrThrow(Registries.LEVEL_STEM).getValueOrThrow(LevelStem.OVERWORLD).generator() instanceof SimChunkGenerator;
			said = flat ? of(Kind.FLAT) : chosen != null ? chosen : of(asked(server) ? Kind.FIELDS : Kind.PLAIN);

			// Of land that is Minecraft's alone nothing is noted: such a world stays as it would be without the mod.
			if (said.kind != Kind.PLAIN) {
				try {
					said.write(world);
				} catch (IOException e) {
					Throughput.LOG.error("Could not note what kind of world this is", e);
				}
			}
		}

		now = said != null ? said : read(world);

		if (!now.known()) {
			throw new IllegalStateException(LATER);
		}
	}

	/** Once the factory is there: in a copy of one, whoever comes for the first time stands in it, and so do those who die without a bed. */
	public static void started(MinecraftServer server) {
		SimHost host = SimHost.active();

		if (fresh && now.kind == Kind.SAVE && host != null && !host.protos().surfaces.isEmpty()) {
			var s = host.protos().surfaces.getFirst();
			BlockPos at = BlockPos.containing(Scale.blocks(s.spawnX() + 0.5), Surfaces.partY(0) + 1, Scale.blocks(s.spawnZ() + 0.5));
			server.setRespawnData(LevelData.RespawnData.of(Surfaces.dimension(0), at, 180, 20));
		}

		fresh = false;
	}

	private static boolean asked(MinecraftServer server) {
		return server instanceof DedicatedServer d && ((SettingsAccessor) d.getProperties()).throughput$properties().getProperty("level-type", "").equals(FIELDS.toString());
	}

	/** The kind of world, among Minecraft's own, that has fields of ore. */
	public static final Identifier FIELDS = Identifier.fromNamespaceAndPath(Throughput.MOD_ID, "ore_fields");

	/** The world that is running. */
	public static WorldKind now() {
		return now;
	}

	/** Whether ore lies open in the land that Minecraft makes. */
	public static boolean fields() {
		return now.kind == Kind.FIELDS;
	}
}
