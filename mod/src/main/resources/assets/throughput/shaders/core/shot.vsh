#version 330
#extension GL_ARB_separate_shader_objects : require

// Shots, five pieces to each: a stripe that always turns its broad side to the
// camera. A piece flies along a curve from one end to the other by the clock, or
// is a fifth of a ray that is there at once and grows thin. Or the whole is one
// picture turned to the camera, moment after moment, which may fly and swell. ModelOffset leads from
// the camera to the point instances count from; TextureMat brings the time.
//
// Or it is what a machine gives off, five faces at the most, each at an age of
// its own, for as long as the record is there. Then From.w is the source's own
// number from 0 to 1; To is half a face's width at first and at last, how high
// it climbs, and the ticks of its life; Build is how many faces, -2 for what
// climbs, -3 for what rolls away over the ground, -4 for what stays and is only
// there now and then, how many moments, and how old a face is at its birth.
//
// Of an engine under way (-5) From.w is the age of its first face, which hangs
// on the way it has gone, and To.w and Build.w are where it was, along x and
// z, when a face was let go that is at its end now.

#include <minecraft:fog.glsl>
#include <minecraft:dynamictransforms.glsl>
#include <minecraft:projection.glsl>
#include <minecraft:sample_lightmap.glsl>

layout(location = 0) in vec3 Corner;    // along, across, and which piece
layout(location = 1) in vec4 From;      // w: the tick it leaves
layout(location = 2) in vec4 To;        // w: ticks it takes
layout(location = 3) in vec4 Build;     // half its width; length of a piece, or 0 for a ray; height of the curve; ticks between pieces or how far it strays. Of a picture: half its width at last, less the times it swells, moments, height of the curve
layout(location = 4) in ivec2 Light;
layout(location = 5) in vec4 Tint;
layout(location = 6) in vec4 Picture;

uniform sampler2D Sampler2;

layout(location = 0) out float sphericalVertexDistance;
layout(location = 1) out float cylindricalVertexDistance;
layout(location = 2) out vec4 vertexColor;
layout(location = 3) out vec2 texCoord0;

const float CLOCK = 9600.0;
const float PIECES = 5.0;
const float REACH = 64.0;

vec3 along(float t, float rise) {
    return mix(From.xyz, To.xyz, t) + vec3(0.0, rise * 4.0 * t * (1.0 - t), 0.0) + ModelOffset;
}

// Between -1 and 1, another for each tick and each of these.
vec3 chance(float which) {
    return fract(sin(vec3(12.9898, 78.233, 37.719) * (which + 1.0) + From.w) * 43758.5453) * 2.0 - 1.0;
}

// A joint of a flash strays; its ends do not.
vec3 strayed(float joint) {
    return joint < 0.5 || joint > PIECES - 0.5 ? vec3(0.0) : chance(joint) * Build.w;
}

void giveOff() {
    vec3 from = From.xyz + ModelOffset;
    float off = length(from);
    bool drives = Build.y < -4.5;
    // The further off, the fewer; each goes at a distance of its own.
    bool seen = Corner.z < Build.x && Corner.z < Build.x * clamp(1.6 - off / 53.0, 0.4, 1.0) + 0.5 && off < REACH;
    vec3 r = fract(sin(vec3(12.9898, 78.233, 37.719) * (Corner.z + 1.0) + (drives ? 0.37 : From.w) * 61.7) * 43758.5453);
    float turn = (drives ? 0.0 : TextureMat[0][0] / To.w) + From.w + (Corner.z + 0.7 * r.x) / Build.x;
    float age = fract(turn);
    float width = mix(To.x, To.y, age) * clamp((REACH - off) / 8.0, 0.0, 1.0);

    if (Build.y > -2.5 || drives) {
        from += vec3(0.45 * To.z * pow(age, 1.4) + 0.7 * age * (r.y - 0.5), To.z * pow(age, 0.85), 0.2 * To.z * pow(age, 1.4) + 0.7 * age * (r.z - 0.5));
        from -= drives ? vec3(To.w, 0.0, Build.w) * age : vec3(0.0);
    } else if (Build.y > -3.5) {
        float way = 6.2831853 * (Corner.z / Build.x + r.y);
        from += vec3(cos(way), 0.0, sin(way)) * (1.0 + 2.2 * age) + vec3(0.0, 0.3 * To.z * age, 0.0);
    } else {
        // Lives go into the clock four hundred times, and so do five of them.
        seen = seen && mod(floor(turn), 5.0) == 0.0;
    }

    // What the camera stands in does not fill the picture.
    width *= clamp(length(from) - 0.7, 0.0, 1.0);

    if (!seen || width <= 0.0) {
        gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
        sphericalVertexDistance = cylindricalVertexDistance = 0.0;
        return;
    }

    vec3 right = vec3(ModelViewMat[0][0], ModelViewMat[1][0], ModelViewMat[2][0]);
    vec3 up = vec3(ModelViewMat[0][1], ModelViewMat[1][1], ModelViewMat[2][1]);
    vec3 pos = from + (right * (Corner.y * 2.0 - 1.0) + up * (Corner.x * 2.0 - 1.0)) * width;
    gl_Position = ProjMat * ModelViewMat * vec4(pos, 1.0);
    sphericalVertexDistance = fog_spherical_distance(pos);
    cylindricalVertexDistance = fog_cylindrical_distance(pos);
    texCoord0.y = mix(Picture.y, Picture.w, (floor(mix(drives ? 0.0 : Build.w, 1.0, age) * Build.z) + 1.0 - Corner.x) / Build.z);
}

