#version 300 es
precision highp float;
out vec4 fragColor;
uniform vec2 u_res;
uniform float u_time;

const float GOLDEN_ANGLE_DEG = 137.507764;
const float M87_SHADOW_UAS = 42.0;
const float M87_RUNG = 7.767202;

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_res) / min(u_res.x, u_res.y);
    vec3 col = vec3(0.006, 0.008, 0.018);
    vec2 center = vec2(-0.18, 0.0);
    vec2 d = uv - center;
    float r = length(d);
    float ang = atan(d.y, d.x);
    float shadow = 0.34;
    float photonRing = smoothstep(0.022, 0.0, abs(r - shadow));
    float lens = 1.0 / (1.0 + 9.0 * max(r - shadow, 0.0));
    float acc = 0.0;
    for (int i = 0; i < 48; ++i) {
        float fi = float(i) + 1.0;
        float rr = sqrt(fi / 48.0) * 0.82;
        float aa = fi * radians(GOLDEN_ANGLE_DEG);
        vec2 vp = center + vec2(cos(aa), sin(aa)) * rr * 0.42;
        float ds = length(uv - vp);
        acc += 0.010 / (0.018 + ds * ds);
    }
    float jet = smoothstep(0.012, 0.0, abs(d.x))
              * smoothstep(0.80, 0.05, abs(d.y))
              * (0.35 + 0.65 * (1.0 - smoothstep(0.0, 0.8, abs(d.y))));
    // TON 618 golden spiral: three logarithmic arms r = 0.03 * phi^(theta / 90 deg).
    float b = log(1.61803398875) / 1.57079632679;
    float th = log(max(r, 0.0001) / 0.03) / b;
    float arm = mod(ang - u_time * 0.12 - th + 12.5663706, 2.0943951);
    float armDist = abs(arm - 1.04719755);
    float spiral = smoothstep(0.26, 0.0, armDist) * smoothstep(0.90, 0.04, r) * smoothstep(0.03, 0.12, r);
    float spiralCore = smoothstep(0.08, 0.0, armDist) * smoothstep(0.5, 0.04, r);
    vec3 gold = vec3(1.0, 0.72, 0.28);
    vec3 spiralCol = mix(gold, vec3(0.42, 0.78, 1.0), 0.5 + 0.5 * sin(th * 1.618 + u_time * 0.4));
    col += spiralCol * spiral * 0.72 + vec3(1.0, 0.93, 0.78) * spiralCore * 0.55;
    col += gold * (photonRing * 1.6 + lens * 0.06 + acc * 0.09);
    col += vec3(0.32, 0.52, 1.0) * jet * 0.42;
    col *= mix(0.35, 1.35, 0.5 + 0.5 * cos(ang - 1.0));
    col *= 0.96 + 0.04 * sin(u_time * 0.7 + r * 12.0);
    fragColor = vec4(pow(max(col, 0.0), vec3(0.86)), 1.0);
}
