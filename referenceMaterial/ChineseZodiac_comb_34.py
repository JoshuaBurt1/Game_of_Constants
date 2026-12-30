import numpy as np
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from mpl_toolkits.mplot3d.art3d import Line3DCollection
import mpmath as mp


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
    plot_extrema_diagnostics_turn(0, outfile="exp_i_e_z_extrema_turn1.png", show_pi_labels=True)
    plt.show()