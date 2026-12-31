import numpy as np
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from mpl_toolkits.mplot3d.art3d import Line3DCollection
import mpmath as mp
from matplotlib.widgets import Slider
from matplotlib.gridspec import GridSpec


def eval_exp_i_e_z(theta_deg):
    """Evaluate w(theta) = exp(i * e * exp(i * theta)) for theta in degrees."""
    theta = np.radians(theta_deg)
    val = np.exp(1j * np.e * np.exp(1j * theta))
    return val, val.real, val.imag, np.abs(val)


def _mp_exp_i_e_z(deg_mp):
    mp.mp.dps = 90
    t = mp.radians(deg_mp)
    return mp.exp(mp.mpc(0, 1) * mp.e * mp.exp(mp.mpc(0, 1) * t))


def _mp_log_mag(z):
    """Safe log(|z|) in mpmath even when |z| underflows/overflows float64."""
    mag = abs(z)
    if mag == 0:
        return mp.mpf("-inf")
    return mp.log(mag)


def _safe_float(val, fallback=0.0):
    try:
        out = float(val)
        return out if np.isfinite(out) else fallback
    except (OverflowError, TypeError, ValueError):
        return fallback


def refine_extrema_interval(start_deg, end_deg, coarse_samples=4001):
    """Find interior + boundary-aware extrema in [start_deg, end_deg] using mpmath."""
    mp.mp.dps = 90
    grid_deg = np.linspace(start_deg, end_deg, coarse_samples)
    _z_g, re_grid, im_grid, mag_grid = eval_exp_i_e_z(grid_deg)

    with np.errstate(divide="ignore", invalid="ignore"):
        log_mag_grid = np.log(np.maximum(mag_grid, 1e-308))
    log_mag_grid = np.where(np.isfinite(log_mag_grid), log_mag_grid, -np.inf)

    def mp_obj(deg_mp, mode):
        z = _mp_exp_i_e_z(deg_mp)
        if mode == "log_mag":
            return _mp_log_mag(z), z
        if mode == "re":
            return mp.re(z), z
        return mp.im(z), z

    def refine(arr_grid, mode, is_min):
        idx = int(np.argmin(arr_grid) if is_min else np.argmax(arr_grid))
        lo = mp.mpf(str(grid_deg[max(0, idx - 2)]))
        hi = mp.mpf(str(grid_deg[min(len(grid_deg) - 1, idx + 2)]))

        phi = (mp.sqrt(5) - 1) / 2
        a, b = lo, hi
        c = b - phi * (b - a)
        d = a + phi * (b - a)
        fc, _ = mp_obj(c, mode)
        fd, _ = mp_obj(d, mode)

        for _ in range(90):
            better_c = (fc < fd) if is_min else (fc > fd)
            if better_c:
                b, d, fd = d, c, fc
                c = b - phi * (b - a)
                fc, _ = mp_obj(c, mode)
            else:
                a, c, fc = c, d, fd
                d = a + phi * (b - a)
                fd, _ = mp_obj(d, mode)

        best_deg_mp = (a + b) / 2
        best_val_mp, best_z_mp = mp_obj(best_deg_mp, mode)

        for edge in (mp.mpf(str(start_deg)), mp.mpf(str(end_deg))):
            ev, ez = mp_obj(edge, mode)
            if (ev < best_val_mp) if is_min else (ev > best_val_mp):
                best_deg_mp, best_val_mp, best_z_mp = edge, ev, ez

        return float(best_deg_mp), best_val_mp, best_z_mp

    return {
        "Min log|w|": refine(log_mag_grid, "log_mag", True),
        "Max log|w|": refine(log_mag_grid, "log_mag", False),
        "Im Min":     refine(im_grid,      "im",      True),
        "Im Max":     refine(im_grid,      "im",      False),
        "Re Min":     refine(re_grid,      "re",      True),
        "Re Max":     refine(re_grid,      "re",      False),
    }


def print_extrema_table_10dp(title, extrema):
    print(f"\n=== {title} ===")
    for name, (deg, val_mp, z_mp) in extrema.items():
        re_s = mp.nstr(mp.re(z_mp), 11)
        im_s = mp.nstr(mp.im(z_mp), 11)
        sign_im = "" if im_s.startswith("-") else "+"
        print(
            f"  {name:<10}: θ = {deg:15.10f}°  |  val = {mp.nstr(val_mp, 11):>18}  "
            f"(w = {re_s} {sign_im}{im_s}i)"
        )


def fmt_val_prec(v, sig=10):
    v_mp = mp.mpf(str(v)) if not isinstance(v, mp.mpf) else v
    if v_mp == 0:
        return "0"
    return mp.nstr(v_mp, sig)


def annotate_point(
    ax,
    x,
    y,
    text,
    color,
    xycoords="data",
    xytext=(0, 10),
    ha="center",
    va="bottom",
    fontsize=6.2,
):
    ax.annotate(
        text,
        xy=(x, y),
        xycoords=xycoords,
        xytext=xytext,
        textcoords="offset points",
        ha=ha,
        va=va,
        fontsize=fontsize,
        color=color,
        bbox=dict(boxstyle="round,pad=0.18", fc="#090d16", ec=color, lw=0.6, alpha=0.92),
        arrowprops=dict(arrowstyle="-", color=color, lw=0.6, alpha=0.75),
        zorder=10,
    )


