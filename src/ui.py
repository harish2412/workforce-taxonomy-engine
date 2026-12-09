"""Look and reusable pieces for the Streamlit demo.

Palette: a cool off-white page, white cards, near-black ink, and a small set of muted jewel tones.
Colour always carries meaning, never decoration:
  - each skill domain has one colour, used everywhere that domain appears;
  - the pipeline's three phases (data, modelling, application) each have one colour;
  - tasks are teal, skills take their domain colour, warnings are saffron;
  - highlighter yellow appears only where text was extracted from a posting.
Type: Literata for headings, Public Sans for text. Charts are plain HTML bars.
All HTML goes through st.html, so nothing is ever parsed as markdown.
"""
from __future__ import annotations

import html

import streamlit as st

INK = "#141A26"
MUTED = "#5A6474"
RULE = "#E1E5EB"
PAPER = "#F6F7F9"
SURFACE = "#FFFFFF"
INDIGO = "#4338CA"
TEAL = "#0F766E"
SAFFRON = "#B45309"
ROSE = "#BE185D"
SKY = "#0369A1"
OLIVE = "#4D7C0F"
VIOLET = "#6D28D9"
RUST = "#9A3412"
SLATE = "#94A3B8"
MARK = "#FFE45C"

BLUE = INDIGO                       # kept for older imports
GREEN = TEAL
PHASES = {"Data": TEAL, "Modelling": INDIGO, "Application": RUST}
BANDS = {"Junior": TEAL, "Mid": "#64748B", "Senior": INDIGO}
# teal is reserved for tasks and saffron for warnings, so neither is a domain colour
DOMAIN_COLORS = [INDIGO, SKY, VIOLET, ROSE, OLIVE, RUST]
REQUIREMENT_COLOR = SLATE


def tint(hex_color: str, alpha: str = "14") -> str:
    """Same colour at low opacity (8-digit hex), for soft backgrounds."""
    return f"{hex_color}{alpha}"


