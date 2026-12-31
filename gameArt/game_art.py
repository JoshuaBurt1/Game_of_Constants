import colorsys
import math
from collections import Counter
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from matplotlib.lines import Line2D
from PIL import Image

# ==========================================
# 1. MERSENNE PRIME #46 (LEFT PANEL)
# ==========================================
MP_EXPONENTS = [
    2, 3, 5, 7, 13, 17, 19, 31, 61, 89, 107, 127, 521, 607, 1279, 2203, 2281,
    3217, 4253, 4423, 9689, 9941, 11213, 19937, 21701, 23209, 44497, 86243,
    110503, 132049, 216091, 756839, 859433, 1257787, 1398269, 2976221,
    3021377, 6972593, 13466917, 20996011, 24036583, 25964951, 30402457,
    32582657, 37156667, 42643801, 43112609, 57885161, 74207281, 77232917,
    82589933, 136279841,
]

MP_RANK = 46
MP_EXPONENT = MP_EXPONENTS[MP_RANK - 1]  # 42643801
LEFT_GRID_NUMBERS = [913, 203, 86, 401, 395, 407, 296]

# Looser highlight stroke around MP digits (in matplotlib points)
MP_HIGHLIGHT_LW_PTS = 42.0


def build_grid(numbers, cols=4):
    grid = []
    for num in numbers:
        digits = [int(ch) for ch in str(num)]
        for i in range(0, len(digits), cols):
            chunk = digits[i : i + cols]
            while len(chunk) < cols:
                chunk.append(None)
            grid.append(chunk)
    return grid


def find_connected_sets(grid, target, allow_diagonals=True):
    """Exact Python port of JS findConnectedSets()."""
    rows, cols = len(grid), len(grid[0])
    t_counts = Counter(target)
    paths = []
    dirs = (
        [(0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)]
        if allow_diagonals
        else [(0, 1), (0, -1), (1, 0), (-1, 0)]
    )

    def dfs(r, c, path, counts):
        if len(path) == len(target):
            paths.append(list(path))
            return
        for dr, dc in dirs:
            nr, nc = r + dr, c + dc
            if (
                0 <= nr < rows
                and 0 <= nc < cols
                and grid[nr][nc] is not None
                and (nr, nc) not in path
            ):
                val = grid[nr][nc]
                if counts[val] < t_counts[val]:
                    counts[val] += 1
                    path.append((nr, nc))
                    dfs(nr, nc, path, counts)
                    path.pop()
                    counts[val] -= 1

    for r in range(rows):
        for c in range(cols):
            val = grid[r][c]
            if val is not None and val in t_counts:
                counts = Counter({val: 1})
                dfs(r, c, [(r, c)], counts)

    unique = []
    seen = set()
    for p in paths:
        key = "|".join(sorted(f"{pos[0]},{pos[1]}" for pos in p))
        if key not in seen:
            unique.append(p)
            seen.add(key)
    return unique


