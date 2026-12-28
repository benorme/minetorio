package dev.throughput.client.render;

import dev.throughput.client.SimClient;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import dev.throughput.world.Cliff;
import dev.throughput.world.PartBlock;
import dev.throughput.world.Scale;
import dev.throughput.world.Surfaces;
import dev.throughput.world.Volume;
import java.util.List;
import java.util.function.Predicate;
import net.fabricmc.fabric.api.client.renderer.v1.mesh.QuadAtlas;
import net.fabricmc.fabric.api.client.renderer.v1.mesh.QuadEmitter;
import net.fabricmc.fabric.api.util.TriState;
import net.minecraft.client.Minecraft;
import net.minecraft.client.multiplayer.ClientLevel;
import net.minecraft.client.renderer.block.BlockAndTintGetter;
import net.minecraft.client.renderer.block.dispatch.BlockStateModel;
import net.minecraft.client.renderer.block.dispatch.BlockStateModelPart;
import net.minecraft.client.renderer.chunk.ChunkSectionLayer;
import net.minecraft.client.resources.model.geometry.BakedQuad;
import net.minecraft.client.resources.model.sprite.Material;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.util.RandomSource;
import net.minecraft.world.level.block.state.BlockState;
import org.jspecify.annotations.Nullable;

/**
 * The one block model of the mod: looks up the entity over this tile and emits
 * that tile's slice of its mesh, so it lands in the normal chunk mesh.
 */
public final class PartModel implements BlockStateModel {
	private final Material.Baked particle;

	PartModel(Material.Baked particle) {
		this.particle = particle;
	}

	@Override
	public void emitQuads(QuadEmitter out, BlockAndTintGetter level, BlockPos pos, BlockState state, RandomSource random,
			Predicate<@Nullable Direction> cullTest) {
		// The region being meshed does not say which level it is from, but a client
		// has one level at a time and drops meshes in flight when it changes.
		ClientLevel client = Minecraft.getInstance().level;
		// Null above the lowest block of a machine, which is meshed with all of its tile.
		ThroughputClient.View view = ThroughputClient.view(client, pos.getY());

		int x = Scale.tile(pos.getX());
		int z = Scale.tile(pos.getZ());

		// The same for the other three blocks of the tile.
		if (view == null || Scale.block(x) != pos.getX() || Scale.block(z) != pos.getZ()) {
			return;
		}

		SimClient.Statics statics = view.statics().chunk(view.surface(), Scale.chunk(pos.getX()), Scale.chunk(pos.getZ()));
		ChunkData.Entity e = view.statics().at(view.surface(), x, z);
		Protos.EntityProto p = e == null ? null : view.sim().entity(e.proto());
		Models models = Models.current();

		if (p != null) {
			BakedTpModel model = models.get(p);
			WildModel wild = model.wild();

			Cliff cliff = wild == null ? null : Volume.of(p).cliff();

			if (cliff != null) {
				// It has more tiles than the core gives it. One of those is surely there.
				if (x >= e.minX(p) && x < e.minX(p) + p.w() && z >= e.minZ(p) && z < e.minZ(p) + p.h() && first(view, e, p, x, z)) {
					int piece = cliff.piece(e);
					wild.emit(out, piece & 255, (piece >> 8) / 16f, 1, (float) Scale.tiles(cliff.middle(e.x())) - x,
							(float) Scale.tiles(cliff.middle(e.z())) - z, true, WildModel.Share.ALL);
				}
			} else if (wild != null) {
				WildModel.Share share = WildModel.share((ox, oz) -> has(view, e, ox, oz), e.minX(p), e.minZ(p), p.w(), p.h(), x, z);

				if (share != null) {
					wild.emit(out, e, e.minX(p), e.minZ(p), p.w(), p.h(), x, z, true, share);
				}
			} else if (PartBlock.swims(p)) {
				Swimmer s = Swimmer.of(level, pos, e, p, x, z);

				for (BakedTpModel.BakedQuad q : model.tile(shape(view, model, p, e), e.dir(), x - e.minX(p), z - e.minZ(p)).quads) {
					emit(out, s.place(q), 0);
				}
			} else {
				cell(out, view, models, model, p, e, x, z);
			}
		}

		// In an ordinary world ore is blocks, and those draw themselves.
		if (view.y() == Surfaces.PART_Y && Surfaces.sheet(view.surface()) == null) {
			OreField.emit(out, level, view, models, statics, pos, x, z, p != null);
		}

		emit(out, models.track(statics, x, z), 0);
	}

	/** A tile's slice of a thing on the grid, less what the next tiles hide. */
	private static void cell(QuadEmitter out, ThroughputClient.View view, Models models, BakedTpModel model, Protos.EntityProto p, ChunkData.Entity e, int x, int z) {
		BakedTpModel.Cell cell = model.tile(shape(view, model, p, e), e.dir(), x - e.minX(p), z - e.minZ(p));

		if (cell.sides == 0 || !joins(p)) {
			emit(out, cell.quads, 0);
			return;
		}

		BakedTpModel.Cell[] beside = beside(view, models, cell.sides, e, x, z);

		for (int i = 0; i < cell.quads.length; i++) {
			if (!cell.hidden(i, beside)) {
				emit(out, cell.quads[i], 0);
			}
		}
	}