_CSS = f"""
@import url('https://fonts.googleapis.com/css2?family=Literata:opsz,wght@7..72,500;7..72,650&family=Public+Sans:wght@400;500;600&display=swap');
html, body, .stApp, .stMarkdown, p, li, label, input, textarea, button {{ font-family: 'Public Sans', -apple-system, 'Segoe UI', sans-serif; }}
.stApp {{ background: {PAPER}; color: {INK}; }}
.block-container {{ padding: 2rem 2.5rem 3rem; }}
h1, h2, h3, h4 {{ font-family: 'Literata', Georgia, serif !important; color: {INK}; letter-spacing: -0.01em; }}
h3 {{ font-weight: 600 !important; font-size: 1.25rem !important; margin-top: 0.6rem !important; }}
h4 {{ font-weight: 600 !important; font-size: 1.05rem !important; }}
section[data-testid="stSidebar"] {{ background: {SURFACE}; border-right: 1px solid {RULE}; }}
.wte, .wte * {{ box-sizing: border-box; }}

.wte.hero {{ padding: 4px 0 6px; }}
.wte.hero h1 {{ font-family: 'Literata', Georgia, serif; font-weight: 650; font-size: 2.2rem; line-height: 1.15; margin: 0 0 10px; color: {INK}; }}
.wte.hero p {{ color: {MUTED}; font-size: 1.05rem; line-height: 1.55; max-width: 70ch; margin: 0; }}
.wte.lede {{ color: {MUTED}; font-size: 1.02rem; line-height: 1.55; max-width: 72ch; margin: -6px 0 16px; }}

.wte.stats {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin: 14px 0 6px; }}
.wte .stat {{ background: {SURFACE}; border: 1px solid {RULE}; border-radius: 12px; padding: 14px 16px; min-width: 0; }}
.wte .stat .num {{ font-family: 'Literata', serif; font-size: 1.65rem; font-weight: 650; line-height: 1.1; }}
.wte .stat .lbl {{ color: {MUTED}; font-size: 0.86rem; margin-top: 4px; }}

.wte.pipeline {{ display: grid; grid-template-columns: repeat(7, minmax(0, 1fr)); gap: 10px; margin: 8px 0 6px; }}
@media (max-width: 1200px) {{ .wte.pipeline {{ grid-template-columns: repeat(4, minmax(0, 1fr)); }} }}
@media (max-width: 720px) {{ .wte.pipeline {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
.wte .node {{ background: {SURFACE}; border: 1px solid {RULE}; border-radius: 12px; padding: 12px 12px 14px; min-width: 0; }}
.wte .node .num {{ width: 26px; height: 26px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; color: #fff; font-weight: 600; font-size: 0.82rem; }}
.wte .node .t {{ font-weight: 600; font-size: 0.95rem; margin: 8px 0 4px; line-height: 1.25; }}
.wte .node .d {{ color: {MUTED}; font-size: 0.82rem; line-height: 1.4; }}
.wte.phases {{ display: flex; gap: 18px; flex-wrap: wrap; color: {MUTED}; font-size: 0.85rem; margin: 2px 0 4px; }}
.wte.phases span {{ display: inline-flex; align-items: center; gap: 6px; }}
.wte.phases i {{ width: 10px; height: 10px; border-radius: 50%; display: inline-block; }}

.wte.card {{ background: {SURFACE}; border: 1px solid {RULE}; border-radius: 12px; padding: 14px 16px; margin: 0 0 10px; min-width: 0; }}
.wte.card.accent {{ border-left-width: 4px; }}
.wte.card h4 {{ font-family: 'Public Sans', sans-serif !important; margin: 0 0 3px; font-size: 1rem; font-weight: 600; line-height: 1.3; }}
.wte .path {{ color: {MUTED}; font-size: 0.83rem; margin-bottom: 6px; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
.wte .dot {{ width: 8px; height: 8px; border-radius: 50%; display: inline-block; flex: none; }}
.wte .meta {{ color: {MUTED}; font-size: 0.84rem; line-height: 1.45; margin-top: 4px; }}
.wte .meta b {{ color: {INK}; font-weight: 600; }}
.wte .desc {{ font-size: 0.9rem; line-height: 1.5; margin: 6px 0; color: {INK}; }}
.wte .label {{ color: {MUTED}; font-size: 0.84rem; margin-bottom: 4px; }}
.wte .big {{ font-family: 'Literata', serif; font-size: 1.35rem; font-weight: 650; margin: 2px 0 4px; }}

.wte .score {{ display: flex; align-items: center; gap: 10px; margin: 6px 0 2px; }}
.wte .score .track {{ flex: 1; height: 6px; background: {tint(INDIGO, "1A")}; border-radius: 3px; overflow: hidden; }}
.wte .score .fill {{ height: 100%; border-radius: 3px; }}
.wte .score .val {{ font-variant-numeric: tabular-nums; font-size: 0.84rem; min-width: 3.2em; text-align: right; }}

.wte .badge {{ display: inline-block; font-size: 0.74rem; font-weight: 500; padding: 2px 9px; border-radius: 999px; background: #EEF1F5; color: {MUTED}; margin: 4px 4px 0 0; }}

.wte details {{ margin-top: 8px; }}
.wte details summary {{ cursor: pointer; color: {INDIGO}; font-size: 0.85rem; font-weight: 500; }}
.wte blockquote {{ margin: 8px 0 0; padding: 7px 11px; border-left: 3px solid {RULE}; font-size: 0.87rem; background: #FAFBFC; border-radius: 0 6px 6px 0; }}
.wte blockquote small {{ display: block; color: {MUTED}; margin-top: 3px; }}

.wte .bands {{ display: flex; height: 12px; border-radius: 6px; overflow: hidden; margin: 8px 0 6px; }}
.wte .bands span {{ display: block; height: 100%; }}
.wte .legend {{ display: flex; flex-wrap: wrap; gap: 4px 14px; font-size: 0.84rem; color: {MUTED}; }}
.wte .legend span {{ display: inline-flex; align-items: center; gap: 6px; }}
.wte .legend i {{ width: 10px; height: 10px; border-radius: 2px; display: inline-block; }}

.wte.posting {{ background: {SURFACE}; border: 1px solid {RULE}; border-radius: 12px; padding: 18px 22px; line-height: 1.7; max-height: 560px; overflow-y: auto; white-space: pre-wrap; font-size: 0.92rem; }}
.wte mark {{ background: {MARK}; color: {INK}; padding: 0 2px; border-radius: 2px; }}
.wte mark.medium {{ background: #FFF3B0; }}
.wte mark.low {{ background: transparent; border-bottom: 2px dotted #C9B23A; }}

.wte.domain {{ background: {SURFACE}; border: 1px solid {RULE}; border-radius: 12px; padding: 14px 16px; margin-bottom: 12px; }}
.wte.domain .dh {{ display: flex; justify-content: space-between; align-items: baseline; gap: 10px; flex-wrap: wrap; }}
.wte.domain .dn {{ font-family: 'Literata', serif; font-weight: 600; font-size: 1.08rem; display: inline-flex; align-items: center; gap: 8px; }}
.wte.domain .dd {{ color: {MUTED}; font-size: 0.86rem; margin: 2px 0 10px; }}
.wte .groups {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 8px; }}
.wte .group {{ border-radius: 9px; padding: 10px 12px; min-width: 0; }}
.wte .group .gn {{ font-weight: 600; font-size: 0.88rem; margin-bottom: 4px; }}
.wte .group .leaf {{ font-size: 0.82rem; color: {MUTED}; line-height: 1.5; }}

.wte .hbar {{ display: grid; grid-template-columns: minmax(120px, 34%) minmax(0, 1fr) 4.2em; align-items: center; gap: 10px; margin: 6px 0; font-size: 0.87rem; }}
.wte .hbar .track {{ height: 10px; background: #EEF1F5; border-radius: 5px; overflow: hidden; }}
.wte .hbar .fill {{ height: 100%; border-radius: 5px; }}
.wte .hbar .v {{ text-align: right; font-variant-numeric: tabular-nums; }}
.wte .note {{ color: {MUTED}; font-size: 0.84rem; }}
.wte .ic {{ width: 36px; height: 36px; border-radius: 10px; display: inline-flex; align-items: center; justify-content: center; flex: none; }}
.wte .ic svg {{ width: 19px; height: 19px; }}

.wte.stats {{ grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); }}
.wte .tstat {{ background: {SURFACE}; border: 1px solid {RULE}; border-radius: 14px; padding: 14px 16px; display: flex; gap: 12px; align-items: center; min-width: 0; }}
.wte .tstat .num {{ font-family: 'Literata', serif; font-size: 1.55rem; font-weight: 650; line-height: 1.05; color: {INK}; }}
.wte .tstat .lbl {{ color: {MUTED}; font-size: 0.83rem; margin-top: 3px; line-height: 1.3; }}

.wte .node {{ position: relative; border-radius: 14px; padding: 14px 14px 16px; border: 1px solid {RULE}; background: {SURFACE}; }}
.wte .node .top {{ display: flex; align-items: center; justify-content: space-between; }}
.wte .node .step {{ font-size: 0.75rem; font-weight: 600; color: {MUTED}; }}
.wte .node .t {{ margin: 10px 0 4px; }}
.wte .node:not(:last-child)::after {{ content: ""; position: absolute; top: 31px; right: -11px; width: 12px; height: 2px; background: #C9D0DA; }}
@media (max-width: 1200px) {{ .wte .node:nth-child(4n)::after {{ display: none; }} }}
@media (max-width: 720px) {{ .wte .node:nth-child(2n)::after {{ display: none; }} }}

.wte.tiles {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }}
.wte a.tile {{ display: flex; flex-direction: column; gap: 10px; text-decoration: none; color: {INK}; background: {SURFACE}; border: 1px solid {RULE}; border-radius: 14px; padding: 16px 18px; transition: border-color .15s, box-shadow .15s, transform .15s; }}
.wte a.tile:hover {{ transform: translateY(-2px); border-color: #C9D0DA; box-shadow: 0 10px 24px -16px rgba(20, 26, 38, 0.45); }}
.wte a.tile .tt {{ font-weight: 600; font-size: 1.02rem; }}
.wte a.tile .td {{ color: {MUTED}; font-size: 0.87rem; line-height: 1.45; flex: 1; }}
.wte a.tile .go {{ font-size: 0.85rem; font-weight: 600; }}

.wte.rcard {{ background: {SURFACE}; border: 1px solid {RULE}; border-radius: 14px; padding: 14px 16px 12px; margin: 0 0 10px; min-width: 0; transition: box-shadow .15s; }}
.wte.rcard .rh {{ display: flex; align-items: flex-start; gap: 12px; }}
.wte.rcard .rank {{ width: 28px; height: 28px; border-radius: 8px; display: inline-flex; align-items: center; justify-content: center; font-weight: 600; font-size: 0.85rem; flex: none; }}
.wte.rcard .rt {{ flex: 1; min-width: 0; }}
.wte.rcard .rt h4 {{ font-family: 'Public Sans', sans-serif !important; margin: 2px 0 4px; font-size: 1rem; font-weight: 600; line-height: 1.3; }}
.wte.rcard .pill {{ font-variant-numeric: tabular-nums; font-weight: 600; font-size: 0.85rem; padding: 4px 10px; border-radius: 999px; flex: none; }}
.wte.rcard .rbar {{ height: 4px; border-radius: 2px; margin: 10px 0 8px; overflow: hidden; }}
.wte.rcard .rbar div {{ height: 100%; border-radius: 2px; }}
.wte.rcard .facts {{ display: flex; flex-wrap: wrap; gap: 6px 18px; font-size: 0.83rem; color: {MUTED}; margin: 6px 0 2px; }}
.wte.rcard .facts b {{ color: {INK}; font-weight: 600; }}
.wte .chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.wte .chip {{ font-size: 0.76rem; padding: 2px 9px; border-radius: 999px; border: 1px solid {RULE}; color: {MUTED}; background: #FAFBFC; }}

.wte .group .gh {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 8px; }}
.wte .group .cnt {{ font-size: 0.72rem; font-weight: 600; padding: 1px 8px; border-radius: 999px; background: {SURFACE}; }}
.wte .lf {{ display: grid; grid-template-columns: minmax(0, 1fr) 46px; gap: 8px; align-items: center; font-size: 0.8rem; color: {INK}; margin: 3px 0; }}
.wte .lf .b {{ height: 5px; border-radius: 3px; background: {SURFACE}; overflow: hidden; }}
.wte .lf .b div {{ height: 100%; border-radius: 3px; }}
.wte.section {{ display: flex; align-items: center; gap: 8px; font-family: 'Literata', serif; font-weight: 600; font-size: 1.15rem; margin: 22px 0 10px; color: {INK}; }}
"""


