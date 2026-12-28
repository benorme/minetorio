package dev.throughput.client.render;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.lang.reflect.Proxy;
import net.minecraft.client.renderer.block.BlockAndTintGetter;
import net.minecraft.core.BlockPos;
import org.junit.jupiter.api.Test;

class MeshPatchTest {
	private static BlockAndTintGetter level() {
		return (BlockAndTintGetter) Proxy.newProxyInstance(MeshPatchTest.class.getClassLoader(), new Class<?>[] {BlockAndTintGetter.class}, (self, method, args) -> null);
	}

	private static MeshPatch at(BlockAndTintGetter level, BlockPos pos) {
		return new MeshPatch(level, pos) {
		};
	}

	/** The same chunk again, by the same thread and in the same object, as Sodium has it. */
	@Test
	void eachBuildBeginsAnew() {
		BlockAndTintGetter level = level();
		MeshPatch p = at(level, new BlockPos(-14, 64, 18));
		assertTrue(MeshPatch.goesOn(p, level, new BlockPos(-12, 64, 18)));
		assertTrue(MeshPatch.goesOn(p, level, new BlockPos(-16, 64, 19)));
		assertFalse(MeshPatch.goesOn(p, level, new BlockPos(-14, 64, 18)), "back at its first block");
		assertFalse(MeshPatch.goesOn(at(level, new BlockPos(0, 64, 0)), level, new BlockPos(0, 64, 0)), "even if it has only that one");
	}

	@Test
	void anotherChunkOrLevelIsAnotherBuild() {
		BlockAndTintGetter level = level();
		assertFalse(MeshPatch.goesOn(null, level, BlockPos.ZERO));
		assertFalse(MeshPatch.goesOn(at(level, BlockPos.ZERO), level, new BlockPos(16, 0, 1)));
		assertFalse(MeshPatch.goesOn(at(level, BlockPos.ZERO), level, new BlockPos(1, 0, 16)));
		assertFalse(MeshPatch.goesOn(at(level, BlockPos.ZERO), level(), new BlockPos(1, 0, 1)));
	}
}
