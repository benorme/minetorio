#version 330
#extension GL_ARB_separate_shader_objects : require

layout(location = 0) in vec2 texCoord0;
layout(location = 1) in vec2 local;
layout(location = 2) in vec4 tint;
layout(location = 3) flat in vec4 form;
layout(location = 4) flat in vec4 inner;

uniform sampler2D Sampler0;
uniform sampler2D Sampler1;

layout(location = 0) out vec4 fragColor;

float inside(float d) {
    return clamp(0.5 - d / max(fwidth(d), 1.0e-5), 0.0, 1.0);
}

// Four looks a pixel, as a picture may be much finer than what it is shown on.
vec4 fine(sampler2D from) {
    vec2 x = dFdx(texCoord0) * 0.25;
    vec2 y = dFdy(texCoord0) * 0.25;
    vec4 a = texture(from, texCoord0 + x + y);
    vec4 b = texture(from, texCoord0 + x - y);
    vec4 c = texture(from, texCoord0 - x + y);
    vec4 d = texture(from, texCoord0 - x - y);
    float all = a.a + b.a + c.a + d.a;
    return all <= 0.0 ? vec4(0.0) : vec4((a.rgb * a.a + b.rgb * b.a + c.rgb * c.a + d.rgb * d.a) / all, all * 0.25);
}

float arrow(vec2 p, float bar) {
    float shaft = max(abs(p.x) - 0.2, abs(p.y + 0.3) - 0.45);
    float head = max(abs(p.x) * 0.78 + (p.y - 0.8) * 0.62, -p.y);
    float all = min(shaft, head);
    // Where it goes into the ground, or comes out of it.
    all = bar == 1.0 ? min(all, max(abs(p.x) - 0.75, abs(p.y - 0.88) - 0.12)) : bar == 2.0 ? min(all, max(abs(p.x) - 0.75, abs(p.y + 0.86) - 0.12)) : all;
    return inside(all);
}

void main() {
    int kind = int(form.y + 0.5);
    vec4 color = tint;

    if (kind == 0) {
        vec2 past = max(abs(local * inner.xy) - inner.zw, 0.0) / (inner.xy - inner.zw);
        color.a *= 1.0 - smoothstep(0.0, 1.0, length(past));
    } else if (kind == 1) {
        color *= fine(Sampler0);
    } else if (kind == 2) {
        color *= fine(Sampler1);
    } else if (kind == 3) {
        color.a *= arrow(local, fract(form.z) * 4.0);
    } else if (kind == 4) {
        float at = (local.x * 0.5 + 0.5) * form.z;
        color.a *= step(fract(at), 0.68);
    } else if (kind == 5) {
        color.a *= inside(abs(local.x - local.y) - 0.22);
    }

    if (color.a < 0.06) {
        discard;
    }

    fragColor = color;
}