_ICON_PATHS = {
    "postings": '<path d="M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z"/><path d="M14 3v6h6"/><path d="M8 13h8M8 17h5"/>',
    "statements": '<path d="M4 6h16M4 12h16M4 18h10"/>',
    "topics": '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="6" cy="18" r="2.5"/><circle cx="18" cy="18" r="2.5"/>',
    "layers": '<path d="M12 3 3 8l9 5 9-5z"/><path d="m3 13 9 5 9-5"/>',
    "tasks": '<path d="M9 6h11M9 12h11M9 18h11"/><path d="m3.5 6 1.2 1.2L7 5M3.5 12l1.2 1.2L7 11M3.5 18l1.2 1.2L7 17"/>',
    "collect": '<path d="M4 7h16v12a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z"/><path d="M3 4h18v3H3zM10 11h4"/>',
    "extract": '<path d="M4 4h16v16H4z"/><path d="M8 9h8M8 13h5"/><path d="m14 15 2 2 4-4"/>',
    "cluster": '<circle cx="7" cy="8" r="2"/><circle cx="16" cy="7" r="2"/><circle cx="9" cy="16" r="2"/><circle cx="17" cy="16" r="2"/><path d="M9 8h5M8 10l1 4M11 16h4"/>',
    "organise": '<path d="M12 3v5M12 8H6v4M12 8h6v4"/><rect x="3" y="12" width="6" height="5" rx="1"/><rect x="15" y="12" width="6" height="5" rx="1"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="m8 12 3 3 5-6"/>',
    "link": '<path d="M10 13a5 5 0 0 0 7.5.5l3-3a5 5 0 0 0-7-7l-1.7 1.7"/><path d="M14 11a5 5 0 0 0-7.5-.5l-3 3a5 5 0 0 0 7 7l1.7-1.7"/>',
    "answer": '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
    "target": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
    "ladder": '<path d="M5 20v-6M12 20V9M19 20V4"/><path d="M3 20h18"/>',
    "search": '<circle cx="11" cy="11" r="6.5"/><path d="m20 20-4.2-4.2"/>',
}


