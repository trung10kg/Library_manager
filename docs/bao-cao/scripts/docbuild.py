"""Cac ham dung tai lieu Word tren nen file mau (python-docx + XML tho)."""
from __future__ import annotations

import copy
import re
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Emu
from PIL import Image

W_NS = nsdecls("w")
MONO = '<w:rFonts w:ascii="Courier New" w:eastAsia="Courier New" w:hAnsi="Courier New" w:cs="Courier New"/>'


def x(s: str) -> str:
    return escape(s, {'"': "&quot;"})


def runs(text: str, base_rpr: str = "", code_sz: int = 23) -> str:
    """Chuyen `code` va **dam** thanh cac run."""
    out = []
    for part in re.split(r"(`[^`]+`|\*\*[^*]+\*\*)", text):
        if not part:
            continue
        if part.startswith("`"):
            rpr = f"<w:rPr>{MONO}<w:sz w:val=\"{code_sz}\"/><w:szCs w:val=\"{code_sz}\"/></w:rPr>"
            out.append(f'<w:r>{rpr}<w:t xml:space="preserve">{x(part[1:-1])}</w:t></w:r>')
        elif part.startswith("**"):
            out.append(f'<w:r><w:rPr><w:b/><w:bCs/>{base_rpr}</w:rPr><w:t xml:space="preserve">{x(part[2:-2])}</w:t></w:r>')
        else:
            rpr = f"<w:rPr>{base_rpr}</w:rPr>" if base_rpr else ""
            out.append(f'<w:r>{rpr}<w:t xml:space="preserve">{x(part)}</w:t></w:r>')
    return "".join(out)