def render_left_panel(out_path, dpi=350):
    grid = build_grid(LEFT_GRID_NUMBERS, cols=4)
    target = [int(ch) for ch in str(MP_EXPONENT)]
    paths = find_connected_sets(grid, target, allow_diagonals=True)
    ortho_paths = find_connected_sets(grid, target, allow_diagonals=False)
    total_rows = len(grid)
    grid_cols = len(grid[0])

    gold_nodes = set()
    red_nodes = set()
    for path in ortho_paths:
        rows_covered = {p[0] for p in path}
        if 0 in rows_covered and (total_rows - 1) in rows_covered:
            gold_nodes.update(path)
        else:
            red_nodes.update(path)

    step = 40.0
    width = grid_cols * step
    height = total_rows * step

    fig, ax = plt.subplots(figsize=(5.6, 9.6), dpi=dpi)
    fig.patch.set_facecolor("#FAF9F6")
    ax.set_facecolor("#FAF9F6")
    # Extra coordinate breathing room so thick highlight caps aren't clipped
    ax.set_xlim(-step * 0.45, width + step * 0.45)
    ax.set_ylim(height + step * 0.45, -step * 0.45)
    ax.set_aspect("equal")
    ax.axis("off")

    ortho_set = {tuple(op) for op in ortho_paths}

    for idx, path in enumerate(paths):
        is_ortho = tuple(path) in ortho_set
        if is_ortho:
            rgba = (0 / 255.0, 123 / 255.0, 255 / 255.0, 0.30)
        else:
            hue = ((idx * 137) % 360) / 360.0
            r_c, g_c, b_c = colorsys.hls_to_rgb(hue, 0.50, 0.70)
            rgba = (r_c, g_c, b_c, 0.15)

        xs = [p[1] * step + step / 2.0 for p in path]
        ys = [p[0] * step + step / 2.0 for p in path]
        ax.add_line(
            Line2D(
                xs,
                ys,
                color=rgba,
                linewidth=MP_HIGHLIGHT_LW_PTS,
                solid_capstyle="round",
                solid_joinstyle="round",
                zorder=1,
            )
        )

    for r, row in enumerate(grid):
        for c, val in enumerate(row):
            if val is None:
                continue
            x = c * step + step / 2.0
            y = r * step + step / 2.0
            if (r, c) in gold_nodes:
                color = "#FFD700"
            elif (r, c) in red_nodes:
                color = "#dc3545"
            else:
                color = "#bbbbbb"

            ax.text(
                x,
                y,
                str(val),
                ha="center",
                va="center",
                fontsize=24,
                fontfamily="DejaVu Sans",
                fontweight="bold",
                color=color,
                zorder=2,
            )

    plt.savefig(out_path, dpi=dpi, bbox_inches="tight", pad_inches=0.28, facecolor="#FAF9F6")
    plt.close(fig)


# ==========================================
# 2. 12-CYCLE DODECAGON (RIGHT PANEL)
# ==========================================
CYCLE_12 = [
    [("1×79", "1+79")],
    [("2×79", "2+79")],
    [("3×79", "3+79")],
    [("4×1", "4+1"), ("4×2", "4+2")],
    [("5×1", "5+1"), ("5×2", "5+2")],
    [("6×1", "6+1"), ("6×2", "6+2")],
    [("7×24", "7+24"), ("7×45", "7+45")],
    [("8×24", "8+24"), ("8×45", "8+45")],
    [("9×24", "9+24"), ("9×45", "9+45")],
    [("10×92", "10+92"), ("10×235", "10+235")],
    [("11×92", "11+92"), ("11×235", "11+235")],
    [("12×1", "12+1")],
]

START_ANGLE_DEG = 90.0
CLOCKWISE = True
ORIENTATION_MODE = "raw"
EDGE_OFFSET = 1.05
FONT_SIZE = 14.5
PINK_SLOT_INDICES = {11}
DIVIDER_POINTS = (1, 7)

PALETTE = {
    "gold": "#D4AF37",
    "silver": "#9CA3AF",
    "black": "#111827",
    "green": "#15803D",
    "pink": "#EC4899",
}


def entry_color(slot_idx, groups):
    if slot_idx in PINK_SLOT_INDICES:
        return PALETTE["pink"]

    tokens = {
        expr.split("×")[1] if "×" in expr else expr.split("+")[1]
        for mul_expr, add_expr in groups
        for expr in (mul_expr, add_expr)
    }

    if "79" in tokens:
        return PALETTE["gold"]
    if "24" in tokens or "45" in tokens:
        return PALETTE["black"]
    if "92" in tokens or "235" in tokens:
        return PALETTE["green"]
    if "1" in tokens or "2" in tokens:
        return PALETTE["silver"]
    return PALETTE["black"]


def format_slot_text(groups):
    lines = []
    for idx, (mul_expr, add_expr) in enumerate(groups):
        if idx > 0:
            lines.append("───")
        lines.append(mul_expr)
        lines.append(add_expr)
    return "\n".join(lines)