def icon(name: str, color: str = INDIGO, chip: bool = True) -> str:
    svg = (f'<svg viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="1.8" stroke-linecap="round" '
           f'stroke-linejoin="round">{_ICON_PATHS.get(name, _ICON_PATHS["topics"])}</svg>')
    return f'<span class="ic" style="background:{tint(color, "1A")}">{svg}</span>' if chip else svg


def apply_theme():
    """Inject the stylesheet with st.html, so it is applied and never shown as text."""
    css = " ".join(line.strip() for line in _CSS.splitlines() if line.strip())
    st.html(f"<style>{css}</style>")


def esc(x) -> str:
    return html.escape("" if x is None else str(x)).replace("$", "&#36;")


def html_block(markup: str, where=None):
    (where or st).html(markup)


def header(title: str, lede: str = ""):
    st.markdown(f"# {title}")
    if lede:
        st.html(f'<p class="wte lede">{lede}</p>')


def hero(title: str, text: str):
    st.html(f'<div class="wte hero"><h1>{esc(title)}</h1><p>{esc(text)}</p></div>')


def section(title: str, color: str | None = None):
    dot = f'<i class="dot" style="background:{color}"></i>' if color else ""
    st.html(f'<div class="wte section">{dot}{esc(title)}</div>')


def score_bar(value: float, color: str = INDIGO, lo: float = 0.3, hi: float = 0.95) -> str:
    pct = max(0.0, min(1.0, (value - lo) / (hi - lo))) * 100
    return (f'<div class="score"><div class="track" style="background:{tint(color, "1A")}"><div class="fill" '
            f'style="width:{pct:.0f}%;background:{color}"></div></div><div class="val">{value:.3f}</div></div>')


