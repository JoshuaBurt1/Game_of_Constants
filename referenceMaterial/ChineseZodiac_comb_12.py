import numpy as np
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from mpl_toolkits.mplot3d.art3d import Line3DCollection
import mpmath as mp


def eval_z_to_z(theta_deg):
    theta = np.radians(theta_deg)
    z_to_z = np.exp(1j * theta * np.exp(1j * theta))
    return z_to_z, z_to_z.real, z_to_z.imag, np.abs(z_to_z)


def _mp_z_to_z(deg_mp):
    mp.mp.dps = 50
    t = mp.radians(deg_mp)
    return mp.exp(mp.mpc(0, 1) * t * mp.exp(mp.mpc(0, 1) * t))


def refine_extrema_interval(start_deg, end_deg, coarse_samples=4001):
    """Find interior + boundary-aware extrema in [start_deg, end_deg] using mpmath."""
    mp.mp.dps = 50
    grid_deg = np.linspace(start_deg, end_deg, coarse_samples)
    _z_g, re_grid, im_grid, mag_grid = eval_z_to_z(grid_deg)

    def mp_obj(deg_mp, mode):
        z = _mp_z_to_z(deg_mp)
        if mode == "mag":
            return abs(z), z
        if mode == "re":
            return mp.re(z), z
        return mp.im(z), z

    def refine(arr_grid, mode, is_min):
        idx = int(np.argmin(arr_grid) if is_min else np.argmax(arr_grid))
        lo = mp.mpf(str(grid_deg[max(0, idx - 2)]))
        hi = mp.mpf(str(grid_deg[min(len(grid_deg) - 1, idx + 2)]))

        # Golden-section refinement in mpmath (~1e-13 deg tolerance)
        phi = (mp.sqrt(5) - 1) / 2
        a, b = lo, hi
        c = b - phi * (b - a)
        d = a + phi * (b - a)
        fc, _ = mp_obj(c, mode)
        fd, _ = mp_obj(d, mode)

        for _ in range(80):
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

        # Check exact endpoints too
        for edge in (mp.mpf(str(start_deg)), mp.mpf(str(end_deg))):
            ev, ez = mp_obj(edge, mode)
            if (ev < best_val_mp) if is_min else (ev > best_val_mp):
                best_deg_mp, best_val_mp, best_z_mp = edge, ev, ez

        return float(best_deg_mp), best_val_mp, best_z_mp

    return {
        "Min |z^z|": refine(mag_grid, "mag", True),
        "Max |z^z|": refine(mag_grid, "mag", False),
        "Im Min":    refine(im_grid,  "im",  True),
        "Im Max":    refine(im_grid,  "im",  False),
        "Re Min":    refine(re_grid,  "re",  True),
        "Re Max":    refine(re_grid,  "re",  False),
    }