def compute_rotation_deg(edge_deg, mode):
    if mode == "raw":
        return edge_deg
    if mode == "radial":
        return edge_deg + 90.0
    if mode == "upright":
        rot = edge_deg % 360.0
        if 90.0 < rot < 270.0:
            rot = (rot + 180.0) % 360.0
        return rot
    raise ValueError(f"Unknown ORIENTATION_MODE: {mode}")


def render_right_panel(out_path, dpi=350):
    poly_radius = 3.2
    vertex_angles = [
        math.radians(START_ANGLE_DEG + i * (-30.0 if CLOCKWISE else 30.0))
        for i in range(12)
    ]
    vertices = np.array([
        [poly_radius * math.cos(a), poly_radius * math.sin(a)]
        for a in vertex_angles
    ])

    fig, ax = plt.subplots(figsize=(13, 13), dpi=dpi)
    fig.patch.set_facecolor("#FAF9F6")
    ax.set_facecolor("#FAF9F6")

    ax.add_patch(
        Polygon(
            vertices,
            closed=True,
            fill=False,
            edgecolor="#1F2937",
            linewidth=2.2,
            zorder=2,
        )
    )
    ax.add_patch(
        plt.Circle(
            (0, 0), poly_radius, fill=False, linestyle="--",
            linewidth=0.8, color="#9CA3AF", zorder=1
        )
    )

    pt_a, pt_b = (DIVIDER_POINTS[0] - 1) % 12, (DIVIDER_POINTS[1] - 1) % 12
    ax.plot(
        [vertices[pt_a, 0], vertices[pt_b, 0]],
        [vertices[pt_a, 1], vertices[pt_b, 1]],
        linestyle="--",
        linewidth=1.8,
        color="#374151",
        zorder=2,
    )
    ax.scatter(vertices[:, 0], vertices[:, 1], s=42, color="#111827", zorder=3)

    max_extent = poly_radius + EDGE_OFFSET
    for i, groups in enumerate(CYCLE_12):
        p1 = vertices[i]
        p2 = vertices[(i + 1) % 12]
        edge_vec = p2 - p1
        edge_len = float(np.linalg.norm(edge_vec))
        tangent = edge_vec / edge_len

        midpoint = 0.5 * (p1 + p2)
        normal = np.array([tangent[1], -tangent[0]])
        if np.dot(normal, midpoint) < 0:
            normal = -normal

        pos = midpoint + EDGE_OFFSET * normal
        max_extent = max(max_extent, float(np.max(np.abs(pos))))

        edge_deg = math.degrees(math.atan2(tangent[1], tangent[0]))
        rot = compute_rotation_deg(edge_deg, ORIENTATION_MODE)

        color = entry_color(i, groups)
        text = format_slot_text(groups)
        ax.text(
            pos[0],
            pos[1],
            text,
            ha="center",
            va="center",
            rotation=rot,
            rotation_mode="anchor",
            fontsize=FONT_SIZE,
            family="monospace",
            fontweight="bold",
            color=color,
            bbox=dict(
                boxstyle="round,pad=0.35",
                facecolor="#FFFFFF",
                edgecolor=color,
                linewidth=1.1,
            ),
            zorder=4,
        )

    limit = max_extent + 1.8
    ax.set_xlim(-limit, limit)
    ax.set_ylim(-limit, limit)
    ax.set_aspect("equal")
    ax.axis("off")

    plt.savefig(out_path, dpi=dpi, bbox_inches="tight", pad_inches=0.10, facecolor="#FAF9F6")
    plt.close(fig)