def _symlog_bounds(arr, pad=1.15, fallback=10.0):
    finite = arr[np.isfinite(arr)]
    if finite.size == 0:
        return -fallback, fallback
    lo, hi = float(finite.min()), float(finite.max())
    lo = lo * pad if lo < 0 else lo / pad
    hi = hi * pad if hi > 0 else hi / pad
    if lo == hi:
        lo, hi = lo - 1.0, hi + 1.0
    return lo, hi


def plot_corkscrew_figure(n_turns, samples=20000, outfile=None):
    max_deg = 360 * n_turns
    theta_deg = np.linspace(0, max_deg, samples)
    _w, re, im, _mag = eval_exp_i_e_z(theta_deg)

    # Exact target point passed over at theta = 270° + 360°*k
    e_to_e = float(np.exp(np.e))

    for k in range(2 * n_turns):
        s, e = k * 180, (k + 1) * 180
        ext = refine_extrema_interval(s, e)
        print_extrema_table_10dp(f"[{n_turns}T] π rotation {k + 1} ({s}°–{e}°)", ext)

    turn_extrema = []
    for t_idx in range(n_turns):
        s, e = t_idx * 360, (t_idx + 1) * 360
        ext = refine_extrema_interval(s, e)
        turn_extrema.append(ext)
        print_extrema_table_10dp(f"[{n_turns}T] Turn {t_idx + 1} ({s}°–{e}°)", ext)

    plt.style.use("dark_background")
    fig = plt.figure(figsize=(14.5, 6.4), dpi=150)

    color_map = {
        "Min log|w|": "#38bdf8",
        "Im Min":     "#f472b6",
        "Re Max":     "#facc15",
        "Max log|w|": "#fb7185",
        "Im Max":     "#34d399",
        "Re Min":     "#a78bfa",
    }
    turn_markers = ["o", "^", "s", "D"]

    # 3D corkscrew
    ax3d = fig.add_subplot(1, 2, 1, projection="3d")
    ax3d.set_facecolor("#000000")
    for axis in (ax3d.xaxis, ax3d.yaxis, ax3d.zaxis):
        axis.set_pane_color((0.0, 0.0, 0.0, 1.0))
        axis.pane.set_edgecolor("#1e293b")
        axis._axinfo["grid"]["color"] = (1.0, 1.0, 1.0, 0.12)
    re_3d = np.clip(re, -1e12, 1e12)
    im_3d = np.clip(im, -1e12, 1e12)
    pts3d = np.array([re_3d, im_3d, theta_deg]).T.reshape(-1, 1, 3)
    segs3d = np.concatenate([pts3d[:-1], pts3d[1:]], axis=1)
    lc3d = Line3DCollection(segs3d, cmap="plasma", linewidth=1.8)
    lc3d.set_array(theta_deg[:-1])
    ax3d.add_collection3d(lc3d)

    for t_idx, ext in enumerate(turn_extrema):
        marker = turn_markers[t_idx % len(turn_markers)]
        for name, (deg, _val_mp, z_mp) in ext.items():
            ax3d.scatter(
                [np.clip(_safe_float(mp.re(z_mp)), -1e12, 1e12)],
                [np.clip(_safe_float(mp.im(z_mp)), -1e12, 1e12)],
                [deg],
                color=color_map[name],
                marker=marker,
                s=38,
                edgecolors="white",
                linewidth=0.5,
            )

    x_lo, x_hi = _symlog_bounds(re_3d)
    y_lo, y_hi = _symlog_bounds(im_3d)
    ax3d.set_xlim(x_lo, x_hi)
    ax3d.set_ylim(y_lo, y_hi)
    ax3d.set_zlim(0, max_deg)
    ax3d.set_xlabel("Re(w)")
    ax3d.set_ylabel("Im(w)")
    ax3d.set_zlabel("θ (degrees)")
    ax3d.set_title("3D Corkscrew: (Re(w), Im(w), θ)")
    ax3d.view_init(elev=24, azim=-58)

    # 2D projection
    ax2d = fig.add_subplot(1, 2, 2)
    pts2d = np.array([re_3d, im_3d]).T.reshape(-1, 1, 2)
    segs2d = np.concatenate([pts2d[:-1], pts2d[1:]], axis=1)
    lc2d = LineCollection(segs2d, cmap="plasma", linewidth=1.8)
    lc2d.set_array(theta_deg[:-1])
    ax2d.add_collection(lc2d)

    # Pin e^e on the positive real axis (hit at θ = 270° + 360°*k)
    ax2d.scatter(
        [e_to_e],
        [0.0],
        color="#ffffff",
        marker="*",
        s=160,
        edgecolors="#facc15",
        linewidth=0.9,
        zorder=12,
        label=f"e^e ≈ {e_to_e:.6f} (at 270°)",
    )

    for t_idx, ext in enumerate(turn_extrema):
        marker = turn_markers[t_idx % len(turn_markers)]
        for name, (deg, _val_mp, z_mp) in ext.items():
            label = f"T{t_idx + 1} {name} ({deg:.6f}°)" if n_turns > 1 else f"{name} ({deg:.6f}°)"
            ax2d.scatter(
                [np.clip(_safe_float(mp.re(z_mp)), -1e12, 1e12)],
                [np.clip(_safe_float(mp.im(z_mp)), -1e12, 1e12)],
                color=color_map[name],
                marker=marker,
                s=45,
                edgecolors="white",
                linewidth=0.6,
                label=label,
            )

    ax2d.axhline(0, color="#64748b", linewidth=0.8, linestyle="--", alpha=0.6)
    ax2d.axvline(0, color="#64748b", linewidth=0.8, linestyle="--", alpha=0.6)
    ax2d.set_xscale("symlog", linthresh=10)
    ax2d.set_yscale("symlog", linthresh=10)
    ax2d.set_xlim(x_lo, x_hi)
    ax2d.set_ylim(y_lo, y_hi)
    ax2d.set_xlabel("Re(w) [symlog]")
    ax2d.set_ylabel("Im(w) [symlog]")
    ax2d.set_title("Complex Plane Projection (θ colored)")
    ax2d.legend(loc="upper left", fontsize=6.0 if n_turns > 1 else 7.0, ncol=2 if n_turns > 1 else 1)
    fig.colorbar(lc2d, ax=ax2d, fraction=0.046, pad=0.04, label="θ (degrees)")

    plt.suptitle(
        f"w(θ) = exp(i·e·exp(iθ))  [0° ≤ θ ≤ {max_deg}° ({n_turns} Turn{'s' if n_turns > 1 else ''})]",
        fontsize=13,
        fontweight="bold",
    )
    plt.tight_layout()
    if outfile:
        plt.savefig(outfile, dpi=150)
    return fig

