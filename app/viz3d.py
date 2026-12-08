"""Interactive, auto-rotating 3-D models (Plotly WebGL inside a self-contained HTML block).

Model A - Load-pressure trajectory: x = 7-day mean total load, y = 14-day mean net intake, z = time.
Model B - Inflow-outflow-census cloud: x = transfers into HHS/day, y = discharges/day, z = HHS census (weekly means).
Both are drawn only from reported data; no value is invented."""
import os
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from app.theme import INK, TEAL, NAVY, CORAL, AMBER, SEA, GRID

STATE_COLORS = {"strain": AMBER, "relief": SEA, "normal": NAVY, "n/a": "#999999"}
TIME_SCALE = [[0, NAVY], [0.5, TEAL], [1, AMBER]]
DIVERGING = [[0, SEA], [0.5, "#EEF2F3"], [1, AMBER]]


def _scene(xt, yt, zt, zticks=None):
    ax = dict(showbackground=True, backgroundcolor="#EAF1F3", gridcolor=GRID, zerolinecolor="#9FB3B9", color=INK)
    z = dict(ax, title=zt)
    if zticks:
        z.update(tickmode="array", tickvals=zticks[0], ticktext=zticks[1])
    return dict(xaxis=dict(ax, title=xt), yaxis=dict(ax, title=yt), zaxis=z, aspectmode="manual",
                aspectratio=dict(x=1.15, y=1, z=0.95), camera=dict(eye=dict(x=1.7, y=1.7, z=0.9)))


def _plane(p0, p1, p2, p3, color, name):
    xs, ys, zs = zip(p0, p1, p2, p3)
    return go.Mesh3d(x=xs, y=ys, z=zs, i=[0, 0], j=[1, 2], k=[2, 3], color=color, opacity=0.14,
                     hoverinfo="skip", name=name, showlegend=True, flatshading=True)


def _color_traces(fig, df, x, y, z, hover, color_by, size=3.5):
    """Adds marker traces coloured by Time / Net intake / State."""
    if color_by == "Strain state":
        for s, c in STATE_COLORS.items():
            m = (df["state"] == s).to_numpy()
            if m.any():
                fig.add_trace(go.Scatter3d(x=x[m], y=y[m], z=z[m], mode="markers", name=s, text=np.array(hover)[m],
                                           hovertemplate="%{text}<extra></extra>", marker=dict(size=size, color=c)))
        return
    if color_by == "Net intake":
        cv, scale, title, extra = df["net"].to_numpy(), DIVERGING, "Net intake", dict(cmid=0)
    else:
        cv, scale, title, extra = df["day"].to_numpy(), TIME_SCALE, "Days since start", {}
    fig.add_trace(go.Scatter3d(x=x, y=y, z=z, mode="markers", name="Observations", text=hover,
                               hovertemplate="%{text}<extra></extra>",
                               marker=dict(size=size, color=cv, colorscale=scale, showscale=True,
                                           colorbar=dict(title=title, thickness=12, len=0.6), **extra)))


