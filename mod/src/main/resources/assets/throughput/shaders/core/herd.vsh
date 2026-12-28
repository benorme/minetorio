#version 330
#extension GL_ARB_separate_shader_objects : require

// Creatures, a whole one to an instance. The mesh says how each of its parts
// moves, the instance where the creature was at the last tick, how it moves on and
// how far it is through its stride; all the rest is worked out here. ModelOffset leads
// from the camera to the point instances count from; TextureMat, which nothing
// else here needs, brings the time and the distance from which the far mesh is shown.

#include <minecraft:fog.glsl>
#include <minecraft:dynamictransforms.glsl>
#include <minecraft:projection.glsl>
#include <minecraft:sample_lightmap.glsl>

layout(location = 0) in vec3 Position;
layout(location = 1) in vec4 Color;
layout(location = 2) in vec2 UV0;
layout(location = 3) in vec4 Normal;    // w: gives light
layout(location = 4) in vec4 Pivot;     // w: how it moves, 4 more in the mesh for afar
layout(location = 5) in vec4 Axis;      // w: how far it turns about it, in radians
layout(location = 6) in vec4 Lift;      // the same for a leg that is lifted
layout(location = 7) in vec4 Wave;      // rate, phase; how high the body bobs, how often to a stride
layout(location = 8) in vec4 Place;     // w: its size
layout(location = 9) in vec4 Gait;      // heading, clockwise, and its change in a tick, in radians; strides made, and those of a tick
layout(location = 10) in vec2 Strike;   // when its blow begins on the clock, and the ticks from one to the next; 0 for none, less for one that died then
layout(location = 11) in ivec2 Speed;   // along x and z, in the core's units to a tick; of the dead, how deep it falls and how high it is
layout(location = 12) in ivec2 Light;
layout(location = 13) in vec4 Tint;

uniform sampler2D Sampler2;

layout(location = 0) out float sphericalVertexDistance;
layout(location = 1) out float cylindricalVertexDistance;
layout(location = 2) out vec4 vertexColor;
layout(location = 3) out vec4 lightMapColor;
layout(location = 4) out vec4 overlayColor;
layout(location = 5) out vec2 texCoord0;

const float DUTY = 0.6;
const float BLOW = 45.0;                // ticks, as in Herd
const float FALL = 30.0;                // ticks, as in Herd
const float CLOCK = 9600.0;             // where the clock starts over

vec3 turned(vec3 v, vec3 axis, float by) {
    float c = cos(by);
    return v * c + cross(axis, v) * sin(by) + axis * dot(axis, v) * (1.0 - c);
}

float there_and_back(float v) {
    return 1.0 - abs(2.0 * fract(v) - 1.0);
}

void main() {
    // Ticks on the clock, blocks a unit of speed has carried them since the last
    // tick, that part of a tick, and where far begins.
    float ticks = TextureMat[0][0];
    float ahead = TextureMat[0][2];
    bool dead = Strike.y < 0.0;
    float since = mod(ticks - Strike.x + CLOCK / 2.0, CLOCK) - CLOCK / 2.0;
    vec3 middle = Place.xyz + (dead ? vec3(0.0) : vec3(Speed.x, 0.0, Speed.y) * TextureMat[0][1]) + ModelOffset;
    bool far = Pivot.w > 3.5;

    if ((length(middle) > TextureMat[0][3]) != far || dead && since >= FALL) {
        // The other mesh is the one to see, or none any more.
        gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
        sphericalVertexDistance = cylindricalVertexDistance = 0.0;
        vertexColor = lightMapColor = overlayColor = vec4(0.0);
        texCoord0 = vec2(0.0);
        return;
    }

    int how = int(Pivot.w + 0.5) - (far ? 4 : 0);
    float stride = Gait.z + Gait.w * ahead;
    float turn = 0.0;
    float lift = 0.0;
    // Its legs give way, then the ground takes it.
    float down = dead ? smoothstep(0.0, 0.45, since / FALL) : 0.0;
    float gone = dead ? smoothstep(0.4, 1.0, since / FALL) : 0.0;

    if (how == 1) {
        // As body.py's stride: the foot stands, then swings forward in the air.
        float t = fract(stride + Wave.y);
        float k = (t - DUTY) / (1.0 - DUTY);
        turn = t < DUTY ? 1.0 - 2.0 * t / DUTY : 2.0 * k * k * (3.0 - 2.0 * k) - 1.0;
        // One that stops has all its feet on the ground.
        lift = dead ? 1.3 * down : t < DUTY || Gait.w == 0.0 ? 0.0 : sin(3.14159265 * k);
    } else if (how == 2) {
        if (Strike.y > 0.0) {
            turn = there_and_back(Wave.x * min(mod(since, Strike.y) / min(Strike.y, BLOW), 1.0));
        }
    } else if (how == 3) {
        turn = ticks / 60.0;
    }

    vec3 at = Position;
    vec3 n = Normal.xyz;

    if (how == 1) {
        at = turned(at - Pivot.xyz, Lift.xyz, Lift.w * lift) + Pivot.xyz;
        n = turned(n, Lift.xyz, Lift.w * lift);
    }

    if (how != 0) {
        at = turned(at - Pivot.xyz, Axis.xyz, Axis.w * turn) + Pivot.xyz;
        n = turned(n, Axis.xyz, Axis.w * turn);
    }

    at.y += Wave.z * there_and_back(stride * Wave.w);
    float heading = Gait.x + Gait.y * ahead;

    if (dead) {
        vec3 along = vec3(0.0, 0.0, 1.0);
        heading = Gait.x;
        at = turned(at, along, Gait.y * down);
        n = turned(n, along, Gait.y * down);
        middle.y -= (float(Speed.x) * down + float(Speed.y) * gone) / 256.0;
    }

    vec3 about = vec3(0.0, -1.0, 0.0);
    vec3 pos = turned(at, about, heading) * Place.w + middle;
    n = turned(n, about, heading);
    gl_Position = ProjMat * ModelViewMat * vec4(pos, 1.0);
    sphericalVertexDistance = fog_spherical_distance(pos);
    cylindricalVertexDistance = fog_cylindrical_distance(pos);

    // As part.vsh, so that they match what stands about.
    bool glows = Normal.w > 0.5;
    float shade = glows ? 1.0 : n.x * n.x * 0.6 + n.z * n.z * 0.8 + n.y * n.y * (n.y > 0.0 ? 1.0 : 0.5);
    vertexColor = vec4(Color.rgb * Tint.rgb * shade, Color.a);
    lightMapColor = sample_lightmap(Sampler2, glows ? ivec2(240, 240) : Light);
    overlayColor = vec4(0.0, 0.0, 0.0, 1.0);
    texCoord0 = UV0;
}