def plot_plane_views(
    n_turns=1,
    samples=12000,
    rot_2d_deg=0.0,
    elev=18,
    azim=-135,
    outfile=None,
):
    """Show orthographic plane projections, modulus/phase planes, and 3D views of w(θ),
    with a live 2D rotation slider on the XY plane and interactive 3D rotation.
    """
    max_deg = 360 * n_turns
    theta_deg = np.linspace(0, max_deg, samples)
    w_base, _re0, _im0, mag = eval_exp_i_e_z(theta_deg)

    mag_c = np.clip(mag, 0.0, 1e12)
    arg_base_deg = np.degrees(np.unwrap(np.angle(w_base)))

    turn_extrema = [
        refine_extrema_interval(t * 360, (t + 1) * 360)
        for t in range(n_turns)
    ]

    color_map = {
        "Min log|w|": "#38bdf8",
        "Im Min":     "#f472b6",
        "Re Max":     "#facc15",
        "Max log|w|": "#fb7185",
        "Im Max":     "#34d399",
        "Re Min":     "#a78bfa",
    }

    def _rotate_complex(z_arr, deg):
        return z_arr * np.exp(1j * np.radians(deg))

    w_init = _rotate_complex(w_base, rot_2d_deg)
    re_c = np.clip(w_init.real, -1e12, 1e12)
    im_c = np.clip(w_init.imag, -1e12, 1e12)
    arg_deg = arg_base_deg + rot_2d_deg

    def _curve_segs(x, y):
        pts = np.array([x, y]).T.reshape(-1, 1, 2)
        return np.concatenate([pts[:-1], pts[1:]], axis=1)

    plt.style.use("dark_background")
    fig = plt.figure(figsize=(17, 10.9), dpi=150)

    # 1. XY plane: Complex plane Re(w) vs Im(w) (rotatable via slider)
    ax_xy = fig.add_subplot(2, 3, 1)
    lc = LineCollection(_curve_segs(re_c, im_c), cmap="plasma", linewidth=1.6)
    lc.set_array(theta_deg[:-1])
    ax_xy.add_collection(lc)

    ext_scatters_xy = []
    for ext in turn_extrema:
        for name, (_deg, _val_mp, z_mp) in ext.items():
            z0 = complex(float(mp.re(z_mp)), float(mp.im(z_mp))) * np.exp(1j * np.radians(rot_2d_deg))
            sp = ax_xy.scatter(
                [np.clip(_safe_float(z0.real), -1e12, 1e12)],
                [np.clip(_safe_float(z0.imag), -1e12, 1e12)],
                color=color_map[name],
                edgecolors="white",
                linewidth=0.5,
                s=36,
                zorder=6,
            )
            ext_scatters_xy.append((sp, z0 / np.exp(1j * np.radians(rot_2d_deg))))

    e_to_e = float(np.exp(np.e))
    e_star = ax_xy.scatter(
        [e_to_e * np.cos(np.radians(rot_2d_deg))],
        [e_to_e * np.sin(np.radians(rot_2d_deg))],
        color="#ffffff", marker="*", s=140, edgecolors="#facc15", zorder=12,
    )
    ax_xy.axhline(0, color="#64748b", ls="--", lw=0.7, alpha=0.6)
    ax_xy.axvline(0, color="#64748b", ls="--", lw=0.7, alpha=0.6)
    ax_xy.set_xscale("symlog", linthresh=10)
    ax_xy.set_yscale("symlog", linthresh=10)
    ax_xy.set_xlim(*_symlog_bounds(re_c))
    ax_xy.set_ylim(*_symlog_bounds(im_c))
    ax_xy.set_xlabel("Re(w) [symlog]")
    ax_xy.set_ylabel("Im(w) [symlog]")
    ax_xy.set_title(f"XY Plane (rot={rot_2d_deg:.0f}°)")
    ax_xy.grid(alpha=0.2)

    # 2. XZ plane: θ vs Re(w)
    ax_xz = fig.add_subplot(2, 3, 2)
    lc_xz = LineCollection(_curve_segs(theta_deg, re_c), cmap="plasma", linewidth=1.6)
    lc_xz.set_array(theta_deg[:-1])
    ax_xz.add_collection(lc_xz)
    ax_xz.set_yscale("symlog", linthresh=10)
    ax_xz.set_ylim(*_symlog_bounds(re_c))
    ax_xz.axhline(0, color="#64748b", ls="--", lw=0.7, alpha=0.6)
    ax_xz.set_xlabel("θ (degrees)")
    ax_xz.set_ylabel("Re(w) [symlog]")
    ax_xz.set_title("XZ Plane (Side View): Real Component")
    ax_xz.grid(alpha=0.2)

    # 3. YZ plane: θ vs Im(w)
    ax_yz = fig.add_subplot(2, 3, 3)
    lc_yz = LineCollection(_curve_segs(theta_deg, im_c), cmap="plasma", linewidth=1.6)
    lc_yz.set_array(theta_deg[:-1])
    ax_yz.add_collection(lc_yz)
    ax_yz.set_yscale("symlog", linthresh=10)
    ax_yz.set_ylim(*_symlog_bounds(im_c))
    ax_yz.axhline(0, color="#64748b", ls="--", lw=0.7, alpha=0.6)
    ax_yz.set_xlabel("θ (degrees)")
    ax_yz.set_ylabel("Im(w) [symlog]")
    ax_yz.set_title("YZ Plane (Front View): Imaginary Component")
    ax_yz.grid(alpha=0.2)

    # 4. Modulus plane: θ vs |w|
    ax_mag = fig.add_subplot(2, 3, 4)
    lc_mag = LineCollection(_curve_segs(theta_deg, mag_c), cmap="plasma", linewidth=1.6)
    lc_mag.set_array(theta_deg[:-1])
    ax_mag.add_collection(lc_mag)
    ax_mag.set_yscale("symlog", linthresh=10)
    ax_mag.autoscale_view()
    ax_mag.set_xlabel("θ (degrees)")
    ax_mag.set_ylabel("|w| [symlog]")
    ax_mag.set_title("Modulus Plane: θ vs |w|")
    ax_mag.grid(alpha=0.2)

    # 5. Unwrapped phase plane: θ vs arg(w)
    ax_arg = fig.add_subplot(2, 3, 5)
    lc_arg = LineCollection(_curve_segs(theta_deg, arg_deg), cmap="plasma", linewidth=1.6)
    lc_arg.set_array(theta_deg[:-1])
    ax_arg.add_collection(lc_arg)
    ax_arg.autoscale_view()
    ax_arg.axvline(270.0, color="#ffffff", ls=":", lw=1.1, alpha=0.8)
    ax_arg.set_xlabel("θ (degrees)")
    ax_arg.set_ylabel("Unwrapped arg(w) (deg)")
    ax_arg.set_title("Phase Plane: θ vs arg(w)")
    ax_arg.grid(alpha=0.2)

    # 6. 3D camera-aligned plane view (interactive drag-rotation in GUI backends)
    ax_3d = fig.add_subplot(2, 3, 6, projection="3d")
    pts3d = np.array([re_c, im_c, theta_deg]).T.reshape(-1, 1, 3)
    segs3d = np.concatenate([pts3d[:-1], pts3d[1:]], axis=1)
    lc3d = Line3DCollection(segs3d, cmap="plasma", linewidth=1.4)
    lc3d.set_array(theta_deg[:-1])
    ax_3d.add_collection3d(lc3d)
    ax_3d.set_xlim(*_symlog_bounds(re_c))
    ax_3d.set_ylim(*_symlog_bounds(im_c))
    ax_3d.set_zlim(0, max_deg)
    ax_3d.set_xlabel("Re(w)")
    ax_3d.set_ylabel("Im(w)")
    ax_3d.set_zlabel("θ°")
    ax_3d.view_init(elev=elev, azim=azim)
    ax_3d.set_title(f"3D Oblique View (elev={elev}°, azim={azim}°)")

    fig.colorbar(lc, ax=[ax_xy, ax_xz, ax_yz, ax_mag, ax_arg], fraction=0.02, pad=0.02, label="θ (degrees)")
    plt.suptitle(
        f"Plane Views of w(θ) = exp(i·e·exp(iθ))  [0° ≤ θ ≤ {max_deg}°]",
        fontsize=13,
        fontweight="bold",
    )
    fig.subplots_adjust(bottom=0.11, hspace=0.28, wspace=0.24)

    # Interactive 2D rotation slider
    slider_ax = fig.add_axes([0.14, 0.025, 0.62, 0.03])
    rot_slider = Slider(slider_ax, "2D Rot (°)", -180.0, 180.0, valinit=rot_2d_deg)

    def _on_rot(val):
        w_rot = _rotate_complex(w_base, val)
        r_rot = np.clip(w_rot.real, -1e12, 1e12)
        i_rot = np.clip(w_rot.imag, -1e12, 1e12)
        lc.set_segments(_curve_segs(r_rot, i_rot))
        lc_xz.set_segments(_curve_segs(theta_deg, r_rot))
        lc_yz.set_segments(_curve_segs(theta_deg, i_rot))
        lc_arg.set_segments(_curve_segs(theta_deg, arg_base_deg + val))

        pts3d_new = np.array([r_rot, i_rot, theta_deg]).T.reshape(-1, 1, 3)
        lc3d.set_segments(np.concatenate([pts3d_new[:-1], pts3d_new[1:]], axis=1))

        phase_rot = np.exp(1j * np.radians(val))
        for sp, z_base in ext_scatters_xy:
            zr = z_base * phase_rot
            sp.set_offsets([[np.clip(_safe_float(zr.real), -1e12, 1e12),
                             np.clip(_safe_float(zr.imag), -1e12, 1e12)]])
        e_star.set_offsets([[e_to_e * np.cos(np.radians(val)),
                             e_to_e * np.sin(np.radians(val))]])
        ax_xy.set_title(f"XY Plane (rot={val:.0f}°)")
        fig.canvas.draw_idle()

    rot_slider.on_changed(_on_rot)
    fig._rot_slider = rot_slider  # keep reference alive

    if outfile:
        plt.savefig(outfile, dpi=150)
    return fig

