#version 330
#extension GL_ARB_separate_shader_objects : require

// What is to be built: all of a chunk in one draw, over the finished world.
// ModelOffset leads from the camera to the corner of the chunk.

#include <minecraft:fog.glsl>
#include <minecraft:dynamictransforms.glsl>
#include <minecraft:projection.glsl>

layout(location = 0) in vec3 Position;
layout(location = 1) in vec2 UV0;
layout(location = 2) in vec4 Color;

layout(location = 0) out vec2 texCoord0;
layout(location = 1) out vec4 tint;

void main() {
    vec3 at = Position + ModelOffset;
    gl_Position = ProjMat * ModelViewMat * vec4(at, 1.0);
    texCoord0 = UV0;
    float fog = total_fog_value(fog_spherical_distance(at), fog_cylindrical_distance(at), FogEnvironmentalStart, FogEnvironmentalEnd,
            FogRenderDistanceStart, FogRenderDistanceEnd);
    tint = vec4(Color.rgb, Color.a * (1.0 - fog));
}
