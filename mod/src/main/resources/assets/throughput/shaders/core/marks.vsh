#version 330
#extension GL_ARB_separate_shader_objects : require

// What machines are set to: flat pictures on a soft dark spot, turned to the
// camera and laid over the finished world, all of a chunk in one draw. Each is
// placed on the picture's plane round a point of its machine. ModelOffset leads
// from the camera to the corner of the chunk.

#include <minecraft:fog.glsl>
#include <minecraft:dynamictransforms.glsl>
#include <minecraft:projection.glsl>

layout(location = 0) in vec2 Corner;
layout(location = 1) in vec4 Anchor;    // w: blocks its machine reaches towards the camera
layout(location = 2) in vec4 Place;     // middle and half its size, in units
layout(location = 3) in vec4 Picture;   // corners of its picture; of a spot, half the size of what is in full
layout(location = 4) in vec4 Form;      // blocks to a unit; what it is; its turn, or how many; half the size it fades by
layout(location = 5) in vec4 Tint;

layout(location = 0) out vec2 texCoord0;
layout(location = 1) out vec2 local;
layout(location = 2) out vec4 tint;
layout(location = 3) flat out vec4 form;
layout(location = 4) flat out vec4 inner;

// Shares of the picture's height: what a machine's icon is at least and at most,
// and where one is gone and where it is there in full.
const float LEAST = 0.02;
const float MOST = 0.13;
const float GONE = 0.009;
const float FULL = 0.016;

void main() {
    vec3 middle = Anchor.xyz + ModelOffset;
    vec4 seen = ModelViewMat * vec4(middle, 1.0);
    vec4 clip = ProjMat * seen;
    float size = clip.w > 0.05 ? Form.x * abs(ProjMat[1][1]) / clip.w : 0.0;
    float fade = smoothstep(GONE, FULL, size * Form.w);
    fade *= 1.0 - total_fog_value(fog_spherical_distance(middle), fog_cylindrical_distance(middle), FogEnvironmentalStart, FogEnvironmentalEnd,
            FogRenderDistanceStart, FogRenderDistanceEnd);

    texCoord0 = mix(Picture.xy, Picture.zw, vec2(Corner.x, 1.0 - Corner.y));
    local = Corner * 2.0 - 1.0;
    tint = vec4(Tint.rgb, Tint.a * fade);
    form = Form;
    inner = vec4(Place.zw, Picture.xy);

    if (fade <= 0.0) {
        gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
        return;
    }

    vec2 at = local * Place.zw;

    if (Form.y == 3.0) {
        // Along a way of the world: up is away from the camera.
        float turn = floor(Form.z + 0.01) * 0.39269908;
        vec2 right = normalize(vec2(ModelViewMat[0][0], ModelViewMat[2][0]));
        vec2 way = vec2(sin(turn), -cos(turn));
        vec2 up = vec2(dot(way, right), dot(way, vec2(right.y, -right.x)));
        at = up * at.y + vec2(up.y, -up.x) * at.x;
    }

    float unit = Form.x * clamp(size, LEAST, MOST) / size;
    vec4 flat_ = ProjMat * (seen + vec4((Place.xy + at) * unit, 0.0, 0.0));
    // As deep as the near side of its machine, so that this does not hide it and all before it does.
    float far = length(middle);
    vec4 near = ProjMat * ModelViewMat * vec4(middle * max(far - Anchor.w, 0.35) / max(far, 0.35), 1.0);
    gl_Position = vec4(flat_.xy, near.z / near.w * flat_.w, flat_.w);
}
