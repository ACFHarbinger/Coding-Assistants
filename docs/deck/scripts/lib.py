"""Drawing primitives for the Rogue Play decks: cards, typed diagram nodes, native
tables and charts. Ported from the Project Dark Star deck kit with this repo's palette."""
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION, XL_TICK_LABEL_POSITION
from pptx.oxml.ns import qn
from lxml import etree

# Rogue Play deck palette: deep indigo night, paper white, teal / gold / pink accents.
BG = "111827"; CARD = "202B40"; LINE = "34445F"; TEAL = "65D8D0"; AMBER = "F5CA76"
TXT = "EDF3FF"; MUTED = "B0BED4"; ROSE = "EC91BB"; VIOLET = "A78BFA"; DARK = "0B1220"
FONT = "Calibri"


def rgb(h):
    return RGBColor.from_string(h)


def _tb(s, x, y, w, h, wrap=True):
    t = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = t.text_frame
    tf.word_wrap = wrap
    tf.margin_left = tf.margin_right = Inches(0.01)
    tf.margin_top = tf.margin_bottom = 0
    return t, tf


def _run(p, text, size, color, bold=False, italic=False):
    r = p.add_run()
    r.text = text
    f = r.font
    f.name = FONT
    f.size = Pt(size)
    f.bold = bold
    f.italic = italic
    f.color.rgb = rgb(color)
    return r


def text(s, x, y, w, h, t, size=13, color=TXT, bold=False, align="l", anchor="t", italic=False, name=None, spacing=None):
    """t may be str or list of str / list of (str,dict) paragraphs"""
    sh, tf = _tb(s, x, y, w, h)
    tf.vertical_anchor = {"t": MSO_ANCHOR.TOP, "m": MSO_ANCHOR.MIDDLE, "b": MSO_ANCHOR.BOTTOM}[anchor]
    paras = t if isinstance(t, list) else [t]
    exp = []
    for para in paras:
        if isinstance(para, tuple):
            exp += [(q, para[1]) for q in para[0].split("\n")]
        else:
            exp += para.split("\n")
    paras = exp
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}[align]
        if spacing:
            p.space_after = Pt(spacing)
        if isinstance(para, tuple):
            txt, o = para
        else:
            txt, o = para, {}
        _run(p, txt, o.get("size", size), o.get("color", color), o.get("bold", bold), o.get("italic", italic))
    if name:
        sh.name = name
    return sh


def box(s, x, y, w, h, fill=CARD, line=LINE, lw=1.0, rounded=True, shape=None, name=None, dash=False):
    st = shape or (MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE)
    sh = s.shapes.add_shape(st, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded and st == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = min(0.12, 0.12 * 0.6 / max(h, 0.3))
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(fill)
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = rgb(line)
        sh.line.width = Pt(lw)
        if dash:
            ln = sh.line._get_or_add_ln()
            d = etree.SubElement(ln, qn("a:prstDash"))
            d.set("val", "dash")
    sh.shadow.inherit = False
    if name:
        sh.name = name
    return sh


def node(s, x, y, w, h, t, kind="dim", size=12, sub=None, bold=True, align="c"):
    """Labelled diagram block. kind: teal, amber, dim, solid, asolid, rose, violet, ghost"""
    spec = {
        "teal": (CARD, TEAL, TXT), "amber": (CARD, AMBER, TXT), "dim": (CARD, LINE, TXT),
        "solid": (TEAL, TEAL, DARK), "asolid": (AMBER, AMBER, DARK), "rose": (CARD, ROSE, TXT),
        "violet": (CARD, VIOLET, TXT), "ghost": (None, LINE, MUTED),
    }[kind]
    sh = box(s, x, y, w, h, fill=spec[0], line=spec[1], lw=1.25, dash=(kind == "ghost"))
    tf = sh.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.06)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER}[align]
    _run(p, t, size, spec[2], bold)
    if sub:
        p2 = tf.add_paragraph()
        p2.alignment = p.alignment
        _run(p2, sub, max(size - 2, 10), MUTED if spec[0] != TEAL and spec[0] != AMBER else DARK)
    return sh


def arr(s, x1, y1, x2, y2, color=MUTED, w=1.5, dash=False, head=True, both=False):
    c = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(w)
    ln = c.line._get_or_add_ln()
    if dash:
        d = etree.SubElement(ln, qn("a:prstDash"))
        d.set("val", "dash")
    if both:
        h = etree.SubElement(ln, qn("a:headEnd"))
        h.set("type", "triangle")
    if head:
        t = etree.SubElement(ln, qn("a:tailEnd"))
        t.set("type", "triangle")
        t.set("w", "med")
        t.set("len", "med")
    return c


