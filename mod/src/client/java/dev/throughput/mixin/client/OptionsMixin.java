package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.ModifyReturnValue;
import com.llamalad7.mixinextras.sugar.Local;
import dev.throughput.client.OldKeys;
import java.io.PrintWriter;
import java.util.Map;
import java.util.TreeMap;
import net.minecraft.client.Options;
import net.minecraft.nbt.CompoundTag;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

/** Keys that were set under the mod's first name are still set, and stay in the file for the earlier version. */
@Mixin(Options.class)
abstract class OptionsMixin {
	@Unique
	private Map<String, String> throughput$old;

	@ModifyReturnValue(method = "dataFix", at = @At("RETURN"))
	private CompoundTag throughput$read(CompoundTag all) {
		this.throughput$old = OldKeys.take(all);
		return all;
	}

	@Inject(method = "save", at = @At(value = "INVOKE", target = "Lnet/minecraft/client/Options;processOptions(Lnet/minecraft/client/Options$FieldAccess;)V", shift = At.Shift.AFTER))
	private void throughput$write(CallbackInfo info, @Local PrintWriter out) {
		(this.throughput$old == null ? new TreeMap<String, String>() : this.throughput$old).forEach((key, value) -> out.println(key + ":" + value));
	}
}
