"""3D Luminous Lotus on Midnight Water (pure math, 60 FPS)."""

from __future__ import annotations

import argparse
import math
import time
from dataclasses import dataclass

import numpy as np
import pygame

# -------- SETTINGS --------
W, H = 1080, 1060
BG = (3, 5, 16)
FPS = 60
BLOOM_SEC = 6.2
QUOTE_START = 5.6
QUOTE_LINES = [
    "Calm like midnight,",
    "bright like magic.",
]
# --------------------------

THEMES = [
    {
        "name": "Midnight Lotus",
        "base": (165, 75, 255),
        "mid": (255, 105, 195),
        "tip": (255, 228, 246),
        "core": (255, 224, 120),
        "ripple": (75, 225, 255),
        "quote_glow": (225, 120, 215),
    },
    {
        "name": "Celestial Cyan",
        "base": (75, 105, 255),
        "mid": (65, 230, 255),
        "tip": (235, 252, 255),
        "core": (255, 226, 145),
        "ripple": (185, 145, 255),
        "quote_glow": (95, 205, 255),
    },
    {
        "name": "Golden Dawn",
        "base": (225, 55, 125),
        "mid": (255, 155, 110),
        "tip": (255, 240, 195),
        "core": (255, 232, 130),
        "ripple": (255, 140, 185),
        "quote_glow": (255, 145, 135),
    },
]


@dataclass
class LotusScene:
    u: np.ndarray
    v: np.ndarray
    layer: np.ndarray
    azimuth: np.ndarray
    glow: np.ndarray
    phase: np.ndarray
    core_pts: np.ndarray
    core_phase: np.ndarray
    stars: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]
    fireflies: tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]


def build_lotus_scene(seed: int = 19) -> LotusScene:
    """Build volumetric 3D golden-ratio lotus petals, golden core, stars & fireflies."""
    rng = np.random.default_rng(seed)
    counts = (7, 6, 6, 5)
    pts_per_petal = 240
    golden_offset = 2.39996323

    u_all, v_all, lay_all, az_all, gl_all = [], [], [], [], []
    for lay_idx, n_petals in enumerate(counts):
        for p_idx in range(n_petals):
            az = (2.0 * math.pi * p_idx) / n_petals + lay_idx * golden_offset * 0.5
            # Bias u & v toward glowing edges, tip, and central vein
            n_edge = int(pts_per_petal * 0.48)
            n_fill = pts_per_petal - n_edge

            u_e = rng.uniform(0.04, 1.0, n_edge) ** 0.78
            v_e = rng.choice([-1.0, 1.0], n_edge) * (1.0 - rng.uniform(0.0, 0.14, n_edge))

            u_f = rng.uniform(0.04, 1.0, n_fill) ** 0.85
            v_f = rng.uniform(-0.96, 0.96, n_fill)

            u = np.concatenate([u_e, u_f]).astype(np.float32)
            v = np.concatenate([v_e, v_f]).astype(np.float32)

            edge_w = np.abs(v) ** 2.2
            midrib = np.exp(-((v / 0.12) ** 2))
            glow = np.clip(0.32 + 0.52 * edge_w + 0.30 * midrib + 0.25 * (u ** 1.5), 0.25, 1.0)

            u_all.append(u)
            v_all.append(v)
            lay_all.append(np.full(pts_per_petal, lay_idx, dtype=np.int32))
            az_all.append(np.full(pts_per_petal, az, dtype=np.float32))
            gl_all.append(glow.astype(np.float32))

    u_arr = np.concatenate(u_all)
    v_arr = np.concatenate(v_all)
    lay_arr = np.concatenate(lay_all)
    az_arr = np.concatenate(az_all)
    gl_arr = np.concatenate(gl_all)

    # Golden stamen / nectar core inside the blossom
    n_core = 720
    cr = (rng.uniform(0.0, 1.0, n_core) ** 0.6) * 0.34
    ca = rng.uniform(0.0, 2.0 * math.pi, n_core)
    cy = rng.uniform(0.06, 0.28, n_core) + 0.14 * (cr / 0.34)
    core_pts = np.stack([cr * np.cos(ca), cy, cr * np.sin(ca)], axis=1).astype(np.float32)

    stars = (
        rng.integers(2, W - 2, 165),
        rng.integers(2, int(H * 0.68), 165),
        rng.uniform(0.35, 1.0, 165).astype(np.float32),
        rng.uniform(0.0, 2.0 * math.pi, 165).astype(np.float32),
    )
    fireflies = (
        rng.uniform(110, W - 110, 78).astype(np.float32),
        rng.uniform(220, H - 120, 78).astype(np.float32),
        rng.uniform(22.0, 52.0, 78).astype(np.float32),
        rng.uniform(0.65, 1.0, 78).astype(np.float32),
        rng.uniform(0.0, 2.0 * math.pi, 78).astype(np.float32),
    )
    return LotusScene(
        u=u_arr,
        v=v_arr,
        layer=lay_arr,
        azimuth=az_arr,
        glow=gl_arr,
        phase=rng.uniform(0.0, 2.0 * math.pi, len(u_arr)).astype(np.float32),
        core_pts=core_pts,
        core_phase=rng.uniform(0.0, 2.0 * math.pi, n_core).astype(np.float32),
        stars=stars,
        fireflies=fireflies,
    )