def plot_decoupled_angle_cloud(
    n_turns=1,
    grid_r=140,
    grid_phi=180,
    line_rings=18,
    include_spokes=True,
    rot_2d_deg=0.0,
    outfile=None,
):
    """Plot overlapping (theta_r, theta_phi) point cloud and line cloud for
    w = exp(-e*sin(theta_r)) * exp(i*e*cos(theta_phi)), with optional 2D rotation.
    """
    max_deg = 360.0 * n_turns
    r_deg = np.linspace(0.0, max_deg, grid_r)
    phi_deg = np.linspace(0.0, max_deg, grid_phi)

    R_DEG, PHI_DEG = np.meshgrid(r_deg, phi_deg, indexing="ij")
    r_rad = np.radians(R_DEG)
    phi_rad = np.radians(PHI_DEG)

    # Full equation: w(θ) = e^(i*e*^(i*θ)) → e^(-e*sinθ)*(cos(e*cosθ) + i*sin(e*cosθ)) → 2 different angles: e^(-e*sinθ)*(cos(e*cosθ) + i*sin(e*cosθ))
    radius = np.exp(-np.e * np.sin(r_rad))                  # real magnitude: e^(-e * sin(θ_r))
    phase = np.e * np.cos(phi_rad)                          # real angle (rad): φ = e*cos(θ_φ)
    w_grid = radius * (np.cos(phase) + 1j * np.sin(phase))  # complex phasor: r * (cos φ + i sin φ)

    if rot_2d_deg:
        w_grid = w_grid * np.exp(1j * np.radians(rot_2d_deg))

    re_pts = w_grid.real.ravel()
    im_pts = w_grid.imag.ravel()
    r_color = R_DEG.ravel()

    plt.style.use("dark_background")
    fig = plt.figure(figsize=(20.5, 6.4), dpi=150, constrained_layout=True)
    # Larger 2D clouds, slim parameter map, dedicated colorbar tracks + spacer before ax_map
    gs = GridSpec(
        1, 6,
        figure=fig,
        width_ratios=[1.35, 1.35, 0.045, 0.22, 0.56, 0.045],
    )

    ax_pt = fig.add_subplot(gs[0, 0])
    ax_ln = fig.add_subplot(gs[0, 1])
    cax_r = fig.add_subplot(gs[0, 2])
    ax_pad = fig.add_subplot(gs[0, 3])
    ax_pad.axis("off")
    ax_map = fig.add_subplot(gs[0, 4])
    cax_m = fig.add_subplot(gs[0, 5])

    # 1. Point cloud in complex plane
    sc = ax_pt.scatter(
        re_pts,
        im_pts,
        c=r_color,
        cmap="plasma",
        s=2.2,
        alpha=0.22,
        edgecolors="none",
    )
    ax_pt.axhline(0, color="#64748b", ls="--", lw=0.7, alpha=0.6)
    ax_pt.axvline(0, color="#64748b", ls="--", lw=0.7, alpha=0.6)
    ax_pt.set_aspect("equal", adjustable="box")
    ax_pt.set_xlabel("Re(w)")
    ax_pt.set_ylabel("Im(w)")
    ax_pt.set_title(f"Point Cloud: (θ_r, θ_φ) [rot={rot_2d_deg:.0f}°]", fontsize=10.5)
    ax_pt.grid(alpha=0.2)

    # 2. Line cloud: constant-θ_r phase arcs + optional radial spokes
    ring_indices = np.linspace(0, grid_r - 1, line_rings, dtype=int)
    segs = []
    seg_colors = []

    for idx in ring_indices:
        pts = np.column_stack([w_grid[idx].real, w_grid[idx].imag])
        ring_segs = np.stack([pts[:-1], pts[1:]], axis=1)
        segs.append(ring_segs)
        seg_colors.append(np.full(len(ring_segs), r_deg[idx]))

    if include_spokes:
        spoke_indices = np.linspace(0, grid_phi - 1, min(100, grid_phi), dtype=int)
        for j in spoke_indices:
            pts = np.column_stack([w_grid[:, j].real, w_grid[:, j].imag])
            spoke_segs = np.stack([pts[:-1], pts[1:]], axis=1)
            segs.append(spoke_segs)
            seg_colors.append(r_deg[:-1])

    all_segs = np.concatenate(segs, axis=0)
    all_colors = np.concatenate(seg_colors, axis=0)
    lc = LineCollection(all_segs, cmap="plasma", linewidths=0.75, alpha=0.45)
    lc.set_array(all_colors)
    ax_ln.add_collection(lc)
    ax_ln.autoscale_view()
    ax_ln.axhline(0, color="#64748b", ls="--", lw=0.7, alpha=0.6)
    ax_ln.axvline(0, color="#64748b", ls="--", lw=0.7, alpha=0.6)
    ax_ln.set_aspect("equal", adjustable="box")
    ax_ln.set_xlabel("Re(w)")
    ax_ln.set_ylabel("Im(w)")
    ax_ln.set_title(f"Line Cloud: Phase Arcs & Spokes [rot={rot_2d_deg:.0f}°]", fontsize=10.5)
    ax_ln.grid(alpha=0.2)

    cbar_r = fig.colorbar(sc, cax=cax_r)
    cbar_r.set_label("θ_r (degrees)")

    # 3. Parameter space density / radius map (θ_r, θ_φ) -> |w|
    im_map = ax_map.pcolormesh(
        PHI_DEG,
        R_DEG,
        np.log10(np.maximum(radius, 1e-12)),
        cmap="inferno",
        shading="auto",
    )
    ax_map.set_xlabel("θ_φ (degrees)")
    ax_map.set_ylabel("θ_r (degrees)")
    ax_map.set_title("Parameter Map: log10(|w|)", fontsize=10.5)

    cbar_m = fig.colorbar(im_map, cax=cax_m)
    cbar_m.set_label("log10(|w|)")

    fig.suptitle(
        f"Decoupled Angle Clouds  [0° ≤ θ_r, θ_φ ≤ {max_deg:.0f}°]",
        fontsize=13,
        fontweight="bold",
    )
    if outfile:
        plt.savefig(outfile, dpi=150)
    return fig

