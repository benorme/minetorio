package dev.throughput.client;

import dev.throughput.sim.ActionPayload;
import dev.throughput.sim.VersionPayload;
import net.fabricmc.fabric.api.client.networking.v1.ServerboundPlayChannelEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientConfigurationConnectionEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientConfigurationNetworking;

/** The guest's side of {@link VersionPayload}. */
final class Meeting {
	/** Whether the host has said which version it has. */
	private static volatile boolean told;

	private Meeting() {
	}

	static void register() {
		ClientConfigurationConnectionEvents.INIT.register((handler, mc) -> told = false);
		ClientConfigurationNetworking.registerGlobalReceiver(VersionPayload.TYPE, (payload, context) -> {
			told = true;

			if (!payload.equals(VersionPayload.OURS)) {
				context.responseSender().disconnect(VersionPayload.OTHER);
			}
		});
		// A host without the mod is none of our business. One that has it and has said nothing is from before.
		ServerboundPlayChannelEvents.REGISTER.register((handler, sender, mc, channels) -> {
			if (!told && channels.contains(ActionPayload.TYPE.id())) {
				sender.disconnect(VersionPayload.HOST_OLD);
			}
		});
	}
}
