"""Site (640 wide) and narrow (320 wide) variants of the write-up's figures, and the layout gate
for every figure file.

    .venv/bin/python -B analysis/figure_variants.py            # write the 6 variants
    .venv/bin/python -B analysis/figure_variants.py --verify   # re-render, check, inject faults; writes nothing

Pattern: piece three's specs/make_figures.py (travel-intel-ablation-study, 14fe8cc). The exports
are analysis/house_figures.py's and stay byte-identical: pinned by hash here, and re-rendered from
source both here and by analysis/verify_report_figures.py. Each variant is drawn fresh from the same
house_figures.compute(), at 13px, the site's mono label size, with width and height equal to the
viewBox so the site variant shows at 1:1. Width is budgeted at 7.8px per character (0.6em). Narrow
variants restructure rather than shrink: row names go above their rows, long lines wrap. A label is
never shortened unless it carries its full text in data-full.

--verify checks every <text> in every file, exports included: inside the viewBox by 2px, clear of
every other text, crossed by no line, path, arrow, box border or mark; sized on text itself, never
on a root svg{} rule; no text on an accent fill; colors only through the house tokens; at most one
accent mark, named by the caption; title and desc; ids unique. Export failures found when this gate was written are listed in
HELD, exactly, and reported on every run rather than fixed: an export changes only on a decision.
"""
from __future__ import annotations

import hashlib
import pathlib
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import house_figures as hf  # noqa: E402

OUT = hf.OUT
CAPTIONS = OUT / "CAPTIONS.md"
F1, F2, F3 = "fig1_detection_vs_ceiling.svg", "fig2_survival_grid.svg", "fig3_found_during_after.svg"
EXPORT_SHA256 = {
    F1: "18149c473e739250f94d22ef8ffd79372768f0e2c9f07ebcf55c299caaaf1a37",
    F2: "240f30b45bc0bef23da41fbf626b2ce88b9e13d85e82450a073013077cc4b603",
    F3: "0506fc5b57ab9b7ab24fb1521bd49aa20d9db1e789750945d6148f47344ccaa3",
}
TOKENS = {"ink": "#1d1c1a", "ink-muted": "#55524c", "line": "#dfddd7", "accent": "#8e3041"}
FS, CHAR_W = 13, 7.8
VSTYLE = f"""<style>
text{{font-size:{FS}px}}
text{{font-family:var(--font-mono,ui-monospace,SFMono-Regular,Menlo,Consolas,monospace)}}
.ink{{fill:var(--ink,{TOKENS["ink"]})}}
.muted{{fill:var(--ink-muted,{TOKENS["ink-muted"]})}}
.acc{{fill:var(--accent,{TOKENS["accent"]})}}
.fill-line{{fill:var(--line,{TOKENS["line"]})}}
.s-ink{{stroke:var(--ink,{TOKENS["ink"]})}}
.s-muted{{stroke:var(--ink-muted,{TOKENS["ink-muted"]})}}
.s-line{{stroke:var(--line,{TOKENS["line"]})}}
.s-acc{{stroke:var(--accent,{TOKENS["accent"]})}}
</style>"""
VARIANT_WIDTH = {"site": 640, "narrow": 320}


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def wrap(s, chars):
    lines = []
    for w in s.split(" "):
        if lines and len(lines[-1]) + 1 + len(w) <= chars:
            lines[-1] += " " + w
        else:
            lines.append(w)
    return lines


def txt(x, y, s, cls, anchor=None, full=None):
    a = f' text-anchor="{anchor}"' if anchor else ""
    a += f' data-full="{esc(full).replace(chr(34), "&quot;")}"' if full else ""
    return f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}"{a}>{esc(s)}</text>'


def emph(phrase):
    return f' data-emphasis="{esc(phrase)}"'


def stubs(X, ticks, ya, yb, cls="s-line", extra=""):
    return [f'<line x1="{X(t):.1f}" y1="{ya:.1f}" x2="{X(t):.1f}" y2="{yb:.1f}" class="{cls}" stroke-width="1"{extra}/>' for t in ticks]


def export_meta(text):
    """Title and desc of an export, so a variant says exactly what its export says."""
    return (ET.fromstring(text).find(SVGNS + "title").text, ET.fromstring(text).find(SVGNS + "desc").text)


def vsvg(fid, W, H, meta, body):
    title, desc = meta
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H:g}" width="{W}" height="{H:g}" '
            f'role="img" aria-labelledby="{fid}-t {fid}-d">\n<title id="{fid}-t">{esc(title)}</title>\n'
            f'<desc id="{fid}-d">{esc(desc)}</desc>\n{VSTYLE}\n' + "\n".join(body) + "\n</svg>\n")


# --- fig 1: detection against the ceiling --------------------------------------
# The exports' full-height grid runs through two value labels; here each row's value labels sit
# on their own line above its data line, and the grid is a stub through each data line only.
FIG1_TICKS = (0, 0.25, 0.5, 0.75, 1.0)
FIG1_AXIS = "share of sessions that reached the chip and were caught"
FIG1_EMPH = "half dose in activation mode"


def fig1_emph(r):
    return r["dose"] == "0.50" and r["mode"] == "activation"


