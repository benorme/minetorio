package dev.throughput.mixin;

import dev.throughput.OldName;
import dev.throughput.Throughput;
import net.minecraft.resources.Identifier;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.ModifyVariable;

/**
 * Worlds begun under the mod's first name are full of it: blocks, items, lands, biomes, clocks, recipes. Every name the game
 * reads or makes comes through here, and there are very many, so the length is looked at first. All three words are constants
 * in the compiled class; none of ours is loaded for this.
 */
@Mixin(Identifier.class)
abstract class IdentifierMixin {
	@ModifyVariable(method = "<init>", at = @At("CTOR_HEAD"), argsOnly = true, ordinal = 0)
	private String throughput$today(String namespace) {
		return namespace.length() == OldName.LETTERS && namespace.equals(OldName.ID) ? Throughput.MOD_ID : namespace;
	}
}
