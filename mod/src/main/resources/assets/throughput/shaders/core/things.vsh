#version 330
#extension GL_ARB_separate_shader_objects : require

// Items: one flat picture each, all in one draw. They are written once a tick
// of the sim and run on between ticks by their own speed.

#include <minecraft:fog.glsl>
#include <minecraft:dynamictransforms.glsl>
#include <minecraft:projection.glsl>
#include <minecraft:sample_lightmap.glsl>

layout(location = 0) in vec2 Corner;
layout(location = 1) in vec4 Middle;    // w: half its size
layout(location = 2) in vec4 Picture;
layout(location = 3) in ivec2 Speed;    // along x and z, in the core's units to a tick
layout(location = 4) in ivec2 Light;

uniform sampler2D Sampler2;

layout(location = 0) out float sphericalVertexDistance;
layout(location = 1) out float cylindricalVertexDistance;
layout(location = 2) out vec4 vertexColor;
layout(location = 3) out vec4 lightMapColor;
layout(location = 4) out vec4 overlayColor;
layout(location = 5) out vec2 texCoord0;

void main() {
    // TextureMat: blocks a unit of speed has carried them since the tick, then the
    // distances up to which they are full size and beyond which there is nothing.
    vec3 pos = Middle.xyz + vec3(Speed.x, 0.0, Speed.y) * TextureMat[0][1] + ModelOffset;
    float size = Middle.w * clamp((TextureMat[0][3] - length(pos)) / (TextureMat[0][3] - TextureMat[0][2]), 0.0, 1.0);
    pos += vec3(Corner.x * 2.0 - 1.0, 0.0, Corner.y * 2.0 - 1.0) * size;
    gl_Position = ProjMat * ModelViewMat * vec4(pos, 1.0);
    sphericalVertexDistance = fog_spherical_distance(pos);
    cylindricalVertexDistance = fog_cylindrical_distance(pos);
    vertexColor = vec4(1.0);
    lightMapColor = sample_lightmap(Sampler2, Light);
    overlayColor = vec4(0.0, 0.0, 0.0, 1.0);
    texCoord0 = mix(Picture.xy, Picture.zw, Corner);
}