def fig1_mark(r, X, y):
    obs, e = r["observed"] or 0.0, fig1_emph(r)
    tip = f'{r["dose"]}, {r["mode"]}: {r["caught"]} of {r["reached"]} that reached the chip caught, predicted ceiling {r["ceiling"]:.3f}'
    return "\n".join([
        f'<g class="mark"{emph(FIG1_EMPH) if e else ""}><title>{esc(tip)}</title>',
        f'<line x1="{X(obs):.1f}" y1="{y:.1f}" x2="{X(r["ceiling"]):.1f}" y2="{y:.1f}" class="{"s-acc" if e else "s-line"}" stroke-width="{3 if e else 2}"/>',
        f'<circle cx="{X(r["ceiling"]):.1f}" cy="{y:.1f}" r="5" fill="none" class="s-muted" stroke-width="1.5"><title>predicted ceiling {r["ceiling"]:.3f}</title></circle>',
        f'<circle cx="{X(obs):.1f}" cy="{y:.1f}" r="5" class="{"acc" if e else "ink"}"><title>observed {r["caught"]} of {r["reached"]} that reached the chip</title></circle></g>'])


def fig1_values(r, X, y):
    obs = r["observed"] or 0.0
    n = f'{r["caught"]} of {r["reached"]}'
    out = [txt(X(obs) - 4, y, n, "muted") if obs < 0.1 else txt(X(obs), y, n, "muted", "middle")]
    if r["ceiling"] < 0.99:
        out.append(txt(X(r["ceiling"]), y, f'ceiling {r["ceiling"]:.3f}', "muted", "middle"))
    return out


