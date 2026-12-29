package dev.throughput.sim;

import dev.throughput.OldName;
import dev.throughput.Throughput;
import dev.throughput.nat.Layout;
import net.fabricmc.fabric.api.event.Event;
import net.fabricmc.fabric.api.networking.v1.PayloadTypeRegistry;
import net.fabricmc.fabric.api.networking.v1.ServerConfigurationConnectionEvents;
import net.fabricmc.fabric.api.networking.v1.ServerConfigurationNetworking;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.network.chat.Component;
import net.minecraft.network.codec.ByteBufCodecs;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.Identifier;

/**
 * The first thing host and guest say to each other, before the game compares what blocks and items they have. Two versions of
 * the mod do not understand each other, and the one that notices says so in words. Those from before there was this say nothing.
 */
public record VersionPayload(int number) implements CustomPacketPayload {
	public static final Type<VersionPayload> TYPE = new Type<>(Identifier.fromNamespaceAndPath(Throughput.MOD_ID, "version"));
	public static final StreamCodec<FriendlyByteBuf, VersionPayload> CODEC = StreamCodec.composite(ByteBufCodecs.VAR_INT, VersionPayload::number, VersionPayload::new);
	/** Changes with everything that host and guest tell each other in numbers. */
	public static final VersionPayload OURS = new VersionPayload(Layout.ABI_VERSION);

	private static final String FORMERLY = " Until now it was called " + OldName.WRITTEN + ".";
	/** To a guest who has no such mod, or one from before there was this. They have only the game's own words, so these are not translated. */
	public static final Component GUEST_OLD = Component.literal("This world runs on the mod Minetorio, and you need the same version of it as your host." + FORMERLY
			+ " Take the old file out of your mods folder, put the new one in and start the game again.");
	public static final Component HOST_OLD = Component.literal("Your host has an older version of the mod Minetorio than you." + FORMERLY
			+ " The host has to put the new file into their mods folder in place of the old one.");
	public static final Component OTHER = Component.literal("You and your host have different versions of the mod Minetorio. Both need the same file in their mods folder.");

	@Override
	public Type<VersionPayload> type() {
		return TYPE;
	}

	public static void register() {
		PayloadTypeRegistry.clientboundConfiguration().register(TYPE, CODEC);
		// Ahead of Fabric, which would only say that names are unknown.
		Identifier first = Throughput.id("first");
		ServerConfigurationConnectionEvents.BEFORE_CONFIGURE.addPhaseOrdering(first, Event.DEFAULT_PHASE);
		ServerConfigurationConnectionEvents.BEFORE_CONFIGURE.register(first, (guest, server) -> {
			if (ServerConfigurationNetworking.canSend(guest, TYPE)) {
				ServerConfigurationNetworking.send(guest, OURS);
			} else {
				guest.disconnect(GUEST_OLD);
			}
		});
	}
}