def badge(text: str, color: str | None = None) -> str:
    style = f' style="background:{tint(color, "1A")};color:{color}"' if color else ""
    return f'<span class="badge"{style}>{esc(text)}</span>'


def stats_row(items: list[tuple]):
    """items: (value, label[, colour[, icon]])."""
    cells = []
    for it in items:
        color = it[2] if len(it) > 2 else INDIGO
        ic = icon(it[3], color) if len(it) > 3 else ""
        cells.append(f'<div class="tstat">{ic}<div><div class="num">{esc(it[0])}</div>'
                     f'<div class="lbl">{esc(it[1])}</div></div></div>')
    st.html(f'<div class="wte stats">{"".join(cells)}</div>')


def seniority_html(probs: dict) -> str:
    order = [b for b in ("Junior", "Mid", "Senior") if b in probs]
    bars = "".join(f'<span style="width:{probs[b] * 100:.1f}%;background:{BANDS[b]}"></span>' for b in order)
    legend = "".join(f'<span><i style="background:{BANDS[b]}"></i>{b} {probs[b]:.0%}</span>' for b in order)
    return f'<div class="bands">{bars}</div><div class="legend">{legend}</div>'


def evidence_html(items: list[dict], label: str = "Evidence from real postings") -> str:
    if not items:
        return ""
    def src(e):
        parts = [str(e[k]) for k in ("posting_title", "agency") if e.get(k)]
        if e.get("n_postings", 0) > 1:
            parts.append(f"in {e['n_postings']} postings")
        if e.get("grounded") is True:
            parts.append("quote verified in posting")
        return f"<small>{esc(' — '.join(parts))}</small>" if parts else ""

    quotes = "".join(f"<blockquote>{esc(e.get('quote') or e.get('text'))}{src(e)}</blockquote>" for e in items)
    return f"<details><summary>{esc(label)} ({len(items)})</summary>{quotes}</details>"


def card(inner: str, color: str | None = None) -> str:
    style = f' style="border-left-color:{color}"' if color else ""
    return f'<div class="wte card{" accent" if color else ""}"{style}>{inner}</div>'


def path_html(parts: list[str], color: str | None = None) -> str:
    dot = f'<i class="dot" style="background:{color}"></i>' if color else ""
    return f'<div class="path">{dot}{" › ".join(esc(p) for p in parts if p)}</div>'


