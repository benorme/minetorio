package dev.throughput.client.render;

import dev.throughput.client.StaticCache;
import dev.throughput.client.ThroughputClient;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Protos;
import dev.throughput.world.Surfaces;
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
final class PartModel implements BlockStateModel {
	private final Material.Baked particle;

	PartModel(Material.Baked particle) {
		this.particle = particle;
	}

	@Override
	public void emitQuads(QuadEmitter out, BlockAndTintGetter level, BlockPos pos, BlockState state, RandomSource random,
			Predicate<@Nullable Direction> cullTest) {
		StaticCache statics = ThroughputClient.statics();
		// The region being meshed does not say which level it is from, but a client
		// has one level at a time and drops meshes in flight when it changes.
		ClientLevel client = Minecraft.getInstance().level;
		int surface = client == null ? -1 : Surfaces.of(client);
		ChunkData.Entity e = statics == null || surface < 0 ? null : statics.at(surface, pos.getX(), pos.getZ());

		if (e == null) {
			return;
		}

		Protos.EntityProto p = statics.protos().entity(e.proto());

		for (BakedTpModel.BakedQuad q : Models.current().get(p).cell(e.shape(), e.turns(), pos.getX() - e.minX(p), pos.getZ() - e.minZ(p))) {
			for (int i = 0; i < 4; i++) {
				out.pos(i, q.pos()[i * 3], q.pos()[i * 3 + 1], q.pos()[i * 3 + 2]);
				out.uv(i, q.uv()[i * 2], q.uv()[i * 2 + 1]);
				out.color(i, q.color());
			}

			out.nominalFace(q.face());
			out.cullFace(null);
			out.atlas(QuadAtlas.BLOCK);
			out.chunkLayer(ChunkSectionLayer.CUTOUT);
			out.animated(q.animated());
			out.emissive(q.glow());
			// Smooth lighting assumes geometry inside one block; machines are not.
			out.ambientOcclusion(TriState.FALSE);
			out.emit();
		}
	}

	@Override
	public void collectParts(RandomSource random, List<BlockStateModelPart> parts) {
		// Without a position there is nothing to show.
	}

	@Override
	public Material.Baked particleMaterial() {
		return this.particle;
	}

	@Override
	public int materialFlags() {
		return BakedQuad.FLAG_ANIMATED;
	}
}