def print_extrema_table_10dp(title, extrema):
    print(f"\n=== {title} ===")
    for name, (deg, val_mp, z_mp) in extrema.items():
        re_s = mp.nstr(mp.re(z_mp), 11)
        im_s = mp.nstr(mp.im(z_mp), 11)
        sign_im = "" if im_s.startswith("-") else "+"
        print(
            f"  {name:<10}: θ = {deg:15.10f}°  |  val = {mp.nstr(val_mp, 11):>18}  "
            f"(z^z = {re_s} {sign_im}{im_s}i)"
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


def plot_corkscrew_figure(n_turns, samples=20000, outfile=None):
    max_deg = 360 * n_turns
    theta_deg = np.linspace(0, max_deg, samples)
    _z_to_z, re, im, _mag = eval_z_to_z(theta_deg)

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
        "Min |z^z|": "#38bdf8",
        "Im Min":    "#f472b6",
        "Re Max":    "#facc15",
        "Max |z^z|": "#fb7185",
        "Im Max":    "#34d399",
        "Re Min":    "#a78bfa",
    }
    turn_markers = ["o", "^", "s", "D"]

    # 3D corkscrew
    ax3d = fig.add_subplot(1, 2, 1, projection="3d")
    pts3d = np.array([re, im, theta_deg]).T.reshape(-1, 1, 3)
    segs3d = np.concatenate([pts3d[:-1], pts3d[1:]], axis=1)
    lc3d = Line3DCollection(segs3d, cmap="plasma", linewidth=1.8)
    lc3d.set_array(theta_deg[:-1])
    ax3d.add_collection3d(lc3d)

    for t_idx, ext in enumerate(turn_extrema):
        marker = turn_markers[t_idx % len(turn_markers)]
        for name, (deg, _val_mp, z_mp) in ext.items():
            ax3d.scatter(
                [float(mp.re(z_mp))],
                [float(mp.im(z_mp))],
                [deg],
                color=color_map[name],
                marker=marker,
                s=38,
                edgecolors="white",
                linewidth=0.5,
            )

    ax3d.set_xlim(re.min() * 1.1, re.max() * 1.1)
    ax3d.set_ylim(im.min() * 1.1, im.max() * 1.1)
    ax3d.set_zlim(0, max_deg)
    ax3d.set_xlabel("Re(z^z)")
    ax3d.set_ylabel("Im(z^z)")
    ax3d.set_zlabel("θ (degrees)")
    ax3d.set_title("3D Corkscrew: (Re(z^z), Im(z^z), θ)")
    ax3d.view_init(elev=24, azim=-58)

    # 2D projection
    ax2d = fig.add_subplot(1, 2, 2)
    pts2d = np.array([re, im]).T.reshape(-1, 1, 2)
    segs2d = np.concatenate([pts2d[:-1], pts2d[1:]], axis=1)
    lc2d = LineCollection(segs2d, cmap="plasma", linewidth=1.8)
    lc2d.set_array(theta_deg[:-1])
    ax2d.add_collection(lc2d)

    for t_idx, ext in enumerate(turn_extrema):
        marker = turn_markers[t_idx % len(turn_markers)]
        for name, (deg, _val_mp, z_mp) in ext.items():
            label = f"T{t_idx + 1} {name} ({deg:.6f}°)" if n_turns > 1 else f"{name} ({deg:.6f}°)"
            ax2d.scatter(
                [float(mp.re(z_mp))],
                [float(mp.im(z_mp))],
                color=color_map[name],
                marker=marker,
                s=45,
                edgecolors="white",
                linewidth=0.6,
                label=label,
            )

    ax2d.axhline(0, color="#64748b", linewidth=0.8, linestyle="--", alpha=0.6)
    ax2d.axvline(0, color="#64748b", linewidth=0.8, linestyle="--", alpha=0.6)
    ax2d.set_xlim(re.min() * 1.15, re.max() * 1.15)
    ax2d.set_ylim(im.min() * 1.15, im.max() * 1.15)
    ax2d.set_aspect("equal", adjustable="box")
    ax2d.set_xlabel("Re(z^z)")
    ax2d.set_ylabel("Im(z^z)")
    ax2d.set_title("Complex Plane Projection (θ colored)")
    ax2d.legend(loc="upper left", fontsize=6.0 if n_turns > 1 else 7.0, ncol=2 if n_turns > 1 else 1)
    fig.colorbar(lc2d, ax=ax2d, fraction=0.046, pad=0.04, label="θ (degrees)")

    plt.suptitle(
        f"z^z on the Unit Circle z = e^(iθ)  [0° ≤ θ ≤ {max_deg}° ({n_turns} Turn{'s' if n_turns > 1 else ''})]",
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
    _z_to_z, re, im, mag = eval_z_to_z(theta_deg)
    log_mag = np.log10(np.maximum(mag, 1e-300))

    pi_rows = [
        (s, s + 180, refine_extrema_interval(s, s + 180))
        for s in range(start_deg, end_deg, 180)
    ]

    plt.style.use("dark_background")
    fig, axes = plt.subplots(4, 1, figsize=(16.5, 13.6), dpi=150, sharex=True)
    ax_lin, ax_log, ax_re, ax_im = axes

    ax_lin.plot(theta_deg, mag, color="#38bdf8", linewidth=1.7, label="|z^z|")
    ax_lin.set_ylabel("|z^z| (linear)")
    ax_lin.set_title(f"{t_label} ({start_deg}°–{end_deg}°) Per-π Min & Max Extrema (10-sig callouts)")
    ax_lin.grid(alpha=0.2)

    ax_log.plot(theta_deg, log_mag, color="#facc15", linewidth=1.7, label="log10(|z^z|)")
    ax_log.set_ylabel("log10(|z^z|)")
    ax_log.grid(alpha=0.2)

    ax_re.plot(theta_deg, re, color="#a78bfa", linewidth=1.5, label="Re(z^z)")
    ax_re.set_yscale("symlog", linthresh=10)
    ax_re.set_ylabel("Re(z^z)")
    ax_re.grid(alpha=0.2)

    ax_im.plot(theta_deg, im, color="#34d399", linewidth=1.5, label="Im(z^z)")
    ax_im.set_yscale("symlog", linthresh=10)
    ax_im.set_ylabel("Im(z^z)")
    ax_im.set_xlabel("θ (degrees)")
    ax_im.grid(alpha=0.2)

    pi_palette = ["#38bdf8", "#facc15"]

    for k, (_s, _e, ext) in enumerate(pi_rows):
        pi_num = turn_index * 2 + k + 1
        col = pi_palette[k % len(pi_palette)]

        # Magnitude (linear & log10) min/max per π
        for key, marker, dy, va, tag in [
            ("Min |z^z|", "v", -20, "top",    "min"),
            ("Max |z^z|", "^",  16, "bottom", "max"),
        ]:
            d, v_mp, _ = ext[key]
            v = float(v_mp)
            lv = float(mp.log10(max(v_mp, mp.mpf("1e-300"))))
            ax_lin.scatter([d], [v], color=col, edgecolors="white", marker=marker, s=58, zorder=6)
            ax_log.scatter([d], [lv], color=col, edgecolors="white", marker=marker, s=58, zorder=6)
            if show_pi_labels:
                dx = -32 if (turn_index == 1 and k == 1 and tag == "max") else 0
                ha = "right" if dx < 0 else "center"
                annotate_point(
                    ax_lin, d, v,
                    f"π{pi_num} {tag}: {d:.10f}°, {fmt_val_prec(v_mp, 10)}",
                    col, xytext=(dx, dy), ha=ha, va=va, fontsize=5.8,
                )
                annotate_point(
                    ax_log, d, lv,
                    f"π{pi_num} {tag}: {d:.10f}°, {fmt_val_prec(v_mp, 10)}",
                    col, xytext=(dx, dy), ha=ha, va=va, fontsize=5.8,
                )

        # Re(z^z) min/max per π
        for key, marker, dy, va, tag in [
            ("Re Min", "v", -20, "top",    "min"),
            ("Re Max", "^",  16, "bottom", "max"),
        ]:
            d, v_mp, _ = ext[key]
            v = float(v_mp)
            ax_re.scatter([d], [v], color=col, edgecolors="white", marker=marker, s=58, zorder=6)
            if show_pi_labels:
                dx = -28 if (turn_index == 1 and k == 1 and tag == "max") else 0
                ha = "right" if dx < 0 else "center"
                annotate_point(
                    ax_re, d, v,
                    f"π{pi_num} Re {tag}: {d:.10f}°, {fmt_val_prec(v_mp, 10)}",
                    col, xytext=(dx, dy), ha=ha, va=va, fontsize=5.8,
                )

        # Im(z^z) min/max per π
        for key, marker, dy, va, tag in [
            ("Im Min", "v", -22, "top",    "min"),
            ("Im Max", "^",  18, "bottom", "max"),
        ]:
            d, v_mp, _ = ext[key]
            v = float(v_mp)
            ax_im.scatter([d], [v], color=col, edgecolors="white", marker=marker, s=58, zorder=6)
            if show_pi_labels:
                if turn_index == 1 and k == 1:
                    dx = -28 if tag == "max" else 28
                else:
                    dx = 0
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

    ax_lin.set_xlim(start_deg, end_deg)
    ax_lin.set_ylim(-max(mag) * 0.08, max(mag) * 1.28)
    ax_log.set_ylim(np.min(log_mag) - 1.8, np.max(log_mag) + 1.8)

    plt.tight_layout()
    if outfile:
        plt.savefig(outfile, dpi=150)
    return fig


if __name__ == "__main__":
    plot_corkscrew_figure(1, outfile="z_to_the_z_1turn.png")
    #plot_corkscrew_figure(2, outfile="z_to_the_z_2turns.png")
    plot_extrema_diagnostics_turn(0, outfile="z_to_the_z_extrema_turn1.png", show_pi_labels=True)
    #plot_extrema_diagnostics_turn(1, outfile="z_to_the_z_extrema_turn2.png", show_pi_labels=True)
    plt.show()