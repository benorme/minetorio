#version 330
#extension GL_ARB_separate_shader_objects : require

// Wires: ribbons whose vertices all lie on the middle. The normal says which
// way each is moved to give them their width: that of a real cable close by,
// more far off, and never less than fills a pixel, or they would break up into
// dashes. What a small window adds to them so is taken from their colour.
// Positions count from the section's corner, which ModelOffset leads to from
// the camera. Shading is in the colours.

#include <minecraft:fog.glsl>
#include <minecraft:globals.glsl>
#include <minecraft:dynamictransforms.glsl>
#include <minecraft:projection.glsl>
#include <minecraft:sample_lightmap.glsl>

layout(location = 0) in vec3 Position;
layout(location = 1) in vec4 Color;
layout(location = 2) in vec2 UV0;
layout(location = 3) in ivec2 UV1;
layout(location = 4) in ivec2 UV2;
layout(location = 6) in vec3 Normal;

uniform sampler2D Sampler1;
uniform sampler2D Sampler2;

layout(location = 0) out float sphericalVertexDistance;
layout(location = 1) out float cylindricalVertexDistance;
layout(location = 2) out vec4 vertexColor;
layout(location = 3) out vec4 lightMapColor;
layout(location = 4) out vec4 overlayColor;
layout(location = 5) out vec2 texCoord0;

void main() {
    vec3 pos = Position + ModelOffset;
    float wide = max(0.02, length(pos) * 0.0008);
    // Half of 1.4 pixels, for a ribbon is often seen aslant.
    float least = 1.4 * (ProjMat * ModelViewMat * vec4(pos, 1.0)).w / (abs(ProjMat[1][1]) * ScreenSize.y);
    pos += Normal * max(wide, least);
    gl_Position = ProjMat * ModelViewMat * vec4(pos, 1.0);
    sphericalVertexDistance = fog_spherical_distance(pos);
    cylindricalVertexDistance = fog_cylindrical_distance(pos);
    vertexColor = vec4(Color.rgb, Color.a * wide / max(wide, least));
    lightMapColor = sample_lightmap(Sampler2, UV2);
    overlayColor = texelFetch(Sampler1, UV1, 0);
    texCoord0 = UV0;
}