def plot_decoupled_3d_washer(
    n_turns=1,
    grid_r=140,
    grid_phi=180,
    line_rings=18,
    include_spokes=True,
    rot_2d_deg=0.0,
    elev=24,
    azim=-58,
    hide_3d_background=True,
    outfile=None,
):
    """3D version of the 2-angle decoupled washer cloud:
      w(theta_r, theta_phi) = exp(-e*sin(theta_r)) * exp(i*e*cos(theta_phi))
      - Left:  3D point cloud (dots) of (Re(w), Im(w), theta_r)
      - Right: 3D line cloud (phase arcs + spokes) of (Re(w), Im(w), theta_r)
    """
    max_deg = 360.0 * n_turns
    r_deg = np.linspace(0.0, max_deg, grid_r)
    phi_deg = np.linspace(0.0, max_deg, grid_phi)

    R_DEG, PHI_DEG = np.meshgrid(r_deg, phi_deg, indexing="ij")
    r_rad = np.radians(R_DEG)
    phi_rad = np.radians(PHI_DEG)

    radius = np.exp(-np.e * np.sin(r_rad))
    phase = np.e * np.cos(phi_rad)
    w_grid = radius * (np.cos(phase) + 1j * np.sin(phase))
    if rot_2d_deg:
        w_grid = w_grid * np.exp(1j * np.radians(rot_2d_deg))

    re_pts = w_grid.real.ravel()
    im_pts = w_grid.imag.ravel()
    z_pts = R_DEG.ravel()

    # Build 3D line segments matching the 2D Line Cloud (constant-theta_r arcs + spokes)
    ring_indices = np.linspace(0, grid_r - 1, line_rings, dtype=int)
    segs, seg_colors = [], []

    for idx in ring_indices:
        pts = np.column_stack([
            w_grid[idx].real,
            w_grid[idx].imag,
            np.full(grid_phi, r_deg[idx]),
        ])
        segs.append(np.stack([pts[:-1], pts[1:]], axis=1))
        seg_colors.append(np.full(grid_phi - 1, r_deg[idx]))

    if include_spokes:
        spoke_indices = np.linspace(0, grid_phi - 1, min(100, grid_phi), dtype=int)
        for j in spoke_indices:
            pts = np.column_stack([
                w_grid[:, j].real,
                w_grid[:, j].imag,
                r_deg,
            ])
            segs.append(np.stack([pts[:-1], pts[1:]], axis=1))
            seg_colors.append(r_deg[:-1])

    all_segs = np.concatenate(segs, axis=0) if segs else np.empty((0, 2, 3))
    all_colors = np.concatenate(seg_colors, axis=0) if seg_colors else np.empty((0,))

    def _style_3d_ax(ax):
        ax.set_facecolor("#000000")
        ax.set_zlim(0, max_deg)
        ax.view_init(elev=elev, azim=azim)
        if hide_3d_background:
            for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
                axis.pane.fill = False
                axis.pane.set_facecolor((0.0, 0.0, 0.0, 1.0))
                axis.pane.set_edgecolor("none")
                axis._axinfo["grid"]["color"] = (0, 0, 0, 0)
                axis.line.set_color((0, 0, 0, 0))
                axis.set_ticks([])
            ax.grid(False)
            ax.set_axis_off()
        else:
            ax.set_xlabel("Re(w)")
            ax.set_ylabel("Im(w)")
            ax.set_zlabel("θ_r (deg)")

    plt.style.use("dark_background")
    fig = plt.figure(figsize=(14.5, 6.4), dpi=150, facecolor="#000000")

    # Left: 3D dots
    ax_pt = fig.add_subplot(1, 2, 1, projection="3d")
    sc = ax_pt.scatter(
        re_pts, im_pts, z_pts,
        c=z_pts, cmap="plasma", s=2.2, alpha=0.28, edgecolors="none", depthshade=False,
    )
    _style_3d_ax(ax_pt)
    ax_pt.set_title(f"3D Point Cloud: (Re, Im, θ_r) [rot={rot_2d_deg:.0f}°]")

    # Right: 3D lines
    ax_ln = fig.add_subplot(1, 2, 2, projection="3d")
    lc = Line3DCollection(all_segs, cmap="plasma", linewidths=0.85, alpha=0.65)
    lc.set_array(all_colors)
    ax_ln.add_collection3d(lc)
    ax_ln.set_xlim(re_pts.min(), re_pts.max())
    ax_ln.set_ylim(im_pts.min(), im_pts.max())
    _style_3d_ax(ax_ln)
    ax_ln.set_title(f"3D Line Cloud: Arcs & Spokes [rot={rot_2d_deg:.0f}°]")

    fig.colorbar(sc, ax=[ax_pt, ax_ln], fraction=0.025, pad=0.04, label="θ_r (degrees)")
    plt.suptitle(
        f"3D Decoupled Washer Clouds  [0° ≤ θ_r, θ_φ ≤ {max_deg:.0f}°]",
        fontsize=13,
        fontweight="bold",
    )
    plt.tight_layout()
    if outfile:
        plt.savefig(outfile, dpi=150, facecolor=fig.get_facecolor())
    return fig

