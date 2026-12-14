#!/usr/bin/env python
"""Build the report: REPORT.md -> report.docx -> report.pdf (through Microsoft Word when it is installed).

usage: build_report.py REPORT.md CONFIG.json CODE_DIR OUT_BASENAME

Markup of REPORT.md (see references/report-structure.md):
  # Chapter title            ## Section         ### Subsection         paragraphs, "- " bullets, | pipe tables |
  @figure path | caption     a picture, scaled to the text width
  @listing file::Symbol | caption     the code of a class, method or top-level name, taken from the real file
  @listing file:10-40 | caption       a range of lines of the real file
  @output path | caption     the text of a file produced by a real run (test results and the like)
  {{file::Symbol}}           inline reference, replaced by "file L12-20"
A missing file, symbol or picture stops the build: a report that quotes code which does not exist is worse than none.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Pt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from codeindex import Tree, fmt  # noqa: E402

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
WIDTH = 467.5
MAX_FIGURE_HEIGHT = 640
PAGE_HEIGHT, BOTTOM_MARGIN, TOP_MARGIN = 841.92, 56.7, 62


class Builder:
    def __init__(self, config, code_dir, base_dir):
        self.config, self.tree, self.base_dir = config, Tree(code_dir), base_dir
        self.code_dir = code_dir
        self.doc = Document()
        section = self.doc.sections[0]
        section.page_width, section.page_height = Pt(595.32), Pt(841.92)
        section.left_margin, section.right_margin = Pt(70.9), Pt(56.7)
        section.top_margin, section.bottom_margin = Pt(62), Pt(56.7)
        normal = self.doc.styles["Normal"]
        normal.font.name, normal.font.size = "Times New Roman", Pt(12)
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
        for level, size, italic in ((1, 14, False), (2, 13, False), (3, 12, True)):
            style = self.doc.styles[f"Heading {level}"]
            style.font.name, style.font.size, style.font.bold, style.font.italic = "Times New Roman", Pt(size), True, italic
            style.font.color.rgb = None
            style.element.rPr.rFonts.set(qn("w:asciiTheme"), "")
            for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
                style.element.rPr.rFonts.attrib.pop(qn(attr), None)
            style.element.rPr.rFonts.set(qn("w:ascii"), "Times New Roman")
            style.element.rPr.rFonts.set(qn("w:hAnsi"), "Times New Roman")
            color = style.element.rPr.find(qn("w:color"))
            if color is not None:
                style.element.rPr.remove(color)
            style.paragraph_format.space_before, style.paragraph_format.space_after = Pt(8), Pt(4)
        self.chapter = 0
        self.counters = [0, 0]

    # ---------- text ----------
    def resolve(self, text):
        def replace(match):
            base, symbol = match.group(1).split("::", 1)
            return self.tree.where(self.base_name(base), symbol)
        return re.sub(r"\{\{(.+?)\}\}", replace, text)

    def base_name(self, path):
        """Accept a path relative to the code folder or a bare file name."""
        rel = path.replace("\\", "/")
        if rel in self.tree.files:
            self.tree.base[os.path.basename(rel)] = rel
            if rel.endswith(".py") and os.path.basename(rel) not in self.tree.sym:
                self.tree.sym[os.path.basename(rel)] = self.tree._index(rel)
            elif rel.endswith(".py"):
                self.tree.sym[os.path.basename(rel)] = self.tree._index(rel)
            return os.path.basename(rel)
        name = os.path.basename(rel)
        if name not in self.tree.base:
            raise SystemExit(f"File not found in the code: {path}")
        return name

    def para(self, text, align=WD_ALIGN_PARAGRAPH.JUSTIFY, bold=False, italic=False, size=12, before=0, after=6,
             keep=False, style=None):
        p = self.doc.add_paragraph(style=style)
        p.alignment = align
        pf = p.paragraph_format
        pf.space_before, pf.space_after, pf.line_spacing, pf.keep_with_next = Pt(before), Pt(after), 1.1, keep
        for i, piece in enumerate(re.split(r"\*\*(.+?)\*\*", self.resolve(text))):
            if piece:
                run = p.add_run(piece)
                run.bold, run.italic, run.font.size = bold or i % 2 == 1, italic, Pt(size)
        return p

    def caption(self, text, keep=False):
        self.para(text, WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=11, before=4, after=8, keep=keep)

    def heading(self, level, text):
        p = self.doc.add_heading(text, level)
        if level == 1:
            p.paragraph_format.page_break_before = True
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER

    def code(self, text, numbered_from=None):
        lines = text.split("\n")
        width = len(str((numbered_from or 0) + len(lines)))
        for i, line in enumerate(lines):
            shown = f"{numbered_from + i:>{width}}  {line}" if numbered_from else line
            p = self.doc.add_paragraph()
            pf = p.paragraph_format
            pf.space_before = pf.space_after = Pt(0)
            pf.line_spacing, pf.left_indent, pf.right_indent, pf.widow_control = Pt(8), Pt(5), Pt(5), False
            run = p.add_run(shown or " ")
            run.font.name, run.font.size = "Courier New", Pt(7)
            ppr = p._p.get_or_add_pPr()
            ppr.append(parse_xml(f'<w:pBdr {nsdecls("w")}>' + "".join(
                f'<w:{s} w:val="single" w:sz="4" w:space="3" w:color="A6A6A6"/>'
                for s in ("top", "left", "bottom", "right")) + "</w:pBdr>"))
            ppr.append(parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="F5F5F5"/>'))

    def table(self, rows):
        count = max(len(r) for r in rows)
        table = self.doc.add_table(rows=len(rows), cols=count)
        table.style, table.alignment, table.autofit = "Table Grid", WD_TABLE_ALIGNMENT.LEFT, True
        for i, row in enumerate(rows):
            tr = table.rows[i]._tr.get_or_add_trPr()
            tr.append(OxmlElement("w:cantSplit"))
            if i == 0:
                tr.append(OxmlElement("w:tblHeader"))
            for j in range(count):
                cell = table.cell(i, j)
                paragraph = cell.paragraphs[0]
                paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER if i == 0 else WD_ALIGN_PARAGRAPH.LEFT
                run = paragraph.add_run(self.resolve(row[j] if j < len(row) else ""))
                run.font.size, run.bold = Pt(10), i == 0
                if i == 0:
                    cell._tc.get_or_add_tcPr().append(
                        parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="D9E2F3"/>'))
        self.para("", size=6, after=4)

    def figure(self, path, caption):
        full = os.path.join(self.base_dir, path)
        if not os.path.exists(full):
            raise SystemExit(f"Picture not found: {path}")
        from PIL import Image
        with Image.open(full) as im:
            ratio, natural = im.height / im.width, im.width * 0.75
        svg = os.path.splitext(full)[0] + ".svg"
        if os.path.exists(svg):
            # the PNG beside an SVG is drawn at several times its size, the SVG gives the true size
            with open(svg, encoding="utf-8") as f:
                m = re.search(r'<svg[^>]*\swidth="([\d.]+)"', f.read(2000))
            natural = float(m.group(1)) * 0.75 if m else natural
        else:
            svg = None
        p = self.doc.add_paragraph()
        p.alignment, p.paragraph_format.keep_with_next = WD_ALIGN_PARAGRAPH.CENTER, True
        # every figure stays upright; a wide one is shrunk to the text width instead of being turned
        width = min(WIDTH, MAX_FIGURE_HEIGHT / ratio, natural)     # never enlarge a small picture until it blurs
        label = caption.split(":", 1)[0].strip()
        if label in self.fit_heights:
            # an earlier build showed this figure jumping to the next page, so it takes the space left instead
            width = min(width, self.fit_heights[label] / ratio)
        inline = p.add_run().add_picture(full, width=Pt(width))
        self.figure_heights[label] = width * ratio
        if svg:
            self.attach_svg(inline, svg)
        self.caption(caption)

    def attach_svg(self, inline, svg_path):
        """
        Puts the SVG next to the PNG the way Word 2016 and later store it: the PNG stays for old
        readers, Word shows and prints the SVG, so the PDF keeps the diagram as vectors.
        """
        from docx.opc.constants import RELATIONSHIP_TYPE as RT
        from docx.opc.packuri import PackURI
        from docx.opc.part import Part
        self.svg_count = getattr(self, "svg_count", 0) + 1
        with open(svg_path, "rb") as f:
            blob = f.read()
        part = Part(PackURI(f"/word/media/diagram{self.svg_count}.svg"), "image/svg+xml", blob, self.doc.part.package)
        rid = self.doc.part.relate_to(part, RT.IMAGE)
        blip = inline._inline.graphic.graphicData.pic.blipFill.blip
        blip.append(parse_xml(
            '<a:extLst xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<a:ext uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}">'
            '<asvg:svgBlip xmlns:asvg="http://schemas.microsoft.com/office/drawing/2016/SVG/main" '
            f'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:embed="{rid}"/>'
            '</a:ext></a:extLst>'))

    def listing(self, source, caption):
        if "::" in source:
            path, symbol = source.split("::", 1)
            base = self.base_name(path)
            if symbol not in self.tree.sym.get(base, {}):
                raise SystemExit(f"Symbol not found: {source}")
            start = self.tree.sym[base][symbol][0]
            self.code(self.tree.code(base, symbol), numbered_from=start)
        else:
            path, _, span = source.rpartition(":")
            base = self.base_name(path)
            a, b = (int(x) for x in span.split("-"))
            self.code("\n".join(self.tree.lines(base, a, b)), numbered_from=a)
        self.caption(caption)

    # ---------- cover and contents ----------
    def behind_text(self, picture_path, width, height):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        run = p.add_run()
        inline = run.add_picture(picture_path, width=Pt(width), height=Pt(height))._inline
        graphic = inline.find(qn("a:graphic"))
        docpr = inline.find(qn("wp:docPr"))
        anchor = parse_xml(
            f'<wp:anchor {nsdecls("wp", "a", "r")} distT="0" distB="0" distL="0" distR="0" simplePos="0" '
            f'relativeHeight="0" behindDoc="1" locked="0" layoutInCell="1" allowOverlap="1">'
            f'<wp:simplePos x="0" y="0"/>'
            f'<wp:positionH relativeFrom="page"><wp:align>center</wp:align></wp:positionH>'
            f'<wp:positionV relativeFrom="page"><wp:align>center</wp:align></wp:positionV>'
            f'<wp:extent cx="{int(width * 12700)}" cy="{int(height * 12700)}"/><wp:wrapNone/>'
            f'<wp:docPr id="{docpr.get("id")}" name="border"/></wp:anchor>')
        anchor.append(graphic)
        inline.getparent().replace(inline, anchor)

    def cover(self):
        c = self.config
        self.behind_text(os.path.join(ASSETS, "border.png"), 560, 800)
        center = WD_ALIGN_PARAGRAPH.CENTER
        self.para(c.get("ministry", "MINISTRY OF SCIENCE AND TECHNOLOGY"), center, bold=True, before=30, after=0)
        self.para(c.get("institute", "POSTS AND TELECOMMUNICATIONS INSTITUTE OF TECHNOLOGY"), center, bold=True, after=14)
        p = self.doc.add_paragraph()
        p.alignment = center
        p.add_run().add_picture(os.path.join(ASSETS, "logo.png"), width=Pt(105))
        self.para(c.get("course", "INFORMATION SYSTEM ANALYSIS AND DESIGN"), center, bold=True, size=13, before=18)
        self.para(c.get("essay", "ESSAY"), center, bold=True, size=12)
        self.para(c["title"].upper(), center, bold=True, size=17, before=10, after=4)
        if c.get("subtitle"):
            self.para(c["subtitle"], center, italic=True, size=13, after=24)
        for label, key in (("Lecturer", "lecturer"), ("Class", "class"), ("Group", "group"),
                           ("Student Name", "student"), ("Student ID", "student_id")):
            if c.get(key):
                q = self.para(f"{label}\t: {c[key]}", WD_ALIGN_PARAGRAPH.LEFT, bold=True, size=13, after=2)
                q.paragraph_format.left_indent = Pt(85)
                q.paragraph_format.tab_stops.add_tab_stop(Pt(185))
        self.para(c.get("place", "Hà Nội") + " – " + str(c.get("year", 2026)), center, bold=True, size=13, before=50)

    def contents(self):
        p = self.para("TABLE OF CONTENTS", WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=14, after=8)
        p.paragraph_format.page_break_before = True
        toc = self.doc.add_paragraph().add_run()
        for kind, text in (("begin", None), (None, 'TOC \\o "1-2" \\h \\z \\u'), ("separate", None),
                           ("text", "Update this field in Word"), ("end", None)):
            if kind == "text":
                toc.add_text(text)
            elif kind:
                e = OxmlElement("w:fldChar")
                e.set(qn("w:fldCharType"), kind)
                toc._r.append(e)
            else:
                e = OxmlElement("w:instrText")
                e.set(qn("xml:space"), "preserve")
                e.text = text
                toc._r.append(e)
        footer = self.doc.sections[0].footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = footer.add_run()
        run.font.size = Pt(11)
        for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
            if kind:
                e = OxmlElement("w:fldChar")
                e.set(qn("w:fldCharType"), kind)
            else:
                e = OxmlElement("w:instrText")
                e.text = text
            run._r.append(e)
        self.doc.sections[0].different_first_page_header_footer = True

    # ---------- document ----------
    def render(self, markdown):
        lines = markdown.split("\n")
        i = 0
        while i < len(lines):
            line = lines[i].rstrip()
            if not line:
                i += 1
            elif line.startswith("#"):
                level = len(line) - len(line.lstrip("#"))
                self.heading(level, line[level:].strip())
                i += 1
            elif line.startswith("@figure "):
                path, _, caption = line[8:].partition("|")
                self.figure(path.strip(), caption.strip())
                i += 1
            elif line.startswith("@listing "):
                source, _, caption = line[9:].partition("|")
                self.listing(source.strip(), caption.strip())
                i += 1
            elif line.startswith("@output "):
                path, _, caption = line[8:].partition("|")
                full = os.path.join(self.base_dir, path.strip())
                if not os.path.exists(full):
                    raise SystemExit(f"Output of a real run not found: {path}")
                self.code(open(full, encoding="utf-8").read().rstrip())
                self.caption(caption.strip())
                i += 1
            elif line.startswith("@appendix"):
                self.appendix()
                i += 1
            elif line.startswith("|"):
                rows = []
                while i < len(lines) and lines[i].startswith("|"):
                    cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                    if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                        rows.append(cells)
                    i += 1
                self.table(rows)
            elif line.startswith(("Table ", "Listing ")) and re.match(r"(Table|Listing) [\dA-Z.]+[.:]", line):
                self.caption(line, keep=True)
                i += 1
            elif line.startswith("- "):
                p = self.para("•\t" + line[2:], after=3)
                p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Pt(18), Pt(-14)
                i += 1
            else:
                self.para(line)
                i += 1

    def appendix(self):
        files = sorted(f for f in self.tree.files if self.tree.files[f] and not f.startswith(("node_modules", ".")))
        for n, rel in enumerate(files, 1):
            self.heading(3, f"A.{n} {rel}")
            self.code("\n".join(self.tree.files[rel]), numbered_from=1)
            self.para("", size=6, after=4)


def to_pdf(docx_path, pdf_path):
    """Word updates the table of contents and exports the PDF."""
    script = (
        "$w=New-Object -ComObject Word.Application;$w.Visible=$false;"
        f"$d=$w.Documents.Open('{docx_path}');"
        "foreach($t in $d.TablesOfContents){$t.Update()};$d.Fields.Update()|Out-Null;$d.Save();"
        f"$d.ExportAsFixedFormat('{pdf_path}',17);$p=$d.ComputeStatistics(2);$d.Close(0);$w.Quit();$p")
    done = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True, errors="replace")
    if done.returncode or not os.path.exists(pdf_path):
        print("Word could not export the PDF; report.docx is ready:", done.stderr[-600:])
        return None
    return done.stdout.strip()


def find_gaps(pdf_path, fit_heights, figure_heights):
    """
    Looks for a figure that Word pushed to the next page, leaving the page before it half empty, and
    records a smaller height for it that fits the space left. Returns the labels changed this time.
    """
    import re
    import pymupdf
    pdf = pymupdf.open(pdf_path)
    bottom_limit = PAGE_HEIGHT - BOTTOM_MARGIN
    changed = []
    for i in range(1, len(pdf)):
        page = pdf[i]
        for block in page.get_text("blocks"):
            m = re.match(r"(Figure \d+\.\d+):", block[4].strip())
            if not m:
                continue
            label, caption_top = m.group(1), block[1]
            if label not in figure_heights:
                continue
            # the figure may be vector drawing, so its size comes from the build, not from the PDF
            height = figure_heights[label]
            # only the figure at the top of its page can have been pushed there
            if caption_top - height > TOP_MARGIN + 25:
                continue
            prev = pdf[i - 1]
            ends = [b[3] for b in prev.get_text("blocks") if b[3] < bottom_limit - 5]
            ends += [r["bbox"][3] for r in prev.get_image_info() if r["bbox"][3] < bottom_limit]
            if not ends:
                continue
            space = bottom_limit - max(ends) - 50          # room for the caption and spacing
            if space > 150 and space >= 0.5 * height and space < height:
                if fit_heights.get(label, 1e9) > space:
                    fit_heights[label] = space
                    changed.append(label)
    return changed


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    markdown_path, config_path, code_dir, out_base = sys.argv[1:]
    with open(config_path, encoding="utf-8") as f:
        config = json.load(f)
    docx_path, pdf_path = os.path.abspath(out_base + ".docx"), os.path.abspath(out_base + ".pdf")
    fit_heights = {}
    for attempt in range(7):
        builder = Builder(config, code_dir, os.path.dirname(os.path.abspath(markdown_path)))
        builder.fit_heights = fit_heights
        builder.figure_heights = {}
        builder.cover()
        builder.contents()
        with open(markdown_path, encoding="utf-8") as f:
            builder.render(f.read())
        builder.doc.core_properties.author = config.get("student", "")
        builder.doc.core_properties.title = config["title"]
        builder.doc.save(docx_path)
        pages = to_pdf(docx_path, pdf_path)
        if not pages:
            break
        changed = find_gaps(pdf_path, fit_heights, builder.figure_heights)
        print(f"build {attempt + 1}: {pages} pages, figures shrunk to close a gap: {changed}")
        if not changed:
            break
    if pages:
        try:
            import pymupdf
            pdf = pymupdf.open(pdf_path)
            pdf.set_metadata({**pdf.metadata, "author": config.get("student", ""), "title": config["title"]})
            pdf.saveIncr()
        except ImportError:
            pass
    print("docx", docx_path, "| pdf", pdf_path if pages else None, "| pages", pages)


if __name__ == "__main__":
    main()