def trajectory_fig(t, strain_level, color_by="Time", height=560):
    """t: output of logic.trajectory(). Returns None if too few points."""
    if len(t) < 10:
        return None
    x, y, z = t["load"].to_numpy(), t["pressure"].to_numpy(), t["day"].to_numpy()
    hover = [f"{i:%d %b %Y}<br>Load (7-day mean): {a:,.0f}<br>Net intake (14-day mean): {b:+.1f}/day<br>State: {s}"
             for i, a, b, s in zip(t.index, x, y, t["state"])]
    fig = go.Figure()
    fig.add_trace(go.Scatter3d(x=x, y=y, z=z, mode="lines", line=dict(color="rgba(16,36,43,0.35)", width=2),
                               hoverinfo="skip", showlegend=False))
    _color_traces(fig, t.assign(net=y), x, y, z, hover, color_by)
    zmax, ymin, ymax, xmin, xmax = z.max(), min(y.min(), -1), max(y.max(), 1), x.min(), x.max()
    fig.add_trace(_plane((xmin, 0, 0), (xmax, 0, 0), (xmax, 0, zmax), (xmin, 0, zmax), SEA, "Net intake = 0 (balance)"))
    if xmin < strain_level < xmax:
        fig.add_trace(_plane((strain_level, ymin, 0), (strain_level, ymax, 0), (strain_level, ymax, zmax),
                             (strain_level, ymin, zmax), AMBER, f"Strain level ({strain_level:,.0f})"))
    fig.add_trace(go.Scatter3d(x=[x[0], x[-1]], y=[y[0], y[-1]], z=[z[0], z[-1]], mode="markers+text",
                               text=[f"Start {t.index[0]:%b %Y}", f"Latest {t.index[-1]:%b %Y}"], textposition="top center",
                               marker=dict(size=7, color=[INK, CORAL], symbol="diamond"), showlegend=False,
                               hoverinfo="skip"))
    ticks = pd.date_range(t.index[0], t.index[-1], periods=5)
    zt = ([int((d - t.index[0]).days) for d in ticks], [f"{d:%b %Y}" for d in ticks])
    fig.update_layout(scene=_scene("Total load (7-day mean)", "Net intake (14-day mean, children/day)", "Time", zt),
                      height=height, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", y=0.02, x=0.0), font=dict(family="IBM Plex Sans, sans-serif", color=INK))
    return fig


def cloud_fig(w, color_by="Time", height=560):
    """w: output of logic.weekly_cloud()."""
    if len(w) < 8:
        return None
    x, y, z = w["transferred"].to_numpy(), w["discharged"].to_numpy(), w["hhs"].to_numpy()
    hover = [f"Week ending {i:%d %b %Y}<br>Transfers into HHS: {a:.1f}/day<br>Discharges: {b:.1f}/day<br>"
             f"Net: {a - b:+.1f}/day<br>HHS census: {c:,.0f}" for i, a, b, c in zip(w.index, x, y, z)]
    fig = go.Figure()
    _color_traces(fig, w, x, y, z, hover, color_by, size=4.5)
    lo, hi, zmin, zmax = min(x.min(), y.min()), max(x.max(), y.max()), z.min(), z.max()
    fig.add_trace(_plane((lo, lo, zmin), (hi, hi, zmin), (hi, hi, zmax), (lo, lo, zmax), SEA,
                         "Balance plane (transfers = discharges)"))
    fig.update_layout(scene=_scene("Transfers into HHS (children/day)", "Discharges (children/day)", "HHS census (children)"),
                      height=height, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", y=0.02, x=0.0), font=dict(family="IBM Plex Sans, sans-serif", color=INK))
    return fig


_JS = """
(function(){
  var gd=document.getElementById('{plot_id}'), S=__CFG__;
  var st={on:S.on,speed:S.speed,ang:Math.atan2(S.ey,S.ex),r:Math.hypot(S.ex,S.ey),z:S.ez,drag:false,t:performance.now(),acc:0};
  var btn=document.getElementById('tm-rot');
  function label(){ if(btn){ btn.textContent = st.on ? 'Pause rotation' : 'Start rotation'; } }
  function eye(){ return {x:st.r*Math.cos(st.ang), y:st.r*Math.sin(st.ang), z:st.z}; }
  function apply(){ Plotly.relayout(gd, {'scene.camera.eye': eye()}); }
  function sync(){ var c=(gd.layout.scene||{}).camera; if(c&&c.eye){ st.ang=Math.atan2(c.eye.y,c.eye.x); st.r=Math.hypot(c.eye.x,c.eye.y); st.z=c.eye.z; } }
  function tick(t){
    var dt=Math.min((t-st.t)/1000,0.1); st.t=t; st.acc+=dt;
    if(st.on && !st.drag && st.acc>0.033){ st.ang += st.speed*Math.PI/180*st.acc; st.acc=0; apply(); }
    requestAnimationFrame(tick);
  }
  gd.addEventListener('mousedown', function(){ st.drag=true; });
  gd.addEventListener('touchstart', function(){ st.drag=true; });
  window.addEventListener('mouseup', function(){ if(st.drag){ st.drag=false; setTimeout(sync,60); } });
  window.addEventListener('touchend', function(){ if(st.drag){ st.drag=false; setTimeout(sync,60); } });
  window.TM = {
    toggle:function(){ st.on=!st.on; label(); },
    speed:function(v){ st.speed=+v; },
    preset:function(n){
      if(n==='iso'){ st.ang=Math.PI/4; st.r=2.4; st.z=0.9; }
      if(n==='front'){ st.ang=-Math.PI/2; st.r=2.6; st.z=0.25; }
      if(n==='side'){ st.ang=0; st.r=2.6; st.z=0.25; }
      if(n==='top'){ st.ang=-Math.PI/2; st.r=0.02; st.z=2.8; }
      apply();
    }
  };
  label(); requestAnimationFrame(tick);
})();
"""

_PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
body{margin:0;background:transparent;font-family:'IBM Plex Sans',system-ui,sans-serif;color:#10242B}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:6px 2px 8px;font-size:13px}
.bar button{border:1px solid #9FB3B9;background:#fff;border-radius:5px;padding:5px 10px;cursor:pointer;font:inherit}
.bar button:hover{background:#E3ECEE} .bar label{display:flex;gap:6px;align-items:center}
.hint{color:#587079;margin-left:auto}
</style></head><body>
<div class="bar"><button id="tm-rot" onclick="TM.toggle()">Pause rotation</button>
<label>Speed <input type="range" min="0" max="40" value="__SPEED__" oninput="TM.speed(this.value)"></label>
<span>View:</span><button onclick="TM.preset('iso')">Isometric</button><button onclick="TM.preset('front')">Front</button>
<button onclick="TM.preset('side')">Side</button><button onclick="TM.preset('top')">Top</button>
<span class="hint">Drag to rotate · scroll to zoom · hover for values</span></div>
__PLOT__</body></html>"""


def rotating_html(fig, autorotate=True, speed=12):
    """Self-contained HTML (plotly.js inlined unless TIDEMARK_PLOTLY_CDN=1) with auto-rotation controls."""
    e = fig.layout.scene.camera.eye
    cfg = {"on": bool(autorotate), "speed": float(speed), "ex": float(e.x), "ey": float(e.y), "ez": float(e.z)}
    import json
    js = _JS.replace("__CFG__", json.dumps(cfg))
    plot = fig.to_html(full_html=False, include_plotlyjs="cdn" if os.getenv("TIDEMARK_PLOTLY_CDN") == "1" else True,
                       post_script=js, config={"displaylogo": False, "responsive": True})
    return _PAGE.replace("__SPEED__", str(int(speed))).replace("__PLOT__", plot)