def plot_extrema_diagnostics_turn(
    turn_index=0,
    samples_per_turn=36001,
    outfile=None,
    show_pi_labels=True,
):
    start_deg = turn_index * 360
    end_deg = (turn_index + 1) * 360
    t_label = f"Turn {turn_index + 1}"

    theta_deg = np.linspace(start_deg, end_deg, samples_per_turn)
    _w, re, im, mag = eval_exp_i_e_z(theta_deg)
    with np.errstate(divide="ignore", invalid="ignore"):
        log_mag = np.log10(np.maximum(mag, 1e-308))
    log_mag = np.where(np.isfinite(log_mag), log_mag, -308.0)

    pi_rows = [
        (s, s + 180, refine_extrema_interval(s, s + 180))
        for s in range(start_deg, end_deg, 180)
    ]

    plt.style.use("dark_background")
    fig, axes = plt.subplots(4, 1, figsize=(16.5, 13.6), dpi=150, sharex=True)
    ax_lin, ax_log, ax_re, ax_im = axes

    ax_lin.plot(theta_deg, np.clip(mag, 0, 1e12), color="#38bdf8", linewidth=1.7, label="|w|")
    ax_lin.set_yscale("symlog", linthresh=10)
    ax_lin.set_ylabel("|w| (symlog)")
    ax_lin.set_title(f"{t_label} ({start_deg}°–{end_deg}°) Per-π Min & Max Extrema (10-sig callouts)")
    ax_lin.grid(alpha=0.2)

    ax_log.plot(theta_deg, log_mag, color="#facc15", linewidth=1.7, label="log10(|w|)")
    ax_log.set_ylabel("log10(|w|)")
    ax_log.grid(alpha=0.2)

    ax_re.plot(theta_deg, np.clip(re, -1e12, 1e12), color="#a78bfa", linewidth=1.5, label="Re(w)")
    ax_re.set_yscale("symlog", linthresh=10)
    ax_re.set_ylabel("Re(w)")
    ax_re.grid(alpha=0.2)

    ax_im.plot(theta_deg, np.clip(im, -1e12, 1e12), color="#34d399", linewidth=1.5, label="Im(w)")
    ax_im.set_yscale("symlog", linthresh=10)
    ax_im.set_ylabel("Im(w)")
    ax_im.set_xlabel("θ (degrees)")
    ax_im.grid(alpha=0.2)

    pi_palette = ["#38bdf8", "#facc15"]

    for k, (_s, _e, ext) in enumerate(pi_rows):
        pi_num = turn_index * 2 + k + 1
        col = pi_palette[k % len(pi_palette)]

        for key, marker, dy, va, tag in [
            ("Min log|w|", "v", -20, "top",    "min"),
            ("Max log|w|", "^",  16, "bottom", "max"),
        ]:
            d, log_nat_mp, z_mp = ext[key]
            mag_mp = abs(z_mp)
            v_lin = np.clip(_safe_float(mag_mp, 1e12), 0, 1e12)
            lv = _safe_float(log_nat_mp / mp.log(10), -308.0)
            ax_lin.scatter([d], [v_lin], color=col, edgecolors="white", marker=marker, s=58, zorder=6)
            ax_log.scatter([d], [lv], color=col, edgecolors="white", marker=marker, s=58, zorder=6)
            if show_pi_labels:
                dx = -32 if (turn_index == 1 and k == 1 and tag == "max") else 0
                ha = "right" if dx < 0 else "center"
                label_txt = f"π{pi_num} {tag}: {d:.10f}°, ln|w|={fmt_val_prec(log_nat_mp, 8)}"
                annotate_point(ax_lin, d, v_lin, label_txt, col, xytext=(dx, dy), ha=ha, va=va, fontsize=5.8)
                annotate_point(ax_log, d, lv, label_txt, col, xytext=(dx, dy), ha=ha, va=va, fontsize=5.8)

        for key, marker, dy, va, tag in [
            ("Re Min", "v", -20, "top",    "min"),
            ("Re Max", "^",  16, "bottom", "max"),
        ]:
            d, v_mp, _ = ext[key]
            v = np.clip(_safe_float(v_mp, 1e12), -1e12, 1e12)
            ax_re.scatter([d], [v], color=col, edgecolors="white", marker=marker, s=58, zorder=6)
            if show_pi_labels:
                dx = -28 if (turn_index == 1 and k == 1 and tag == "max") else 0
                ha = "right" if dx < 0 else "center"
                annotate_point(
                    ax_re, d, v,
                    f"π{pi_num} Re {tag}: {d:.10f}°, {fmt_val_prec(v_mp, 10)}",
                    col, xytext=(dx, dy), ha=ha, va=va, fontsize=5.8,
                )

        for key, marker, dy, va, tag in [
            ("Im Min", "v", -22, "top",    "min"),
            ("Im Max", "^",  18, "bottom", "max"),
        ]:
            d, v_mp, _ = ext[key]
            v = np.clip(_safe_float(v_mp, 1e12), -1e12, 1e12)
            ax_im.scatter([d], [v], color=col, edgecolors="white", marker=marker, s=58, zorder=6)
            if show_pi_labels:
                dx = (-28 if tag == "max" else 28) if (turn_index == 1 and k == 1) else 0
                ha = "right" if dx < 0 else ("left" if dx > 0 else "center")
                annotate_point(
                    ax_im, d, v,
                    f"π{pi_num} Im {tag}: {d:.10f}°, {fmt_val_prec(v_mp, 10)}",
                    col, xytext=(dx, dy), ha=ha, va=va, fontsize=5.8,
                )

    for b_deg in (start_deg, start_deg + 180, end_deg):
        line_col = "#fb7185" if b_deg != start_deg + 180 else "#94a3b8"
        for ax in axes:
            ax.axvline(b_deg, color=line_col, linestyle="--", linewidth=1.0, alpha=0.75)

    # Mark the exact e^e crossing at 270° on Turn 1
    if turn_index == 0:
        e_to_e = float(np.exp(np.e))
        ax_lin.axvline(270.0, color="#ffffff", linestyle=":", linewidth=1.2, alpha=0.8)
        ax_re.scatter([270.0], [e_to_e], color="#ffffff", marker="*", s=120, zorder=9)

    ax_lin.set_xlim(start_deg, end_deg)
    ax_log.set_ylim(float(log_mag.min()) - 10, float(log_mag.max()) + 10)

    plt.tight_layout()
    if outfile:
        plt.savefig(outfile, dpi=150)
    return fig

if __name__ == "__main__":
    mp.mp.dps = 90
    w_270 = _mp_exp_i_e_z(mp.mpf("270"))
    target = mp.e ** mp.e
    print(f"w(270°) = {mp.nstr(w_270, 20)}")
    print(f"e^e     = {mp.nstr(target, 20)}")
    print(f"|diff|  = {mp.nstr(abs(w_270 - target), 5)}")

    plot_corkscrew_figure(1, outfile="exp_i_e_z_1turn.png")
    #plot_plane_views(1, outfile="exp_i_e_z_plane_views.png")
    plot_decoupled_angle_cloud(1, outfile="exp_i_e_z_decoupled_cloud.png")
    plot_decoupled_3d_washer(1, outfile="exp_i_e_z_decoupled_3d_washer.png")
    plot_extrema_diagnostics_turn(0, outfile="exp_i_e_z_extrema_turn1.png", show_pi_labels=True)
    plt.show()