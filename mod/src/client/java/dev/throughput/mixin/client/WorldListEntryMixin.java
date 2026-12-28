package dev.throughput.mixin.client;

import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import com.llamalad7.mixinextras.injector.wrapoperation.WrapOperation;
import dev.throughput.client.saves.Kinds;
import dev.throughput.client.screen.KindScreen;
import dev.throughput.client.screen.SavesScreen;
import dev.throughput.world.WorldKind;
import java.nio.file.Path;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.worldselection.CreateWorldScreen;
import net.minecraft.client.gui.screens.worldselection.WorldCreationContext;
import net.minecraft.client.gui.screens.worldselection.WorldSelectionList;
import net.minecraft.core.registries.Registries;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceKey;
import net.minecraft.world.level.LevelSettings;
import net.minecraft.world.level.storage.LevelSummary;
import org.spongepowered.asm.mixin.Final;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Shadow;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(WorldSelectionList.WorldListEntry.class)
abstract class WorldListEntryMixin {
	@Shadow
	@Final
	private Minecraft minecraft;
	@Shadow
	@Final
	private Screen screen;
	@Shadow
	@Final
	private LevelSummary summary;

	/** The line that says how one plays there begins with what kind of world it is. */
	@WrapOperation(method = "<init>", at = @At(value = "INVOKE", target = "Lnet/minecraft/world/level/storage/LevelSummary;getInfo()Lnet/minecraft/network/chat/Component;"))
	private Component throughput$kind(LevelSummary summary, Operation<Component> info) {
		return Kinds.before(summary, info.call(summary));
	}

	/** Of a copy Minecraft would make an empty world anew. It is the save that is copied anew. */
	@Inject(method = "recreateWorld", at = @At("HEAD"), cancellable = true)
	private void throughput$copyAnew(CallbackInfo ci) {
		WorldKind kind = Kinds.of(this.summary);

		if (kind.kind() == WorldKind.Kind.SAVE) {
			this.minecraft.gui.setScreen(new SavesScreen(this.screen, kind.save()));
			ci.cancel();
		}
	}

	/** Minecraft takes a world with ore fields for one of its own. */
	@WrapOperation(method = "recreateWorld", at = @At(value = "INVOKE",
			target = "Lnet/minecraft/client/gui/screens/worldselection/CreateWorldScreen;createFromExisting(Lnet/minecraft/client/Minecraft;Ljava/lang/Runnable;Lnet/minecraft/world/level/LevelSettings;Lnet/minecraft/client/gui/screens/worldselection/WorldCreationContext;Ljava/nio/file/Path;)Lnet/minecraft/client/gui/screens/worldselection/CreateWorldScreen;"))
	private CreateWorldScreen throughput$sameKind(Minecraft mc, Runnable back, LevelSettings settings, WorldCreationContext context, Path packs, Operation<CreateWorldScreen> make) {
		CreateWorldScreen made = make.call(mc, back, settings, context, packs);

		if (Kinds.of(this.summary).kind() == WorldKind.Kind.FIELDS) {
			KindScreen.set(made, ResourceKey.create(Registries.WORLD_PRESET, WorldKind.FIELDS));
		}

		return made;
	}
}
