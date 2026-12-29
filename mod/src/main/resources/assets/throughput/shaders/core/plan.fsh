#version 330
#extension GL_ARB_separate_shader_objects : require

#include <minecraft:dynamictransforms.glsl>

layout(location = 0) in vec2 texCoord0;
layout(location = 1) in vec4 tint;

uniform sampler2D Sampler0;

layout(location = 0) out vec4 fragColor;

void main() {
    vec4 color = texture(Sampler0, texCoord0);

    if (color.a < 0.1) {
        discard;
    }

    // Its own picture, tinted, and over that a glow, as what is in hand has it. Both see-through at once: colours are multiplied already.
    fragColor = vec4(color.rgb * tint.rgb * tint.a + ColorModulator.rgb * ColorModulator.a * tint.a, tint.a);
}