# ==========================================
# 3. CONCATENATE TO BANNER (EXTRA HEIGHT)
# ==========================================
BANNER_W_PX = 1584
BANNER_H_PX = 456                # Increased from 396 (+60px at 1x, +120px at 2x)
EXPORT_SCALE = 2                 # 2 -> 3168x912; 1 -> 1584x456
LEFT_SCALE_FACTOR = 0.90         # Slightly smaller than right dodecagon
RIGHT_SCALE_FACTOR = 1.18        # Slightly larger because it holds more detail
LEFT_RIGHT_MARGIN_PX = 28        # Small right margin on left symbol (at 1x scale)
RIGHT_LEFT_MARGIN_PX = 28        # Small left margin on right symbol (at 1x scale)
GAP_PX = 12                      # Base spacing between the two margin boxes
MAX_GROUP_WIDTH_RATIO = 0.94
MAX_GROUP_HEIGHT_RATIO = 0.92    # Guarantees top/bottom breathing room
BG_COLOR = (250, 249, 246, 255)  # #FAF9F6
OUTPUT_FILE = "cycle_12_mp46_banner.png"

def trim_bg(img, bg_rgb=(250, 249, 246), tol=8):
    arr = np.asarray(img.convert("RGB"), dtype=np.int16)
    diff = np.max(np.abs(arr - np.array(bg_rgb, dtype=np.int16)), axis=2)
    mask = diff > tol
    coords = np.argwhere(mask)
    if coords.size == 0:
        return img
    y0, x0 = coords.min(axis=0)
    y1, x1 = coords.max(axis=0) + 1
    return img.crop((x0, y0, x1, y1))


def build_banner():
    left_tmp = "_left_mp46_hi.png"
    right_tmp = "_right_cycle12_hi.png"

    render_left_panel(left_tmp, dpi=350)
    render_right_panel(right_tmp, dpi=350)

    left_img = trim_bg(Image.open(left_tmp))
    right_img = trim_bg(Image.open(right_tmp))

    out_w = BANNER_W_PX * EXPORT_SCALE
    out_h = BANNER_H_PX * EXPORT_SCALE
    base_h = out_h * 0.84

    def fit_height(im, h):
        h = max(1, int(round(h)))
        w = max(1, int(round(im.width * (h / im.height))))
        return im.resize((w, h), Image.Resampling.LANCZOS)

    left_resized = fit_height(left_img, base_h * LEFT_SCALE_FACTOR)
    right_resized = fit_height(right_img, base_h * RIGHT_SCALE_FACTOR)

    left_r_margin = int(round(LEFT_RIGHT_MARGIN_PX * EXPORT_SCALE))
    right_l_margin = int(round(RIGHT_LEFT_MARGIN_PX * EXPORT_SCALE))
    gap = int(round(GAP_PX * EXPORT_SCALE))

    # Clamp height if either symbol exceeds vertical headroom
    max_h = out_h * MAX_GROUP_HEIGHT_RATIO
    tallest = max(left_resized.height, right_resized.height)
    scale_down = 1.0
    if tallest > max_h:
        scale_down = min(scale_down, max_h / tallest)

    # Clamp total width inside canvas
    total_w = left_resized.width + left_r_margin + gap + right_l_margin + right_resized.width
    max_group_w = int(out_w * MAX_GROUP_WIDTH_RATIO)
    if total_w > max_group_w:
        scale_down = min(scale_down, max_group_w / total_w)

    if scale_down < 1.0:
        left_resized = fit_height(left_resized, left_resized.height * scale_down)
        right_resized = fit_height(right_resized, right_resized.height * scale_down)
        left_r_margin = int(round(left_r_margin * scale_down))
        right_l_margin = int(round(right_l_margin * scale_down))
        gap = int(round(gap * scale_down))
        total_w = left_resized.width + left_r_margin + gap + right_l_margin + right_resized.width

    canvas = Image.new("RGBA", (out_w, out_h), BG_COLOR)
    start_x = (out_w - total_w) // 2
    left_y = (out_h - left_resized.height) // 2
    right_y = (out_h - right_resized.height) // 2

    canvas.paste(left_resized, (start_x, left_y))
    right_x = start_x + left_resized.width + left_r_margin + gap + right_l_margin
    canvas.paste(right_resized, (right_x, right_y))

    canvas.convert("RGB").save(OUTPUT_FILE, optimize=True)
    print(f"Saved {OUTPUT_FILE} ({out_w}x{out_h})")


if __name__ == "__main__":
    build_banner()