class Report:
    def __init__(self, template: str):
        self.doc = Document(template)
        self.body = self.doc.element.body
        self.fig_no = {}
        self.tab_no = {}
        self.code_no = {}
        self.chapter = 0
        self._num_next = 100
        self.usable_w = Cm(16.0)

    # ---------------------------------------------------------------- co ban
    def _append(self, xml: str):
        el = parse_xml(xml)
        self.body.insert(len(self.body) - 1, el)
        return el

    def p(self, text: str, indent=True, align="both"):
        ind = '<w:ind w:firstLine="567"/>' if indent else ""
        jc = f'<w:jc w:val="{align}"/>' if align else ""
        return self._append(f"<w:p {W_NS}><w:pPr>{ind}{jc}</w:pPr>{runs(text)}</w:p>")

    def styled(self, style: str, text: str, extra_ppr: str = ""):
        return self._append(f'<w:p {W_NS}><w:pPr><w:pStyle w:val="{style}"/>{extra_ppr}</w:pPr>{runs(text)}</w:p>')

    def h1(self, text):
        if text.startswith("CHƯƠNG"):
            self.chapter += 1
        return self.styled("Heading1", text)

    def h2(self, text):
        return self.styled("Heading2", text)

    def h3(self, text):
        return self.styled("Heading3", text)

    def front(self, text):
        return self.styled("FrontTitle", text)

    def bullets(self, items):
        for it in items:
            self._append(
                f'<w:p {W_NS}><w:pPr><w:pStyle w:val="ListParagraph"/><w:numPr><w:ilvl w:val="0"/>'
                f'<w:numId w:val="2"/></w:numPr><w:spacing w:after="60"/><w:jc w:val="both"/></w:pPr>{runs(it)}</w:p>'
            )

    def numbered(self, items):
        num_id = self._new_decimal_num()
        for it in items:
            self._append(
                f'<w:p {W_NS}><w:pPr><w:pStyle w:val="ListParagraph"/><w:numPr><w:ilvl w:val="0"/>'
                f'<w:numId w:val="{num_id}"/></w:numPr><w:spacing w:after="60"/><w:jc w:val="both"/></w:pPr>{runs(it)}</w:p>'
            )

    def _new_decimal_num(self) -> int:
        numbering = self.doc.part.numbering_part.element
        self._num_next += 1
        nid = self._num_next
        el = parse_xml(
            f'<w:num {W_NS} w:numId="{nid}"><w:abstractNumId w:val="2"/>'
            f'<w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride></w:num>'
        )
        numbering.append(el)
        return nid

    def page_break(self):
        self._append(f'<w:p {W_NS}><w:r><w:br w:type="page"/></w:r></w:p>')

    def toc(self, instr: str, hint: str):
        self._append(
            f'<w:p {W_NS}><w:pPr><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9061"/></w:tabs></w:pPr>'
            f'<w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r>'
            f'<w:r><w:instrText xml:space="preserve"> {x(instr)} </w:instrText></w:r>'
            f'<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
            f'<w:r><w:rPr><w:i/><w:color w:val="808080"/></w:rPr><w:t>{x(hint)}</w:t></w:r>'
            f'<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>'
        )

    # ---------------------------------------------------------------- bang
    def table(self, caption: str | None, header, rows, widths, center_cols=(), font_sz=None):
        if caption:
            n = self.tab_no.get(self.chapter, 0) + 1
            self.tab_no[self.chapter] = n
            self.styled("TableCaption", f"Bảng {self.chapter}.{n}. {caption}", "<w:keepNext/>")
        total = sum(widths)
        b = '<w:top w:val="single" w:sz="4" w:space="0" w:color="808080"/><w:left w:val="single" w:sz="4" w:space="0" w:color="808080"/><w:bottom w:val="single" w:sz="4" w:space="0" w:color="808080"/><w:right w:val="single" w:sz="4" w:space="0" w:color="808080"/>'
        mar = '<w:tcMar><w:top w:w="50" w:type="dxa"/><w:left w:w="90" w:type="dxa"/><w:bottom w:w="50" w:type="dxa"/><w:right w:w="90" w:type="dxa"/></w:tcMar>'
        sz = f'<w:sz w:val="{font_sz}"/><w:szCs w:val="{font_sz}"/>' if font_sz else ""

        def cell(text, w, head=False, center=False):
            shd = '<w:shd w:val="clear" w:color="auto" w:fill="DCE6F1"/>' if head else ""
            jc = '<w:jc w:val="center"/>' if (head or center) else ""
            paras = []
            for line in str(text).split("\n"):
                r = runs(line, ("<w:b/><w:bCs/>" if head else "") + sz, code_sz=(font_sz - 3) if font_sz else 20)
                paras.append(f'<w:p><w:pPr><w:spacing w:before="20" w:after="20" w:line="252" w:lineRule="auto"/>{jc}</w:pPr>{r}</w:p>')
            return f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/><w:tcBorders>{b}</w:tcBorders>{shd}{mar}</w:tcPr>{"".join(paras)}</w:tc>'

        grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
        trs = []
        if header:
            trs.append('<w:tr><w:trPr><w:cantSplit/><w:tblHeader/></w:trPr>' + "".join(cell(h, w, True) for h, w in zip(header, widths)) + "</w:tr>")
        for row in rows:
            trs.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>' + "".join(
                cell(c, w, False, i in center_cols) for i, (c, w) in enumerate(zip(row, widths))) + "</w:tr>")
        xml = (
            f'<w:tbl {W_NS}><w:tblPr><w:tblW w:w="{total}" w:type="dxa"/><w:tblBorders>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:left w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:right w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
            '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="auto"/><w:insideV w:val="single" w:sz="4" w:space="0" w:color="auto"/>'
            '</w:tblBorders><w:tblLayout w:type="fixed"/><w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" w:firstColumn="1" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/>'
            f'</w:tblPr><w:tblGrid>{grid}</w:tblGrid>{"".join(trs)}</w:tbl>'
        )
        self._append(xml)
        # doan trong sau bang de tach noi dung
        self._append(f'<w:p {W_NS}><w:pPr><w:spacing w:after="0"/></w:pPr></w:p>')

    def uc_table(self, caption, rows):
        """Bang dac ta ca su dung 2 cot."""
        self.table(caption, None, rows, [2300, 6771])

    # ---------------------------------------------------------------- ma nguon
    def code(self, caption: str, code: str):
        n = self.code_no.get(self.chapter, 0) + 1
        self.code_no[self.chapter] = n
        self._append(
            f'<w:p {W_NS}><w:pPr><w:keepNext/><w:spacing w:before="80" w:after="60"/></w:pPr>'
            f'<w:r><w:rPr><w:i/><w:iCs/><w:sz w:val="22"/><w:szCs w:val="22"/></w:rPr>'
            f'<w:t>{x(f"Đoạn mã {self.chapter}.{n}. {caption}")}</w:t></w:r></w:p>'
        )
        lines = code.strip("\n").split("\n")
        for i, line in enumerate(lines):
            keep = "<w:keepNext/>" if i < len(lines) - 1 else ""
            after = "0" if i < len(lines) - 1 else "120"
            self._append(
                f'<w:p {W_NS}><w:pPr>{keep}<w:keepLines/><w:pBdr><w:left w:val="single" w:sz="12" w:space="6" w:color="2F5D8A"/></w:pBdr>'
                f'<w:shd w:val="clear" w:color="auto" w:fill="F3F3F3"/><w:spacing w:after="{after}" w:line="240" w:lineRule="auto"/>'
                f'<w:ind w:left="170"/></w:pPr><w:r><w:rPr>{MONO}<w:sz w:val="15"/><w:szCs w:val="15"/></w:rPr>'
                f'<w:t xml:space="preserve">{x(line) if line else " "}</w:t></w:r></w:p>'
            )

    # ---------------------------------------------------------------- hinh
    def figure(self, path: str, caption: str, landscape: bool | None = None):
        n = self.fig_no.get(self.chapter, 0) + 1
        self.fig_no[self.chapter] = n
        im = Image.open(path)
        wpx, hpx = im.size
        css_w = wpx / 2
        if landscape is None:
            landscape = css_w > 1000 and wpx / hpx >= 1.3
        if landscape:
            self._switch(True)
            max_w, max_h = Cm(24.7), Cm(14.8)
        else:
            max_w, max_h = self.usable_w, Cm(21.5)
        w = max_w
        h = int(w * hpx / wpx)
        if h > max_h:
            h = max_h
            w = int(h * wpx / hpx)
        para = self.doc.add_paragraph()
        para.paragraph_format.keep_with_next = True
        para.alignment = 1
        pf = para.paragraph_format
        pf.space_before = Emu(76200)
        pf.space_after = Emu(38100)
        para.paragraph_format.first_line_indent = 0
        para.add_run().add_picture(path, width=Emu(w), height=Emu(h))
        self.styled("FigureCaption", f"Hình {self.chapter}.{n}. {caption}")
        if landscape:
            self._switch(False)

    def _switch(self, landscape: bool):
        sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
        sec.different_first_page_header_footer = False
        pw, ph = Emu(7560310), Emu(10692130)
        if landscape:
            sec.orientation = WD_ORIENT.LANDSCAPE
            sec.page_width, sec.page_height = ph, pw
        else:
            sec.orientation = WD_ORIENT.PORTRAIT
            sec.page_width, sec.page_height = pw, ph
        sec.left_margin, sec.right_margin = Emu(1080135), Emu(720090)
        sec.top_margin, sec.bottom_margin = Emu(720090), Emu(720090)

    # ---------------------------------------------------------------- tien ich
    def replace_in_paragraph(self, para, new_text):
        rs = para.runs
        if not rs:
            para.add_run(new_text)
            return
        rs[0].text = new_text
        for r in rs[1:]:
            r.text = ""

    def save(self, out):
        settings = self.doc.settings.element
        if settings.find(qn("w:updateFields")) is None:
            settings.append(parse_xml(f'<w:updateFields {W_NS} w:val="true"/>'))
        self.doc.save(out)
