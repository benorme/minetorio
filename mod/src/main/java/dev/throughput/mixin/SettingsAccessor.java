package dev.throughput.mixin;

import java.util.Properties;
import net.minecraft.server.dedicated.Settings;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.gen.Accessor;

/** What is written in server.properties: the kind of world asked for there is not kept once the land is made up. */
@Mixin(Settings.class)
public interface SettingsAccessor {
	@Accessor("properties")
	Properties throughput$properties();
}