def load_italic_font(size: int) -> pygame.font.Font:
    for name in ("georgia", "timesnewroman", "palatinolinotype", "serif"):
        matched = pygame.font.match_font(name, italic=True)
        if matched:
            return pygame.font.Font(matched, size)
    return pygame.font.SysFont("serif", size, italic=True)


def _render_quote(screen: pygame.Surface, font: pygame.font.Font, glow_col: tuple[int, int, int], t: float) -> None:
    if t < QUOTE_START:
        return
    dt = t - QUOTE_START
    wps = 2.8
    shown = int(dt * wps) + 1
    y = 74
    cursor = 0
    for line in QUOTE_LINES:
        words = line.split()
        vis = words[: max(0, shown - cursor)]
        cursor += len(words)
        if not vis:
            y += 64
            continue
        text = " ".join(vis)
        alpha = min(255, int(255 * min(1.0, (dt - max(0.0, (cursor - len(words)) / wps)) * 1.4)))

        glow_surf = font.render(text, True, glow_col)
        glow_surf.set_alpha(int(alpha * 0.45))
        gx = (W - glow_surf.get_width()) // 2
        for dx, dy in ((-3, 0), (3, 0), (0, -3), (0, 3)):
            screen.blit(glow_surf, (gx + dx, y + dy))

        main_surf = font.render(text, True, (255, 244, 250))
        main_surf.set_alpha(alpha)
        screen.blit(main_surf, ((W - main_surf.get_width()) // 2, y))
        y += 64


def draw_lotus_frame(
    screen: pygame.Surface,
    scene: LotusScene,
    quote_font: pygame.font.Font,
    theme: dict,
    t: float,
) -> None:
    """Render one frame of the 3D Luminous Lotus, midnight water ripples & reflection."""
    screen.fill(BG)
    water_y = 748

    # 1. Midnight upper-sky stars + subtle sapphire water gradient
    sx, sy, sb, sp = scene.stars
    star_buf = np.zeros((W, H, 3), dtype=np.uint8)
    tw = 0.42 + 0.58 * np.sin(t * 2.1 + sp)
    star_buf[sx, sy] = np.clip((sb * tw)[:, None] * np.array([[210.0, 220.0, 255.0]]), 0, 255).astype(np.uint8)
    screen.blit(pygame.surfarray.make_surface(star_buf), (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    # Horizon shimmer band on midnight water
    pygame.draw.line(screen, (28, 38, 82), (80, water_y), (W - 80, water_y), 1)

    p_buf = np.zeros((W, H, 3), dtype=np.uint8)
    cx, cy = W * 0.5, water_y - 24.0
    bob = 6.0 * math.sin(t * 1.25)
    scale_px = 278.0
    cam_z, focal = 4.6, 4.1

    # 2. Expanding perspective concentric water ripples
    rip_col = np.array(theme["ripple"], dtype=np.float32)
    for k in range(5):
        cycle = ((t * 0.34 + k * 0.20) % 1.0)
        rx = 110.0 + cycle * 370.0
        ry = rx * 0.22
        fade = (1.0 - cycle) ** 1.65
        ang = np.linspace(0.0, 2.0 * math.pi, 180, endpoint=False)
        wobble = 2.0 * np.sin(ang * 8.0 + t * 2.5)
        px_r = np.rint(cx + (rx + wobble) * np.cos(ang)).astype(np.int32)
        py_r = np.rint(water_y + 12 + (ry + wobble * 0.25) * np.sin(ang)).astype(np.int32)
        val = (px_r >= 1) & (px_r < W - 1) & (py_r >= water_y) & (py_r < H - 1)
        rc = np.clip(rip_col * (0.78 * fade), 0, 255).astype(np.uint8)
        p_buf[px_r[val], py_r[val]] = np.maximum(p_buf[px_r[val], py_r[val]], rc)

    # 3. 3D Golden-Ratio Lotus sequential layer-by-layer bloom
    u = scene.u
    v = scene.v
    lay = scene.layer.astype(np.float32)
    layer_delay = lay * 0.65
    layer_open = np.clip((t - layer_delay) / max(0.5, BLOOM_SEC - 2.0), 0.0, 1.0)
    ease = layer_open * layer_open * (3.0 - 2.0 * layer_open)
    grow = np.clip((t - layer_delay * 0.6) / 2.2, 0.0, 1.0)
    grow_e = 1.0 - (1.0 - grow) ** 2.2

    # Tilt smoothly from upright bud (0.20 rad) to open layered lotus
    tilt_closed = 0.20 + lay * 0.06
    tilt_open = 1.24 - lay * 0.22
    tilt = tilt_closed + (tilt_open - tilt_closed) * ease

    len_scale = (1.14 - lay * 0.13) * grow_e
    half_w = (0.38 * (np.sin(math.pi * u) ** 0.72) * (1.0 - 0.18 * u)) * (1.0 - lay * 0.10)
    petal_r = u * len_scale

    # Local petal coordinates before radial placement
    lx = v * half_w
    ly = petal_r * np.cos(tilt) + 0.07 * np.sin(math.pi * u) * (1.0 - ease * 0.4)
    lz = petal_r * np.sin(tilt) + 0.08 * (1.0 - v * v) * ease - 0.04 * u * (1.0 - u)

    az = scene.azimuth + t * 0.20
    ca, sa = np.cos(az), np.sin(az)
    wx = lx * ca - lz * sa
    wz = lx * sa + lz * ca
    wy = ly

    # Pitch camera gently downward (~0.32 rad) so blossom interior & layers read clearly
    cp, sp_c = math.cos(0.32), math.sin(0.32)
    cy3 = wy * cp - wz * sp_c
    cz3 = wy * sp_c + wz * cp
    cx3 = wx

    persp = focal / np.maximum(1.0, cam_z - cz3)
    px = np.rint(cx + cx3 * scale_px * persp).astype(np.int32)
    py = np.rint(cy + bob - cy3 * scale_px * persp).astype(np.int32)

    valid = (px >= 1) & (px < W - 1) & (py >= 1) & (py < water_y + 18) & (grow_e > 0.03)

    c_base = np.array(theme["base"], dtype=np.float32)
    c_mid = np.array(theme["mid"], dtype=np.float32)
    c_tip = np.array(theme["tip"], dtype=np.float32)
    col_p = np.where(
        u[:, None] < 0.55,
        c_base * (1.0 - u[:, None] / 0.55) + c_mid * (u[:, None] / 0.55),
        c_mid * (1.0 - (u[:, None] - 0.55) / 0.45) + c_tip * ((u[:, None] - 0.55) / 0.45),
    )
    depth_l = np.clip(0.58 + 0.42 * ((cz3 + 1.1) / 2.2), 0.38, 1.0)
    shimmer = 0.84 + 0.22 * np.sin(t * 3.0 + scene.phase)
    col_u8 = np.clip(col_p * (scene.glow * depth_l * shimmer)[:, None], 0, 255).astype(np.uint8)[valid]
    vx, vy = px[valid], py[valid]
    p_buf[vx, vy] = np.maximum(p_buf[vx, vy], col_u8)

    # Tip & edge sparkle cross
    hero = scene.glow[valid] > 0.84
    hx, hy, hcol = vx[hero], vy[hero], (col_u8[hero].astype(np.float32) * 0.55).astype(np.uint8)
    p_buf[hx + 1, hy] = np.maximum(p_buf[hx + 1, hy], hcol)
    p_buf[hx - 1, hy] = np.maximum(p_buf[hx - 1, hy], hcol)
    p_buf[hx, hy + 1] = np.maximum(p_buf[hx, hy + 1], hcol)
    p_buf[hx, hy - 1] = np.maximum(p_buf[hx, hy - 1], hcol)

    # 4. Golden stamen / nectar core glowing inside
    core_fade = min(1.0, max(0.0, (t - 1.2) / 2.5))
    if core_fade > 0.02:
        kx0, ky0, kz0 = scene.core_pts[:, 0], scene.core_pts[:, 1], scene.core_pts[:, 2]
        kc, ks = math.cos(t * 0.20), math.sin(t * 0.20)
        kx = kx0 * kc - kz0 * ks
        kz = kx0 * ks + kz0 * kc
        ky_p = ky0 * cp - kz * sp_c
        kz_p = ky0 * sp_c + kz * cp
        kp = focal / np.maximum(1.0, cam_z - kz_p)
        ksx = np.rint(cx + kx * scale_px * kp).astype(np.int32)
        ksy = np.rint(cy + bob - ky_p * scale_px * kp).astype(np.int32)
        kval = (ksx >= 1) & (ksx < W - 1) & (ksy >= 1) & (ksy < water_y)
        ktw = (0.72 + 0.32 * np.sin(t * 4.0 + scene.core_phase)) * core_fade
        kcol = np.clip(ktw[:, None] * np.array(theme["core"], dtype=np.float32)[None, :], 0, 255).astype(np.uint8)[kval]
        p_buf[ksx[kval], ksy[kval]] = np.maximum(p_buf[ksx[kval], ksy[kval]], kcol)

    # 5. Live rippled liquid reflection on midnight water below water_y
    refl_h = min(260, H - water_y - 4)
    lotus_slice = p_buf[:, water_y - refl_h : water_y, :]
    flipped = lotus_slice[:, ::-1, :].astype(np.float32)
    for row in range(refl_h):
        fade_row = max(0.0, 0.44 * (1.0 - row / refl_h) ** 1.35)
        if fade_row <= 0.01:
            continue
        shift = int(round(7.5 * math.sin(row * 0.14 - t * 4.2)))
        shifted_row = np.roll(flipped[:, row, :], shift, axis=0) * fade_row
        p_buf[:, water_y + row, :] = np.maximum(
            p_buf[:, water_y + row, :],
            np.clip(shifted_row, 0, 255).astype(np.uint8),
        )

    # 6. Rising bioluminescent fireflies
    fx, fy, fv, fs, fp = scene.fireflies
    if t > 1.8:
        ff_fade = min(1.0, (t - 1.8) / 2.2)
        cur_fy = np.rint((fy - t * fv) % (H - 180) + 160).astype(np.int32)
        cur_fx = np.rint((fx + 22.0 * np.sin(t * 1.1 + fp)) % (W - 6) + 3).astype(np.int32)
        ftw = (0.45 + 0.55 * np.sin(t * 3.8 + fp)) * ff_fade * fs
        fcol = np.clip(ftw[:, None] * np.array(theme["core"], dtype=np.float32)[None, :], 0, 255).astype(np.uint8)
        p_buf[cur_fx, cur_fy] = np.maximum(p_buf[cur_fx, cur_fy], fcol)
        p_buf[cur_fx + 1, cur_fy] = np.maximum(p_buf[cur_fx + 1, cur_fy], (fcol.astype(np.float32) * 0.7).astype(np.uint8))
        p_buf[cur_fx - 1, cur_fy] = np.maximum(p_buf[cur_fx - 1, cur_fy], (fcol.astype(np.float32) * 0.7).astype(np.uint8))
        p_buf[cur_fx, cur_fy + 1] = np.maximum(p_buf[cur_fx, cur_fy + 1], (fcol.astype(np.float32) * 0.7).astype(np.uint8))
        p_buf[cur_fx, cur_fy - 1] = np.maximum(p_buf[cur_fx, cur_fy - 1], (fcol.astype(np.float32) * 0.7).astype(np.uint8))

    particle_surf = pygame.surfarray.make_surface(p_buf)

    # Multi-pass additive neon bloom
    bloom_med = pygame.transform.smoothscale(
        pygame.transform.smoothscale(particle_surf, (W // 4, H // 4)), (W, H)
    )
    bloom_wide = pygame.transform.smoothscale(
        pygame.transform.smoothscale(particle_surf, (W // 10, H // 10)), (W, H)
    )
    screen.blit(bloom_wide, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    screen.blit(bloom_med, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    screen.blit(particle_surf, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    # 7. Glowing italic serif quote at top
    _render_quote(screen, quote_font, theme["quote_glow"], t)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="3D Luminous Lotus standalone preview.")
    parser.add_argument("--theme", type=int, default=0, choices=(0, 1, 2))
    parser.add_argument("--frames", type=int, default=None)
    args = parser.parse_args(argv)

    pygame.init()
    try:
        # Scale down cleanly for desktop standalone preview while keeping 1080x1060 internal canvas
        win_w, win_h = 820, 805
        screen = pygame.display.set_mode((win_w, win_h))
        pygame.display.set_caption("3D Luminous Lotus")
        canvas = pygame.Surface((W, H))
        quote_font = load_italic_font(52)
        scene = build_lotus_scene()

        theme_idx = args.theme
        elapsed, paused = 0.0, False
        clock = pygame.time.Clock()
        last = time.monotonic()
        frames = 0
        running = True

        while running:
            now = time.monotonic()
            dt = min(0.1, now - last)
            last = now
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_ESCAPE, pygame.K_q):
                        running = False
                    elif event.key == pygame.K_r:
                        elapsed = 0.0
                    elif event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key == pygame.K_c:
                        theme_idx = (theme_idx + 1) % len(THEMES)

            if not paused:
                elapsed += dt
            draw_lotus_frame(canvas, scene, quote_font, THEMES[theme_idx], elapsed)
            screen.blit(pygame.transform.smoothscale(canvas, (win_w, win_h)), (0, 0))
            pygame.display.flip()
            frames += 1
            if args.frames is not None and frames >= args.frames:
                break
            clock.tick(FPS)
    finally:
        pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