	/** Whether its sides may hide those of the next thing, or be hidden by them. Trees change by the hundred, and one is not to redraw what is next to it. */
	public static boolean joins(Protos.EntityProto p) {
		return p.entityClass() != Layout.CLASS_TREE;
	}

	private static boolean has(ThroughputClient.View view, ChunkData.Entity e, int x, int z) {
		ChunkData.Entity o = view.statics().at(view.surface(), x, z);
		return o != null && o.id() == e.id();
	}

	/** Whether a tile is the first that is still its own, of a cliff: where two overlap, the later has the tile. */
	private static boolean first(ThroughputClient.View view, ChunkData.Entity e, Protos.EntityProto p, int x, int z) {
		for (int oz = e.minZ(p); oz <= z; oz++) {
			for (int ox = e.minX(p); ox < e.minX(p) + p.w() && (oz < z || ox < x); ox++) {
				if (has(view, e, ox, oz)) {
					return false;
				}
			}
		}

		return true;
	}

	private static int shape(ThroughputClient.View view, BakedTpModel model, Protos.EntityProto p, ChunkData.Entity e) {
		return p.entityClass() == Layout.CLASS_WALL ? ends(view, e, model.shape(e)) : model.shape(e);
	}

	/** What stands on the tiles next to one, for the sides asked for, as far as it is something else. */
	private static BakedTpModel.Cell[] beside(ThroughputClient.View view, Models models, int sides, ChunkData.Entity self, int x, int z) {
		BakedTpModel.Cell[] out = new BakedTpModel.Cell[4];

		for (int s = 0; s < 4; s++) {
			int ox = x + (s == 1 ? 1 : s == 3 ? -1 : 0);
			int oz = z + (s == 0 ? -1 : s == 2 ? 1 : 0);
			ChunkData.Entity o = (sides >> s & 1) == 0 ? null : view.statics().at(view.surface(), ox, oz);
			Protos.EntityProto p = o == null || o.id() == self.id() ? null : view.sim().entity(o.proto());

			if (p != null && joins(p)) {
				BakedTpModel m = models.get(p);
				out[s] = m.tile(shape(view, m, p, o), o.dir(), ox - o.minX(p), oz - o.minZ(p));
			}
		}

		return out;
	}

	/** The core counts a gate as one more piece of wall; a wall keeps its flat end beside one. */
	private static int ends(ThroughputClient.View view, ChunkData.Entity e, int joined) {
		int x = e.x() >> 8;
		int z = e.z() >> 8;

		for (int side = 0; side < 4; side++) {
			ChunkData.Entity o = (joined >> side & 1) == 0 ? null : view.statics().at(view.surface(), x + (side == 1 ? 1 : side == 3 ? -1 : 0), z + (side == 0 ? -1 : side == 2 ? 1 : 0));
			Protos.EntityProto p = o == null ? null : view.sim().entity(o.proto());

			if (p != null && p.entityClass() == Layout.CLASS_GATE) {
				joined &= ~(1 << side);
			}
		}

		return joined;
	}

	/** {@code up} is how far above the block they stand. */
	static void emit(QuadEmitter out, BakedTpModel.BakedQuad[] quads, float up) {
		for (BakedTpModel.BakedQuad q : quads) {
			emit(out, q, up);
		}
	}

	private static void emit(QuadEmitter out, BakedTpModel.BakedQuad q, float up) {
		for (int i = 0; i < 4; i++) {
			out.pos(i, q.pos()[i * 3], q.pos()[i * 3 + 1] + up, q.pos()[i * 3 + 2]);
			out.uv(i, q.uv()[i * 2], q.uv()[i * 2 + 1]);
			out.color(i, q.color(i, 1));
		}

		finish(out, q.face(), q.glow(), q.glass());
	}

	/** Sends off a face whose corners are set. */
	static void finish(QuadEmitter out, Direction face, boolean glow, boolean glass) {
		out.nominalFace(face);
		// Turned faces are lit like the direction they are nearest to, and what
		// gives light like the brightest one: full light alone would still be dimmed.
		out.shadeDirectionOverride(glow ? Direction.UP : face);
		out.cullFace(null);
		out.atlas(QuadAtlas.BLOCK);
		out.chunkLayer(glass ? ChunkSectionLayer.TRANSLUCENT : ChunkSectionLayer.CUTOUT);
		out.emissive(glow);
		// Smooth lighting assumes geometry inside one block; machines are not.
		out.ambientOcclusion(TriState.FALSE);
		out.emit();
	}

	@Override
	public void collectParts(RandomSource random, List<BlockStateModelPart> parts) {
		// Without a position there is nothing to show. Distant terrain asks this,
		// gets nothing, and falls back on the colour of the particle sprite.
	}

	@Override
	public Material.Baked particleMaterial() {
		return this.particle;
	}

	@Override
	public int materialFlags() {
		return BakedQuad.FLAG_TRANSLUCENT;
	}
}