def poly(s, pts, color=MUTED, w=1.5, dash=False):
    """polyline with arrow on the last segment"""
    for i in range(len(pts) - 1):
        arr(s, *pts[i], *pts[i + 1], color=color, w=w, dash=dash, head=(i == len(pts) - 2))


def circle(s, cx, cy, r, fill=TEAL, line=None, t=None, size=11, color=DARK):
    sh = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx - r), Inches(cy - r), Inches(2 * r), Inches(2 * r))
    sh.fill.solid(); sh.fill.fore_color.rgb = rgb(fill)
    if line:
        sh.line.color.rgb = rgb(line)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    if t:
        tf = sh.text_frame
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
        _run(p, t, size, color, True)
    return sh


def card(s, x, y, w, h, head, body, accent=TEAL, hs=11.5, bs=13):
    box(s, x, y, w, h, fill=CARD, line=LINE)
    text(s, x + 0.18, y + 0.14, w - 0.36, 0.3, head.upper(), size=hs, color=accent, bold=True)
    text(s, x + 0.18, y + 0.5, w - 0.36, h - 0.6, body, size=bs, color=TXT)


def caption(s, t, y=6.62):
    text(s, 0.66, y, 12.0, 0.25, t, size=10, color=MUTED)


# ---------------------------------------------------------------- tables
def table(s, x, y, w, colw, rows, rowh=0.42, size=12, head_color=TEAL, first_col_bold=True, hsize=11):
    nr, nc = len(rows), len(rows[0])
    gs = s.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(rowh * nr))
    tbl = gs.table
    # strip style banding
    tblPr = tbl._tbl.tblPr
    tblPr.set("firstRow", "0"); tblPr.set("bandRow", "0")
    tot = sum(colw)
    for i, cw in enumerate(colw):
        tbl.columns[i].width = Inches(w * cw / tot)
    for r in range(nr):
        tbl.rows[r].height = Inches(rowh)
        for c in range(nc):
            cell = tbl.cell(r, c)
            val = rows[r][c]
            col = None
            if isinstance(val, tuple):
                val, col = val
            cell.fill.solid()
            cell.fill.fore_color.rgb = rgb(BG if r == 0 else CARD)
            cell.margin_left = cell.margin_right = Inches(0.1)
            cell.margin_top = cell.margin_bottom = Inches(0.04)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame; tf.word_wrap = True
            p = tf.paragraphs[0]
            if r == 0:
                _run(p, str(val).upper(), hsize, head_color, True)
            else:
                _run(p, str(val), size, col or (TXT if c else TXT), bold=(c == 0 and first_col_bold))
            # borders
            tcPr = cell._tc.get_or_add_tcPr()
            for tag in ("a:lnL", "a:lnR", "a:lnT", "a:lnB"):
                ln = etree.SubElement(tcPr, qn(tag)); ln.set("w", "9525")
                sf = etree.SubElement(ln, qn("a:solidFill")); cl = etree.SubElement(sf, qn("a:srgbClr")); cl.set("val", LINE)
            # schema order: borders must precede fill → move fill to end
            for f in tcPr.findall(qn("a:solidFill")):
                tcPr.remove(f); tcPr.append(f)
    return tbl


# ---------------------------------------------------------------- charts
def _axis_style(ax, size=11, grid=True, title=None, numfmt=None):
    ax.tick_labels.font.size = Pt(size)
    ax.tick_labels.font.color.rgb = rgb(MUTED)
    ax.tick_labels.font.name = FONT
    ax.format.line.color.rgb = rgb(LINE)
    ax.has_major_gridlines = grid
    if grid:
        ax.major_gridlines.format.line.color.rgb = rgb(LINE)
        ax.major_gridlines.format.line.width = Pt(0.5)
    if numfmt:
        ax.tick_labels.number_format = numfmt
        ax.tick_labels.number_format_is_linked = False
    if title:
        ax.has_title = True
        tf = ax.axis_title.text_frame
        tf.text = title
        r = tf.paragraphs[0].runs[0]
        r.font.size = Pt(11); r.font.color.rgb = rgb(MUTED); r.font.bold = False; r.font.name = FONT


