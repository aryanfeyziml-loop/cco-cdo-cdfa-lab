"""Plotly figure builders (no Streamlit dependency). One shared dark 'radar console' template."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from theme import AMBER, CYAN, FONT_STACK, GRID, GREEN, MONO_STACK, MUTED, RED, TEXT, AIRCRAFT_COLORS

PLOT_CONFIG = {
    "displaylogo": False,
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
    # The camera icon in the chart toolbar saves a PNG (works offline, no extra packages).
    "toImageButtonOptions": {"format": "png", "scale": 2, "filename": "atc_lab_chart"},
}
# Same export options, toolbar hidden: used for purely decorative graphics (home hero).
PLOT_CONFIG_QUIET = {**PLOT_CONFIG, "displayModeBar": False}
AXIS_LINE = "#2a3d62"
CAMERA_EYE = dict(x=1.6, y=-1.6, z=0.9)          # shows lateral path and altitude together


def _fs(pres: bool) -> int:
    return 18 if pres else 13


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def _title(text: str, subtitle: str | None, fs: int) -> dict:
    """One title style for every figure: bold white title, small muted subtitle underneath."""
    t = f"<b>{text}</b>" if text else ""
    if subtitle:
        t += f"<br><span style='font-size:{fs - 1}px;color:{MUTED}'>{subtitle}</span>"
    return dict(text=t, x=0.01, y=0.985, xanchor="left", yanchor="top", font=dict(size=fs + 4, color="#ffffff"))


def _radar_backdrop(n: int = 7) -> list:
    """Faux radial gradient: a base fill plus concentric translucent ellipses (rgba layers).

    Plotly has no gradient fill for the plot area, so the glow is built from stacked low-alpha shapes in
    paper coordinates. Pure layout shapes: works offline and is included in PNG export.
    """
    shapes = [dict(type="rect", xref="paper", yref="paper", x0=0, x1=1, y0=0, y1=1,
                   fillcolor="rgba(7,13,27,.90)", line=dict(width=0), layer="below")]
    for k in range(n):
        f = 1.0 - k / n                                   # 1.0 (outer) -> small (inner)
        rx, ry = 0.5 * f, 0.5 * f
        col = "56,189,248" if k < n - 3 else "57,255,136"
        shapes.append(dict(type="circle", xref="paper", yref="paper", x0=0.5 - rx, x1=0.5 + rx, y0=0.5 - ry, y1=0.5 + ry,
                           fillcolor=f"rgba({col},.016)", line=dict(width=0), layer="below"))
    return shapes


def style(fig, title: str, pres: bool, height: int = 540, bottom: int = 150, subtitle: str | None = None,
          bg: bool = True, unified: bool = False):
    """Apply the shared template (radar-console background, soft grid, glow-ready, readable fonts).

    unified=True switches to hovermode "x unified". Use it only for charts whose x axis is time and that have
    no second subplot sharing the figure (the plan view of the traffic chart is not a time axis).
    """
    fs = _fs(pres)
    fig.update_layout(
        title=_title(title, subtitle, fs),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)" if bg else "rgba(8,15,30,.85)",
        font=dict(family=FONT_STACK, color=TEXT, size=fs),
        height=height + (80 if pres else 0),
        margin=dict(l=76, r=28, t=96 + (16 if subtitle else 0) + (10 if pres else 0), b=bottom),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1.0,
                    bgcolor="rgba(0,0,0,0)", font=dict(size=fs - 1, color=TEXT)),
        hoverlabel=dict(bgcolor="#0f1b33", bordercolor=GREEN, font=dict(family=MONO_STACK, size=fs - 1, color=TEXT)),
        hovermode="x unified" if unified else "closest",
    )
    axis = dict(gridcolor="rgba(120,160,255,.07)", griddash="dot", zerolinecolor=AXIS_LINE, linecolor=AXIS_LINE, showline=True,
                ticks="outside", tickcolor=AXIS_LINE, tickfont=dict(size=fs - 1), title_font=dict(size=fs), title_standoff=10)
    fig.update_xaxes(**axis)
    fig.update_yaxes(**axis)
    if bg:                                                # backdrop goes UNDER every shape the builders already added
        fig.layout.shapes = tuple(_radar_backdrop()) + tuple(fig.layout.shapes)
    return fig


def attach_animation(fig, n_static: int, frames: list, labels: list, frame_ms: int, pres: bool, redraw: bool = False):
    """Play/Pause buttons + time slider. frames[i] = list of traces replacing traces n_static.. .

    Guard: the figure must hold exactly n_static static traces plus one trace per entry of frames[0], and every
    frame must have the same length. Otherwise Plotly would silently animate the wrong traces.
    redraw=True is required for 3D scenes (Plotly cannot patch gl3d traces in place).
    """
    if not frames:
        raise ValueError("attach_animation: frames is empty.")
    if n_static + len(frames[0]) != len(fig.data):
        raise ValueError(
            f"attach_animation: n_static ({n_static}) + animated traces per frame ({len(frames[0])}) = "
            f"{n_static + len(frames[0])}, but the figure holds {len(fig.data)} traces. Add the first frame's traces "
            "to the figure right after counting n_static.")
    bad = [i for i, f in enumerate(frames) if len(f) != len(frames[0])]
    if bad:
        raise ValueError(f"attach_animation: frame {bad[0]} has {len(frames[bad[0]])} traces, expected {len(frames[0])}.")
    if len(labels) != len(frames):
        raise ValueError(f"attach_animation: {len(labels)} labels for {len(frames)} frames.")
    fs = _fs(pres)
    idx = list(range(n_static, n_static + len(frames[0])))
    fig.frames = [go.Frame(data=f, traces=idx, name=str(i)) for i, f in enumerate(frames)]
    no_redraw = dict(frame=dict(duration=0, redraw=redraw), mode="immediate", transition=dict(duration=0))
    fig.update_layout(
        updatemenus=[dict(
            type="buttons", direction="left", x=0.0, y=-0.19, xanchor="left", yanchor="top", showactive=False,
            bgcolor="#12233f", bordercolor=GREEN, font=dict(color=GREEN, size=fs), pad=dict(r=6, t=2),
            buttons=[
                dict(label="▶  Play", method="animate",
                     args=[None, dict(frame=dict(duration=frame_ms, redraw=redraw), transition=dict(duration=0),
                                      fromcurrent=True, mode="immediate")]),
                dict(label="⏸  Pause", method="animate", args=[[None], no_redraw]),
            ])],
        sliders=[dict(
            active=0, x=0.2, y=-0.19, len=0.8, xanchor="left", yanchor="top", pad=dict(t=0, b=0),
            currentvalue=dict(prefix="Time: ", font=dict(color=GREEN, size=fs, family=MONO_STACK)),
            font=dict(color="rgba(0,0,0,0)", size=1),        # hide the dense tick labels
            tickcolor="rgba(0,0,0,0)", bgcolor=GRID, bordercolor=AXIS_LINE, activebgcolor=GREEN,
            steps=[dict(method="animate", label=lab, args=[[str(i)], no_redraw]) for i, lab in enumerate(labels)],
        )])
    return fig


def _marker(x, y, color, text=None, size=16, symbol="diamond"):
    return go.Scatter(x=[x], y=[y], mode="markers+text" if text else "markers",
                      text=[text] if text else None, textposition="top center", textfont=dict(color=color),
                      marker=dict(size=size, color=color, symbol=symbol, line=dict(color="#ffffff", width=1.5)),
                      showlegend=False, hoverinfo="skip")


def flat_segments(df, xcol):
    """Level-flight pieces of a profile (consecutive samples with identical altitude)."""
    x, y = df[xcol].to_numpy(), df["alt_ft"].to_numpy()
    flat = np.isclose(np.diff(y), 0.0)
    segs, i = [], 0
    while i < len(flat):
        if flat[i]:
            j = i
            while j < len(flat) and flat[j]:
                j += 1
            segs.append((x[i:j + 1], y[i:j + 1]))
            i = j
        else:
            i += 1
    return segs


def _glow_line(fig, x, y, color, width=4, row=None, col=None, layers=((3.4, 0.07), (2.0, 0.13)), **kw):
    """Soft glow: duplicate wide, low-opacity line traces drawn BEHIND the main line (call it first)."""
    for mult, opacity in layers:
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", showlegend=False, hoverinfo="skip", opacity=opacity,
                                 line=dict(color=color, width=width * mult), **kw), row=row, col=col)


def _line(df, xcol, name, color, width=4, dash=None, tip="", fill=None):
    return go.Scatter(x=df[xcol], y=df["alt_ft"], mode="lines", name=name,
                      line=dict(color=color, width=width, dash=dash),
                      fill="tozeroy" if fill else None, fillcolor=fill,
                      hovertemplate=f"{tip}<br>%{{x:.1f}} NM, %{{y:,.0f}} ft<extra></extra>")


def _level_traces(fig, df, xcol, label="ATC level-off", band=300.0):
    """Level-off segments: a hatched strip hanging under the level line, with a thin red outline."""
    for k, (xs, ys) in enumerate(flat_segments(df, xcol)):
        alt, x0, x1 = float(ys[0]), float(np.min(xs)), float(np.max(xs))
        fig.add_trace(go.Scatter(
            x=[x0, x1, x1, x0, x0], y=[alt, alt, alt - band, alt - band, alt], mode="lines", name=label,
            legendgroup="lvl", showlegend=(k == 0), fill="toself", fillcolor="rgba(255,77,94,.05)",
            fillpattern=dict(shape="/", fgcolor="rgba(255,77,94,.60)", bgcolor="rgba(255,77,94,.05)", size=7, solidity=0.35),
            line=dict(color=RED, width=1.5), hoveron="fills", hoverinfo="text", text=f"Level at {alt:,.0f} ft"))


def _marker_group(xs, ys, i, color, size, symbol, trail=10, text=None):
    """Animated marker = short trail + soft halo + core marker (3 traces)."""
    lo = max(0, i - trail)
    return [
        go.Scatter(x=xs[lo:i + 1], y=ys[lo:i + 1], mode="lines", line=dict(color=color, width=5), opacity=0.45,
                   showlegend=False, hoverinfo="skip"),
        go.Scatter(x=[xs[i]], y=[ys[i]], mode="markers", showlegend=False, hoverinfo="skip",
                   marker=dict(size=size * 2.1, color=_rgba(color, 0.22), line=dict(width=0))),
        _marker(xs[i], ys[i], color, text, size, symbol),
    ]


def _chip_box(fig, box):
    """Static rounded-looking chip background (paper coordinates). The text inside is a per-frame trace."""
    x0, y0, x1, y1 = box
    fig.add_shape(type="rect", xref="paper", yref="paper", x0=x0, x1=x1, y0=y0, y1=y1, layer="above",
                  fillcolor="rgba(12,22,42,.82)", line=dict(color="rgba(57,255,136,.45)", width=1))


def _two_marker_frames(a, b, xcol, ycol, ts, col_a, col_b, pres=False, chip=None, text_a=None, text_b=None):
    """Frames for two aircraft. chip = dict(box, xr, yr, names, dist_word) adds a live altitude/distance read-out.

    Every frame has 7 traces with a chip (3 per aircraft + 1 text) or 6 without, so n_static stays valid.
    """
    size = 28 if pres else 20
    xa, ya = np.interp(ts, a["time_min"], a[xcol]), np.interp(ts, a["time_min"], a[ycol])
    xb, yb = np.interp(ts, b["time_min"], b[xcol]), np.interp(ts, b["time_min"], b[ycol])
    frames, labels = [], []
    for i, t in enumerate(ts):
        tr = _marker_group(xa, ya, i, col_a, size, "diamond", text=text_a) + \
             _marker_group(xb, yb, i, col_b, size, "diamond-open", text=text_b)
        if chip:
            (bx0, by0, _bx1, by1), xr, yr = chip["box"], chip["xr"], chip["yr"]
            cx = xr[0] + (bx0 + 0.012) * (xr[1] - xr[0])
            cy = yr[0] + (by0 + by1) / 2 * (yr[1] - yr[0])
            na, nb = chip["names"]
            w = chip["dist_word"]
            txt = (f"<span style='color:{col_a}'><b>{na}</b>  {ya[i]:,.0f} ft  {xa[i]:.1f} NM{w}</span><br>"
                   f"<span style='color:{col_b}'><b>{nb}</b>  {yb[i]:,.0f} ft  {xb[i]:.1f} NM{w}</span>")
            tr.append(go.Scatter(x=[cx], y=[cy], mode="text", text=[txt], textposition="middle right", showlegend=False,
                                 hoverinfo="skip", textfont=dict(family=MONO_STACK, size=_fs(pres) - 1, color=TEXT)))
        frames.append(tr)
        labels.append(f"{t:.1f} min")
    return frames, labels


def _chip(fig, pres, xr, yr, anchor, names, dist_word=""):
    """Build the chip spec and draw its box. anchor = (x0, y0) of the box in paper coordinates."""
    w, h = (0.40, 0.16) if pres else (0.31, 0.14)
    box = (anchor[0], anchor[1], anchor[0] + w, anchor[1] + h)
    _chip_box(fig, box)
    return dict(box=box, xr=xr, yr=yr, names=names, dist_word=dist_word)


# ----------------------------------------------------------------------------
# A) CCO
# ----------------------------------------------------------------------------
def cco_figure(cont, step, cruise_alt, pres, n_frames=90):
    fig = go.Figure()
    fig.add_trace(_line(step, "dist_nm", "Stepped climb", AMBER, 3, "dash", "Stepped climb"))
    _glow_line(fig, cont["dist_nm"], cont["alt_ft"], GREEN, 4)
    fig.add_trace(_line(cont, "dist_nm", "Continuous climb (CCO)", GREEN, 4, None, "CCO", fill=_rgba(GREEN, 0.07)))
    _level_traces(fig, step, "dist_nm", band=cruise_alt * 0.035)
    for df, col, nm in ((cont, GREEN, "ToC (CCO)"), (step, AMBER, "ToC (stepped)")):
        fig.add_trace(go.Scatter(x=[df.dist_nm.iloc[-1]], y=[cruise_alt], mode="markers", name=nm, showlegend=False,
                                 marker=dict(size=11, color=col, symbol="star", line=dict(color="#fff", width=1)),
                                 hovertemplate=nm + "<br>%{x:.1f} NM<extra></extra>"))
    fig.add_hline(y=cruise_alt, line=dict(color=MUTED, dash="dot", width=1),
                  annotation_text=f"Initial cruise FL{cruise_alt / 100:.0f}", annotation_position="top left",
                  annotation_font=dict(color=MUTED))
    xmax = float(max(cont.dist_nm.max(), step.dist_nm.max()))
    xr, yr = [-xmax * 0.02, xmax * 1.04], [0.0, cruise_alt * 1.12]
    chip = _chip(fig, pres, xr, yr, (0.66 if not pres else 0.58, 0.05), ("CCO ", "STEP"), "")
    n_static = len(fig.data)
    T = max(cont.time_min.max(), step.time_min.max())
    ts = np.linspace(0, T, n_frames)
    frames, labels = _two_marker_frames(cont, step, "dist_nm", "alt_ft", ts, GREEN, AMBER, pres, chip)
    fig.add_traces(frames[0])
    style(fig, "CCO side view: continuous vs stepped climb", pres, subtitle="Same climb rate and ground speed; only the level-offs differ")
    fig.update_xaxes(title="Horizontal distance flown (NM)", range=xr)
    fig.update_yaxes(title="Altitude (ft)", tickformat=",", range=yr)
    return attach_animation(fig, n_static, frames, labels, 70, pres)


# ----------------------------------------------------------------------------
# B) CDO
# ----------------------------------------------------------------------------
def cdo_figure(cdo, step, start_alt, faf_alt, d_desc, pres, n_frames=90):
    fig = go.Figure()
    fig.add_trace(_line(step, "to_go_nm", "Step-down arrival", AMBER, 3, "dash", "Step-down"))
    _glow_line(fig, cdo["to_go_nm"], cdo["alt_ft"], GREEN, 4)
    fig.add_trace(_line(cdo, "to_go_nm", "CDO (idle descent)", GREEN, 4, None, "CDO", fill=_rgba(GREEN, 0.07)))
    _level_traces(fig, step, "to_go_nm", band=max(150.0, start_alt * 0.03))
    fig.add_hline(y=faf_alt, line=dict(color=CYAN, dash="dot", width=1), annotation_text=f"FAF {faf_alt:,.0f} ft",
                  annotation_position="bottom right", annotation_font=dict(color=CYAN))
    fig.add_vline(x=d_desc, line=dict(color=GREEN, dash="dot", width=1), annotation_text="TOD (CDO)",
                  annotation_position="top", annotation_font=dict(color=GREEN))
    xmax = float(max(cdo.to_go_nm.max(), step.to_go_nm.max()))
    xr, yr = [xmax * 1.03, -xmax * 0.02], [max(0, faf_alt - 1500), start_alt * 1.08 + 500]
    chip = _chip(fig, pres, xr, yr, (0.66 if not pres else 0.58, 0.66), ("CDO ", "STEP"), " to go")
    n_static = len(fig.data)
    ts = np.linspace(0, cdo.time_min.max(), n_frames)
    frames, labels = _two_marker_frames(cdo, step, "to_go_nm", "alt_ft", ts, GREEN, AMBER, pres, chip)
    fig.add_traces(frames[0])
    style(fig, "CDO side view: continuous descent vs step-down", pres, subtitle="Both aircraft reach the FAF at the same time")
    fig.update_xaxes(title="Distance to FAF (NM)", range=xr)
    fig.update_yaxes(title="Altitude (ft)", tickformat=",", range=yr)
    return attach_animation(fig, n_static, frames, labels, 70, pres)


def dtg_figure(dtg, elev, current_alt, path_fn, pres):
    xs = np.linspace(0, max(60.0, dtg * 1.25), 120)
    ys = [path_fn(x) for x in xs]
    fig = go.Figure()
    _glow_line(fig, xs, ys, GREEN, 4)
    fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="3-degree path",
                             line=dict(color=GREEN, width=4), hovertemplate="%{x:.1f} NM to go, %{y:,.0f} ft<extra></extra>"))
    fig.add_trace(go.Scatter(x=[dtg], y=[path_fn(dtg)], mode="markers+text", name="Suggested altitude",
                             text=[f"{path_fn(dtg):,.0f} ft"], textposition="bottom right",
                             marker=dict(size=13, color=GREEN, symbol="diamond", line=dict(color="#fff", width=1.5))))
    if current_alt is not None:
        fig.add_trace(go.Scatter(x=[dtg], y=[current_alt], mode="markers+text", name="Current altitude",
                                 text=[f"{current_alt:,.0f} ft"], textposition="top right",
                                 marker=dict(size=13, color=AMBER, symbol="triangle-up", line=dict(color="#fff", width=1.5))))
    style(fig, "Distance-to-Go: suggested altitude on a 3-degree path", pres, height=420, bottom=80)
    fig.update_xaxes(title="Distance to go to the airport (NM)", autorange="reversed")
    fig.update_yaxes(title="Altitude (ft)", tickformat=",")
    return fig


# ----------------------------------------------------------------------------
# C) CDFA
# ----------------------------------------------------------------------------
def cdfa_figure(cdfa, dd, g, faf_alt, thr_elev, mda, terrain_fn, zones, pres, n_frames=90):
    fig = go.Figure()
    xs = np.linspace(g["d_faf"] + 1.0, -0.6, 400)
    ter = terrain_fn(xs)
    fig.add_trace(go.Scatter(x=xs, y=ter, mode="lines", name="Terrain", fill="tozeroy", fillcolor="rgba(120,140,170,.28)",
                             line=dict(color="#7f93b5", width=1.5), hovertemplate="Terrain %{y:,.0f} ft<extra></extra>"))
    fig.add_trace(_line(dd, "to_go_nm", "Dive and drive", AMBER, 3, "dash", "Dive and drive"))
    above = cdfa[cdfa.alt_ft >= g["dda"]]
    below = cdfa[cdfa.alt_ft <= g["dda"]]
    _glow_line(fig, above["to_go_nm"], above["alt_ft"], GREEN, 4)
    fig.add_trace(_line(above, "to_go_nm", "CDFA (constant VDA)", GREEN, 4, None, "CDFA", fill=_rgba(GREEN, 0.06)))
    fig.add_trace(go.Scatter(x=below.to_go_nm, y=below.alt_ft, mode="lines", name="Below DDA (visual segment)",
                             line=dict(color=GREEN, width=2, dash="dot"), hoverinfo="skip"))
    _level_traces(fig, dd, "to_go_nm", label="Dive-and-drive level at MDA", band=max(60.0, faf_alt * 0.03))
    fig.add_hline(y=mda, line=dict(color=AMBER, dash="dot", width=1), annotation_text=f"MDA {mda:,.0f} ft",
                  annotation_position="top left", annotation_font=dict(color=AMBER))
    fig.add_hline(y=g["dda"], line=dict(color=CYAN, dash="dot", width=1), annotation_text=f"DDA {g['dda']:,.0f} ft",
                  annotation_position="bottom left", annotation_font=dict(color=CYAN))
    fig.add_vline(x=g["d_faf"], line=dict(color=MUTED, dash="dot", width=1), annotation_text="FAF",
                  annotation_position="top", annotation_font=dict(color=MUTED))
    for k, (xa, xb) in enumerate(zones):
        fig.add_vrect(x0=xa, x1=xb, fillcolor=RED, opacity=0.2, line_width=0, layer="below",
                      annotation_text="CFIT risk zone" if k == 0 else None, annotation_position="top",
                      annotation_font=dict(color=RED))
    fig.add_shape(type="rect", x0=0, x1=-0.5, y0=thr_elev - 25, y1=thr_elev, fillcolor=MUTED, line_width=0)
    fig.add_annotation(x=-0.25, y=thr_elev, text="RWY", showarrow=False, yshift=-22, font=dict(color=MUTED))
    xr, yr = [g["d_faf"] + 1.0, -0.6], [max(0, thr_elev - 250), faf_alt * 1.08 + 100]
    chip = _chip(fig, pres, xr, yr, (0.66 if not pres else 0.58, 0.56), ("CDFA", "D&D "), " to go")
    n_static = len(fig.data)
    ts = np.linspace(0, cdfa.time_min.max(), n_frames)
    frames, labels = _two_marker_frames(cdfa, dd, "to_go_nm", "alt_ft", ts, GREEN, AMBER, pres, chip)
    fig.add_traces(frames[0])
    style(fig, "CDFA side view: constant slope vs dive and drive", pres, subtitle="Distance is measured to the runway threshold")
    fig.update_xaxes(title="Distance to runway threshold (NM)", range=xr)
    fig.update_yaxes(title="Altitude (ft)", tickformat=",", range=yr)
    return attach_animation(fig, n_static, frames, labels, 70, pres)


# ----------------------------------------------------------------------------
# D / E) Plan view + altitude-time view with animation (shared by SID/STAR and multi-aircraft)
# ----------------------------------------------------------------------------
def _in_violation(names, pairs, n):
    """Per aircraft: boolean array, True while it is part of a separation loss."""
    in_viol = {nm: np.zeros(n, bool) for nm in names}
    for (a, b), (_, _, viol) in pairs.items():
        in_viol[a] |= viol
        in_viol[b] |= viol
    return in_viol


def traffic_figure(t, tracks, pairs, min_h, min_v, pres, extra_points=None, ghost=None,
                   title="Plan view and altitude profile", n_frames=120):
    """tracks: name -> (x, y, alt) arrays (NaN when not visible); pairs: (a, b) -> (H, V, viol)."""
    names = list(tracks)
    colors = {n: AIRCRAFT_COLORS[i % len(AIRCRAFT_COLORS)] for i, n in enumerate(names)}
    fig = make_subplots(rows=1, cols=2, column_widths=[0.52, 0.48], horizontal_spacing=0.09,
                        subplot_titles=("Plan view (NM)", "Altitude vs time"))
    # static: full trajectories
    for n in names:
        x, y, alt = tracks[n]
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", name=n, legendgroup=n, line=dict(color=colors[n], width=2, dash="dot"),
                                 hovertemplate=n + "<br>%{x:.1f}, %{y:.1f} NM<extra></extra>"), row=1, col=1)
    for n in names:
        _glow_line(fig, t, tracks[n][2], colors[n], 3, row=1, col=2)
        fig.add_trace(go.Scatter(x=t, y=tracks[n][2], mode="lines", name=n, legendgroup=n, showlegend=False,
                                 line=dict(color=colors[n], width=3),
                                 hovertemplate=n + "<br>%{x:.1f} min, %{y:,.0f} ft<extra></extra>"), row=1, col=2)
    for n, alt in (ghost or {}).items():
        fig.add_trace(go.Scatter(x=t, y=alt, mode="lines", name=f"{n} without level-off",
                                 line=dict(color=MUTED, width=2, dash="dash"),
                                 hovertemplate="Original profile<br>%{x:.1f} min, %{y:,.0f} ft<extra></extra>"), row=1, col=2)
    for (px, py, label) in (extra_points or []):
        fig.add_trace(go.Scatter(x=[px], y=[py], mode="markers+text", text=[label], textposition="bottom center",
                                 name=label, showlegend=False, textfont=dict(color=MUTED),
                                 marker=dict(size=10, color=MUTED, symbol="x")), row=1, col=1)
    conflict_pairs = [p for p, (_, _, viol) in pairs.items() if viol.any()]
    for p in conflict_pairs:
        viol = pairs[p][2]
        i = 0
        while i < len(viol):
            if viol[i]:
                j = i
                while j < len(viol) and viol[j]:
                    j += 1
                fig.add_vrect(x0=t[i], x1=t[j - 1], fillcolor=RED, opacity=0.22, line_width=0, layer="below", row=1, col=2)
                i = j
            else:
                i += 1
    n_static = len(fig.data)

    in_viol = _in_violation(names, pairs, len(t))
    amax = np.nanmax([np.nanmax(tracks[n][2]) for n in names])
    msize = 22 if pres else 15

    def frame_traces(i):
        out = []
        for n in names:                                   # plan markers
            x, y, _ = tracks[n]
            c = RED if in_viol[n][i] else colors[n]
            out.append(_marker(x[i], y[i], c, n if np.isfinite(x[i]) else None, size=msize))
        for p in conflict_pairs:                          # separation links
            (a, b), (h, v, viol) = p, pairs[p]
            if viol[i]:
                xa, ya, xb, yb = tracks[a][0][i], tracks[a][1][i], tracks[b][0][i], tracks[b][1][i]
                out.append(go.Scatter(x=[xa, xb], y=[ya, yb], mode="lines+text", text=["", f"H {h[i]:.1f} NM / V {v[i]:,.0f} ft"],
                                      textposition="top right", textfont=dict(color=RED),
                                      line=dict(color=RED, width=3), showlegend=False, hoverinfo="skip"))
            else:
                out.append(go.Scatter(x=[None, None], y=[None, None], mode="lines", showlegend=False, hoverinfo="skip"))
        for n in names:                                   # altitude markers
            c = RED if in_viol[n][i] else colors[n]
            out.append(_marker(t[i], tracks[n][2][i], c, None, size=msize - 2))
        out.append(go.Scatter(x=[t[i], t[i]], y=[0, amax * 1.1], mode="lines", showlegend=False, hoverinfo="skip",
                              line=dict(color=GREEN, width=1, dash="dot")))
        return out

    idx = np.unique(np.linspace(0, len(t) - 1, n_frames).astype(int))
    frames = [frame_traces(i) for i in idx]
    labels = [f"{t[i]:.1f} min" for i in idx]
    plan_n = len(names) + len(conflict_pairs)
    for k, tr in enumerate(frames[0]):                    # initial state = first frame
        fig.add_trace(tr, row=1, col=1 if k < plan_n else 2)

    allx = np.concatenate([tracks[n][0][np.isfinite(tracks[n][0])] for n in names] +
                          [np.array([p[0] for p in (extra_points or [])])])
    ally = np.concatenate([tracks[n][1][np.isfinite(tracks[n][1])] for n in names] +
                          [np.array([p[1] for p in (extra_points or [])])])
    cx, cy = (allx.min() + allx.max()) / 2, (ally.min() + ally.max()) / 2
    half = max(allx.max() - allx.min(), ally.max() - ally.min(), 10.0) / 2 * 1.12
    style(fig, title, pres, height=560, bottom=160)
    fig.update_xaxes(title="East (NM)", range=[cx - half, cx + half], row=1, col=1)
    fig.update_yaxes(title="North (NM)", range=[cy - half, cy + half], scaleanchor="x", scaleratio=1, row=1, col=1)
    fig.update_xaxes(title="Time (min)", row=1, col=2)
    fig.update_yaxes(title="Altitude (ft)", tickformat=",", range=[0, amax * 1.1], row=1, col=2)
    for a in fig.layout.annotations:                      # subplot titles
        a.font = dict(size=_fs(pres) + 1, color=TEXT)
    return attach_animation(fig, n_static, frames, labels, 80, pres)


# ----------------------------------------------------------------------------
# 3D views (built lazily by sims.py, only when the "Show 3D view" toggle is on)
# X = East (NM), Y = North (NM), Z = altitude (ft)
# ----------------------------------------------------------------------------
_FLAT_LIGHT = dict(ambient=1.0, diffuse=0.0, specular=0.0, roughness=1.0, fresnel=0.0)


def style3d(fig, title, pres, xr, yr, zr, aspect, subtitle=None, height=600, bottom=30):
    """Shared 3D template: same palette, fonts, title and hover style as style(); camera eye ~ (1.6, -1.6, 0.9)."""
    fs = _fs(pres)
    ax = dict(showbackground=True, backgroundcolor="rgba(10,20,40,.55)", gridcolor="rgba(120,160,255,.16)",
              zerolinecolor=AXIS_LINE, linecolor=AXIS_LINE, showspikes=False,
              tickfont=dict(size=fs - 2, color=TEXT), title_font=dict(size=fs - 1, color=MUTED))
    fig.update_layout(
        title=_title(title, subtitle, fs),
        paper_bgcolor="rgba(0,0,0,0)", font=dict(family=FONT_STACK, color=TEXT, size=fs),
        height=height + (100 if pres else 0), margin=dict(l=0, r=0, t=96 + (16 if subtitle else 0), b=bottom),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1.0, bgcolor="rgba(0,0,0,0)",
                    font=dict(size=fs - 1, color=TEXT)),
        hoverlabel=dict(bgcolor="#0f1b33", bordercolor=GREEN, font=dict(family=MONO_STACK, size=fs - 1, color=TEXT)),
        uirevision="atc3d",                                   # keep the user's camera while frames play
        scene=dict(bgcolor="rgba(0,0,0,0)", aspectmode="manual", aspectratio=dict(x=aspect[0], y=aspect[1], z=aspect[2]),
                   camera=dict(eye=CAMERA_EYE, up=dict(x=0, y=0, z=1), center=dict(x=0, y=0, z=-0.05)),
                   xaxis=dict(title="East (NM)", range=list(xr), **ax),
                   yaxis=dict(title="North (NM)", range=list(yr), **ax),
                   zaxis=dict(title="Altitude (ft)", range=list(zr), tickformat=",", **ax)))
    return fig


def _knots_idx(alt, min_pts=60):
    """Indices where a piecewise-linear profile changes slope (exact shape) plus an even spread for hover."""
    n = len(alt)
    if n <= min_pts:
        return np.arange(n)
    d = np.diff(alt)
    tol = 1e-6 * max(1.0, float(np.nanmax(np.abs(alt))))
    knots = np.where(np.abs(np.diff(d)) > tol)[0] + 1
    return np.unique(np.concatenate([[0, n - 1], knots, np.linspace(0, n - 1, min_pts).astype(int)]))


def _grid_mesh(X, Y, Z):
    """Triangulate a (ny, nx) grid -> flat vertex lists and i/j/k triangle indices for go.Mesh3d."""
    ny, nx = X.shape
    idx = np.arange(ny * nx).reshape(ny, nx)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel()
    return X.ravel(), Y.ravel(), Z.ravel(), np.concatenate([a, b]), np.concatenate([b, d]), np.concatenate([c, c])


def _curtain(x, y, z, ground):
    """Vertical sheet between a 3D polyline and the ground plane (the extruded vertical profile)."""
    n = len(x)
    X = np.concatenate([x, x])
    Y = np.concatenate([np.full(n, y), np.full(n, y)])
    Z = np.concatenate([z, np.full(n, ground)])
    i = np.arange(n - 1)
    return X, Y, Z, np.concatenate([i, i + n]), np.concatenate([i + n, i + n + 1]), np.concatenate([i + 1, i + 1])


def _prism(xs, bottoms, top, y0, y1):
    """Closed slab (translucent box) between z=bottoms[x] and z=top, spanning y0..y1 -> Mesh3d arrays."""
    n = len(xs)
    X, Y, Z = [], [], []
    for x, bot in zip(xs, bottoms):
        X += [x, x, x, x]
        Y += [y0, y0, y1, y1]
        Z += [bot, top, top, bot]
    I, J, K = [], [], []
    quad = lambda p, q, r, s: (I.extend([p, p]), J.extend([q, r]), K.extend([r, s]))
    for s in range(n - 1):
        a, b = 4 * s, 4 * (s + 1)
        for e0, e1 in ((0, 1), (1, 2), (2, 3), (3, 0)):
            quad(a + e0, a + e1, b + e1, b + e0)
    for base in (0, 4 * (n - 1)):                            # end caps
        quad(base, base + 1, base + 2, base + 3)
    return np.array(X), np.array(Y), np.array(Z), I, J, K


def _mesh(x, y, z, i, j, k, color, opacity, name=None, legend=False):
    return go.Mesh3d(x=x, y=y, z=z, i=i, j=j, k=k, color=color, opacity=opacity, flatshading=True, lighting=_FLAT_LIGHT,
                     name=name, showlegend=legend, hoverinfo="skip")


def _scatter3d_line(x, y, z, color, width, name=None, dash=None, legend=True, opacity=1.0, hover=None):
    return go.Scatter3d(x=x, y=y, z=z, mode="lines", name=name, showlegend=bool(name) and legend, opacity=opacity,
                        line=dict(color=color, width=width, dash=dash or "solid"),
                        hovertemplate=hover, hoverinfo=None if hover else "skip")


def profile_3d(profiles, xcol, ground_ft=0.0, pres=False, title="3D flight profile", subtitle=None, marks=None):
    """Vertical profile(s) extruded along a straight route (East) as a 3D curtain, with a ground shadow.

    profiles: name -> DataFrame with `xcol` (NM along the route) and `alt_ft`. The first profile is drawn green,
    the second amber/dashed; tracks run parallel and are offset sideways only so that both stay visible.
    marks: list of (profile name, sample index, label) drawn as labelled points.
    """
    names = list(profiles)
    pal = [(GREEN, None, 7), (AMBER, "dash", 5)]
    xs_all = np.concatenate([profiles[n][xcol].to_numpy() for n in names])
    zs_all = np.concatenate([profiles[n]["alt_ft"].to_numpy() for n in names])
    x0, x1 = float(xs_all.min()), float(xs_all.max())
    xspan = max(x1 - x0, 1.0)
    lane = max(0.4, 0.03 * xspan)
    lanes = [0.0] if len(names) == 1 else [lane, -lane][:len(names)]
    ymax = max(1.0, lane * 2.4)
    xr = (x0 - 0.02 * xspan, x1 + 0.02 * xspan)
    zr = (min(float(zs_all.min()), ground_ft) - 0.03 * (float(zs_all.max()) - ground_ft), float(zs_all.max()) * 1.08)
    fig = go.Figure()
    # ground plane (semi-transparent) at the terrain / threshold reference
    gx = np.array([[xr[0], xr[1]], [xr[0], xr[1]]])
    gy = np.array([[-ymax, -ymax], [ymax, ymax]])
    fig.add_trace(_mesh(*_grid_mesh(gx, gy, np.full_like(gx, ground_ft)), "#1c3a6b", 0.30, "Ground reference", True))
    for n, yl, (col, dash, w) in zip(names, lanes, pal):
        df = profiles[n].iloc[_knots_idx(profiles[n]["alt_ft"].to_numpy())]
        x, z = df[xcol].to_numpy(), df["alt_ft"].to_numpy()
        fig.add_trace(_mesh(*_curtain(x, yl, z, ground_ft), col, 0.12))                       # extruded sheet
        fig.add_trace(_scatter3d_line(x, np.full_like(x, yl), np.full_like(x, ground_ft), "#0a1020", 5, opacity=0.55))   # shadow
        fig.add_trace(_scatter3d_line(x, np.full_like(x, yl), z, col, w * 3, opacity=0.18))   # glow
        fig.add_trace(_scatter3d_line(x, np.full_like(x, yl), z, col, w, n, dash,
                                      hover=n + "<br>%{x:.1f} NM east, %{z:,.0f} ft<extra></extra>"))
        for k, (xs_, ys_) in enumerate(flat_segments(profiles[n], xcol)):                    # level-offs
            fig.add_trace(_scatter3d_line(xs_, np.full_like(xs_, yl), ys_, RED, 10, "ATC level-off" if k == 0 else None,
                                          hover="Level at %{z:,.0f} ft<extra></extra>"))
    for n, k, label in (marks or []):
        df = profiles[n]
        yl = lanes[names.index(n)]
        col = pal[names.index(n)][0]
        fig.add_trace(go.Scatter3d(x=[float(df[xcol].iloc[k])], y=[yl], z=[float(df["alt_ft"].iloc[k])], mode="markers+text",
                                   text=[label], textposition="top center", textfont=dict(color=col, size=_fs(pres)),
                                   marker=dict(size=7, color=col, symbol="diamond", line=dict(color="#fff", width=1)),
                                   showlegend=False, hoverinfo="skip"))
    zspan = max(zr[1] - zr[0], 1.0)
    zr_ratio = 0.46 if pres else 0.42
    aspect = (1.0, float(np.clip(2 * ymax / xspan, 0.22, 0.5)), zr_ratio)
    exag = zr_ratio * xspan / (zspan / 6076.12)
    sub = (subtitle + " · " if subtitle else "") + f"Altitude scale exaggerated about {exag:.0f}x; parallel tracks are offset sideways for clarity"
    return style3d(fig, title, pres, xr, (-ymax, ymax), zr, aspect, subtitle=sub)


def cdfa_3d(cdfa, dd, g, faf_alt, thr_elev, mda, terrain_fn, zones, pres=False):
    """Terrain ridge (Mesh3d) with the CDFA and dive-and-drive paths, an approach funnel and the CFIT risk slab.

    X = distance to the threshold (the approach comes from the east), Y = lateral, Z = altitude.
    The ridge is the same terrain_fn as the 2D chart, extruded across the track (educational terrain model).
    """
    d_faf = float(g["d_faf"])
    W = max(1.6, 0.22 * d_faf)
    xs = np.linspace(-0.6, d_faf + 1.0, 160)
    ter = np.asarray(terrain_fn(xs), float)
    fig = go.Figure()
    # terrain surface
    ys = np.linspace(-W, W, 2)
    X, Y = np.meshgrid(xs, ys)
    Z = np.tile(ter, (2, 1))
    tx, ty, tz, ti, tj, tk = _grid_mesh(X, Y, Z)
    cmax = max(float(ter.max()), float(ter.min()) + 1.0)
    fig.add_trace(go.Mesh3d(x=tx, y=ty, z=tz, i=ti, j=tj, k=tk, intensity=tz, cmin=float(ter.min()), cmax=cmax,
                            colorscale=[[0, "#0d1b33"], [0.5, "#2b4570"], [1, "#9ab0d4"]], showscale=False, name="Terrain",
                            showlegend=True, opacity=1.0, flatshading=True, hoverinfo="skip",
                            lighting=dict(ambient=0.7, diffuse=0.6, specular=0.05, roughness=0.9)))
    # runway strip
    rx, ry = np.array([[-0.5, 0.0], [-0.5, 0.0]]), np.array([[-0.09, -0.09], [0.09, 0.09]])
    fig.add_trace(_mesh(*_grid_mesh(rx, ry, np.full_like(rx, thr_elev + 6.0)), "#d6e4ff", 1.0, "Runway", False))
    # approach funnel: sloped ribbon on the CDFA path, narrowing toward the threshold
    fx = np.linspace(d_faf, 0.0, 40)
    fz = thr_elev + fx * g["ft_nm"]
    hw = 0.30 + 0.55 * fx / max(d_faf, 1e-6)
    FX, FY = np.vstack([fx, fx]), np.vstack([-hw, hw])
    fig.add_trace(_mesh(*_grid_mesh(FX, FY, np.vstack([fz, fz])), GREEN, 0.10, "Approach funnel", True))
    for sgn in (-1, 1):
        fig.add_trace(_scatter3d_line(fx, sgn * hw, fz, _rgba(GREEN, 0.55), 2))
    # CFIT risk slab between the MDA and the terrain
    for k, (za, zb) in enumerate(zones):
        lo, hi = min(za, zb), max(za, zb)
        sx = np.linspace(lo, hi, max(3, int((hi - lo) / 0.05) + 1))
        bot = np.minimum(np.asarray(terrain_fn(sx), float), mda)
        fig.add_trace(_mesh(*_prism(sx, bot, mda, -0.5, 0.5), RED, 0.38, "CFIT risk zone", k == 0))
    # paths (slightly offset sideways so both stay visible) and the ground track on the terrain
    lane = 0.2
    d1 = dd.iloc[_knots_idx(dd["alt_ft"].to_numpy())]
    above = cdfa[cdfa.alt_ft >= g["dda"]]
    below = cdfa[cdfa.alt_ft <= g["dda"]]
    a1, b1 = above.iloc[_knots_idx(above["alt_ft"].to_numpy())], below.iloc[_knots_idx(below["alt_ft"].to_numpy())]
    gx_ = np.linspace(d_faf, 0.0, 120)
    fig.add_trace(_scatter3d_line(gx_, np.zeros_like(gx_), np.asarray(terrain_fn(gx_), float) + 8.0, "rgba(255,255,255,.40)", 3, "Ground track"))
    fig.add_trace(_scatter3d_line(d1["to_go_nm"], np.full(len(d1), -lane), d1["alt_ft"], AMBER, 6, "Dive and drive", "dash",
                                  hover="Dive and drive<br>%{x:.1f} NM, %{z:,.0f} ft<extra></extra>"))
    fig.add_trace(_scatter3d_line(a1["to_go_nm"], np.full(len(a1), lane), a1["alt_ft"], GREEN, 20, opacity=0.16))
    fig.add_trace(_scatter3d_line(a1["to_go_nm"], np.full(len(a1), lane), a1["alt_ft"], GREEN, 7, "CDFA (constant VDA)",
                                  hover="CDFA<br>%{x:.1f} NM, %{z:,.0f} ft<extra></extra>"))
    fig.add_trace(_scatter3d_line(b1["to_go_nm"], np.full(len(b1), lane), b1["alt_ft"], GREEN, 4, "Below DDA (visual segment)", "dot"))
    zr = (max(0.0, thr_elev - 200.0), faf_alt * 1.1 + 100.0)
    xspan = d_faf + 1.7
    aspect = (1.0, float(np.clip(2 * W / xspan, 0.25, 0.55)), 0.42 if not pres else 0.46)
    exag = aspect[2] * xspan / ((zr[1] - zr[0]) / 6076.12)
    sub = (f"Terrain ridge extruded across the track; altitude scale exaggerated about {exag:.0f}x; "
           "the two paths are offset sideways for clarity")
    return style3d(fig, "CDFA in 3D: terrain, approach funnel and CFIT risk zone", pres, (-0.7, d_faf + 1.1), (-W, W), zr, aspect, subtitle=sub, height=620)


def traffic_3d(t, tracks, pairs, min_h, min_v, pres=False, extra_points=None, ghost=None,
               title="All aircraft in 3D", n_frames=60):
    """One 3D line per aircraft (same colours as traffic_figure) plus animated 3D markers.

    Uses the same frames / attach_animation contract as traffic_figure (redraw=True because gl3d cannot be patched in place).
    """
    names = list(tracks)
    colors = {n: AIRCRAFT_COLORS[i % len(AIRCRAFT_COLORS)] for i, n in enumerate(names)}
    fig = go.Figure()
    amax = float(np.nanmax([np.nanmax(tracks[n][2]) for n in names]))
    for n in names:                                                             # trajectories
        x, y, z = tracks[n]
        fig.add_trace(go.Scatter3d(x=x, y=y, z=z, mode="lines", name=n, legendgroup=n, customdata=t,
                                   line=dict(color=colors[n], width=6),
                                   hovertemplate=n + "<br>t = %{customdata:.1f} min<br>%{x:.1f} E, %{y:.1f} N, %{z:,.0f} ft<extra></extra>"))
    for n in names:                                                             # ground shadow
        x, y, _ = tracks[n]
        fig.add_trace(go.Scatter3d(x=x, y=y, z=np.where(np.isfinite(x), 0.0, np.nan), mode="lines", showlegend=False,
                                   hoverinfo="skip", line=dict(color="rgba(142,163,199,.35)", width=3)))
    for n, alt in (ghost or {}).items():                                        # profile without the level-off
        x, y, _ = tracks[n]
        fig.add_trace(go.Scatter3d(x=x, y=y, z=alt, mode="lines", name=f"{n} without level-off",
                                   line=dict(color=MUTED, width=4, dash="dash"),
                                   hovertemplate="Original profile<br>%{z:,.0f} ft<extra></extra>"))
    for (px, py, label) in (extra_points or []):                                # crossing point with a vertical pole
        fig.add_trace(go.Scatter3d(x=[px, px], y=[py, py], z=[0, amax * 1.05], mode="lines", showlegend=False, hoverinfo="skip",
                                   line=dict(color=MUTED, width=2, dash="dot")))
        fig.add_trace(go.Scatter3d(x=[px], y=[py], z=[0], mode="markers+text", text=[label], textposition="bottom center",
                                   textfont=dict(color=MUTED), showlegend=False, hoverinfo="skip",
                                   marker=dict(size=5, color=MUTED, symbol="x")))
    conflict_pairs = [p for p, (_, _, viol) in pairs.items() if viol.any()]
    n_static = len(fig.data)
    in_viol = _in_violation(names, pairs, len(t))
    msize = 11 if pres else 8

    def frame_traces(i):
        out = []
        for n in names:                                                         # 3D markers
            x, y, z = tracks[n]
            c = RED if in_viol[n][i] else colors[n]
            out.append(go.Scatter3d(x=[x[i]], y=[y[i]], z=[z[i]], mode="markers+text", text=[n if np.isfinite(x[i]) else ""],
                                    textposition="top center", textfont=dict(color=c, size=_fs(pres)), showlegend=False, hoverinfo="skip",
                                    marker=dict(size=msize, color=c, symbol="circle", line=dict(color="#ffffff", width=2))))
        for n in names:                                                         # drop lines to the ground
            x, y, z = tracks[n]
            out.append(go.Scatter3d(x=[x[i], x[i]], y=[y[i], y[i]], z=[z[i], 0.0], mode="lines", showlegend=False, hoverinfo="skip",
                                    line=dict(color=_rgba(colors[n], 0.45), width=2)))
        for p in conflict_pairs:                                                # separation links
            (a, b), (h, v, viol) = p, pairs[p]
            if viol[i]:
                out.append(go.Scatter3d(x=[tracks[a][0][i], tracks[b][0][i]], y=[tracks[a][1][i], tracks[b][1][i]],
                                        z=[tracks[a][2][i], tracks[b][2][i]], mode="lines+text",
                                        text=["", f"H {h[i]:.1f} NM / V {v[i]:,.0f} ft"], textposition="top center",
                                        textfont=dict(color=RED, size=_fs(pres)), line=dict(color=RED, width=7),
                                        showlegend=False, hoverinfo="skip"))
            else:
                out.append(go.Scatter3d(x=[None, None], y=[None, None], z=[None, None], mode="lines", showlegend=False, hoverinfo="skip"))
        return out

    idx = np.unique(np.linspace(0, len(t) - 1, n_frames).astype(int))
    frames = [frame_traces(i) for i in idx]
    labels = [f"{t[i]:.1f} min" for i in idx]
    fig.add_traces(frames[0])
    allx = np.concatenate([tracks[n][0][np.isfinite(tracks[n][0])] for n in names] + [np.array([p[0] for p in (extra_points or [])])])
    ally = np.concatenate([tracks[n][1][np.isfinite(tracks[n][1])] for n in names] + [np.array([p[1] for p in (extra_points or [])])])
    cx, cy = (allx.min() + allx.max()) / 2, (ally.min() + ally.max()) / 2
    half = max(allx.max() - allx.min(), ally.max() - ally.min(), 10.0) / 2 * 1.12
    zr_ratio = 0.5 if pres else 0.45
    exag = zr_ratio * 2 * half / (amax * 1.1 / 6076.12)
    style3d(fig, title, pres, (cx - half, cx + half), (cy - half, cy + half), (0, amax * 1.1), (1.0, 1.0, zr_ratio),
            subtitle=f"Drop lines show height above the ground; altitude scale exaggerated about {exag:.0f}x", height=640, bottom=150)
    return attach_animation(fig, n_static, frames, labels, 90, pres, redraw=True)


def trajectory_3d(df_or_states, *, kind=None, t=None, pairs=None, min_h=3.0, min_v=1000.0, xcol="dist_nm", ground_ft=0.0,
                  pres=False, title=None, subtitle=None, marks=None, extra_points=None, ghost=None, **cdfa_kw):
    """Single entry point for every 3D view (X = East NM, Y = North NM, Z = altitude ft).

    - DataFrame or {name: DataFrame}  -> kind "profile": CCO / CDO vertical profile(s) as an extruded 3D curtain.
    - {name: (x, y, alt)} + t, pairs  -> kind "traffic": SID/STAR and multi-aircraft, animated 3D markers.
    - kind="cdfa" with {"cdfa": df, "dd": df} + g, faf_alt, thr_elev, mda, terrain_fn, zones -> terrain + funnel view.
    """
    if kind is None:
        if isinstance(df_or_states, pd.DataFrame) or (isinstance(df_or_states, dict) and
                                                      all(isinstance(v, pd.DataFrame) for v in df_or_states.values())):
            kind = "profile"
        elif isinstance(df_or_states, dict):
            kind = "traffic"
        else:
            raise TypeError("trajectory_3d expects a DataFrame, a dict of DataFrames or a dict of (x, y, alt) tracks.")
    if kind == "profile":
        profiles = {"Profile": df_or_states} if isinstance(df_or_states, pd.DataFrame) else df_or_states
        return profile_3d(profiles, xcol, ground_ft, pres, title or "3D flight profile", subtitle, marks)
    if kind == "traffic":
        if t is None or pairs is None:
            raise ValueError("trajectory_3d(kind='traffic') needs t= and pairs=.")
        return traffic_3d(t, df_or_states, pairs, min_h, min_v, pres, extra_points, ghost, title or "All aircraft in 3D")
    if kind == "cdfa":
        return cdfa_3d(df_or_states["cdfa"], df_or_states["dd"], pres=pres, **cdfa_kw)
    raise ValueError(f"trajectory_3d: unknown kind {kind!r}.")


# ----------------------------------------------------------------------------
# Home / comparison
# ----------------------------------------------------------------------------
def concept_map(pres, compact: bool = False):
    """Schematic flight profile showing where CCO, CDO and CDFA sit, with CNS and ATM underneath.

    compact=True: profile only, no CNS/ATM bands, no title or legend, transparent so it blends into the home hero panel.
    """
    fig = go.Figure()
    phases = [
        ("CCO: takeoff to Top of Climb", [0, 24], [8, 68], GREEN),
        ("Cruise", [24, 62], [68, 68], MUTED),
        ("CDO: ToD to FAF", [62, 88], [68, 22], CYAN),
        ("CDFA: FAF to threshold / DDA", [88, 100], [22, 4], AMBER),
    ]
    for name, xs, ys, col in phases:
        _glow_line(fig, xs, ys, col, 6 if col != MUTED else 3)
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name=name, line=dict(color=col, width=6 if col != MUTED else 3),
                                 hoverinfo="name"))
    for x, y, txt, col, anchor in ((8, 46, "CCO", GREEN, "right"), (75, 52, "CDO", CYAN, "left"), (95, 22, "CDFA", AMBER, "left")):
        fig.add_annotation(x=x, y=y, text=f"<b>{txt}</b>", showarrow=False, xanchor=anchor, font=dict(color=col, size=_fs(pres) + 4))
    if compact:
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False, height=250,
                          margin=dict(l=10, r=10, t=10, b=10), font=dict(family=FONT_STACK, color=TEXT, size=_fs(pres)),
                          hoverlabel=dict(bgcolor="#0f1b33", bordercolor=GREEN, font=dict(family=MONO_STACK, color=TEXT)))
        fig.update_xaxes(visible=False, range=[-2, 102], showgrid=False)
        fig.update_yaxes(visible=False, range=[-4, 82], showgrid=False)
        return fig
    fig.add_shape(type="rect", x0=0, x1=100, y0=-22, y1=-8, fillcolor="rgba(56,189,248,.12)", line=dict(color=CYAN, width=1))
    fig.add_annotation(x=50, y=-15, showarrow=False, font=dict(color=CYAN, size=_fs(pres)),
                       text="CNS: Communication (CPDLC) + Navigation (PBN, VNAV) + Surveillance (ADS-B, radar)")
    fig.add_shape(type="rect", x0=0, x1=100, y0=-42, y1=-28, fillcolor="rgba(57,255,136,.10)", line=dict(color=GREEN, width=1))
    fig.add_annotation(x=50, y=-35, showarrow=False, font=dict(color=GREEN, size=_fs(pres)),
                       text="ATM: Trajectory-Based Operations + AMAN / DMAN + cross-sector coordination")
    style(fig, "Where each technique sits (schematic, not to scale)", pres, height=430, bottom=30)
    fig.update_xaxes(visible=False, range=[-2, 102], showgrid=False)
    fig.update_yaxes(visible=False, range=[-46, 78], showgrid=False)
    fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, xanchor="left"))
    return fig


BENEFIT_DIMS = ["Fuel and CO2 savings", "Noise mitigation", "Workload reduction", "CFIT risk elimination",
                "Predictable profile for ATC"]
BENEFIT_CITED = {   # 1 = explicitly cited in the guide for that operation, 0 = not cited
    "CCO": [1, 1, 1, 0, 0],
    "CDO": [1, 1, 1, 0, 0],
    "CDFA": [0, 0, 1, 1, 1],
}
_CMP_COLORS = {"CCO": GREEN, "CDO": CYAN, "CDFA": AMBER}


def comparison_figure(kind: str, pres: bool):
    fig = go.Figure()
    for op, vals in BENEFIT_CITED.items():
        col = _CMP_COLORS[op]
        if kind == "Radar":
            fig.add_trace(go.Scatterpolar(r=vals + vals[:1], theta=BENEFIT_DIMS + BENEFIT_DIMS[:1], name=op, fill="toself",
                                          line=dict(color=col, width=3), opacity=0.55))
        else:
            fig.add_trace(go.Bar(x=BENEFIT_DIMS, y=vals, name=op, marker_color=col))
    style(fig, "Benefits explicitly cited in the guide (1 = cited, 0 = not cited)", pres, height=500, bottom=60,
          bg=(kind != "Radar"))
    if kind == "Radar":
        fig.update_layout(polar=dict(bgcolor="#0c1424", radialaxis=dict(range=[0, 1], tickvals=[0, 1], gridcolor=GRID, tickfont=dict(size=_fs(pres))),
                                     angularaxis=dict(gridcolor=GRID, tickfont=dict(size=_fs(pres)))))
    else:
        fig.update_layout(barmode="group")
        fig.update_yaxes(title="Cited in guide (1 = yes)", range=[0, 1.2], tickvals=[0, 1])
        fig.update_xaxes(title="Benefit dimension")
    return fig