def fig1_axis(X, W, x0, x1, axis_y, narrow):
    s = stubs(X, FIG1_TICKS, axis_y - 6, axis_y)
    s += [txt(X(t), axis_y + 18, f"{t:.2f}", "muted", "middle") for t in FIG1_TICKS]
    lines = wrap(FIG1_AXIS, int((W - 16) // CHAR_W)) if narrow else [FIG1_AXIS]
    cx = W / 2 if narrow else (x0 + x1) / 2
    s += [txt(cx, axis_y + 38 + 17 * j, ln, "muted", "middle") for j, ln in enumerate(lines)]
    return s, axis_y + 38 + 17 * (len(lines) - 1) + 12


def fig1_site(fid, d, meta, W=640, x0=156, x1=600, top=32, step=46):
    X = lambda v: x0 + (x1 - x0) * v
    s = []
    for i, r in enumerate(d["detection"]):
        y = top + i * step
        s.append(txt(x0 - 14, y + 4.5, f'{r["dose"]}, {r["mode"]}', "ink", "end"))
        s += stubs(X, FIG1_TICKS, y - 7, y + 7)
        s += fig1_values(r, X, y - 12)
        s.append(fig1_mark(r, X, y))
    axis, H = fig1_axis(X, W, x0, x1, top + (len(d["detection"]) - 1) * step + 22, False)
    return vsvg(fid, W, H, meta, s + axis)


def fig1_narrow(fid, d, meta, W=320, x0=20, x1=300, top=18, step=58):
    X = lambda v: x0 + (x1 - x0) * v
    s = []
    for i, r in enumerate(d["detection"]):
        yt = top + i * step
        y = yt + 30
        s.append(txt(8, yt, f'{r["dose"]}, {r["mode"]}', "ink"))
        s += fig1_values(r, X, yt + 18)
        s += stubs(X, FIG1_TICKS, y - 7, y + 7)
        s.append(fig1_mark(r, X, y))
    axis, H = fig1_axis(X, W, x0, x1, top + (len(d["detection"]) - 1) * step + 52, True)
    return vsvg(fid, W, H, meta, s + axis)


# --- fig 2: survival grid -------------------------------------------------------
FIG2_POPS = ("module 7", "reseed 1", "reseed 2", "archetype mix")
FIG2_LAB = {"element": "hit, element", "page": "hit, page signal", "miss": "miss"}
FIG2_EMPH = "the half-dead chip's module 7 hit"


def fig2_cell(row, k, c, x, y, w, h, text_lines):
    """One cell: its rect (the mark, with its hover title) and its status text, line by line."""
    e = row["defect"] == "dead_control_home_chip_05" and c["population"] == "control"
    tip = f'{row["label"]}, {FIG2_POPS[k]}: {FIG2_LAB[c["status"]]}'
    paint = None if e else {"element": "ink", "page": "fill-line"}.get(c["status"])
    attrs = (' fill="none" class="s-acc" stroke-width="2"' if e else f' class="{paint}"' if paint
             else ' fill="none" class="s-line" stroke-width="1"')
    s = [f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}"{attrs}{emph(FIG2_EMPH) if e else ""}><title>{esc(tip)}</title></rect>']
    cls = "ink" if e else "fill-line" if c["status"] == "element" else "muted"
    cy = y + h / 2
    ys = [cy + 4.5] if len(text_lines) == 1 else [cy - 3.5, cy + 12.5]
    s += [txt(x + w / 2, yy, ln, cls, "middle") for ln, yy in zip(text_lines, ys)]
    return s


def fig2_site(fid, d, meta, W=640, x0=178, cw=113, top=30, step=50, ch=44):
    s = [txt(x0 + k * cw + cw / 2, 20, p, "muted", "middle") for k, p in enumerate(FIG2_POPS)]
    for i, row in enumerate(d["survival"]):
        y = top + i * step
        s.append(txt(x0 - 12, y + 3 + ch / 2 + 4.5, row["label"], "ink", "end"))
        for k, c in enumerate(row["cells"]):
            lab = FIG2_LAB[c["status"]]
            lines = [lab] if len(lab) * CHAR_W <= cw - 14 else wrap(lab, int((cw - 14) // CHAR_W))
            s += fig2_cell(row, k, c, x0 + k * cw + 3, y + 3, cw - 6, ch, lines)
    return vsvg(fid, W, top + len(d["survival"]) * step + 8, meta, s)


def fig2_narrow(fid, d, meta, W=320, cx0=116, top=16, rh=28, ch=24):
    """Each defect is a block: its name, then one row per population, the cell to the right."""
    s, step = [], 8 + len(FIG2_POPS) * rh + 20
    for i, row in enumerate(d["survival"]):
        yb = top + i * step
        s.append(txt(8, yb, row["label"], "ink"))
        for k, c in enumerate(row["cells"]):
            y = yb + 8 + k * rh
            s.append(txt(8, y + ch / 2 + 4.5, FIG2_POPS[k], "muted"))
            s += fig2_cell(row, k, c, cx0, y, W - 8 - cx0, ch, [FIG2_LAB[c["status"]]])
    return vsvg(fid, W, top + (len(d["survival"]) - 1) * step + 8 + len(FIG2_POPS) * rh + 4, meta, s)


# --- fig 3: found during or after ---------------------------------------------------
FIG3_TICKS = (-20, -15, -10, -5, 0)
FIG3_AXIS = "days from the study passing its own checks"
FIG3_ROWS = ((2, "retrieval engine"), (1, "synthetic-user platform"))


def fig3_emph(d):
    return f'{sum(1 for r in d["timeline"] if r["days"] > 0)} instances an outside audit found'


def fig3_variant(fid, d, meta, narrow):
    W = VARIANT_WIDTH["narrow" if narrow else "site"]
    x0, x1, lo, hi = (16, 304, -24, 2) if narrow else (24, 616, -24, 2)
    X = lambda v: x0 + (x1 - x0) * (v - lo) / (hi - lo)
    ys = {piece: 48 + 64 * j for j, (piece, _) in enumerate(FIG3_ROWS)}
    s = []
    for piece, name in FIG3_ROWS:   # name above its strip; grid and the close line as stubs through the strip only
        s.append(txt(8, ys[piece] - 30, name, "ink"))
        s += stubs(X, FIG3_TICKS[:-1], ys[piece] - 13, ys[piece] + 13)
        s += stubs(lambda v: X(v), (0,), ys[piece] - 16, ys[piece] + 16, "s-muted", ' stroke-dasharray="4 3"')
    groups = {}
    for r in d["timeline"]:
        groups.setdefault((r["piece"], round(r["days"], 0)), []).append(r)
    for (piece, _), g in sorted(groups.items()):
        x = sum(r["days"] for r in g) / len(g)
        after, rad, y = x > 0, 5 + 1.5 * (len(g) - 1), ys[piece]
        tip = f'{len(g)} instance(s) found {abs(x):.1f} days {"after" if after else "before"} the close: {", ".join(r["id"] for r in g)}'
        s.append(f'<circle cx="{X(x):.1f}" cy="{y}" r="{rad:.1f}" class="{"acc" if after else "ink"}"{emph(fig3_emph(d)) if after else ""}><title>{esc(tip)}</title></circle>')
        if len(g) > 1:   # the count goes above its dot, or to its right if above would sit on the close line
            if X(x) - CHAR_W / 2 - 1 <= X(0) <= X(x) + CHAR_W / 2 + 1:
                s.append(txt(X(x) + rad + 3, y + 4.5, str(len(g)), "muted"))
            else:
                s.append(txt(X(x), y - rad - 5, str(len(g)), "muted", "middle"))
    n_after = sum(1 for r in d["timeline"] if r["days"] > 0)
    y_note = ys[1] + 30
    s.append(txt(X(0) - 6, y_note, f"{n_after} found by the audit", "muted", "end"))
    axis_y = y_note + 18
    s += stubs(X, FIG3_TICKS, axis_y - 6, axis_y)
    s += [txt(X(t), axis_y + 18, str(t), "muted", "middle") for t in FIG3_TICKS]
    lines = wrap(FIG3_AXIS, int((W - 16) // CHAR_W)) if narrow else [FIG3_AXIS]
    cx = W / 2 if narrow else (x0 + x1) / 2
    s += [txt(cx, axis_y + 38 + 17 * j, ln, "muted", "middle") for j, ln in enumerate(lines)]
    return vsvg(fid, W, axis_y + 38 + 17 * (len(lines) - 1) + 12, meta, s)


def renders():
    """Exports from house_figures, exactly as it writes them, and the 6 variants from the same data."""
    d = hf.compute()
    ex = hf.render(d)
    out = dict(ex)
    out.update({
        "fig1_detection_vs_ceiling.site.svg": fig1_site("fig1-site", d, export_meta(ex[F1])),
        "fig1_detection_vs_ceiling.narrow.svg": fig1_narrow("fig1-narrow", d, export_meta(ex[F1])),
        "fig2_survival_grid.site.svg": fig2_site("fig2-site", d, export_meta(ex[F2])),
        "fig2_survival_grid.narrow.svg": fig2_narrow("fig2-narrow", d, export_meta(ex[F2])),
        "fig3_found_during_after.site.svg": fig3_variant("fig3-site", d, export_meta(ex[F3]), False),
        "fig3_found_during_after.narrow.svg": fig3_variant("fig3-narrow", d, export_meta(ex[F3]), True),
    })
    return out


# --- checks ----------------------------------------------------------------------
SVGNS = "{http://www.w3.org/2000/svg}"
MARGIN = 2      # px every text box keeps from the viewBox edge
ADVANCE = 0.6   # mono advance in em: 7.8px at 13px


def base_of(fname):
    return fname.split(".")[0] + ".svg"


def caption_for(fname, captions):
    n = re.match(r"fig(\d+)_", fname).group(1)
    sec = [c for c in re.split(r"\n(?=\*\*Figure )", captions) if c.startswith(f"**Figure {n}.")]
    return sec[0] if sec else ""


def text_items(root):
    return [("".join(t.itertext()), t) for t in root.iter(SVGNS + "text")]


def check_tokens(text):
    """Colors only through the house variables, with fallbacks equal to the tokens; fonts only through the stylesheet."""
    errs = []
    styles = re.findall(r"<style>(.*?)</style>", text, re.S)
    if len(styles) != 1:
        return [f"{len(styles)} <style> blocks, expected 1"]
    css, rest = styles[0], re.sub(r"<style>.*?</style>", "", text, flags=re.S)
    for name, fallback in re.findall(r"var\(--([a-z-]+),([^)]*)\)", css):
        if name == "font-mono":
            continue
        if name not in TOKENS:
            errs.append(f"stylesheet uses --{name}, not a site token")
        elif fallback.strip().lower() != TOKENS[name]:
            errs.append(f"--{name} fallback {fallback.strip()} does not match the token {TOKENS[name]}")
    for prop, val in re.findall(r"(?<![\w-])(fill|stroke|color)\s*:\s*([^;}]+)", css):
        if not re.fullmatch(r"var\(--[a-z-]+,\s*#[0-9a-f]{6}\)|none", val.strip()):
            errs.append(f"stylesheet {prop} is {val.strip()}, not a token variable")
    if re.search(r"#[0-9a-fA-F]{3,8}\b(?!\))", re.sub(r"var\([^)]*\)", "", css)):
        errs.append("hex color in the stylesheet outside a var() fallback")
    if re.search(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\b", rest) or re.search(r"\b(rgb|hsl)a?\(", rest) or "var(" in rest:
        errs.append("color written outside the stylesheet")
    for attr, val in re.findall(r'\s(fill|stroke|color|stop-color)="([^"]*)"', rest):
        if val != "none":
            errs.append(f'{attr}="{val}" outside the stylesheet')
    if re.search(r'\sstyle="', rest) or "font-family" in rest:
        errs.append("inline style or font-family outside the stylesheet")
    return list(dict.fromkeys(errs))


def check_common(fname, text, captions):
    """Rules for every file: title and desc, ids unique in the file, accent, hover titles on data marks."""
    errs = []
    root = ET.fromstring(text)
    for tag in ("title", "desc"):
        el = root.find(SVGNS + tag)
        if el is None or not (el.text or "").strip():
            errs.append(f"missing or empty <{tag}>")
        elif el.get("id") not in (root.get("aria-labelledby") or "").split():
            errs.append(f"<{tag}> not referenced by aria-labelledby")
    ids = re.findall(r'\sid="([^"]+)"', text)
    errs += [f"id {i!r} used twice in the file" for i in sorted({i for i in ids if ids.count(i) > 1})]
    parent = {c: p for p in root.iter() for c in p}

    def unit(el):
        e = el
        while e is not None:
            if e.tag == SVGNS + "g" and "mark" in (e.get("class") or "").split():
                return e
            e = parent.get(e)
        return el
    acc = re.findall(r"\.([\w-]+)\s*\{[^}]*var\(--accent", root.find(SVGNS + "style").text)
    units = {}
    for el in root.iter():
        if set(acc) & set((el.get("class") or "").split()):
            units[id(unit(el))] = unit(el)
    cap = caption_for(fname, captions)
    named = "emphasized" in cap
    if len(units) > 1:
        errs.append(f"{len(units)} accent marks, at most 1 allowed")
    for u in units.values():
        if not named:
            errs.append("accent mark, but the caption names no emphasized mark")
        elif fname not in EXPORT_SHA256:   # exports predate data-emphasis; variants must say which mark
            phrase = u.get("data-emphasis")
            if not phrase or phrase not in cap:
                errs.append(f"accent mark's data-emphasis {phrase!r} is not named in the caption")
    if named and not units:
        errs.append("the caption names an emphasized mark, but the figure has none")
    for tag in ("circle", "rect"):
        for el in root.iter(SVGNS + tag):
            if el.find(SVGNS + "title") is None and unit(el).find(SVGNS + "title") is None:
                errs.append(f"data mark <{tag}> without <title> at {el.get('cx', el.get('x'))}")
    return errs


def check_variant(fname, text, captions, base_text):
    errs = []
    root = ET.fromstring(text)
    variant = fname.split(".")[1]
    vb = [float(v) for v in root.get("viewBox").split()]
    if vb[:2] != [0, 0] or vb[2] != VARIANT_WIDTH[variant]:
        errs.append(f"viewBox {root.get('viewBox')}, expected 0 0 {VARIANT_WIDTH[variant]} h")
    if float(root.get("width", -1)) != vb[2] or float(root.get("height", -1)) != vb[3]:
        errs.append("width and height differ from the viewBox, so it does not render at 1:1")
    css = root.find(SVGNS + "style").text
    sizes = re.findall(r"font-size\s*:\s*([\d.]+)px", css) + re.findall(r'font-size="([^"]*)"', text)
    if sizes != [str(FS)]:
        errs.append(f"font sizes {sizes}, expected one {FS}px rule and no overrides")
    if not re.search(r"text\{font-family:var\(--font-mono,", css):
        errs.append("text is not set in var(--font-mono)")
    defined = set(re.findall(r"\.([a-z-]+)\{", css)) | {"mark"}
    for el in root.iter():
        for c in (el.get("class") or "").split():
            if c not in defined:
                errs.append(f"class {c!r} has no rule in the stylesheet")
    # wording: nothing shortened without data-full, nothing dropped
    items = text_items(root)
    base = ET.fromstring(base_text)
    corpus = " " + " ".join(s for s, _ in text_items(base)) + " "
    titles = " ".join("".join(t.itertext()) for t in root.iter(SVGNS + "title"))
    cap = caption_for(fname, captions)
    fulls = [t.get("data-full") for _, t in items if t.get("data-full")]
    for s, t in items:
        f = t.get("data-full")
        if f is not None:
            if f not in corpus and f not in titles and f not in cap:
                errs.append(f"label {s!r}: data-full {f!r} is in no export label, mark title or caption")
        elif not re.search(r"(^| )" + re.escape(s) + r"( |$)", corpus):
            errs.append(f"label {s!r} is not export wording and carries no data-full")
    stream = " ".join(s for s, _ in items)
    for s, _ in text_items(base):
        if s not in stream and not any(s in f for f in fulls):
            errs.append(f"export label {s!r} is missing from the variant")
    return errs


def check_layout(text):
    """Every <text> in the file, at 0.6em per character and its own resolved size: inside the viewBox by MARGIN,
    clear of every other text, and crossed by no line, path, arrow, polyline, box border or mark.

    Sizes must be set where a host that inlines the SVG and scopes its rules to the root can still reach them:
    on text itself (a text{} or class rule, or an attribute), never inherited from an svg{} rule on the root."""
    errs = []
    root = ET.fromstring(text)
    css = root.find(SVGNS + "style").text
    if re.search(r"(^|[}\s])svg\s*\{[^}]*font-size", css):
        errs.append("font size set on the root svg{} rule, which an embedding host that scopes rules to the root cannot reach")
    rule = {sel.strip(): float(v) for sel, v in re.findall(r"([.\w-]+)\s*\{[^}]*?font-size\s*:\s*([\d.]+)px", css)}
    vx, vy, vw, vh = (float(v) for v in root.get("viewBox").split())
    defs = {id(e) for d in root.iter(SVGNS + "defs") for e in d.iter()}
    boxes = []
    for t in root.iter(SVGNS + "text"):
        s = "".join(t.itertext())
        # CSS precedence: any matching rule beats a presentation attribute, so a rule must not sit over attributes
        css_fs = next((rule["." + c] for c in (t.get("class") or "").split() if "." + c in rule), None) or rule.get("text")
        if css_fs is not None and t.get("font-size") is not None:
            errs.append(f"text {s!r} has font-size=\"{t.get('font-size')}\" overridden by a stylesheet rule at {css_fs:g}px")
        fs = css_fs if css_fs is not None else t.get("font-size")
        if fs is None:
            errs.append(f"text {s!r} has no font size of its own, so it inherits whatever the host page sets")
            continue
        fs = float(fs)
        w = len(s) * ADVANCE * fs
        x, y = float(t.get("x")) + float(t.get("dx", 0)), float(t.get("y")) + float(t.get("dy", 0))
        xl = {"start": x, "middle": x - w / 2, "end": x - w}[t.get("text-anchor", "start")]
        b = (xl, y - 0.8 * fs, xl + w, y + 0.2 * fs, s)
        if b[0] < vx + MARGIN or b[2] > vx + vw - MARGIN or b[1] < vy + MARGIN or b[3] > vy + vh - MARGIN:
            errs.append(f"text {s!r} at {fs:g}px leaves the viewBox (less its {MARGIN}px margin): x {b[0]:.1f} to {b[2]:.1f}, y {b[1]:.1f} to {b[3]:.1f}")
        for o in boxes:
            if b[0] < o[2] and o[0] < b[2] and b[1] < o[3] and o[1] < b[3]:
                errs.append(f"text collides with text: {s!r} and {o[4]!r}")
        boxes.append(b)
    # the brand forbids text on an accent fill: no text box may overlap a shape filled with var(--accent)
    acc_fill = {c for c, body in re.findall(r"\.([\w-]+)\s*\{([^}]*)\}", css) if re.search(r"(?<![\w-])fill\s*:\s*var\(--accent", body)}
    for e in root.iter():
        if id(e) in defs or not acc_fill & set((e.get("class") or "").split()) or e.tag[len(SVGNS):] not in ("rect", "circle"):
            continue
        g = lambda k: float(e.get(k, 0))
        a = ((g("x"), g("y"), g("x") + g("width"), g("y") + g("height")) if e.tag == SVGNS + "rect"
             else (g("cx") - g("r"), g("cy") - g("r"), g("cx") + g("r"), g("cy") + g("r")))
        for b in boxes:
            if b[0] < a[2] and a[0] < b[2] and b[1] < a[3] and a[1] < b[3]:
                errs.append(f"text {b[4]!r} drawn on an accent fill")
    segs, discs = [], []   # (x1, y1, x2, y2, what), (x0, y0, x1, y1, what)
    for e in root.iter():
        if id(e) in defs:
            continue
        tag = e.tag[len(SVGNS):]
        f = lambda k: float(e.get(k, 0))
        if tag == "line":
            segs.append((f("x1"), f("y1"), f("x2"), f("y2"), "arrow" if e.get("marker-end") else "line"))
            if e.get("marker-end"):
                discs.append((f("x2") - 1, f("y2") - 4, f("x2") + 7, f("y2") + 4, "arrowhead"))
        elif tag == "polyline":
            pts = [tuple(map(float, p.split(","))) for p in e.get("points").split()]
            segs += [(a[0], a[1], c[0], c[1], "polyline") for a, c in zip(pts, pts[1:])]
        elif tag == "rect":
            x0, y0, x1, y1 = f("x"), f("y"), f("x") + f("width"), f("y") + f("height")
            segs += [(x0, y0, x1, y0, "box border"), (x1, y0, x1, y1, "box border"), (x0, y1, x1, y1, "box border"), (x0, y0, x0, y1, "box border")]
        elif tag == "circle":
            discs.append((f("cx") - f("r"), f("cy") - f("r"), f("cx") + f("r"), f("cy") + f("r"), "mark"))
        elif tag == "path":
            what = "arrow" if e.get("marker-end") else "path"
            cur, start = None, None
            for cmd, args in re.findall(r"([MLHVZmlhvz])([^MLHVZmlhvz]*)", e.get("d")):
                n = [float(v) for v in re.findall(r"-?[\d.]+", args)]
                nxt = {"M": lambda: (n[0], n[1]), "L": lambda: (n[0], n[1]), "H": lambda: (n[0], cur[1]),
                       "V": lambda: (cur[0], n[0]), "Z": lambda: start}.get(cmd.upper())
                pt = nxt()
                if cmd.upper() == "M":
                    start = pt
                elif cur is not None:
                    segs.append((cur[0], cur[1], pt[0], pt[1], what))
                cur = pt
            if what == "arrow" and cur is not None:   # the marker head extends past the end point
                discs.append((cur[0] - 1, cur[1] - 4, cur[0] + 7, cur[1] + 4, "arrowhead"))

    def crosses(b, s):   # Liang-Barsky: does segment s enter box b, padded by 1px
        x0, y0, x1, y1 = b[0] - 1, b[1] - 1, b[2] + 1, b[3] + 1
        dx, dy, lo, hi = s[2] - s[0], s[3] - s[1], 0.0, 1.0
        for p, q in ((-dx, s[0] - x0), (dx, x1 - s[0]), (-dy, s[1] - y0), (dy, y1 - s[1])):
            if p == 0:
                if q < 0:
                    return False
            elif p < 0:
                lo = max(lo, q / p)
            else:
                hi = min(hi, q / p)
        return lo <= hi
    for b in boxes:
        hit = {s[4] for s in segs if crosses(b, s)} | {d[4] for d in discs if b[0] < d[2] and d[0] < b[2] and b[1] < d[3] and d[1] < b[3]}
        for what in sorted(hit):
            errs.append(f"{what} drawn through text {b[4]!r}")
    return errs


def check_all(files, captions):
    """files: name -> text for the 3 exports and 6 variants. Returns name -> errors."""
    out = {}
    for name, text in files.items():
        errs = check_tokens(text)
        if name in EXPORT_SHA256 and hashlib.sha256(text.encode()).hexdigest() != EXPORT_SHA256[name]:
            errs.append("export differs from its pinned hash")
        try:
            errs += check_common(name, text, captions)
            if name not in EXPORT_SHA256:
                errs += check_variant(name, text, captions, files[base_of(name)])
            errs += check_layout(text)
        except Exception as e:   # malformed XML, or a file missing what the checks read
            errs.append(f"not well-formed or not checkable: {type(e).__name__}: {e}")
        out[name] = errs
    seen = {}
    for name, text in files.items():
        if name in EXPORT_SHA256:   # the exports each use t and d; they are never inlined beside the variants
            continue
        for i in re.findall(r'\sid="([^"]+)"', text):
            if i in seen and seen[i] != name:
                out[name].append(f"id {i!r} also used in {seen[i]}; inlined on one page they would clash")
            seen.setdefault(i, name)
    return out


# Export failures known and held unchanged pending a decision, by exact message. Reported on every run, not fixed.
# Each entry must still occur, so a fixed export forces its entry out of this list. The 13 found when this gate was
# written (fallbacks, fig 1's two accent elements, grid lines through 3 labels) were fixed in house_figures.py on
# 2026-10-11; the list is empty.
HELD = {F1: [], F2: [], F3: []}


FAULTS = [   # (file, find, replace, error the check must raise); each find must occur in the clean render
    # the root cause on the site: size set on svg{}, which a host scoping rules below the root never applies
    ("fig1_detection_vs_ceiling.site.svg", "text{font-size:13px}", "svg{font-size:13px}", "root svg{} rule"),
    ("fig3_found_during_after.narrow.svg", "text{font-size:13px}", "svg{font-size:13px}", "root svg{} rule"),
    (F2, "  .tick { font-size: 11px; }", "  svg { font-size: 11px; }\n  .tick { font-size: 11px; }", "root svg{} rule"),
    # a footnote clipped: the audit note pushed off the left edge, and the axis caption lengthened past the right
    (F3, 'x="676.3" y="136" text-anchor="end">', 'x="120.0" y="136" text-anchor="end">', "leaves the viewBox"),
    ("fig3_found_during_after.site.svg", ">3 found by the audit<", ">3 found by the audit, after the synthetic-user study had passed every one of its own checks<", "leaves the viewBox"),
    ("fig1_detection_vs_ceiling.narrow.svg", ">chip and were caught<", ">chip and were caught, of all the sessions that reached it<", "leaves the viewBox"),
    (F1, ">share of sessions that reached the chip and were caught<", ">share of sessions that reached the chip and were caught, of every session in the module 7 population<", "leaves the viewBox"),
    # an arrow drawn over a label, by its shaft and by its head alone
    (F3, "</svg>", '<defs><marker id="ah" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,0 L7,3.5 L0,7 z" class="muted"/></marker></defs>\n'
     '<path d="M560 132 L690 132" class="stroke-muted" marker-end="url(#ah)"/>\n</svg>', "arrow drawn through text '3 found by the audit'"),
    ("fig3_found_during_after.site.svg", "</svg>", '<defs><marker id="ah" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0,0 L7,3.5 L0,7 z" class="muted"/></marker></defs>\n'
     '<line x1="20" y1="13" x2="40" y2="13" class="s-muted" marker-end="url(#ah)"/>\n</svg>', "arrowhead drawn through text 'retrieval engine'"),
    ("fig1_detection_vs_ceiling.narrow.svg", "</svg>", '<path d="M60 14 L100 14" class="s-muted" marker-end="url(#x)"/>\n</svg>', "arrow drawn through text '0.50, activation'"),
    # colors
    ("fig2_survival_grid.site.svg", 'class="ink"><title>dead chip 1.00, reseed 1', 'fill="#1d1c1a"><title>dead chip 1.00, reseed 1', 'fill="#1d1c1a" outside'),
    ("fig3_found_during_after.site.svg", "var(--accent,#8e3041)", "var(--brand,#8e3041)", "not a site token"),
    ("fig2_survival_grid.narrow.svg", "var(--ink,#1d1c1a)}", "var(--ink,#1f2328)}", "does not match the token"),
    ("fig1_detection_vs_ceiling.site.svg", ".muted{fill:var(--ink-muted,#55524c)}", ".muted{fill:#55524c}", "not a token variable"),
    # sizes
    ("fig1_detection_vs_ceiling.narrow.svg", 'class="ink">0.50, activation<', 'class="ink" font-size="12">0.50, activation<', "font sizes"),
    ("fig2_survival_grid.narrow.svg", "text{font-size:13px}", "text{font-size:11.5px}", "font sizes"),
    (F1, 'class="ink" x="216" y="38"', 'class="ink" font-size="14" x="216" y="38"', "overridden by a stylesheet rule"),
    (F3, " font-size: 12px; }", " }", "no font size of its own"),
    # text on text, marks and lines through text
    ("fig2_survival_grid.site.svg", '>reseed 1</text>', ' dx="-60">reseed 1</text>', "collides with text"),
    (F2, 'x="386.0" y="28"', 'x="280.0" y="28"', "collides with text"),
    ("fig1_detection_vs_ceiling.site.svg", ">9 of 19</text>", ' dy="12">9 of 19</text>', "drawn through text '9 of 19'"),
    ("fig3_found_during_after.narrow.svg", ">synthetic-user platform<", ' dy="22">synthetic-user platform<', "drawn through text 'synthetic-user platform'"),
    ("fig2_survival_grid.narrow.svg", ">archetype mix<", ' dx="60">archetype mix<', "box border drawn through text 'archetype mix'"),
    # accent; and text on an accent fill, in the export and both variants
    (F2, 'class="nofill stroke-accent" stroke-width="2"', 'class="accent"', "drawn on an accent fill"),
    ("fig2_survival_grid.site.svg", 'fill="none" class="s-acc" stroke-width="2"', 'class="acc"', "drawn on an accent fill"),
    ("fig2_survival_grid.narrow.svg", 'fill="none" class="s-acc" stroke-width="2"', 'class="acc"', "drawn on an accent fill"),
    ("fig3_found_during_after.site.svg", 'class="muted" text-anchor="middle">3</text>', 'class="muted" text-anchor="middle" dy="17">3</text>', "text '3' drawn on an accent fill"),
    ("fig2_survival_grid.site.svg", 'class="ink"><title>dead chip 1.00, module 7', 'class="acc"><title>dead chip 1.00, module 7', "accent marks"),
    (F3, '<circle class="ink" cx="597.3"', '<circle class="accent" cx="597.3"', "accent marks"),
    ("fig3_found_during_after.narrow.svg", 'data-emphasis="3 instances an outside audit found"', 'data-emphasis="the late dot"', "not named in the caption"),
    ("fig2_survival_grid.narrow.svg", ' class="s-acc" stroke-width="2" data-emphasis', ' class="s-line" stroke-width="2" data-emphasis', "names an emphasized mark, but"),
    # structure
    ("fig3_found_during_after.site.svg", 'width="640" height=', 'width="560" height=', "does not render at 1:1"),
    ("fig2_survival_grid.narrow.svg", ">archetype mix<", ">arch. mix<", "not export wording"),
    ("fig2_survival_grid.narrow.svg", ">server error /saved<", ' data-full="server error, saved">server error<', "is in no export label"),
    ("fig1_detection_vs_ceiling.site.svg", ">ceiling 0.512<", ">0.512<", "missing from the variant"),
    ("fig2_survival_grid.site.svg", 'class="fill-line"', 'class="fill-grid"', "has no rule"),
    ("fig3_found_during_after.narrow.svg", 'id="fig3-narrow-t"', 'id="fig3-site-t"', "would clash"),
    (F2, '<desc id="d">', '<desc id="t">', "used twice in the file"),
    ("fig1_detection_vs_ceiling.site.svg", "</svg>", "</sv>", "not well-formed"),
]


def fault_cases(clean):
    """Every fault is built from the clean render, so a renamed string fails loudly instead of testing nothing."""
    cases = list(FAULTS)
    for fname, tag in (("fig1_detection_vs_ceiling.narrow.svg", "title"), ("fig3_found_during_after.site.svg", "desc"), (F2, "desc")):
        el = re.search(rf'<{tag} id="[^"]*">[^<]*</{tag}>', clean[fname]).group(0)
        cases.append((fname, el, "", f"missing or empty <{tag}>"))
    tip = re.search(r"<title>1 instance\(s\) found 13.9[^<]*</title>", clean["fig3_found_during_after.narrow.svg"]).group(0)
    cases.append(("fig3_found_during_after.narrow.svg", tip, "", "data mark <circle> without <title>"))
    for n in EXPORT_SHA256:
        cases.append((n, "</svg>", "</svg> ", "pinned hash"))
    return cases


def run_faults(clean, captions):
    missed, cases = 0, fault_cases(clean)
    for i, (fname, find, repl, expect) in enumerate(cases):
        if find not in clean[fname]:
            print(f"FAIL fault {i}: pattern not in the clean {fname}: {find!r}")
            missed += 1
            continue
        files = dict(clean)
        files[fname] = clean[fname].replace(find, repl, 1)
        errs = check_all(files, captions)[fname]
        if not any(expect in e for e in errs):
            print(f"FAIL fault {i} in {fname} not caught: expected {expect!r}, got {errs}")
            missed += 1
    return missed, len(cases)


def verify():
    """Re-render, compare with disk, check every file, then confirm the checks catch injected faults. Writes nothing."""
    captions = CAPTIONS.read_text()
    fresh = renders()
    disk = {n: (OUT / n).read_text() if (OUT / n).exists() else None for n in fresh}
    files = {n: t for n, t in disk.items() if t is not None}
    results = check_all(files, captions)
    bad = held_n = 0
    for n in disk:
        errs, held = [], []
        if disk[n] is None:
            errs.append("missing on disk")
        elif fresh[n] != disk[n]:
            errs.append("file on disk differs from a re-render of the sources")
        for e in results.get(n, []):
            (held if e in HELD.get(n, []) else errs).append(e)
        errs += [f"held failure no longer occurs, remove it from HELD: {e}" for e in HELD.get(n, []) if e not in results.get(n, [])]
        bad += bool(errs)
        held_n += len(held)
        print(("FAIL " if errs else "held " if held else "ok   ") + n + "".join(f"\n     {e}" for e in errs)
              + "".join(f"\n     held: {e}" for e in held))
    if bad:
        return 1
    missed, n = run_faults(files, captions)
    print(f"{'FAIL' if missed else 'ok  '} fault injection: {n - missed} of {n} injected faults caught")
    if held_n:
        print(f"note {held_n} export failures held unchanged, pending a decision on the exports")
    return 1 if missed else 0


if __name__ == "__main__":
    if "--verify" in sys.argv:
        sys.exit(verify())
    for name, text in renders().items():
        if name not in EXPORT_SHA256:
            (OUT / name).write_text(text)
    print("6 variants ->", OUT)