def chart(s, kind, x, y, w, h, cats=None, series=None, colors=None, legend=True, labels=False, xt=None, yt=None,
          numfmt=None, lblfmt=None, smooth=False, xy=None, gap=60, overlap=None, ymin=None, ymax=None, xmin=None, xmax=None,
          marker=False, log=False, lw=2.25, xnum=None):
    colors = colors or [TEAL, AMBER, ROSE, VIOLET]
    if xy is not None:
        cd = XyChartData()
        for name, pts in xy:
            sr = cd.add_series(name)
            for px, py in pts:
                sr.add_data_point(px, py)
    else:
        cd = CategoryChartData()
        cd.categories = cats
        for name, vals in series:
            cd.add_series(name, vals)
    gf = s.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd)
    ch = gf.chart
    ch.font.name = FONT; ch.font.size = Pt(11); ch.font.color.rgb = rgb(MUTED)
    ch.has_title = False
    ch.has_legend = legend and len(cd._series) > 1
    if ch.has_legend:
        ch.legend.position = XL_LEGEND_POSITION.BOTTOM
        ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(11); ch.legend.font.color.rgb = rgb(TXT)
    # transparent plot
    cs = ch._chartSpace
    spPr = cs.find(qn("c:spPr"))
    if spPr is None:
        spPr = etree.SubElement(cs, qn("c:spPr"))
        # c:spPr must come before c:txPr
        txPr = cs.find(qn("c:txPr"))
        if txPr is not None:
            cs.remove(spPr); txPr.addprevious(spPr)
    for ch_ in list(spPr):
        spPr.remove(ch_)
    etree.SubElement(spPr, qn("a:noFill"))
    ln = etree.SubElement(spPr, qn("a:ln")); etree.SubElement(ln, qn("a:noFill"))
    plot = ch.plots[0]
    isbar = kind in (XL_CHART_TYPE.COLUMN_CLUSTERED, XL_CHART_TYPE.COLUMN_STACKED, XL_CHART_TYPE.BAR_CLUSTERED, XL_CHART_TYPE.BAR_STACKED)
    if isbar:
        plot.gap_width = gap
        if overlap is not None:
            plot.overlap = overlap
    for i, sr in enumerate(plot.series):
        c = colors[i % len(colors)]
        if isbar or kind == XL_CHART_TYPE.RADAR_FILLED:
            sr.format.fill.solid(); sr.format.fill.fore_color.rgb = rgb(c)
            sr.format.line.fill.background()
        else:
            sr.format.line.color.rgb = rgb(c)
            sr.format.line.width = Pt(lw)
            sr.smooth = smooth
            if marker:
                from pptx.enum.chart import XL_MARKER_STYLE
                sr.marker.style = XL_MARKER_STYLE.CIRCLE; sr.marker.size = 7
                sr.marker.format.fill.solid(); sr.marker.format.fill.fore_color.rgb = rgb(c)
                sr.marker.format.line.color.rgb = rgb(c)
            else:
                from pptx.enum.chart import XL_MARKER_STYLE
                sr.marker.style = XL_MARKER_STYLE.NONE
    if labels:
        plot.has_data_labels = True
        dl = plot.data_labels
        dl.font.size = Pt(11); dl.font.color.rgb = rgb(TXT); dl.font.name = FONT
        if lblfmt:
            dl.number_format = lblfmt; dl.number_format_is_linked = False
        if kind in (XL_CHART_TYPE.COLUMN_CLUSTERED, XL_CHART_TYPE.BAR_CLUSTERED):
            dl.position = XL_LABEL_POSITION.OUTSIDE_END
        elif kind in (XL_CHART_TYPE.COLUMN_STACKED, XL_CHART_TYPE.BAR_STACKED):
            dl.position = XL_LABEL_POSITION.CENTER
            dl.font.color.rgb = rgb(DARK); dl.font.bold = True
    if kind != XL_CHART_TYPE.RADAR_FILLED and kind != XL_CHART_TYPE.RADAR_MARKERS and kind != XL_CHART_TYPE.RADAR:
        _axis_style(ch.category_axis, grid=False, title=xt, numfmt=xnum)
        try:
            ch.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
        except Exception:
            pass
        _axis_style(ch.value_axis, grid=True, title=yt, numfmt=numfmt)
        va = ch.value_axis
        if ymin is not None: va.minimum_scale = ymin
        if ymax is not None: va.maximum_scale = ymax
        if xy is not None:
            ca = ch.category_axis
            if xmin is not None: ca.minimum_scale = xmin
            if xmax is not None: ca.maximum_scale = xmax
            ca.has_major_gridlines = False
        if log:
            sc = va._element.find(qn("c:scaling"))
            lb = etree.Element(qn("c:logBase")); lb.set("val", "10")
            sc.insert(0, lb)
    else:
        va = ch.value_axis
        va.tick_labels.font.size = Pt(10); va.tick_labels.font.color.rgb = rgb(MUTED)
        va.major_gridlines.format.line.color.rgb = rgb(LINE)
        va.format.line.color.rgb = rgb(LINE)
        ch.category_axis.tick_labels.font.size = Pt(12); ch.category_axis.tick_labels.font.color.rgb = rgb(TXT)
        if ymin is not None: va.minimum_scale = ymin
        if ymax is not None: va.maximum_scale = ymax
    return ch


