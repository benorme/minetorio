#version 330
#extension GL_ARB_separate_shader_objects : require

// What machines give off while they work: smoke, steam, dust and sparks. One
// record to a source, which is there for as long as its machine is; the puffs
// are made of it here, each at an age of its own, round and round by the clock,
// so that nothing has to be sent for them. They leave close together, swell,
// slow down, go with the wind, tear open and are gone. ModelOffset leads from
// the camera to the point instances count from; TextureMat brings the clock.

#include <minecraft:fog.glsl>
#include <minecraft:dynamictransforms.glsl>
#include <minecraft:projection.glsl>
#include <minecraft:sample_lightmap.glsl>

layout(location = 0) in vec4 Corner;    // across and up, -1 to 1; which puff, and where in a life that one stands, so that the first few are always as far apart as they can be
layout(location = 1) in vec4 From;      // w: the source's own number, 0 to 1
layout(location = 2) in vec4 Size;      // half a puff's width at first and at last, how high it climbs, blocks; ticks it lives
layout(location = 3) in vec4 Build;     // how many puffs; what it does, below, and 4 to a picture; blocks up to a roof; how hard it works, in 4 steps, and after the point its share among many
layout(location = 4) in vec2 Span;      // the ticks it began and ended at, or below 0. Of an engine: where it was, along x and z, when a puff was let go that is at its end now
layout(location = 5) in ivec2 Light;
layout(location = 6) in vec4 Tint;      // r: how bright it leaves; a: how dense
layout(location = 7) in vec4 Picture;

uniform sampler2D Sampler2;

layout(location = 0) out float sphericalVertexDistance;
layout(location = 1) out float cylindricalVertexDistance;
layout(location = 2) out vec4 vertexColor;
layout(location = 3) out vec3 texCoord0;    // z: how thick a puff must be to be there yet; below 0, it is as drawn

// Build.y: it climbs, it rolls away over the ground, it stays and is only there now and then, or it is an engine's, under way.
const float ROLLS = 1.0;
const float FLASHES = 2.0;
const float DRIVES = 3.0;
const float CLOCK = 9600.0;
const float REACH = 64.0;
const float FULL = 4.0;
const float TURN = 6.2831853;

float since(float tick, float now) {
    return mod(now - tick + CLOCK / 2.0, CLOCK) - CLOCK / 2.0;
}

void main() {
    float now = TextureMat[0][0];
    float does = mod(Build.y, 4.0);
    float pictures = floor(Build.y / 4.0);
    bool drives = does == DRIVES;
    bool flashes = does == FLASHES;
    vec3 from = From.xyz + ModelOffset;
    float off = length(from);

    // Near by each gives all it has; in the distance a hall of a thousand of them would be gone in its own cloud.
    float share = mix(1.0, fract(Build.w), smoothstep(20.0, 44.0, off));
    float hard = floor(Build.w) / FULL * (0.35 + 0.65 * share);
    float puffs = flashes ? Build.x : max(min(Build.x, 6.0), Build.x * share * clamp(1.4 - off / 50.0, 0.4, 1.0));

    // Each time round it is another puff. Lives go into the clock, or all would jump when that starts afresh.
    float turn = (drives ? 0.0 : now / Size.w) + From.w + Corner.w;
    float age = fract(turn);
    float round_ = drives ? 0.0 : mod(floor(turn), CLOCK / Size.w);
    vec4 r = fract(sin(vec4(12.9898, 78.233, 37.719, 51.137) * (Corner.z + 1.0 + 17.0 * round_) + (drives ? 0.37 : From.w) * 61.7) * 43758.5453);

    float width = mix(Size.x, Size.y, pow(age, 0.7)) * (0.8 + 0.4 * r.x) * (0.7 + 0.3 * hard) * mix(1.3, 1.0, puffs / Build.x);
    float climbs = Size.z * (0.55 + 0.45 * hard);
    float up = climbs * (1.0 - pow(1.0 - age, 1.7)) * (0.9 + 0.2 * r.y);
    float blows = 0.42 + 0.5 * sin(now * TURN * 3.0 / CLOCK);
    vec2 side = vec2(cos(blows), sin(blows)) * 0.35 * climbs * pow(age, 1.6) + (r.zw - 0.5) * (0.15 + 0.9 * age) * Size.y;
    float alpha = Tint.a * smoothstep(0.0, 0.06, age) * pow(1.0 - age, 1.1) * clamp(puffs - Corner.z, 0.0, 1.0) * (0.35 + 0.65 * hard);

    if (drives) {
        side -= Span * age;
    } else if (flashes) {
        // Lives go into the clock four hundred times, and so do five of them.
        up = 0.0;
        side = vec2(0.0);
        width = Size.x;
        alpha = Corner.z < puffs && mod(floor(turn), 5.0) == 0.0 ? 1.0 : 0.0;
    } else {
        if (does == ROLLS) {
            float way = TURN * (Corner.z * 0.618 + r.y);
            up = climbs * (1.0 - pow(1.0 - age, 1.7)) * (0.3 + 0.7 * r.z);
            side = vec2(cos(way), sin(way)) * Size.y * (0.3 + 1.4 * pow(age, 0.7));
        }

        // Under a roof it goes aside.
        float over = max(up + width - Build.z, 0.0);
        up = max(up - over, -0.2);
        side += vec2(cos(TURN * r.z), sin(TURN * r.z)) * min(over, 3.0) * (0.3 + 0.7 * r.w);

        // What left before it began, or after it ended, never did.
        float lived = age * Size.w;
        alpha *= Span.x >= 0.0 && since(Span.x, now) < lived || Span.y >= 0.0 && since(Span.y, now) > lived ? 0.0 : 1.0;
    }

    from += vec3(side.x, up, side.y);
    // What the camera stands in does not fill the picture.
    alpha *= smoothstep(0.6, 2.2, length(from)) * (1.0 - smoothstep(REACH - 14.0, REACH, off));

    if (alpha <= 0.004) {
        gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
        sphericalVertexDistance = cylindricalVertexDistance = 0.0;
        vertexColor = vec4(0.0);
        texCoord0 = vec3(0.0);
        return;
    }

    // It turns a little as it goes.
    float lies = flashes ? 0.0 : TURN * r.y + (r.z - 0.5) * 2.0 * age;
    vec2 at = vec2(Corner.x * cos(lies) - Corner.y * sin(lies), Corner.x * sin(lies) + Corner.y * cos(lies));
    vec3 right = vec3(ModelViewMat[0][0], ModelViewMat[1][0], ModelViewMat[2][0]);
    vec3 above = vec3(ModelViewMat[0][1], ModelViewMat[1][1], ModelViewMat[2][1]);
    vec3 pos = from + (right * at.x + above * at.y) * width;
    gl_Position = ProjMat * ModelViewMat * vec4(pos, 1.0);
    sphericalVertexDistance = fog_spherical_distance(pos);
    cylindricalVertexDistance = fog_cylindrical_distance(pos);

    // Lighter where it is thin, and darker below.
    float bright = flashes ? 1.0 : mix(Tint.r, 1.0, age) * (1.0 + 0.12 * at.y);
    vertexColor = vec4(sample_lightmap(Sampler2, Light).rgb * bright, alpha);
    float picture = flashes ? floor(age * pictures) : floor(r.x * pictures);
    texCoord0 = vec3(mix(Picture.x, Picture.z, Corner.x * 0.5 + 0.5), mix(Picture.y, Picture.w, (picture + 0.5 - Corner.y * 0.5) / pictures), flashes ? -1.0 : 0.36 * age);
}
