"""GLSL 330 Core shaders for Solar Drift's multi-pass HDR OpenGL pipeline."""

FULLSCREEN_VERT = """
#version 330 core
in vec2 in_pos;
out vec2 v_uv;
void main() {
    v_uv = in_pos * 0.5 + 0.5;
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""

# ---------------------------------------------------------------------------
# Pass 0: Procedural Space, Solar Nebula & Gravity-Warped Tactical Grid
# ---------------------------------------------------------------------------
BG_FRAG = """
#version 330 core
in vec2 v_uv;
out vec4 fragColor;

uniform vec2 u_cam_pos;
uniform float u_cam_zoom;
uniform float u_aspect;
uniform float u_view_h;
uniform float u_time;
uniform vec2 u_arena_half;
uniform float u_hyperflux;
uniform int u_well_count;
uniform vec4 u_wells[12]; // xy = world pos, z = strength (+repel/-pull), w = radius

float hash21(vec2 p) {
    p = fract(p * vec2(234.34, 435.345));
    p += dot(p, p + 34.23);
    return fract(p.x * p.y);
}

float noise2d(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    vec2 u = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

float fbm(vec2 p) {
    float v = 0.0;
    float a = 0.5;
    mat2 rot = mat2(0.8, 0.6, -0.6, 0.8);
    for (int i = 0; i < 4; i++) {
        v += a * noise2d(p);
        p = rot * p * 2.02;
        a *= 0.5;
    }
    return v;
}

float star_layer(vec2 uv, float scale, float density, float t) {
    vec2 gv = fract(uv * scale) - 0.5;
    vec2 id = floor(uv * scale);
    float rnd = hash21(id);
    if (rnd < density) return 0.0;
    vec2 offset = vec2(hash21(id + 13.7), hash21(id + 71.3)) - 0.5;
    float d = length(gv - offset * 0.65);
    float twinkle = 0.65 + 0.35 * sin(t * (2.0 + rnd * 4.5) + rnd * 31.4);
    float core = smoothstep(0.11, 0.0, d) * twinkle;
    return core * (0.5 + 0.8 * fract(rnd * 91.7));
}

void main() {
    // Reconstruct world coordinates from screen UV
    vec2 ndc = v_uv * 2.0 - 1.0;
    float half_h = (u_view_h * 0.5) / u_cam_zoom;
    float half_w = half_h * u_aspect;
    vec2 world = u_cam_pos + vec2(ndc.x * half_w, ndc.y * half_h);

    // Nova Drift-inspired deep cosmic space + violet/magenta & coral-gold nebula layers
    vec2 neb_uv = world * 0.00105 + vec2(u_time * 0.007, -u_time * 0.004);
    float n1 = fbm(neb_uv);
    float n2 = fbm(neb_uv * 1.85 + vec2(4.2, -2.7));
    float n3 = fbm(neb_uv * 2.9 - vec2(1.9, 5.1));
    vec3 col = vec3(0.022, 0.012, 0.044);
    col += vec3(0.115, 0.032, 0.165) * smoothstep(0.28, 0.88, n1) * 0.92;
    col += vec3(0.185, 0.052, 0.095) * smoothstep(0.42, 0.92, n2) * 0.58;
    col += vec3(0.035, 0.075, 0.165) * smoothstep(0.48, 0.94, n3) * 0.48;

    // Distant procedural glowing coral-rose planet / star with soft atmospheric rim & parallax
    vec2 p_uv = (ndc * vec2(u_aspect, 1.0)) - vec2(0.62, 0.18) + u_cam_pos * 0.000045;
    float p_dist = length(p_uv);
    float p_rad = 0.34;
    if (p_dist < p_rad * 2.4) {
        float rim_halo = exp(-max(0.0, p_dist - p_rad * 0.88) * 5.2);
        col += vec3(0.38, 0.11, 0.14) * rim_halo * 0.52;
        if (p_dist < p_rad) {
            vec2 p_local = p_uv / p_rad;
            float z = sqrt(max(0.001, 1.0 - dot(p_local, p_local)));
            float surf_n = fbm(p_local * 3.4 + vec2(u_time * 0.012, -u_time * 0.006));
            float fresnel = pow(1.0 - z, 2.2);
            float light_dir = clamp(dot(normalize(vec3(p_local, z)), normalize(vec3(-0.45, 0.55, 0.70))), 0.0, 1.0);
            vec3 p_col = mix(vec3(0.28, 0.07, 0.13), vec3(0.72, 0.28, 0.24), light_dir * 0.75 + surf_n * 0.35);
            p_col += vec3(0.88, 0.42, 0.32) * fresnel * 0.65;
            float edge_aa = smoothstep(p_rad, p_rad - 0.012, p_dist);
            col = mix(col, p_col * 0.58, edge_aa * 0.78);
        }
    }

    // Subtle drifting dark foreground-parallax asteroid silhouettes (Nova Drift depth)
    vec2 ast_uv = world * 0.0022 + vec2(u_time * 0.025, -u_time * 0.018);
    vec2 ast_id = floor(ast_uv);
    vec2 ast_gv = fract(ast_uv) - 0.5;
    float ast_rnd = hash21(ast_id + 19.3);
    if (ast_rnd > 0.86) {
        vec2 ast_off = vec2(hash21(ast_id + 3.1), hash21(ast_id + 8.7)) - 0.5;
        vec2 ad = ast_gv - ast_off * 0.55;
        float a_ang = atan(ad.y, ad.x) + ast_rnd * 6.28 + u_time * 0.25;
        float a_rad = 0.055 + 0.03 * hash21(ast_id + 41.2) + 0.014 * sin(a_ang * 5.0 + ast_rnd * 12.0);
        float a_mask = 1.0 - smoothstep(a_rad - 0.006, a_rad, length(ad));
        col = mix(col, vec3(0.010, 0.008, 0.022), a_mask * 0.82);
    }

    // Subtle hyperflux cyan atmosphere tint
    col += vec3(0.02, 0.09, 0.14) * u_hyperflux;

    // Parallax 3-layer starfield
    float s1 = star_layer(world * 0.00055 + u_cam_pos * 0.00018, 8.0, 0.72, u_time);
    float s2 = star_layer(world * 0.00095 + u_cam_pos * 0.00010, 11.0, 0.80, u_time * 1.3);
    float s3 = star_layer(world * 0.00160, 14.0, 0.88, u_time * 0.8);
    col += vec3(0.82, 0.88, 1.08) * s1 * 0.78;
    col += vec3(1.18, 0.86, 0.72) * s2 * 0.58;
    col += vec3(0.75, 0.82, 1.18) * s3 * 0.42;

    // Interactive gravity-warped tactical arena grid
    vec2 warped = world;
    float energy_boost = 0.0;
    for (int i = 0; i < 12; i++) {
        if (i >= u_well_count) break;
        vec2 delta = warped - u_wells[i].xy;
        float dist = length(delta) + 0.001;
        float rad = max(u_wells[i].w, 1.0);
        float falloff = exp(-dist * dist / (rad * rad));
        warped += normalize(delta) * u_wells[i].z * falloff;
        energy_boost += abs(u_wells[i].z) * 0.015 * falloff;
    }

    // Fine & major grid lines
    float cell = 80.0;
    vec2 g = abs(fract(warped / cell - 0.5) - 0.5) * cell;
    float line_minor = 1.0 - smoothstep(0.8, 2.2, min(g.x, g.y));

    vec2 gm = abs(fract(warped / (cell * 4.0) - 0.5) - 0.5) * (cell * 4.0);
    float line_major = 1.0 - smoothstep(1.0, 2.8, min(gm.x, gm.y));

    // Fade grid softly outside the arena bounds
    vec2 edge_d = abs(world) - u_arena_half;
    float outside = max(edge_d.x, edge_d.y);
    float inside_mask = 1.0 - smoothstep(0.0, 24.0, outside);

    vec3 grid_col = mix(vec3(0.07, 0.16, 0.30), vec3(0.22, 0.65, 0.95), clamp(energy_boost, 0.0, 1.0));
    vec3 major_col = mix(vec3(0.11, 0.25, 0.44), vec3(0.95, 0.58, 0.22), clamp(energy_boost * 0.7, 0.0, 1.0));
    col += grid_col * line_minor * 0.22 * inside_mask;
    col += major_col * line_major * 0.32 * inside_mask;
    col += vec3(0.18, 0.55, 0.90) * clamp(energy_boost * 0.35, 0.0, 0.65) * inside_mask;

    // Subtle dark void tint outside arena boundary
    if (outside > 0.0) {
        col *= mix(1.0, 0.35, smoothstep(0.0, 140.0, outside));
    }

    // Subtle glowing arena boundary aura
    float border_glow = exp(-abs(outside) * 0.055) * step(min(edge_d.x, edge_d.y), 18.0);
    vec3 bcol = mix(vec3(0.25, 0.75, 1.25), vec3(0.40, 1.45, 1.65), u_hyperflux);
    col += bcol * border_glow * 0.55;

    fragColor = vec4(col, 1.0);
}
"""

# ---------------------------------------------------------------------------
# Pass 1A: Batched 2D HDR Vector Geometry
# ---------------------------------------------------------------------------
GEO_VERT = """
#version 330 core
in vec2 in_pos;
in vec4 in_col;
out vec4 v_col;

uniform vec2 u_cam_pos;
uniform float u_cam_zoom;
uniform float u_aspect;
uniform float u_view_h;

void main() {
    float half_h = (u_view_h * 0.5) / u_cam_zoom;
    float half_w = half_h * u_aspect;
    vec2 rel = in_pos - u_cam_pos;
    vec2 ndc = vec2(rel.x / half_w, rel.y / half_h);
    gl_Position = vec4(ndc, 0.0, 1.0);
    v_col = in_col;
}
"""

GEO_FRAG = """
#version 330 core
in vec4 v_col;
out vec4 fragColor;
void main() {
    fragColor = v_col;
}
"""

# ---------------------------------------------------------------------------
# Pass 1B: Instanced GPU SDF Particle Renderer
# ---------------------------------------------------------------------------
PARTICLE_VERT = """
#version 330 core
// Per-vertex quad (-1..1)
in vec2 in_quad;

// Per-instance attributes
in vec2 i_pos;
in vec2 i_size;
in float i_angle;
in float i_shape;
in vec4 i_col;

out vec2 v_local;
out float v_shape;
out vec4 v_col;

uniform vec2 u_cam_pos;
uniform float u_cam_zoom;
uniform float u_aspect;
uniform float u_view_h;

void main() {
    float c = cos(i_angle);
    float s = sin(i_angle);
    vec2 scaled = in_quad * i_size;
    vec2 rotated = vec2(scaled.x * c - scaled.y * s, scaled.x * s + scaled.y * c);
    vec2 world = i_pos + rotated;

    float half_h = (u_view_h * 0.5) / u_cam_zoom;
    float half_w = half_h * u_aspect;
    vec2 rel = world - u_cam_pos;
    gl_Position = vec4(rel.x / half_w, rel.y / half_h, 0.0, 1.0);

    v_local = in_quad;
    v_shape = i_shape;
    v_col = i_col;
}
"""

PARTICLE_FRAG = """
#version 330 core
in vec2 v_local;
in float v_shape;
in vec4 v_col;
out vec4 fragColor;

void main() {
    float alpha = 0.0;
    if (v_shape < 0.5) {
        // 0: Soft glowing radial orb
        float d = length(v_local);
        if (d > 1.0) discard;
        alpha = pow(1.0 - d, 2.1);
    } else if (v_shape < 1.5) {
        // 1: Crisp diamond crystal / spark
        float d = abs(v_local.x) + abs(v_local.y);
        if (d > 1.0) discard;
        alpha = smoothstep(1.0, 0.15, d);
    } else if (v_shape < 2.5) {
        // 2: Hollow expanding shockwave ring
        float d = length(v_local);
        if (d > 1.0) discard;
        float ring = exp(-pow((d - 0.80) / 0.11, 2.0));
        alpha = ring;
    } else {
        // 3: Streaked velocity spark
        float d = length(vec2(v_local.x, v_local.y * 1.4));
        if (d > 1.0) discard;
        alpha = pow(1.0 - d, 1.6);
    }

    if (alpha <= 0.002) discard;
    fragColor = vec4(v_col.rgb * alpha, v_col.a * alpha);
}
"""

# ---------------------------------------------------------------------------
# Pass 2: Bright-Pass Extraction (Soft Knee)
# ---------------------------------------------------------------------------
BRIGHT_FRAG = """
#version 330 core
in vec2 v_uv;
out vec4 fragColor;

uniform sampler2D u_tex;
uniform float u_threshold;

void main() {
    vec3 c = texture(u_tex, v_uv).rgb;
    float lum = max(c.r, max(c.g, c.b));
    float knee = 0.35;
    float soft = clamp(lum - u_threshold + knee, 0.0, 2.0 * knee);
    soft = (soft * soft) / (4.0 * knee + 0.0001);
    float contrib = max(soft, lum - u_threshold) / max(lum, 0.0001);
    fragColor = vec4(c * max(contrib, 0.0), 1.0);
}
"""

# ---------------------------------------------------------------------------
# Pass 3: Separable 9-Tap Gaussian Blur
# ---------------------------------------------------------------------------
BLUR_FRAG = """
#version 330 core
in vec2 v_uv;
out vec4 fragColor;

uniform sampler2D u_tex;
uniform vec2 u_dir; // (1/w, 0) or (0, 1/h)

void main() {
    vec3 sum = texture(u_tex, v_uv).rgb * 0.227027;
    sum += texture(u_tex, v_uv + u_dir * 1.384615).rgb * 0.316216;
    sum += texture(u_tex, v_uv - u_dir * 1.384615).rgb * 0.316216;
    sum += texture(u_tex, v_uv + u_dir * 3.230769).rgb * 0.070270;
    sum += texture(u_tex, v_uv - u_dir * 3.230769).rgb * 0.070270;
    fragColor = vec4(sum, 1.0);
}
"""

# ---------------------------------------------------------------------------
# Pass 4: Final Composite (Shockwaves + Chromatic Aberration + ACES Filmic)
# ---------------------------------------------------------------------------
COMPOSITE_FRAG = """
#version 330 core
in vec2 v_uv;
out vec4 fragColor;

uniform sampler2D u_scene;
uniform sampler2D u_bloom;
uniform float u_bloom_strength;
uniform float u_aspect;
uniform float u_aberration;
uniform float u_damage_flash;
uniform int u_wave_count;
uniform vec4 u_waves[6]; // xy = center UV, z = radius, w = strength

vec3 aces_tonemap(vec3 x) {
    const float a = 2.51;
    const float b = 0.03;
    const float c = 2.43;
    const float d = 0.59;
    const float e = 0.14;
    return clamp((x * (a * x + b)) / (x * (c * x + d) + e), 0.0, 1.0);
}

void main() {
    vec2 uv = v_uv;

    // Apply real-time radial shockwave refraction
    for (int i = 0; i < 6; i++) {
        if (i >= u_wave_count) break;
        vec2 delta = uv - u_waves[i].xy;
        vec2 scaled = vec2(delta.x * u_aspect, delta.y);
        float dist = length(scaled);
        float r = u_waves[i].z;
        float diff = dist - r;
        float band = exp(-(diff * diff) / 0.0016);
        if (dist > 0.0001) {
            uv -= normalize(delta) * band * u_waves[i].w;
        }
    }

    // Subtle impact-driven chromatic aberration
    vec2 ca_dir = (uv - 0.5) * u_aberration;
    vec3 scene;
    scene.r = texture(u_scene, clamp(uv + ca_dir, 0.001, 0.999)).r;
    scene.g = texture(u_scene, clamp(uv, 0.001, 0.999)).g;
    scene.b = texture(u_scene, clamp(uv - ca_dir, 0.001, 0.999)).b;

    vec3 bloom = texture(u_bloom, clamp(uv, 0.001, 0.999)).rgb;
    vec3 hdr = scene + bloom * u_bloom_strength;

    // ACES Filmic tone mapping + gamma
    vec3 mapped = aces_tonemap(hdr * 1.05);
    mapped = pow(mapped, vec3(1.0 / 2.2));

    // Subtle atmospheric vignette
    vec2 vig_uv = v_uv * 2.0 - 1.0;
    float vig = 1.0 - dot(vig_uv * vec2(0.45, 0.55), vig_uv * vec2(0.45, 0.55));
    mapped *= clamp(vig, 0.52, 1.0);

    // Damage edge pulse
    if (u_damage_flash > 0.001) {
        float edge = smoothstep(0.35, 1.15, length(vig_uv));
        mapped = mix(mapped, vec3(0.95, 0.10, 0.22), edge * u_damage_flash * 0.65);
    }

    fragColor = vec4(mapped, 1.0);
}
"""

# ---------------------------------------------------------------------------
# Pass 5: Crisp Vector HUD Overlay (alpha blended after bloom & tonemapping)
# ---------------------------------------------------------------------------
HUD_VERT = """
#version 330 core
in vec2 in_pos;
out vec2 v_uv;
void main() {
    // Flip Y so pygame top-left origin maps cleanly to OpenGL screen
    v_uv = vec2(in_pos.x * 0.5 + 0.5, 0.5 - in_pos.y * 0.5);
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""

HUD_FRAG = """
#version 330 core
in vec2 v_uv;
out vec4 fragColor;
uniform sampler2D u_hud;
void main() {
    fragColor = texture(u_hud, v_uv);
}
"""