# ================= reference-style (pastel token / trapezoid) diagram kit =================
PAL = {  # fill, outline  (pastels pop on the dark slide, like the reference figure)
    "x": ("FFD9A8", "E0A85A"),    # data / input x      (orange)
    "xp": ("D2BFEF", "A58AD6"),   # output x'           (purple)
    "z": ("AFCDF0", "6FA0D6"),    # latent z / tokens   (blue)
    "g": ("BFE5C3", "7DBA86"),    # function / block    (green)
    "r": ("F5A9A9", "D46F6F"),    # decision / loss     (red)
    "y": ("FFF0A8", "D9C45A"),    # label / reward      (yellow)
    "k": ("2A3B55", "5C7396"),    # frozen / neutral    (slate)
}
ARR = "D8E0EA"


def tok(s, cx, cy, label, kind="x", w=0.46, h=0.78, size=15, sub=None):
    f, l = PAL[kind]
    sh = box(s, cx - w / 2, cy - h / 2, w, h, fill=f, line=l, lw=1.0, rounded=True)
    tf = sh.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    _run(p, label, size, DARK, True)
    if sub:
        text(s, cx - 0.9, cy + h / 2 + 0.03, 1.8, 0.25, sub, size=10, color=MUTED, align="c")
    return sh


def fblock(s, x, y, w, h, label, kind="g", size=13, top=None):
    f, l = PAL[kind]
    sh = box(s, x, y, w, h, fill=f, line=l, lw=1.0, rounded=False if kind == "g" else True)
    tf = sh.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.04); tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    _run(p, label, size, (TXT if kind == "k" else DARK), True)
    if top:
        text(s, x - 0.3, y - 0.26, w + 0.6, 0.22, top, size=10.5, color=TXT, align="c")
    return sh


def trap(s, cx, cy, w, h, kind="enc", fill="g", label=None, top=None, narrow=0.38):
    """Encoder (wide left -> narrow right) or decoder (narrow left -> wide right) trapezoid, centred on (cx, cy)."""
    f, l = PAL[fill]
    # unrotated shape has its own w=h_vis, h=w_vis; rotate 90 / 270 to turn it sideways
    sh = s.shapes.add_shape(MSO_SHAPE.TRAPEZOID, Inches(cx - h / 2), Inches(cy - w / 2), Inches(h), Inches(w))
    sh.rotation = 90 if kind == "enc" else 270
    sh.adjustments[0] = narrow
    sh.fill.solid(); sh.fill.fore_color.rgb = rgb(f)
    sh.line.color.rgb = rgb(l); sh.line.width = Pt(1.0)
    sh.shadow.inherit = False
    if label:
        text(s, cx - w / 2, cy - 0.14, w, 0.28, label, size=11, color=(TXT if fill == "k" else DARK), bold=True, align="c")
    if top:
        text(s, cx - w / 2 - 0.3, cy - h / 2 - 0.25, w + 0.6, 0.22, top, size=10.5, color=TXT, align="c")
    return sh


def parr(s, x1, y1, x2, y2, dash=False, color=ARR, w=1.25, both=False):
    return arr(s, x1, y1, x2, y2, color=color, w=w, dash=dash, both=both)


def rowlabel(s, x, y, w, title, desc, size=13):
    text(s, x, y, w, 0.9, [(title, {"bold": True, "color": TXT, "size": size + 1}), (desc, {"color": MUTED, "size": size - 1})], size=size)


def circ(s, cx, cy, r, label, kind="r", size=12):
    f, l = PAL[kind]
    return circle(s, cx, cy, r, fill=f, line=l, t=label, size=size, color=DARK)
