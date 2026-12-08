"""Look & feel: palette, CSS, KPI cards, Streamlit-version-safe wrappers."""
import contextlib
import html
import streamlit as st

INK, TEAL, NAVY, CORAL, AMBER, SEA, MUTED, GRID = "#10242B", "#0E7C86", "#1F4E79", "#C2512F", "#B8651B", "#2F7D5B", "#587079", "#D5E0E3"
TIER_COLORS = {"Normal": SEA, "Watch": "#8A7A1B", "Alert": AMBER, "Surge": CORAL}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Newsreader:opsz,wght@6..72,500;6..72,700&family=IBM+Plex+Sans:wght@400;500;600&display=swap');
html, body, [class*="css"], .stMarkdown { font-family: 'IBM Plex Sans', system-ui, sans-serif; }
h1, h2, h3 { font-family: 'Newsreader', Georgia, serif !important; letter-spacing: -0.01em; color: #10242B; }
.block-container { padding-top: 1.2rem; max-width: 1480px; }
header[data-testid="stHeader"] { background: transparent; }

/* ---------- sidebar: dark panel, light text everywhere EXCEPT buttons (pills keep Streamlit's own readable colours) ---------- */
section[data-testid="stSidebar"] { background: linear-gradient(180deg, #0A1D24 0%, #11323D 100%); border-right: 0; }
section[data-testid="stSidebar"] div[data-testid="stSidebarUserContent"] { padding-top: .4rem; }
section[data-testid="stSidebar"] *:not(button):not(button *):not(input):not(.brand):not(.brand *):not(.sec) { color: #E3EEF0; }
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"], section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] * { color: #9DBBC3 !important; }
section[data-testid="stSidebar"] input { color: #10242B !important; }
section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] button, section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] button *,
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] *, button[data-testid="stExpandSidebarButton"] * { color: #E3EEF0 !important; }
section[data-testid="stSidebar"] hr { border-color: rgba(255,255,255,.14); }
.brand { display:flex; align-items:center; gap:10px; margin: 4px 0 4px; }
.brand .mark { width:38px; height:38px; border-radius:10px; background:linear-gradient(135deg,#0E7C86,#1F4E79); display:flex; align-items:center; justify-content:center; }
.brand .name { font-family:'Newsreader',Georgia,serif; font-size:1.55rem; font-weight:700; color:#fff; line-height:1; }
.brand .tag { font-size:.7rem; color:#9FCFD5; letter-spacing:.06em; text-transform:uppercase; margin-top:3px; }
.sec { font-size:.72rem; letter-spacing:.12em; text-transform:uppercase; color:#7FD0D8; margin:18px 0 6px; font-weight:700; }

/* ---------- hero ---------- */
.hero2 { display:flex; justify-content:space-between; align-items:center; gap:18px; flex-wrap:wrap; padding:20px 24px; border-radius:12px;
  background: radial-gradient(1200px 300px at 85% -40%, rgba(14,124,134,.55), transparent), linear-gradient(120deg,#0A1D24,#15404D); }
.hero2 .eyebrow { color:#8FD0D6; font-size:.75rem; letter-spacing:.14em; text-transform:uppercase; font-weight:600; }
.hero2 h1 { margin:2px 0 4px; font-size:2.05rem; line-height:1.1; color:#fff !important; }
.hero2 .sub { color:#B7D0D5; font-size:.9rem; }
.hero2 .right { text-align:right; } .hero2 .asof { color:#B7D0D5; font-size:.8rem; margin-top:6px; }
.badge { display:inline-flex; align-items:center; gap:8px; padding:8px 18px; border-radius:999px; color:#fff; font-weight:600; font-size:.95rem; box-shadow:0 2px 10px rgba(0,0,0,.25); }
.badge .dot { width:9px; height:9px; border-radius:50%; background:#fff; box-shadow:0 0 0 4px rgba(255,255,255,.25); animation:pulse 2s infinite; }
@keyframes pulse { 50% { box-shadow:0 0 0 7px rgba(255,255,255,0); } }
.statusline { background:#fff; border:1px solid #D5E0E3; border-left:4px solid #0E7C86; border-radius:6px; padding:9px 14px; margin:12px 0; color:#35525B; font-size:.9rem; }

/* ---------- KPI + insight cards ---------- */
.kpis { display:grid; grid-template-columns: repeat(5, minmax(0,1fr)); gap:12px; margin: 4px 0 14px; }
@media (max-width: 1250px) { .kpis { grid-template-columns: repeat(3, minmax(0,1fr)); } }
@media (max-width: 800px)  { .kpis { grid-template-columns: repeat(2, minmax(0,1fr)); } }
.kpi { background:#fff; border:1px solid #D5E0E3; border-radius:10px; padding:12px 14px 8px; box-shadow:0 1px 2px rgba(16,36,43,.05); transition:transform .15s, box-shadow .15s; }
.kpi:hover { transform: translateY(-2px); box-shadow:0 6px 16px rgba(16,36,43,.10); }
.kpi .l { font-size:.72rem; text-transform:uppercase; letter-spacing:.07em; color:#587079; font-weight:600; }
.kpi .v { font-family:'Newsreader',Georgia,serif; font-size:2.05rem; font-weight:700; color:#10242B; line-height:1.15; }
.kpi .s { font-size:.78rem; color:#587079; min-height:1.1em; }
.kpi .spark { margin-top:4px; display:block; }
.chip { display:inline-block; margin-top:4px; font-size:.72rem; padding:2px 8px; border-radius:999px; font-weight:600; }
.chip.good { background:#E1F0E8; color:#1F6B47; } .chip.bad { background:#F8E4DB; color:#9A3F1F; } .chip.flat { background:#E6ECEE; color:#587079; }
.insights { display:grid; grid-template-columns: repeat(auto-fit, minmax(250px,1fr)); gap:12px; margin: 2px 0 16px; }
.ins { background:#fff; border:1px solid #D5E0E3; border-left:4px solid #0E7C86; border-radius:8px; padding:10px 14px; }
.ins b { display:block; font-size:.72rem; text-transform:uppercase; letter-spacing:.07em; color:#0E7C86; margin-bottom:3px; }
.ins span { font-size:.88rem; color:#23404A; }
.note { color:#587079; font-size:.86rem; }

/* ---------- tabs, cards, buttons ---------- */
div[data-baseweb="tab-list"] { gap: 6px; border-bottom: 1px solid #D5E0E3; }
button[data-baseweb="tab"] { font-weight:600; padding: 10px 16px; border-radius: 8px 8px 0 0; }
button[data-baseweb="tab"][aria-selected="true"] { background:#fff; color:#0E7C86; }
div[data-testid="stVerticalBlockBorderWrapper"] { border-color:#D5E0E3; border-radius:10px; background:#fff; box-shadow:0 1px 2px rgba(16,36,43,.05); }
div[data-testid="stMetric"] { background:#fff; border:1px solid #D5E0E3; border-radius:8px; padding:10px 14px; }
.stButton > button, .stDownloadButton > button { border-radius:8px; border:1px solid #0E7C86; background:#0E7C86; color:#fff; font-weight:600; }
.stButton > button:hover, .stDownloadButton > button:hover { background:#0B636B; border-color:#0B636B; color:#fff; }
</style>
"""

LOGO = ('<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round">'
        '<path d="M2 9c2.5-3 5-3 7.5 0s5 3 7.5 0 3-2 5-1"/><path d="M2 15c2.5-3 5-3 7.5 0s5 3 7.5 0 3-2 5-1"/></svg>')


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def brand():
    st.markdown(f'<div class="brand"><div class="mark">{LOGO}</div><div><div class="name">Tidemark</div>'
                f'<div class="tag">UAC care-load analytics</div></div></div>', unsafe_allow_html=True)


def section(label):
    st.markdown(f'<div class="sec">{html.escape(label)}</div>', unsafe_allow_html=True)


def choose(label, options, default, kind="pills", **kw):
    """Pill / segmented buttons where the Streamlit version has them, radio otherwise."""
    if kind == "pills" and hasattr(st, "pills"):
        v = st.pills(label, options, selection_mode="single", default=default, label_visibility="collapsed", **kw)
    elif hasattr(st, "segmented_control"):
        v = st.segmented_control(label, options, default=default, label_visibility="collapsed", **kw)
    else:
        v = st.radio(label, options, index=options.index(default), label_visibility="collapsed", horizontal=(kind != "pills"))
    return v or default


def delta_chip(cur, prev, good="down", pct=False, fmt="{:+.2f}"):
    if cur is None or prev is None:
        return ""
    diff = cur - prev
    if pct:
        if not prev:
            return ""
        diff = 100 * diff / abs(prev)
    if abs(diff) < 1e-9:
        cls, arrow = "flat", "■"
    else:
        cls = "good" if ((diff < 0) == (good == "down")) else "bad"
        arrow = "▲" if diff > 0 else "▼"
    txt = f"{diff:+.1f}%" if pct else fmt.format(diff)
    return f'<span class="chip {cls}">{arrow} {txt} vs prior period</span>'


def kpi_card(label, value, sub="", chip="", tip="", spark=""):
    return (f'<div class="kpi" title="{html.escape(tip, quote=True)}"><div class="l">{html.escape(label)}</div>'
            f'<div class="v">{html.escape(value)}</div><div class="s">{html.escape(sub)}</div>{chip}{spark}</div>')


def kpi_row(cards):
    st.markdown('<div class="kpis">' + "".join(cards) + "</div>", unsafe_allow_html=True)


def insight_row(items):
    st.markdown('<div class="insights">' + "".join(
        f'<div class="ins"><b>{html.escape(t)}</b><span>{html.escape(x)}</span></div>' for t, x in items) + "</div>",
        unsafe_allow_html=True)


def badge(tier):
    return f'<span class="badge" style="background:{TIER_COLORS[tier]}"><span class="dot"></span>{tier}</span>'


def style_fig(fig, h=380, legend=True):
    fig.update_layout(height=h, margin=dict(l=12, r=12, t=74, b=12), template="plotly_white", hovermode="x unified",
                      font=dict(family="IBM Plex Sans, sans-serif", color=INK), paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="#FFFFFF", showlegend=legend,
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1.0, bgcolor="rgba(0,0,0,0)"),
                      title=dict(font=dict(family="Newsreader, Georgia, serif", size=18), x=0.01, y=0.97, yanchor="top"))
    fig.update_xaxes(gridcolor=GRID, linecolor=GRID); fig.update_yaxes(gridcolor=GRID, linecolor=GRID)
    return fig


# --- wrappers that work across Streamlit versions (use_container_width was replaced by width="stretch")
def show(fig, card=True, **kw):
    box = st.container(border=True) if card else contextlib.nullcontext()
    with box:
        try:
            return st.plotly_chart(fig, width="stretch", **kw)
        except TypeError:
            return st.plotly_chart(fig, use_container_width=True, **kw)


def table(df, **kw):
    try:
        return st.dataframe(df, hide_index=True, width="stretch", **kw)
    except TypeError:
        return st.dataframe(df, hide_index=True, use_container_width=True, **kw)