def hbars(rows: list[tuple], color: str = INDIGO, fmt: str = "{:.3f}", vmax: float | None = None) -> str:
    """rows: (label, value) or (label, value, colour)."""
    vmax = vmax or max((r[1] for r in rows), default=1) or 1
    out = []
    for r in rows:
        c = r[2] if len(r) > 2 else color
        out.append(f'<div class="hbar"><div>{esc(r[0])}</div><div class="track"><div class="fill" '
                   f'style="width:{max(0, r[1]) / vmax * 100:.1f}%;background:{c}"></div></div>'
                   f'<div class="v">{fmt.format(r[1])}</div></div>')
    return f'<div class="wte">{"".join(out)}</div>'


def pipeline(steps: list[tuple], cols: int | None = None, color: str | None = None):
    """steps: (title, description, phase[, icon]) coloured by phase, or (title, description) with one colour.
    cols fixes the number of columns (it should divide len(steps) so no step sits alone on a row)."""
    phased = color is None and all(len(s) > 2 for s in steps)
    legend = ("<div class='wte phases'>" + "".join(f'<span><i style="background:{c}"></i>{p}</span>'
                                                 for p, c in PHASES.items()) + "</div>") if phased else ""
    nodes = []
    for i, s in enumerate(steps, 1):
        c = PHASES[s[2]] if phased else (color or INDIGO)
        ic = icon(s[3], c) if len(s) > 3 else f'<span class="num" style="background:{c}">{i}</span>'
        nodes.append(f'<div class="node">'
                     f'<div class="top">{ic}<span class="step">Step {i}</span></div>'
                     f'<div class="t">{esc(s[0])}</div><div class="d">{esc(s[1])}</div></div>')
    grid = f' style="grid-template-columns:repeat({cols}, minmax(0, 1fr))"' if cols else ""
    st.html(f'{legend}<div class="wte pipeline"{grid}>{"".join(nodes)}</div>')


def link_tiles(tiles: list[tuple]):
    """tiles: (title, description, url_path, colour, icon, action text). Whole tile is a link to that page."""
    cells = "".join(
        f'<a class="tile" href="./{url}" target="_self" style="border-top:3px solid {c}">'
        f'{icon(ic, c)}<div class="tt">{esc(t)}</div><div class="td">{esc(d)}</div>'
        f'<div class="go" style="color:{c}">{esc(go)}</div></a>'
        for t, d, url, c, ic, go in tiles)
    st.html(f'<div class="wte tiles">{cells}</div>')


def tile_head(icon_name: str, color: str, label: str) -> str:
    return (f'<div style="display:flex;align-items:center;gap:10px;margin-bottom:6px">{icon(icon_name, color)}'
            f'<div class="label" style="margin:0">{label}</div></div>')


def result_card(rank: int, title: str, path: list[str], color: str, score: float, body: str = "",
                tags: str = "", lo: float = 0.3, hi: float = 0.95) -> str:
    pct = max(0.0, min(1.0, (score - lo) / (hi - lo))) * 100
    chips = "".join(f'<span class="chip">{esc(p)}</span>' for p in path if p)
    return (f'<div class="wte rcard" style="border-left:4px solid {color}"><div class="rh">'
            f'<span class="rank" style="background:{tint(color, "1A")};color:{color}">{rank}</span>'
            f'<div class="rt"><h4>{esc(title)}</h4><div class="chips">{chips}</div></div>'
            f'<span class="pill" style="background:{tint(color, "1A")};color:{color}">{score:.3f}</span></div>'
            f'<div class="rbar" style="background:{tint(color, "1A")}"><div style="width:{pct:.0f}%;background:{color}">'
            f'</div></div>{tags}{body}</div>')


def domain_colors(domains: list[str], requirement_domains: set) -> dict:
    """One colour per domain, stable across pages: skill domains in the given order, requirements grey."""
    out, i = {}, 0
    for d in domains:
        if d in requirement_domains:
            out[d] = REQUIREMENT_COLOR
        else:
            out[d] = DOMAIN_COLORS[i % len(DOMAIN_COLORS)]
            i += 1
    return out