void main() {
    float since = mod(TextureMat[0][0] - From.w + CLOCK / 2.0, CLOCK) - CLOCK / 2.0;
    float width = Build.x;
    vec3 a;
    vec3 b;
    bool seen;

    vertexColor = Tint * sample_lightmap(Sampler2, Light);
    texCoord0 = vec2(mix(Picture.x, Picture.z, Corner.y), mix(Picture.w, Picture.y, Corner.x));

    if (Build.y < -1.5) {
        giveOff();
        return;
    }

    if (Build.y < 0.0 && Corner.z == 0.0 && since >= 0.0 && since < To.w) {
        vec3 right = vec3(ModelViewMat[0][0], ModelViewMat[1][0], ModelViewMat[2][0]);
        vec3 up = vec3(ModelViewMat[0][1], ModelViewMat[1][1], ModelViewMat[2][1]);
        float t = since / To.w;
        vec3 r = Build.y < -1.0 ? chance(0.0) : vec3(0.0);
        width *= mix(-1.0 / Build.y, 1.0, sqrt(t)) * (1.0 + 0.3 * r.z);
        vec3 middle = along(t, Build.w) + r * width * 0.25;
        // A little nearer than what it is on.
        middle -= normalize(middle) * min(0.4, length(middle) * 0.5);
        vec3 pos = middle + (right * (Corner.y * 2.0 - 1.0) * (r.x < 0.0 ? -1.0 : 1.0) + up * (Corner.x * 2.0 - 1.0)) * width;
        gl_Position = ProjMat * ModelViewMat * vec4(pos, 1.0);
        sphericalVertexDistance = fog_spherical_distance(pos);
        cylindricalVertexDistance = fog_cylindrical_distance(pos);
        texCoord0.y = mix(Picture.y, Picture.w, (floor(t * Build.z) + 1.0 - Corner.x) / Build.z);
        return;
    }

    if (Build.y < 0.0) {
        seen = false;
        a = b = vec3(0.0);
    } else if (Build.y == 0.0) {
        seen = since >= 0.0 && since < To.w;
        width *= 1.0 - since / To.w;
        a = along(Corner.z / PIECES, Build.z) + strayed(Corner.z);
        b = along((Corner.z + 1.0) / PIECES, Build.z) + strayed(Corner.z + 1.0);
    } else {
        float head = (since - Corner.z * Build.w) / To.w;
        float tail = head - Build.y / max(distance(From.xyz, To.xyz), 0.01);
        seen = head > 0.0 && tail < 1.0 && (Corner.z == 0.0 || Build.w > 0.0);
        width *= 1.0 - 0.13 * Corner.z;
        a = along(clamp(tail, 0.0, 1.0), Build.z);
        b = along(clamp(head, 0.0, 1.0), Build.z);
    }

    vec3 side = cross(b - a, a);
    float size = length(side);

    if (!seen || size < 1.0e-5) {
        gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
        sphericalVertexDistance = cylindricalVertexDistance = 0.0;
        return;
    }

    vec3 pos = mix(a, b, Corner.x);
    // From afar no thinner than can be seen. One in its own colours is a picture, and the light in it is a quarter as wide.
    float least = Tint == vec4(1.0) ? 0.0028 : 0.0007;
    pos += side / size * max(width, least * length(pos)) * (Corner.y * 2.0 - 1.0);
    gl_Position = ProjMat * ModelViewMat * vec4(pos, 1.0);
    sphericalVertexDistance = fog_spherical_distance(pos);
    cylindricalVertexDistance = fog_cylindrical_distance(pos);
}
