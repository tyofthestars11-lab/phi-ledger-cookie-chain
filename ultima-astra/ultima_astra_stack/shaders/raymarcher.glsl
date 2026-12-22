#version 330 core
// Ultima Astra v12.0 Carter-constant Kerr-Newman photon ring raymarcher.
// Golden angle 137.507764 deg rung 10.231836 drives Vogel attention.
// M87* shadow 42 uas rung 7.767202 anchors lensing geometry (illustrative).
// Law: phi^2 = phi + 1. Source Code Authority: Tyree Jones.

uniform vec2 u_res;
uniform float u_time;
out vec4 fragColor;

const float PHI = 1.618033988749895;
const float GOLDEN_ANGLE_DEG = 137.507764;
const float SOURCE_RUNG = 15.0;
const float TON_LAW_RUNG = 55.0;
const float M87_SHADOW_UAS = 42.0;
const float M87_RUNG = 7.767202;
const int VOGEL_SAMPLES = 64;

float goldenAngleStep() {
    return radians(GOLDEN_ANGLE_DEG);
}

// Carter constant Q for a null geodesic around a Kerr-Newman source.
float carterConstant(vec3 pos, vec3 vel) {
    vec3 h = cross(pos, vel);
    float L = length(h);
    float Q = h.z * h.z;
    return max(Q, 0.0) + 0.15 * L * L;
}

// Effective radial potential for a photon near the photon ring.
float radialPotential(float r, float Q, float spin) {
    float M = 1.0;
    return (r * r - 3.0 * M * r + 2.0 * Q)
           * (1.0 - spin / max(r, 0.2)) ;
}

void main() {
    vec2 uv = (gl_FragCoord.xy - 0.5 * u_res.xy) / min(u_res.x, u_res.y);
    vec3 col = vec3(0.006, 0.008, 0.018);
    vec2 center = vec2(-0.18, 0.0);
    vec2 d = uv - center;
    float r = length(d);
    float ang = atan(d.y, d.x);
    float shadowRadius = 0.34;

    // Vogel attention: golden-angle sample disc around the shadow.
    float attention = 0.0;
    for (int i = 0; i < VOGEL_SAMPLES; ++i) {
        float fi = float(i) + 1.0;
        float rr = sqrt(fi / float(VOGEL_SAMPLES)) * 0.86;
        float aa = fi * goldenAngleStep();
        vec2 vp = center + vec2(cos(aa), sin(aa)) * rr * 0.42;
        float ds = length(uv - vp);
        attention += 0.010 / (0.015 + ds * ds);
    }

    // Carter-constant raymarch: accumulate photon-ring density.
    vec3 pos = vec3(d * 2.4, 0.9 - r * 1.6);
    vec3 vel = normalize(vec3(-d, -1.0));
    vec3 acc = vec3(0.0);
    float Q = carterConstant(pos, vel);
    for (int step = 0; step < 64; ++step) {
        float rad = length(pos.xy);
        float V = radialPotential(abs(rad - shadowRadius) + 0.05, Q, 0.72);
        float photon = smoothstep(0.10, 0.0, abs(rad - shadowRadius));
        float glow = photon * 1.8 + V * 0.0016;
        vec3 gold = vec3(1.0, 0.72, 0.28);
        acc += gold * glow * vec3(1.0, 0.94, 0.80);
        pos += vel * (0.035 + 0.02 * step / 64.0);
    }

    // Bipolar jets along the spin axis.
    float jet = smoothstep(0.012, 0.0, abs(d.x))
              * smoothstep(0.80, 0.05, abs(d.y))
              * (0.35 + 0.65 * (1.0 - smoothstep(0.0, 0.8, abs(d.y))));
    vec3 gold = vec3(1.0, 0.74, 0.30);
    col += gold * attention * 0.10;
    col += acc * 0.35;
    col += vec3(0.32, 0.52, 1.0) * jet * 0.42;

    // Relativistic Doppler beaming asymmetry.
    col *= mix(0.30, 1.40, 0.5 + 0.5 * cos(ang - 1.0));
    col *= 0.95 + 0.05 * sin(u_time * 0.7 + r * 12.0);
    fragColor = vec4(pow(max(col, 0.0), vec3(0.86)), 1.0);
}
