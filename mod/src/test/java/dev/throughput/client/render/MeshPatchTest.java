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
		return new MeshPatch(level, pos, 7) {
		};
	}

	/** The same chunk again, by the same thread and in the same object, as Sodium has it. */
	@Test
	void eachBuildBeginsAnew() {
		BlockAndTintGetter level = level();
		MeshPatch p = at(level, new BlockPos(-14, 64, 18));
		assertTrue(MeshPatch.goesOn(p, level, new BlockPos(-12, 64, 18), 7));
		assertTrue(MeshPatch.goesOn(p, level, new BlockPos(-16, 64, 19), 7));
		assertFalse(MeshPatch.goesOn(p, level, new BlockPos(-14, 64, 18), 7), "back at its first block");
		assertFalse(MeshPatch.goesOn(at(level, new BlockPos(0, 64, 0)), level, new BlockPos(0, 64, 0), 7), "even if it has only that one");
	}

	/** A floor tile at the first corner, taken up again, then one further south: the second build starts after where the first ended. */
	@Test
	void aBuildThatStartsLaterIsNewToo() {
		BlockAndTintGetter level = level();
		MeshPatch p = at(level, new BlockPos(0, 64, 0));

		for (BlockPos next : new BlockPos[] {new BlockPos(1, 64, 0), new BlockPos(0, 64, 1), new BlockPos(1, 64, 1)}) {
			assertTrue(MeshPatch.goesOn(p, level, next, 7));
		}

		assertFalse(MeshPatch.goesOn(p, level, new BlockPos(0, 64, 4), 9), "laid after two changes");
	}

	@Test
	void anotherChunkOrLevelIsAnotherBuild() {
		BlockAndTintGetter level = level();
		assertFalse(MeshPatch.goesOn(null, level, BlockPos.ZERO, 7));
		assertFalse(MeshPatch.goesOn(at(level, BlockPos.ZERO), level, new BlockPos(16, 0, 1), 7));
		assertFalse(MeshPatch.goesOn(at(level, BlockPos.ZERO), level, new BlockPos(1, 0, 16), 7));
		assertFalse(MeshPatch.goesOn(at(level, BlockPos.ZERO), level(), new BlockPos(1, 0, 1), 7));
	}
}
