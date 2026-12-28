#version 330
#extension GL_ARB_separate_shader_objects : require

// Parts of machines, many of a kind in one draw: the mesh stays on the GPU and
// each instance brings where it stands and how bright it is. ModelOffset leads
// from the camera to the point instances count from; TextureMat, which nothing
// else here needs, brings the sim's clock.

#include <minecraft:fog.glsl>
#include <minecraft:dynamictransforms.glsl>
#include <minecraft:projection.glsl>
#include <minecraft:sample_lightmap.glsl>

layout(location = 0) in vec3 Position;
layout(location = 1) in vec4 Color;
layout(location = 2) in vec2 UV0;
layout(location = 3) in vec4 Normal;    // w: gives light
layout(location = 4) in vec4 Strip;     // V to a frame, frames, frames to a tick; ticks from flash to flash
layout(location = 5) in vec4 RowX;
layout(location = 6) in vec4 RowY;
layout(location = 7) in vec4 RowZ;
layout(location = 8) in ivec2 Light;
layout(location = 9) in vec4 Tint;      // a: flashes

uniform sampler2D Sampler2;

layout(location = 0) out float sphericalVertexDistance;
layout(location = 1) out float cylindricalVertexDistance;
layout(location = 2) out vec4 vertexColor;
layout(location = 3) out vec4 lightMapColor;
layout(location = 4) out vec4 overlayColor;
layout(location = 5) out vec2 texCoord0;

void main() {
    float ticks = TextureMat[0][0];
    vec4 at = vec4(Position, 1.0);
    vec3 pos = vec3(dot(RowX, at), dot(RowY, at), dot(RowZ, at)) + ModelOffset;
    gl_Position = ProjMat * ModelViewMat * vec4(pos, 1.0);
    sphericalVertexDistance = fog_spherical_distance(pos);
    cylindricalVertexDistance = fog_cylindrical_distance(pos);

    // As the terrain shades its faces, blended while they turn, so that what
    // moves matches what it is attached to.
    bool glows = Normal.w > 0.5;
    vec3 n = vec3(dot(RowX.xyz, Normal.xyz), dot(RowY.xyz, Normal.xyz), dot(RowZ.xyz, Normal.xyz));
    float shade = glows ? 1.0 : n.x * n.x * 0.6 + n.z * n.z * 0.8 + n.y * n.y * (n.y > 0.0 ? 1.0 : 0.5);

    if (Strip.w > 0.0) {
        // Each in its own time.
        float phase = fract(ticks / Strip.w + fract(RowX.w * 0.137 + RowZ.w * 0.291));
        shade *= Tint.a > 0.5 && phase < 0.4 ? 1.0 : 0.3;
    }

    vertexColor = vec4(Color.rgb * Tint.rgb * shade, Color.a);
    lightMapColor = sample_lightmap(Sampler2, glows ? ivec2(240, 240) : Light);
    overlayColor = vec4(0.0, 0.0, 0.0, 1.0);
    texCoord0 = UV0 + vec2(0.0, Strip.x * mod(floor(ticks * Strip.z), max(Strip.y, 1.0)));
}
