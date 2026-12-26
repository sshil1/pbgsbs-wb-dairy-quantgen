#!/usr/bin/env python3
"""
Build the complete, submission-ready Journal of Dairy Research (JDR) Word
manuscript (.docx) directly onto ./results/paper2_demography_repro_audit/
Includes: 245-word Abstract, 37-char Short Title, 13 co-authors, 3 native Word
OMML equations, 5 publication-styled tables (native bold, zero stray '**'),
26 CrossRef-verified Harvard references, and 6 figure legends.
"""
import pathlib
import re
import sys
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn

DEFAULT_OUT = pathlib.Path(
    "./results/paper2_demography_repro_audit/Paper2_JDR_Manuscript_JDR_Submission.docx"
)
OUT_DOC = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
OUT_DOC.parent.mkdir(parents=True, exist_ok=True)

NAVY       = RGBColor(0x1B, 0x36, 0x5D)
SLATE_DARK = RGBColor(0x1E, 0x29, 0x3B)
SLATE_MID  = RGBColor(0x33, 0x41, 0x55)
BODY_COL   = RGBColor(0x11, 0x18, 0x27)
MUTED_COL  = RGBColor(0x47, 0x55, 0x69)


def set_cell_shading(cell, fill_hex):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)


def set_cell_margins(cell, top=70, bottom=70, left=100, right=100):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        tcMar.append(el)
    tcPr.append(tcMar)


def set_cell_borders(cell, **kwargs):
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    for edge in ("top", "bottom", "left", "right"):
        if edge in kwargs:
            spec = kwargs[edge]
            el = OxmlElement(f"w:{edge}")
            el.set(qn("w:val"), spec.get("val", "single"))
            if spec.get("val") != "none":
                el.set(qn("w:sz"), str(spec.get("sz", "4")))
                el.set(qn("w:space"), "0")
                el.set(qn("w:color"), spec.get("color", "CBD5E1"))
            tcBorders.append(el)
    tcPr.append(tcBorders)


def set_table_borders_none(table):
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "none")
        borders.append(el)
    tblPr.append(borders)


def set_col_width(cell, width_cm):
    cell.width = Cm(width_cm)
    tcPr = cell._tc.get_or_add_tcPr()
    tcW = OxmlElement("w:tcW")
    tcW.set(qn("w:w"), str(int(round(width_cm * 567))))
    tcW.set(qn("w:type"), "dxa")
    tcPr.append(tcW)


def set_row_cant_split(row):
    row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))


def set_row_header(row):
    row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))


def add_page_number_field(para):
    r1 = para.add_run("Page ")
    r1.font.name = "Times New Roman"; r1.font.size = Pt(9); r1.font.color.rgb = MUTED_COL
    fld_begin = OxmlElement("w:fldChar"); fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText"); instr.set(qn("xml:space"), "preserve"); instr.text = " PAGE "
    fld_sep = OxmlElement("w:fldChar"); fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar"); fld_end.set(qn("w:fldCharType"), "end")
    r_pg = para.add_run()
    r_pg.font.name = "Times New Roman"; r_pg.font.size = Pt(9); r_pg.font.color.rgb = MUTED_COL
    r_pg._r.append(fld_begin); r_pg._r.append(instr); r_pg._r.append(fld_sep); r_pg._r.append(fld_end)


def add_formatted_runs(p, segments, size=11, color=BODY_COL):
    for seg in segments:
        if isinstance(seg, str):
            r = p.add_run(seg)
            r.font.name = "Times New Roman"; r.font.size = Pt(size); r.font.color.rgb = color
        else:
            txt, flags = seg
            r = p.add_run(txt)
            r.font.name = "Times New Roman"; r.font.size = Pt(size); r.font.color.rgb = color
            if "b" in flags: r.bold = True
            if "i" in flags: r.italic = True
            if "sup" in flags: r.font.superscript = True
            if "sub" in flags: r.font.subscript = True


def add_body_p(doc, text_or_segs, space_after=6, line_spacing=1.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing
    if isinstance(text_or_segs, str):
        r = p.add_run(text_or_segs)
        r.font.name = "Times New Roman"; r.font.size = Pt(11); r.font.color.rgb = BODY_COL
    else:
        add_formatted_runs(p, text_or_segs, size=11, color=BODY_COL)
    return p


def add_h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"; r.font.size = Pt(12.5); r.bold = True; r.font.color.rgb = NAVY
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    btm = OxmlElement("w:bottom")
    btm.set(qn("w:val"), "single"); btm.set(qn("w:sz"), "6"); btm.set(qn("w:space"), "3"); btm.set(qn("w:color"), "CBD5E1")
    pBdr.append(btm); pPr.append(pBdr)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Times New Roman"; r.font.size = Pt(11); r.bold = True; r.italic = True; r.font.color.rgb = SLATE_DARK
    return p


def mr(text, italic=True):
    sty = "" if italic else '<m:rPr><m:sty m:val="p"/></m:rPr>'
    return f'<m:r>{sty}<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/></w:rPr><m:t>{text}</m:t></m:r>'


def msub(base, sub, base_it=True, sub_it=True):
    return f'<m:sSub><m:e>{mr(base, base_it)}</m:e><m:sub>{mr(sub, sub_it)}</m:sub></m:sSub>'


def msup(base, sup, base_it=True, sup_it=False):
    return f'<m:sSup><m:e>{mr(base, base_it)}</m:e><m:sup>{mr(sup, sup_it)}</m:sup></m:sSup>'


def msubsup(base, sub, sup, base_it=True, sub_it=True, sup_it=False):
    return f'<m:sSubSup><m:e>{mr(base, base_it)}</m:e><m:sub>{mr(sub, sub_it)}</m:sub><m:sup>{mr(sup, sup_it)}</m:sup></m:sSubSup>'


def mfrac(num_xml, den_xml):
    return f'<m:f><m:num>{num_xml}</m:num><m:den>{den_xml}</m:den></m:f>'


def add_omml_equation(doc, omml_inner_xml, eq_num):
    tbl = doc.add_table(rows=1, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders_none(tbl)
    row = tbl.rows[0]
    set_row_cant_split(row)
    c0, c1 = row.cells[0], row.cells[1]
    set_col_width(c0, 14.5); set_col_width(c1, 1.5)
    set_cell_margins(c0, top=60, bottom=60, left=40, right=40)
    set_cell_margins(c1, top=60, bottom=60, left=20, right=20)
    c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    p0 = c0.paragraphs[0]
    p0.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p0.paragraph_format.space_before = Pt(2); p0.paragraph_format.space_after = Pt(2)
    p0._p.append(parse_xml(
        '<m:oMathPara xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
        'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<m:oMath>{omml_inner_xml}</m:oMath></m:oMathPara>'
    ))

    p1 = c1.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p1.paragraph_format.space_before = Pt(2); p1.paragraph_format.space_after = Pt(2)
    r = p1.add_run(f"({eq_num})")
    r.font.name = "Times New Roman"; r.font.size = Pt(10.5); r.font.color.rgb = BODY_COL

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0); sp.paragraph_format.space_after = Pt(4)


def add_styled_table(doc, caption_num, caption_text, headers, rows_data, col_widths_cm, footnote=None, alignments=None):
    pc = doc.add_paragraph()
    pc.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pc.paragraph_format.space_before = Pt(10); pc.paragraph_format.space_after = Pt(4)
    pc.paragraph_format.line_spacing = 1.15; pc.paragraph_format.keep_with_next = True
    r1 = pc.add_run(f"Table {caption_num}. ")
    r1.font.name = "Times New Roman"; r1.font.size = Pt(10); r1.bold = True; r1.font.color.rgb = NAVY
    r2 = pc.add_run(caption_text)
    r2.font.name = "Times New Roman"; r2.font.size = Pt(10); r2.font.color.rgb = BODY_COL

    ncols = len(headers)
    tbl = doc.add_table(rows=1 + len(rows_data), cols=ncols)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_table_borders_none(tbl)

    hdr_row = tbl.rows[0]
    set_row_header(hdr_row); set_row_cant_split(hdr_row)
    for j, htxt in enumerate(headers):
        cell = hdr_row.cells[j]
        set_col_width(cell, col_widths_cm[j])
        set_cell_shading(cell, "1B365D")
        set_cell_margins(cell, top=80, bottom=80, left=75, right=75)
        set_cell_borders(
            cell,
            top={"val": "single", "sz": "10", "color": "1B365D"},
            bottom={"val": "single", "sz": "10", "color": "1B365D"},
            left={"val": "none"}, right={"val": "none"},
        )
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else (alignments[j] if alignments else WD_ALIGN_PARAGRAPH.CENTER)
        p.paragraph_format.space_before = Pt(0); p.paragraph_format.space_after = Pt(0); p.paragraph_format.line_spacing = 1.05
        r = p.add_run(htxt)
        r.font.name = "Times New Roman"; r.font.size = Pt(8.8); r.bold = True; r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    zebra_idx = 0
    for idx, rdata in enumerate(rows_data):
        row = tbl.rows[idx + 1]
        set_row_cant_split(row)
        is_last = (idx == len(rows_data) - 1)
        if isinstance(rdata, tuple) and rdata[0] == "PANEL":
            merged = row.cells[0]
            for j in range(1, ncols):
                merged = merged.merge(row.cells[j])
            set_col_width(merged, sum(col_widths_cm))
            set_cell_shading(merged, "E2E8F0")
            set_cell_margins(merged, top=55, bottom=55, left=75, right=75)
            set_cell_borders(
                merged,
                top={"val": "single", "sz": "6", "color": "94A3B8"},
                bottom={"val": "single", "sz": "6", "color": "94A3B8"},
                left={"val": "none"}, right={"val": "none"},
            )
            p = merged.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(0); p.paragraph_format.space_after = Pt(0)
            r = p.add_run(rdata[1])
            r.font.name = "Times New Roman"; r.font.size = Pt(8.8); r.bold = True; r.italic = True; r.font.color.rgb = NAVY
            zebra_idx = 0
            continue

        bg = "F8FAFC" if (zebra_idx % 2 == 1) else "FFFFFF"
        zebra_idx += 1
        for j, val in enumerate(rdata):
            cell = row.cells[j]
            set_col_width(cell, col_widths_cm[j])
            set_cell_shading(cell, bg)
            set_cell_margins(cell, top=55, bottom=55, left=75, right=75)
            btm_spec = {"val": "single", "sz": "10", "color": "1B365D"} if is_last else {"val": "single", "sz": "4", "color": "E2E8F0"}
            set_cell_borders(cell, top={"val": "none"}, bottom=btm_spec, left={"val": "none"}, right={"val": "none"})
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if j == 0 else (alignments[j] if alignments else WD_ALIGN_PARAGRAPH.CENTER)
            p.paragraph_format.space_before = Pt(0); p.paragraph_format.space_after = Pt(0); p.paragraph_format.line_spacing = 1.08
            for part in re.split(r"(\*\*.*?\*\*)", str(val)):
                if not part:
                    continue
                if part.startswith("**") and part.endswith("**"):
                    r = p.add_run(part[2:-2]); r.bold = True
                else:
                    r = p.add_run(part); r.bold = False
                r.font.name = "Times New Roman"; r.font.size = Pt(8.6); r.font.color.rgb = BODY_COL

    if footnote:
        pf = doc.add_paragraph()
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf.paragraph_format.space_before = Pt(3); pf.paragraph_format.space_after = Pt(10); pf.paragraph_format.line_spacing = 1.12
        r = pf.add_run(footnote)
        r.font.name = "Times New Roman"; r.font.size = Pt(8.5); r.italic = True; r.font.color.rgb = MUTED_COL


def build_manuscript():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width = Cm(21.0); sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.4); sec.bottom_margin = Cm(2.4)
    sec.left_margin = Cm(2.5); sec.right_margin = Cm(2.5)
    sec.different_first_page_header_footer = True

    hdr_p = sec.header.paragraphs[0]
    hdr_p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    r_h = hdr_p.add_run("Shil et al.  |  Smallholder dairy demography, AI dynamics & digital recording audit")
    r_h.font.name = "Times New Roman"; r_h.font.size = Pt(8.8); r_h.italic = True; r_h.font.color.rgb = MUTED_COL

    ftr_p = sec.footer.paragraphs[0]
    ftr_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number_field(ftr_p)

    fp_ftr = sec.first_page_footer.paragraphs[0]
    fp_ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r_fp = fp_ftr.add_run("Manuscript prepared for submission to Journal of Dairy Research (Cambridge University Press)")
    r_fp.font.name = "Times New Roman"; r_fp.font.size = Pt(8.5); r_fp.italic = True; r_fp.font.color.rgb = MUTED_COL

    doc.styles["Normal"].font.name = "Times New Roman"
    doc.styles["Normal"].font.size = Pt(11)
    doc.styles["Normal"].font.color.rgb = BODY_COL

    # TITLE BLOCK
    p_type = doc.add_paragraph()
    p_type.paragraph_format.space_before = Pt(0); p_type.paragraph_format.space_after = Pt(4)
    rt = p_type.add_run("RESEARCH PAPER  |  JOURNAL OF DAIRY RESEARCH")
    rt.font.name = "Times New Roman"; rt.font.size = Pt(9.5); rt.bold = True; rt.font.color.rgb = NAVY

    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(2); p_title.paragraph_format.space_after = Pt(6); p_title.paragraph_format.line_spacing = 1.2
    r_t = p_title.add_run(
        "Reproductive demography, artificial insemination dynamics, gender equity, and digital "
        "recording selection bias in tropical smallholder dairy cattle ahead of genomic selection "
        "in eastern India"
    )
    r_t.font.name = "Times New Roman"; r_t.font.size = Pt(15); r_t.bold = True; r_t.font.color.rgb = NAVY

    p_run = doc.add_paragraph()
    p_run.paragraph_format.space_before = Pt(0); p_run.paragraph_format.space_after = Pt(10)
    add_formatted_runs(p_run, [("Short title: ", "b"), ("Smallholder dairy demography and bias", "i")], size=10, color=SLATE_MID)

    p_auth = doc.add_paragraph()
    p_auth.paragraph_format.space_before = Pt(2); p_auth.paragraph_format.space_after = Pt(8); p_auth.paragraph_format.line_spacing = 1.25
    authors_spec = [
        ("Sharadindu Shil", "1*#"), ("Vinod V Potdar", "4#"), ("Akshay Joshi", "4"),
        ("Yuvaraj Shashikant Gaundare", "4"), ("Nikhil Punde", "4"), ("Sourav Pal", "5"),
        ("Kaustubh Bhave", "4"), ("Gouri Shankar Koner", "1"), ("Biswajit Saha", "1"),
        ("Shraboni Sarkar", "1"), ("Utpal Kumar Karmakar", "2"), ("Sachin Joshi", "4"),
        ("Ajoy Mandal", "3"),
    ]
    auth_segs = []
    for idx, (nm, aff) in enumerate(authors_spec):
        if idx > 0:
            auth_segs.append((" and " if idx == len(authors_spec) - 1 else ", ", ""))
        auth_segs.append((nm, "b")); auth_segs.append((aff, "sup"))
    add_formatted_runs(p_auth, auth_segs, size=10.5, color=SLATE_DARK)

    affiliations = [
        ("1", "Genomics and Molecular Biology Laboratory (GMBL), Paschimbanga Go-Sampad Bikash Sanstha (PBGSBS), Animal Resources Development Department, Government of West Bengal, Kalyani, Nadia, West Bengal 741235, India"),
        ("2", "Centre for Laboratory Animal Research and Training (CLART), West Bengal Livestock Development Corporation Limited, Animal Resources Development Department, Government of West Bengal, Kalyani, Nadia, West Bengal 741235, India"),
        ("3", "ICAR–National Dairy Research Institute, Eastern Regional Station (ERS), Kalyani, Nadia, West Bengal 741235, India"),
        ("4", "BAIF Development Research Foundation, Uruli Kanchan, Pune, Maharashtra 412202, India"),
        ("5", "Bull Mother Farm, Haringhata, Paschimbanga Go-Sampad Bikash Sanstha (PBGSBS), Animal Resources Development Department, Government of West Bengal, Kalyani, Nadia, West Bengal 741235, India"),
    ]
    for num, addr in affiliations:
        pa = doc.add_paragraph()
        pa.paragraph_format.space_before = Pt(0); pa.paragraph_format.space_after = Pt(2); pa.paragraph_format.line_spacing = 1.15
        add_formatted_runs(pa, [(num, "sup"), (" " + addr, "i")], size=9.2, color=SLATE_MID)

    p_corr = doc.add_paragraph()
    p_corr.paragraph_format.space_before = Pt(6); p_corr.paragraph_format.space_after = Pt(10); p_corr.paragraph_format.line_spacing = 1.15
    add_formatted_runs(p_corr, [
        ("*Corresponding author: ", "b"), ("Sharadindu Shil; e-mail: dr.sharadindu@gmail.com\n", ""),
        ("# ", "b"), ("These authors contributed equally to this work.", "i"),
    ], size=9.5, color=SLATE_DARK)
    pBdr = OxmlElement("w:pBdr")
    btm = OxmlElement("w:bottom")
    btm.set(qn("w:val"), "single"); btm.set(qn("w:sz"), "10"); btm.set(qn("w:space"), "6"); btm.set(qn("w:color"), "1B365D")
    pBdr.append(btm); p_corr._p.get_or_add_pPr().append(pBdr)

    # ABSTRACT (245 WORDS <= 250 JDR LIMIT)
    add_h1(doc, "Abstract")
    add_body_p(doc, [
        ("Smallholder dairy genomic selection relies on digital recording, yet reference selection bias, reproductive bottlenecks, gender disparities, and platform data defects remain under-audited before genotyping. We audited the PBGSBS Genomic Selection Programme archive across 17 Livestock Development Centres (LDCs), 105 villages, 2,645 households, 5,645 cows, and 6,441 lactation cycles in Purba Bardhaman and Hooghly districts, West Bengal, India (March–December 2026) using multi-level ", ""),
        ("lme4", "i"),
        (" models and overdispersion-adjusted 52-week harmonic seasonality models. Programme-wide attrition stemmed primarily from five rollout-stalled LDCs (0.0–0.7% recorded; random-effect ICC = 0.815 across 17 LDCs vs 0.210 within 12 operational LDCs). Within operational LDCs, herd size drove household conversion (2 cows: aOR = 2.36; ≥3 cows: aOR = 5.57, ", ""),
        ("P", "i"), (" < 10", ""), ("−16", "sup"),
        ("; +45.8%/cow), whereas apparent indigenous under-recording vanished after spatial adjustment (Breed LRT ", ""),
        ("P", "i"), (" = 0.748). Female-headed households (14.7%) achieved enrolment parity and 46% higher cow-level compliance inside recorded sheds (aOR = 1.46, ", ""),
        ("P", "i"), (" = 0.007). Artificial insemination (AI) averaged 92.9% but lagged in Non-Descriptive cattle (76.9%; improved-breed aOR = 14.5–24.0, ", ""),
        ("P", "i"), (" = 4.17 × 10", ""), ("−42", "sup"),
        (") and older parities (P3–P4+ aOR = 0.37–0.39). Inter-calving intervals averaged 463.5 ± 111.3 d (", ""),
        ("n", "i"), (" = 780) with AI parity (", ""), ("P", "i"),
        (" = 0.445) and a primiparous bottleneck (P3 −27.9 d vs P2, ", ""), ("P", "i"),
        (" = 0.005). Calving was bimodal in Jersey X (", ""), ("P", "i"),
        (" = 0.019) and Non-Descriptive (", ""), ("P", "i"),
        (" = 0.006) cattle, versus unimodal in Graded Sahiwal and Holstein-Friesian X. Forensic auditing exposed five platform defects—including day-1 birth-date heaping (15.8%), a visit-scaled valuation bug, and 791 dry-off conflicts—guiding genomic-programme safeguards.", ""),
    ], space_after=6, line_spacing=1.45)

    p_kw = doc.add_paragraph()
    p_kw.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_kw.paragraph_format.space_before = Pt(2); p_kw.paragraph_format.space_after = Pt(8); p_kw.paragraph_format.line_spacing = 1.3
    add_formatted_runs(p_kw, [
        ("Keywords: ", "b"),
        ("Smallholder dairy systems; genomic reference selection bias; inter-calving interval; bimodal calving seasonality; artificial insemination; women dairy farmers; digital animal recording", ""),
    ], size=10.5, color=SLATE_DARK)

    # INTRODUCTION
    add_h1(doc, "Introduction")
    add_body_p(doc, [
        ("India is the world's largest milk producer, yet its dairy sector is anchored almost entirely in low-input smallholder farming systems where households typically manage one to five cows without formal pedigree registration or progeny-testing infrastructure (Ducrocq et al., 2018; Mrode et al., 2019). Across the humid subtropical alluvial plains of eastern India, decades of public and non-governmental artificial insemination (AI) initiatives have transformed traditional zebu herds into genetically admixed populations combining ", ""),
        ("Bos taurus", "i"), (" crossbreds (principally Jersey and Holstein-Friesian) with graded ", ""),
        ("Bos indicus", "i"), (" breeds (Sahiwal and Gir) and non-descriptive indigenous cattle (Galukande et al., 2013; Paul et al., 2026). Genomic selection offers a compelling mechanism to accelerate genetic gain in such unpedigreed smallholder settings by substituting dense single-nucleotide polymorphism (SNP) genotypes for missing sire and dam identities (Aliloo et al., 2018; Ojango et al., 2019; Powell et al., 2021). However, the operational success and equity of any smallholder genomic selection programme depend as heavily on herd demography, reproductive efficiency, farmer participation dynamics, and digital data integrity as on downstream statistical breeding models (Marshall et al., 2019).", ""),
    ])
    add_body_p(doc, [
        ("Four interconnected knowledge gaps routinely undermine the transition from household enrolment to routine milk recording and selective genotyping in tropical smallholder programmes. First, substantial attrition frequently occurs between initial farm registration and active test-day milk recording, raising the critical risk of ", ""),
        ("genomic reference selection bias", "i"),
        (". If voluntary digital recording disproportionately captures larger herds, exotic crossbred cows, or wealthier households while excluding indigenous genotypes and smallholders, the resulting genomic reference cohort will misrepresent the target commercial population and distort multi-breed genomic predictions (Ducrocq et al., 2018; Powell et al., 2021). Crucially, naive unadjusted comparisons across breeds can conflate true farm-level or recorder-level cherry-picking with uneven administrative rollout across Livestock Development Centres (LDCs), underscoring the need for multi-level hierarchical audits.", ""),
    ])
    add_body_p(doc, [
        ("Second, reproductive performance—specifically inter-calving interval (ICI), age at first calving (AFC), AI adoption, and seasonal calving patterns—directly determines generation intervals, replacement availability, and cow retention in genomic selection pipelines (Galukande et al., 2013; Bebe et al., 2003). In humid subtropical milk-sheds such as West Bengal, lactating and breeding cattle experience intense thermal and humidity loads during pre-monsoon summers and the southwest monsoon (Bohmanova et al., 2007; Jeelani et al., 2019). Because heat stress compromises oocyte competence, oestrus expression, and early embryonic survival far more severely in ", ""),
        ("Bos taurus", "i"), (" crossbreds than in thermotolerant ", ""),
        ("Bos indicus", "i"), (" genotypes (Ravagnolo & Misztal, 2002; Hansen, 2004, 2009; Wolfenson & Roth, 2019), contrasting breed-specific calving calendars via overdispersion-adjusted harmonic models provides a direct field window into thermal fertility constraints.", ""),
    ])
    add_body_p(doc, [
        ("Third, women play a foundational role in smallholder dairy husbandry across South Asia and sub-Saharan Africa, yet women-headed households are frequently assumed to face structural barriers in accessing breeding services, crossbred germplasm, and digital agricultural technologies (Kristjanson et al., 2014; Marshall et al., 2019). Empirical evidence comparing female- and male-headed dairy households across the full enrolment-to-recording funnel—adjusted for herd scale and spatial clustering—remains scarce in eastern India. Fourth, while mobile-based animal recording platforms are expanding rapidly across India and other low- and middle-income countries (LMICs), production databases rarely undergo forensic data-quality audits before their outputs inform breeding decisions or farmer economic advisories. Unflagged farmer birth-date recall heaping, backend valuation formula errors, conflicting dry-off states, GPS capture drift, and sandbox test-record leakage can silently compromise both demographic inference and operational credibility.", ""),
    ])
    add_body_p(doc, [
        ("The Paschimbanga Go-Sampad Bikash Sanstha (PBGSBS) Genomic Selection Programme in Purba Bardhaman and Hooghly districts represents a major Government of West Bengal initiative integrating mobile digital field recording with upcoming high-density bovine SNP genotyping. Whereas our companion pre-genomic quantitative evaluation focused exclusively on test-day milk yield variance partitioning, multi-software BLUP concordance, lactation persistency, and satellite thermal baselines on recorded cows, the present study audits the complete nine-month enrolment, reproductive, demographic, gender, and platform-integrity archive across all 2,645 registered households, 5,645 cows, and 6,441 lactation cycles. Specifically, we aimed to: (i) decompose enrolment-to-recording attrition and test for genomic reference selection bias across administrative LDC tiers using multi-level logistic models; (ii) quantify breed-, parity-, and spatial determinants of AI uptake, ICI, and AFC while auditing birth-date recall bias; (iii) characterise breed- and district-specific bimodal versus unimodal calving seasonality and back-projected conception windows; (iv) evaluate gender and farmer-age equity in dairy adoption and cow-level recording compliance; and (v) establish a forensic digital data-quality audit yielding actionable validation safeguards for smallholder dairy platforms.", ""),
    ])

    # MATERIALS AND METHODS
    add_h1(doc, "Materials and methods")
    add_h2(doc, "Study area, institutional architecture, and baseline database archive")
    add_body_p(doc, [
        ("Field data originated from the PBGSBS Genomic Selection Programme implemented across Purba Bardhaman and Hooghly districts (Burdwan Zone, West Bengal, India; 22.7°–23.6°N, 87.4°–88.3°E) in collaboration with BAIF Development Research Foundation, the West Bengal Livestock Development Corporation Limited (CLART), and ICAR–National Dairy Research Institute (ERS, Kalyani). The study region lies within the humid subtropical Gangetic alluvial plain, characterised by hot, dry-to-humid pre-monsoon summers (March–May), warm, high-humidity southwest monsoons (June–September), and mild, dry post-monsoon winters (November–February). Field enrolment, animal registration, lactation-history capture, and geo-referenced milk recording were executed via a dedicated mobile application by trained field performance recorders deployed across 18 Livestock Development Centres (LDCs) spanning eight administrative blocks (tehsils: Raina - II, Burdwan - I, Purbasthali - I, Galsi - I, and Galsi - II in Purba Bardhaman; Goghat - II, Goghat - I, and Arambag in Hooghly) and 105 villages.", ""),
    ])
    add_body_p(doc, [
        ("The complete relational database export spanning 23 March 2026 through 23 December 2026 comprised nine linked tables keyed by universally unique identifiers (UUIDs): ", ""),
        ("Households", "i"), (" (", ""), ("n", "i"), (" = 2,646), ", ""),
        ("Household Project Participations", "i"), (" (", ""), ("n", "i"), (" = 2,188), ", ""),
        ("Baseline Surveys", "i"), (" (", ""), ("n", "i"), (" = 2,162 header records; 2,154 completed), ", ""),
        ("Herd Management Surveys", "i"), (" (", ""), ("n", "i"), (" = 2,150 header records; 2,145 completed), ", ""),
        ("Animal Lactation Cycles", "i"), (" (", ""), ("n", "i"), (" = 6,445 cycles across 5,648 unique cows in 102 villages), ", ""),
        ("Milk Records", "i"), (" (", ""), ("n", "i"), (" = 3,491 raw test-days on 2,565 cows across 1,252 households collected between mid-October and 22 December 2026), ", ""),
        ("Inseminations", "i"), (" (", ""), ("n", "i"), (" = 112), ", ""),
        ("Calving Follow-ups", "i"), (" (", ""), ("n", "i"), (" = 6), and ", ""),
        ("Animal Program Participations", "i"), (" (", ""), ("n", "i"), (" = 2). All analyses in the present manuscript utilised strictly de-identified UUID-linked demographic, reproductive, participation, and audit tables without overlapping any test-day quantitative-genetic variance-component or BLUP analyses. Cattle were field-classified into five genetic groups: Jersey Crossbred (Jersey X), Holstein-Friesian Crossbred (HF X), Graded Sahiwal, Graded Gir, and Non-Descriptive indigenous cattle.", ""),
    ])

    add_h2(doc, "Data harmonisation, sandbox exclusion, and LDC rollout stratification")
    add_body_p(doc, [
        ("Initial relational auditing identified one non-production sandbox centre (", ""), ("Test-CDC", "i"),
        (" in Hooghly) that leaked one household, four lactation cycles (all Graded Sahiwal), and one milk record into the live export, as well as a packaging anomaly in which the ", ""),
        ("Calving Follow-ups", "i"), (" archive contained a nested duplicate copy of ", ""),
        ("Herd Management Surveys", "i"), (". All ", ""), ("Test-CDC", "i"),
        (" records and duplicate archive entries were excluded prior to formal statistical modelling, yielding a harmonised production cohort of ", ""),
        ("17 real LDCs, 2,645 households, 5,645 unique cows, and 6,441 lactation cycles", "b"),
        (". Note that descriptive raw-archive diagnostics (such as the platform data-quality audit) explicitly report both raw export counts and harmonised denominators for full traceability.", ""),
    ])
    add_body_p(doc, [
        ("Inspecting household conversion from registration to digital milk recording revealed an abrupt bimodal split across the 17 real LDCs. Four LDCs in Purba Bardhaman (CDC02, CDC03, CDC04, CDC05; ", ""),
        ("n", "i"), (" = 396 households; 94.2–97.4% active) had not yet initiated milk recording (0.0% recorded), and one Hooghly centre (CDC18; ", ""),
        ("n", "i"), (" = 147 households; 97.3% active) had recorded only a single household (0.7%). By contrast, the remaining 12 operational LDCs (CDC01, CDC06–CDC09, CDC11–CDC13, CDC15–CDC17, CDC19; ", ""),
        ("n", "i"), (" = 2,102 households) achieved 39.8%–82.5% household recording coverage. To separate administrative rollout delays from genuine farm- or cow-level selection bias, all selection-bias models were fitted systematically across three nested LDC tiers: (i) ", ""),
        ("Operational-12 (Op-12)", "b"), (" (primary inference tier: 1,643 active households with ≥1 enrolled cow and complete socio-demographics; 4,335 cows), (ii) ", ""),
        ("Any-13", "b"), (" (including nascent CDC18: 1,783 active households; 4,637 cows), and (iii) ", ""),
        ("All-17", "b"), (" real LDCs (2,155 active households; 5,645 cows). In addition, a ", ""),
        ("Within-Recorded-Household", "b"), (" model (", ""), ("n", "i"),
        (" = 3,510 cows inside Op-12 households having ≥1 recorded cow) isolated whether recorders or farmers selectively skipped specific cows inside already-participating sheds.", ""),
    ])

    add_h2(doc, "Variable definitions and reproductive trait editing")
    add_body_p(doc, [
        ("Household-level variables included participation status (Active vs Non-Participant / In-Active), binary milk-recording conversion (≥1 linked milk record), enrolled herd size (categorised as 1, 2, or ≥3 cows, plus continuous cow count for linear dose-response sensitivity), crossbred ownership (≥1 Jersey X or HF X cow in the herd), household-head gender (Male vs Female; one transgender record was retained in descriptive totals and omitted from binary gender contrasts), and farmer age in years as of 23 December 2026 (centred at 50 years and scaled per 10-year increment, restricted to 15–95 years). Cow parity was grouped into four classes (P1, P2, P3, and P4+ for lactations ≥4).", ""),
    ])
    add_body_p(doc, [
        ("Inter-calving interval (ICI, days) was calculated strictly from consecutive recorded lactations (", ""),
        ("lactation_no", "i"), (" difference = 1) within the same cow UUID after chronological sorting of calving dates. Following tropical smallholder dairy editing guidelines (Galukande et al., 2013; ICAR, 2023), biologically plausible ICIs were bounded at 280–900 days, retaining 779 harmonised consecutive transitions (780 prior to ", ""),
        ("Test-CDC", "i"), (" removal, out of 797 total transitions). Age at first calving (AFC, months) was computed on primiparous (Parity 1) cows as (calving date − birth date) / 30.4375 and bounded at 18–72 months, retaining 1,743 clean heifers (1,742 with binary AI vs natural conception for mixed modelling; 1,746 raw). Every birth date carried a platform flag (", ""),
        ("tentative_date_of_birth", "i"), (": True vs False) distinguishing farmer-recalled ages from exact documented birth dates, enabling direct quantification of recall bias and day-of-month heaping. Conception mode was modelled as binary AI versus natural insemination (excluding the single embryo-transfer cycle).", ""),
    ])

    add_h2(doc, "Multi-level statistical modelling and overdispersion-adjusted seasonality")
    add_body_p(doc, [
        ("All data harmonisation and graphical workflows ran in Python 3.13 (SciPy; Virtanen et al., 2020) and all hierarchical and count regression models were fitted in R 4.5 (R Core Team, 2025) using ", ""),
        ("lme4", "i"), (" (Bates et al., 2015) with the ", ""), ("bobyqa", "i"),
        (" optimiser (", ""), ("maxfun", "i"), (" = 2 × 10", ""), ("5", "sup"), (") and ", ""), ("MASS", "i"),
        (" (Venables & Ripley, 2002). Binary outcomes—enrolment retention, household milk-recording conversion, cow-level reference inclusion, within-recorded-household compliance, and AI uptake—were modelled via multi-level logistic generalised linear mixed models (", ""),
        ("glmer", "i"), ("):", ""),
    ])

    eq1_xml = (
        mr("logit", False)
        + f'<m:d><m:e>{mr("Pr", False)}<m:d><m:e>{msub("Y", "ijk")}{mr(" = 1", False)}</m:e></m:d></m:e></m:d>'
        + mr(" = ", False)
        + msub("β", "0", sub_it=False) + mr(" + ", False)
        + msubsup("x", "ijk", "′", base_it=True, sub_it=True, sup_it=False) + mr("β")
        + mr(" + ", False) + msub("u", "k") + mr(" + ", False) + msub("v", "jk")
        + mr(",    ", False)
        + msub("ICC", "RE", base_it=False, sub_it=False)
        + mr(" = ", False)
        + mfrac(
            msubsup("σ", "u", "2") + mr(" + ", False) + msubsup("σ", "v", "2"),
            msubsup("σ", "u", "2") + mr(" + ", False) + msubsup("σ", "v", "2")
            + mr(" + ", False) + mfrac(msup("π", "2"), mr("3", False))
        )
    )
    add_omml_equation(doc, eq1_xml, 1)

    add_body_p(doc, [
        ("where ", ""), ("x", "b"), ("ijk", "sub"),
        (" denotes fixed-effect covariates (herd size, crossbred status or cow breed, parity, household-head gender, farmer age, and district), ", ""),
        ("u", "i"), ("k", "sub"), (" ~ ", ""), ("N", "i"), ("(0, ", ""), ("σ", "i"), ("2", "sup"), ("u", "sub"),
        (") is the random LDC intercept, and ", ""), ("v", "i"), ("jk", "sub"),
        (" ~ ", ""), ("N", "i"), ("(0, ", ""), ("σ", "i"), ("2", "sup"), ("v", "sub"),
        (") is the nested random village (or household, for within-household and AI uptake models) intercept. Automatic boundary diagnostics checked for singular fits and reverted to a parsimonious non-singular random structure where required (triggered only when adding tehsil above LDC in the AI model). Logistic latent-scale random-effect intra-class correlation (ICC", ""),
        ("RE", "sub"), (") was computed using the standard logistic residual variance ", ""),
        ("π", "i"), ("2", "sup"), ("/3 ≈ 3.29 (Nakagawa et al., 2017). Fixed-effect significance was assessed via Wald ", ""),
        ("z", "i"), ("-tests and exact likelihood-ratio tests (LRTs) comparing nested log-likelihoods. Binomial proportions and 95% confidence intervals (CIs) in descriptive comparisons used the Wilson score method (Wilson, 1927).", ""),
    ])

    add_body_p(doc, [
        ("Continuous reproductive intervals (ICI in days; AFC in months) were analysed via restricted maximum-likelihood linear mixed-effects models (", ""),
        ("lmer", "i"), ("), with maximum-likelihood LRTs for omnibus breed, conception-mode, and tentative-DOB hypotheses:", ""),
    ])
    eq2_xml = (
        msub("y", "ijk") + mr(" = ", False) + mr("μ") + mr(" + ", False)
        + msub("B", "i") + mr(" + ", False) + msub("C", "m") + mr(" + ", False)
        + msub("Z", "ijk") + mr("γ") + mr(" + ", False) + msub("l", "k")
        + mr(" + ", False) + msub("h", "jk") + mr(" + ", False) + msub("e", "ijk")
    )
    add_omml_equation(doc, eq2_xml, 2)

    add_body_p(doc, [
        ("where ", ""), ("B", "i"), ("i", "sub"), (" is genetic group (reference: Jersey X, the largest cohort), ", ""),
        ("C", "i"), ("m", "sub"), (" is conception type (AI vs natural service), ", ""),
        ("Z", "b"), ("ijk", "sub"), ("γ", "i"),
        (" collects fixed covariates (parity class for ICI, or tentative-DOB indicator for AFC, alongside district and household-head gender), ", ""),
        ("l", "i"), ("k", "sub"), (" and ", ""), ("h", "i"), ("jk", "sub"),
        (" are random LDC and household intercepts, and ", ""), ("e", "i"), ("ijk", "sub"),
        (" is residual error. Unadjusted non-parametric contrasts used Kruskal–Wallis ", ""),
        ("H", "i"), (" and two-sided Mann–Whitney ", ""), ("U", "i"), (" tests.", ""),
    ])

    add_body_p(doc, [
        ("Calving seasonality across all 6,441 harmonised cycles was evaluated first using the circular Rayleigh test of uniformity (Fisher, 1993) and 12-month Poisson harmonic regressions. Because monthly aggregation leaves only seven residual degrees of freedom and raw calving counts exhibited substantial clustering/overdispersion (dispersion parameter ", ""),
        ("φ", "i"), (" = 2.67–21.27), we rigorously validated bimodality on an equal-width 52-week annual grid (47 residual degrees of freedom) using both Quasi-Poisson ", ""),
        ("F", "i"), ("-tests and Negative Binomial LRTs comparing 1-harmonic (unimodal) against 2-harmonic (bimodal) periodic models:", ""),
    ])
    eq3_xml = (
        mr("log", False) + f'<m:d><m:e>{msub("μ", "w")}</m:e></m:d>'
        + mr(" = ", False) + msub("β", "0", sub_it=False)
        + mr(" + ", False) + msub("β", "1", sub_it=False) + mr("cos", False) + f'<m:d><m:e>{msub("ω", "w")}</m:e></m:d>'
        + mr(" + ", False) + msub("β", "2", sub_it=False) + mr("sin", False) + f'<m:d><m:e>{msub("ω", "w")}</m:e></m:d>'
        + mr(" + ", False) + msub("β", "3", sub_it=False) + mr("cos", False) + f'<m:d><m:e>{mr("2", False)}{msub("ω", "w")}</m:e></m:d>'
        + mr(" + ", False) + msub("β", "4", sub_it=False) + mr("sin", False) + f'<m:d><m:e>{mr("2", False)}{msub("ω", "w")}</m:e></m:d>'
    )
    add_omml_equation(doc, eq3_xml, 3)

    add_body_p(doc, [
        ("where ", ""), ("ω", "i"), ("w", "sub"), (" = 2", ""), ("π", "i"), ("(", ""), ("w", "i"),
        (" − 0.5)/52 for week ", ""), ("w", "i"), (" = 1, …, 52. Peak conception windows were back-projected 280 days (~40 weeks) from the fitted calving peaks. Finally, the forensic digital data-quality audit evaluated (i) day-of-month and 1 January birth-date heaping in tentative vs exact DOBs, (ii) implied farm-gate milk price (", ""),
        ("305_days_milk_value / 305_days_milk_yield", "i"), (") stratified by test-day visit count (", ""),
        ("n", "i"), (" = 2,226), (iii) logical state conflicts between ", ""), ("is_dry", "i"), (" and ", ""),
        ("animal_milking_status", "i"), (", and (iv) Haversine great-circle offsets between registered household GPS coordinates and registration-capture GPS coordinates (", ""),
        ("n", "i"), (" = 2,403 valid coordinate pairs within West Bengal bounds).", ""),
    ])

    # RESULTS
    add_h1(doc, "Results")
    add_h2(doc, "Herd demographic structure, AI penetration, and extended lactations")
    add_body_p(doc, [
        ("Across the 6,441 harmonised lactation cycles (5,645 unique cows in 2,645 households across 17 real LDCs), Jersey X dominated the regional dairy population (63.2%; ", ""),
        ("n", "i"), (" = 4,069 cycles), followed by Non-Descriptive indigenous cattle (14.7%; ", ""),
        ("n", "i"), (" = 949), Graded Sahiwal (10.9%; ", ""), ("n", "i"), (" = 705), Holstein-Friesian X (7.3%; ", ""),
        ("n", "i"), (" = 467), and Graded Gir (3.9%; ", ""), ("n", "i"), (" = 251; Table 1). Overall herd disposal over the nine-month baseline remained modest: 160 cows (2.5%) were recorded as sold and 20 (0.3%) as dead, while 2,473 cycles (38.4%) carried the status ", ""),
        ("Milking Crossed 350 Days", "i"), (", occurring uniformly across all five genetic groups (37.7%–41.4%; ", ""),
        ("χ", "i"), ("2", "sup"), (" ", ""), ("P", "i"), (" = 0.411; Table 1).", ""),
    ])
    add_body_p(doc, [
        ("Overall AI coverage across the milk-shed was high (92.9%; 5,986 AI vs 458 natural service and 1 embryo-transfer cycle), but exhibited steep genetic and spatial disparities (Table 1; Fig. 3). Unadjusted AI uptake exceeded 93% in all improved genetic groups—Graded Sahiwal (97.0%), Jersey X (95.6%), HF X (94.9%), and Graded Gir (93.2%)—but fell by 16–20 percentage points to 76.9% in Non-Descriptive cattle (", ""),
        ("χ", "i"), ("2", "sup"), (" ", ""), ("P", "i"), (" = 2.03 × 10", ""), ("−92", "sup"),
        ("). Spatially, AI penetration ranged from near-universal in Goghat - II (99.6%; ", ""), ("n", "i"),
        (" = 827) and Burdwan - I (98.6%; ", ""), ("n", "i"), (" = 1,275) down to 87.4% in Purbasthali - I, 78.5% in Galsi - I (", ""),
        ("n", "i"), (" = 642), and 69.2% in Galsi - II (", ""), ("n", "i"), (" = 13). In the multi-level ", ""), ("glmer", "i"),
        (" model adjusting for LDC and household clustering (", ""), ("n", "i"),
        (" = 6,440 cycles; Table 4), genetic group remained an overwhelming predictor of AI use (Breed LRT ", ""),
        ("χ", "i"), ("2", "sup"), (" = 199.79, df = 4, ", ""), ("P", "i"), (" = 4.17 × 10", ""), ("−42", "sup"),
        ("): compared with Non-Descriptive cattle, adjusted AI odds were 14.5-fold higher in Graded Gir (aOR = 14.54, 95% CI 6.10–34.69), 15.2-fold higher in Graded Sahiwal (aOR = 15.17, 7.12–32.33), 22.6-fold higher in Jersey X (aOR = 22.55, 13.13–38.74), and 24.0-fold higher in HF X (aOR = 24.04, 10.92–52.95). Crucially, adjusted AI odds declined monotonically with advancing parity relative to Parity 1 (P2 aOR = 0.60, ", ""),
        ("P", "i"), (" = 0.027; P3 aOR = 0.37, ", ""), ("P", "i"), (" = 6.93 × 10", ""), ("−5", "sup"),
        ("; P4+ aOR = 0.39, ", ""), ("P", "i"), (" = 1.06 × 10", ""), ("−4", "sup"),
        ("), and were significantly lower in Purba Bardhaman than Hooghly (aOR = 0.084, ", ""), ("P", "i"), (" = 0.035).", ""),
    ])

    add_h2(doc, "Inter-calving intervals, age at first calving, and spatial confounding")
    add_body_p(doc, [
        ("Across biologically valid consecutive calving transitions (", ""), ("n", "i"),
        (" = 780 raw; 779 harmonised), unadjusted ICI averaged 463.5 ± 111.3 d (median 444.0 d; IQR 375.0–536.0 d)—exceeding the standard 400 d tropical smallholder target by more than two months (Table 1; Fig. 1A). Unadjusted ICIs varied significantly across breeds (Kruskal–Wallis ", ""),
        ("H", "i"), (" = 27.48, ", ""), ("P", "i"), (" = 1.59 × 10", ""), ("−5", "sup"),
        ("), spanning a 60.6-day gap from Jersey X (450.8 ± 105.1 d; median 431.5 d) and HF X (458.7 ± 122.7 d) to Graded Gir (484.7 ± 94.1 d), Non-Descriptive cattle (487.7 ± 123.7 d), and Graded Sahiwal (511.4 ± 110.1 d; median 511.0 d). However, fitting the multi-level ", ""),
        ("lmer", "i"), (" model adjusting for LDC and household random effects (", ""), ("n", "i"),
        (" = 779; Table 2) substantially attenuated the raw breed gap, rendering omnibus breed differences statistically non-significant (Breed LRT ", ""),
        ("χ", "i"), ("2", "sup"), (" = 5.41, df = 4, ", ""), ("P", "i"),
        (" = 0.248; adjusted zebu/indigenous differences +16.0 to +28.1 d vs Jersey X, all ", ""), ("P", "i"),
        (" ≥ 0.115). Conversely, parity emerged as the primary adjusted determinant of ICI: mature transitions in Parity 3 (−27.9 ± 9.9 d, ", ""),
        ("t", "i"), (" = −2.82, ", ""), ("P", "i"), (" = 0.0048) and Parity 4+ (−21.3 ± 9.3 d, ", ""),
        ("t", "i"), (" = −2.29, ", ""), ("P", "i"), (" = 0.0222) calved three to four weeks faster than first-to-second lactation (Parity 2) transitions. Artificial insemination achieved complete fertility parity with natural service in both unadjusted (463.1 vs 466.0 d; Mann–Whitney ", ""),
        ("P", "i"), (" = 0.484) and adjusted analyses (−16.3 ± 22.4 d; LRT ", ""), ("χ", "i"), ("2", "sup"),
        (" = 0.58, ", ""), ("P", "i"), (" = 0.445; Table 2).", ""),
    ])
    add_body_p(doc, [
        ("Primiparous AFC averaged 41.4–43.6 months across all five genetic groups (overall Kruskal–Wallis ", ""),
        ("H", "i"), (" = 16.11, ", ""), ("P", "i"), (" = 0.0029; Table 1; Fig. 1B), sitting roughly 11–13 months above the 30-month tropical crossbred benchmark. In the adjusted ", ""),
        ("lmer", "i"), (" model (", ""), ("n", "i"), (" = 1,742; Table 2), the omnibus breed effect was borderline (Breed LRT ", ""),
        ("χ", "i"), ("2", "sup"), (" = 9.28, df = 4, ", ""), ("P", "i"),
        (" = 0.0544), with Non-Descriptive heifers calving modestly later than Jersey X (+1.27 ± 0.64 months, ", ""),
        ("P", "i"), (" = 0.0491) once household and LDC variation were controlled. Importantly, farmer-recalled birth dates (", ""),
        ("tentative_date_of_birth = True", "i"), ("; 79.6% of heifers) did not significantly shift mean AFC relative to exact documented birth dates either unadjusted (43.0 ± 9.2 vs 42.2 ± 10.9 months; Mann–Whitney ", ""),
        ("P", "i"), (" = 0.061) or adjusted (−1.17 ± 0.74 months; LRT ", ""), ("χ", "i"), ("2", "sup"),
        (" = 2.49, ", ""), ("P", "i"), (" = 0.114), nor did conception mode (", ""), ("P", "i"), (" = 0.780) or farmer gender (", ""), ("P", "i"), (" = 0.717).", ""),
    ])

    add_h2(doc, "Divergent bimodal versus unimodal calving calendars across breeds")
    add_body_p(doc, [
        ("Calving dates across the 6,445 raw cycles departed strongly from annual uniformity (Rayleigh ", ""),
        ("R̄", "i"), (" = 0.0855, ", ""), ("Z", "i"), (" = 47.15, ", ""), ("P", "i"), (" = 3.07 × 10", ""), ("−21", "sup"),
        ("), exhibiting a pronounced bimodal profile with surges in April (", ""), ("n", "i"), (" = 846) and October (", ""),
        ("n", "i"), (" = 734) separated by a sharp early-monsoon trough in May–July (", ""), ("n", "i"),
        (" = 368–397 per month; Fig. 2A). On the 12-month Poisson grid (", ""), ("n", "i"),
        (" = 6,441), adding a second harmonic raised deviance explained from 15.4% to 52.2% (LRT = 155.07, ", ""),
        ("P", "i"), (" = 2.13 × 10", ""), ("−34", "sup"),
        ("). Crucially, rigorous verification on the 52-week grid (47 residual df) confirmed that overall bimodality remained statistically significant even after accounting for severe weekly overdispersion (", ""),
        ("φ", "i"), (" = 21.27; Quasi-Poisson ", ""), ("F", "i"), (" = 3.23, ", ""), ("P", "i"),
        (" = 0.0486; Negative Binomial LRT ", ""), ("P", "i"),
        (" = 0.0304; Table 3), with fitted annual calving peaks in Week 12 (late March) and Week 41 (mid-October).", ""),
    ])
    add_body_p(doc, [
        ("Stratifying the 52-week overdispersion-adjusted harmonic models by genetic group uncovered a striking physiological divergence in seasonal reproductive calendars (Table 3; Fig. 2B). Both ", ""),
        ("Jersey X", "b"), (" (Quasi-Poisson ", ""), ("F", "i"), (" = 4.06, ", ""), ("P", "i"),
        (" = 0.0236; NB ", ""), ("P", "i"), (" = 0.0185; peaks Weeks 12 and 41) and ", ""),
        ("Non-Descriptive cattle", "b"), (" (Quasi-Poisson ", ""), ("F", "i"), (" = 5.10, ", ""), ("P", "i"),
        (" = 0.0099; NB ", ""), ("P", "i"), (" = 0.0059; peaks Weeks 12 and 42) were strictly bimodal, corresponding to two back-projected peak conception windows—cool winter (Weeks 1–2; early January) and early monsoon onset (Weeks 24–25; mid-June)—separated by a shared conception failure during peak hot-humid monsoon months (August–October). By sharp contrast, both ", ""),
        ("Graded Sahiwal", "b"), (" (Quasi-Poisson ", ""), ("P", "i"), (" = 0.820; NB ", ""), ("P", "i"),
        (" = 0.620; 27.1% of weekly deviance and 72.2% of monthly deviance captured by the first harmonic alone) and ", ""),
        ("Holstein-Friesian X", "b"), (" (Quasi-Poisson ", ""), ("P", "i"), (" = 0.761; NB ", ""), ("P", "i"),
        (" = 0.764) were strictly unimodal, but peaked in opposite halves of the thermal year: HF X peaked in Week 43 (late October; back-projected conception Week 3, mid-January winter), whereas Graded Sahiwal peaked in Week 7 (mid-February; back-projected conception Week 19, early–mid May peak pre-monsoon summer). Graded Gir showed an intermediate bimodal tendency (peaks Weeks 11 and 42; 12-month Poisson ", ""),
        ("P", "i"), (" = 0.0026; 52-week NB ", ""), ("P", "i"), (" = 0.140 due to smaller ", ""), ("n", "i"), (" = 251).", ""),
    ])

    add_h2(doc, "Programme attrition, genomic reference selection bias, and gender equity")
    add_body_p(doc, [
        ("Tracking all 2,645 real households from initial registration revealed a two-stage attrition funnel: 2,188 (82.7%) remained active project participants (309 Non-Participant [11.7%]; 149 In-Active [5.6%]), and 1,250 active households had entered test-day milk recording by 22 December 2026 (Fig. 4A). Active enrolment odds were markedly higher in Purba Bardhaman than Hooghly (aOR = 5.68, 95% CI 1.43–22.54, ", ""),
        ("P", "i"), (" = 0.0135; Table 4), with zero gender (", ""), ("P", "i"), (" = 0.907) or farmer-age (", ""),
        ("P", "i"), (" = 0.967) attrition. Across all 17 real LDCs, administrative clustering dominated milk-recording conversion (random-effect ICC", ""),
        ("RE", "sub"), (" = 0.815), falling to 0.503 across Any-13 LDCs and to 0.210 once the five rollout-stalled centres (CDC02–05 and CDC18; 543 households, 20.5% of the programme) were separated from the 12 operational LDCs (76.0% active conversion; Table 4).", ""),
    ])
    add_body_p(doc, [
        ("Within the 12 operational LDCs (", ""), ("n", "i"), (" = 1,643 active households), ", ""), ("herd size", "b"),
        (" was the single dominant farm-level driver of recording conversion: relative to single-cow households, two-cow farms had 2.36-fold higher odds of recording (95% CI 1.68–3.32, ", ""),
        ("P", "i"), (" = 8.54 × 10", ""), ("−7", "sup"), (") and multi-cow farms (≥3 cows) had 5.57-fold higher odds (3.71–8.34, ", ""),
        ("P", "i"), (" = 9.72 × 10", ""), ("−17", "sup"),
        ("), closely mirrored across Any-13 (aOR = 5.81) and All-17 (aOR = 5.82) sensitivity tiers and confirmed by a clean linear dose-response (+45.8% higher odds per additional enrolled cow: aOR = 1.458, 1.30–1.64, ", ""),
        ("P", "i"), (" = 1.99 × 10", ""), ("−10", "sup"),
        ("; Table 4). Unadjusted mean herd size was correspondingly larger in recorded than unrecorded active households (2.81 ± 1.96 vs 2.28 ± 1.42 cows; Mann–Whitney ", ""),
        ("P", "i"), (" = 2.27 × 10", ""), ("−12", "sup"),
        ("). Crucially, owning crossbred cattle exerted zero independent effect on household conversion once herd size and LDC were controlled (aOR = 0.975, ", ""),
        ("P", "i"), (" = 0.886).", ""),
    ])
    add_body_p(doc, [
        ("At the individual cow level, naive pooled tabulations suggested strong breed-based selection bias favouring Jersey X (47.9% recorded; rising from 60.0% of unrecorded cows to 66.6% of recorded cows) over Non-Descriptive cattle (37.8% recorded; ", ""),
        ("χ", "i"), ("2", "sup"), (" = 32.05, df = 4, ", ""), ("P", "i"), (" = 1.87 × 10", ""), ("−6", "sup"),
        ("). Strikingly, adjusting for LDC and village random intercepts completely eliminated this apparent breed bias across every sensitivity tier: Op-12 Breed LRT ", ""),
        ("χ", "i"), ("2", "sup"), (" = 1.93 (", ""), ("P", "i"), (" = 0.748; all breed aORs 0.97–1.23, ", ""),
        ("P", "i"), (" ≥ 0.282; Table 4; Fig. 4B), Any-13 (", ""), ("P", "i"), (" = 0.705), All-17 (", ""), ("P", "i"),
        (" = 0.694), and within already-recorded households (", ""), ("n", "i"), (" = 3,510; all breed aORs 0.96–1.42, ", ""),
        ("P", "i"), (" ≥ 0.147). Only mature parity (Parity 4+ vs Parity 1: aOR = 1.33, 95% CI 1.09–1.62, ", ""),
        ("P", "i"), (" = 0.0044) showed modest positive selection across operational LDCs.", ""),
    ])
    add_body_p(doc, [
        ("Female-headed households accounted for 14.7% (", ""), ("n", "i"),
        (" = 389) of registered dairy farms (vs 2,256 male-headed and 1 transgender-headed). Compared with male household heads, female heads were younger (mean 46.1 vs 50.7 years; Fig. 5A), managed 34% smaller herds (1.48 vs 2.25 enrolled cows), and kept a modestly lower raw share of exotic crossbreds (65.6% vs 71.0%), yet achieved identical unadjusted AI uptake (92.9% vs 92.9%) and slightly higher overall milk-recording conversion (49.6% vs 46.9%; Fig. 5B). In adjusted multi-level models (Table 4), women-headed households displayed full parity in active enrolment (aOR = 1.02, ", ""),
        ("P", "i"), (" = 0.907) and household recording conversion (Op-12 aOR = 1.08, ", ""), ("P", "i"),
        (" = 0.686), a positive cow-level recording trend across Op-12 (aOR = 1.22, ", ""), ("P", "i"),
        (" = 0.076), and—most notably—a statistically significant ", ""),
        ("46% higher cow-level recording compliance inside already-recorded households", "b"),
        (" (aOR = 1.460, 95% CI 1.109–1.920, ", ""), ("P", "i"), (" = 0.0070; RE ICC = 0.070). A borderline lower adjusted odds of AI use in female-headed herds (aOR = 0.48, 95% CI 0.22–1.04, ", ""),
        ("P", "i"), (" = 0.0625) was observed after household and LDC random-effect adjustment. Farmer age showed zero barrier to adoption across all models (aOR = 0.92–1.00 per decade, all ", ""),
        ("P", "i"), (" ≥ 0.17).", ""),
    ])

    add_h2(doc, "Forensic digital platform data-quality audit")
    add_body_p(doc, [
        ("Auditing all relational tables uncovered five structural software and capture defects with immediate operational implications (Table 5; Fig. 6). First, 80.8% (5,209 / 6,445) of registered animals carried farmer-recalled birth dates (", ""),
        ("tentative_date_of_birth = True", "i"),
        ("), producing severe calendar heaping on day 1 of the month (15.8% vs 5.6% in exact DOBs; uniform expectation 3.3%) and on 1 January (3.9% vs 0.3%; Fig. 6A). Second, the platform's automated ", ""),
        ("305_days_milk_value_(approx)_(rs.)", "i"), (" field (", ""), ("n", "i"),
        (" = 2,226) exhibited a critical backend formula defect: despite a biologically coherent median approximate 305-day yield of 1,079.5 kg (mean 1,300.8 ± 849.4 kg), median projected revenue was only ₹875.2 (mean ₹4,536.3), implying an impossible farm-gate price of ₹0.90/kg (IQR ₹0.20–₹5.55/kg). Stratifying by test-day visit count revealed monotonic scaling with visit number—₹431.4 (₹0.26/kg) at 1 visit (", ""),
        ("n", "i"), (" = 1,340), ₹7,018.8 (₹6.12/kg) at 2 visits (", ""), ("n", "i"),
        (" = 833), ₹10,029.8 (₹7.22/kg) at 3 visits (", ""), ("n", "i"), (" = 39), ₹13,833.9 (₹7.28/kg) at 4 visits (", ""),
        ("n", "i"), (" = 11), and ₹21,067.8 (₹15.75/kg) at 5 visits (", ""), ("n", "i"),
        (" = 2; Fig. 6B)—confirming that the module accumulates observed visit revenue rather than scaling projected 305-day milk yield by farm-gate milk price.", ""),
    ])
    add_body_p(doc, [
        ("Third, cross-tabulating ", ""), ("is_dry", "i"), (" against ", ""), ("animal_milking_status", "i"),
        (" exposed an acute state-machine contradiction: of 831 cycles flagged ", ""), ("is_dry = True", "i"),
        (", 791 (95.2%) simultaneously carried ", ""), ("animal_milking_status = Milking", "i"),
        (" while only 27 were labelled ", ""), ("Dry", "i"),
        (" (7 Dead, 6 Sold), and all 2,473 cycles exceeding 350 days in milk remained ", ""), ("is_dry = False", "i"),
        (" (Fig. 6C). Fourth, although median Haversine offset between registered household GPS and registration-capture GPS (", ""),
        ("n", "i"), (" = 2,403 pairs) was tight (44 m; 75th percentile 764 m), 22.7% of entries exceeded 1 km and 3.2% exceeded 5 km, indicating off-site batch form entry (Fig. 6D). Fifth, schema and export-governance audits detected production leakage of the sandbox ", ""),
        ("Test-CDC", "i"), (" entity (1 household, 4 lactations, 1 milk record), a duplicate ", ""),
        ("Herd Management Surveys", "i"), (" file nested inside the ", ""), ("Calving Follow-ups", "i"),
        (" export, near-zero pedigree linkage (sire ID 1/5,648; dam ID 0%; ", ""), ("baif_progeny", "i"),
        (" = Yes for 1/6,445), and survey tables exporting completion status without itemised feeding, housing, or socioeconomic responses.", ""),
    ])

    # DISCUSSION
    add_h1(doc, "Discussion")
    add_h2(doc, "Untangling rollout bottlenecks from genuine genomic reference selection bias")
    add_body_p(doc, [
        ("A central methodological contribution of this study is demonstrating how multi-level modelling reverses naive conclusions about smallholder genomic reference bias. Unadjusted breed comparisons indicated a highly significant 10.1-percentage-point deficit in milk recording of Non-Descriptive indigenous cattle relative to Jersey X (", ""),
        ("P", "i"), (" = 1.87 × 10", ""), ("−6", "sup"),
        (")—a finding that would ordinarily suggest field recorders or farmers systematically favour exotic crossbreds when enrolling cows into milk recording. Yet once administrative clustering across the 17 LDCs and 105 villages was modelled explicitly, breed effects vanished entirely across every operational tier (", ""),
        ("P", "i"), (" = 0.694–0.748) and inside already-recorded sheds (", ""), ("P", "i"),
        (" = 0.147–0.867). The apparent indigenous deficit was a classic spatial artefact created because four of the five rollout-stalled LDCs (CDC02–05 in Purba Bardhaman) held a higher density of indigenous cattle and had not yet commenced milk recording. This parallels our companion finding that household and spatial clustering dominate phenotypic milk-yield variation in the same milk-shed, and reinforces broader smallholder genomic design warnings from East Africa and India (Aliloo et al., 2018; Ducrocq et al., 2018; Powell et al., 2021): programme governance must audit rollout geography before attributing gaps in reference-panel coverage to farmer breed preference.", ""),
    ])
    add_body_p(doc, [
        ("By contrast, two genuine, unconfounded sources of selection bias persisted inside the 12 operational LDCs and require proactive management before high-density SNP genotyping begins. First, household recording conversion scaled steeply with herd size (aOR = 2.36 for 2-cow herds and 5.57 for ≥3-cow herds; +45.8% per additional cow), reflecting both recorder travel-time incentives—visiting multi-cow sheds yields more test-days per morning/evening circuit—and the higher probability that at least one cow in a multi-cow herd is actively lactating during a 10-week baseline window. While prioritising multi-cow herds improves within-household producing-ability reliability by separating cow from farm management effects (Powell et al., 2021), over-sampling commercial-leaning multi-cow farms risks under-representing single-cow subsistence households unless targeted village-level quotas are enforced. Second, mature cows (Parity 4+; aOR = 1.33) were modestly over-represented relative to primiparous heifers, likely because first-calving heifers entering lactation late in the recording window had fewer eligible test-day visits; intentionally capturing early-lactation Parity 1–2 cows is essential to shorten generation intervals under upcoming single-step GBLUP (Mrode et al., 2019; Ojango et al., 2019).", ""),
    ])

    add_h2(doc, "Gender equity and women's leadership in digital dairy recording")
    add_body_p(doc, [
        ("Contrary to widespread assumptions that women smallholders lag in adopting digital agricultural platforms (Kristjanson et al., 2014; Marshall et al., 2019), female-headed dairy households in West Bengal (14.7% of all farms) matched male-headed households in active programme retention (aOR = 1.02) and household recording conversion (aOR = 1.08) despite managing 34% smaller herds. More remarkably, once enrolled into active milk recording, cows in female-headed herds had 46% higher adjusted odds of being consistently recorded than cows in male-headed sheds (aOR = 1.46, ", ""),
        ("P", "i"), (" = 0.007). Because women in eastern Indian smallholder households frequently oversee daily milking, feeding, and shed routines directly at the homestead, their availability during dawn and dusk recorder visits likely facilitates complete herd coverage. Conversely, the borderline lower adjusted AI odds among female-headed herds (aOR = 0.48, ", ""),
        ("P", "i"), (" = 0.063)—despite identical unadjusted AI rates (92.9%)—merits proactive monitoring to ensure doorstep AI technician mobility and semen-access equity for younger women farmers managing smaller herds.", ""),
    ])

    add_h2(doc, "Reproductive drag, parity-driven AI fallback, and thermal calving calendars")
    add_body_p(doc, [
        ("Both primary reproductive benchmarks—mean ICI of 463.5 d (median 444.0 d) and primiparous AFC of 41.4–43.6 months—reveal substantial biological and economic drag relative to achievable tropical crossbred targets (ICI ≤ 400 d; AFC ≤ 30–32 months; Galukande et al., 2013; Msanga et al., 2000). Two results stand out for extension design. First, multi-level adjustment proved that the 60.6-day raw ICI penalty in Graded Sahiwal relative to Jersey X was largely confounded by LDC and household management (adjusted Breed LRT ", ""),
        ("P", "i"), (" = 0.248), whereas ", ""), ("parity", "b"),
        (" remained highly significant: primiparous-to-second-lactation transitions took 21–28 days longer than Parity 3–4+ transitions, pointing to acute negative energy balance and delayed post-partum ovarian resumption in growing first-calf heifers. Second, AI achieved complete ICI parity with natural service (−16.3 d, ", ""),
        ("P", "i"), (" = 0.445), dispelling local farmer perceptions that field AI prolongs calving intervals. Yet the 14.5- to 24.0-fold AI advantage of improved breeds over Non-Descriptive cattle and the sharp drop in AI odds in Parity 3–4+ (aOR = 0.37–0.39) reveal a dual behavioural bottleneck (Bebe et al., 2003): farmers in lagging blocks such as Galsi - I (78.5% AI) still rely on scrub bulls for indigenous cows, and across all blocks farmers default to natural service for older repeat-breeder cows after failed inseminations. Coupled with the 38.4% prevalence of lactations crossing 350 days across every breed, targeted repeat-breeder veterinary camps, mineral supplementation for heifers, and sire-ID-logged AI in Purba Bardhaman will deliver immediate fertility and pedigree-linkage gains.", ""),
    ])
    add_body_p(doc, [
        ("Overdispersion-adjusted 52-week harmonic modelling illuminated how West Bengal's subtropical thermal cycle shapes breed-specific conception windows. In Jersey X and Non-Descriptive cattle, significant bimodality (peaks in late March and mid-October; NB ", ""),
        ("P", "i"), (" = 0.006–0.019) reflects two favourable conception windows—cool dry winter (January) and early monsoon green-fodder flush (June)—interrupted by sharp conception failure during peak hot-humid monsoon months (August–October), when elevated Temperature–Humidity Index impairs follicular development and early embryonic survival (Ravagnolo & Misztal, 2002; Bohmanova et al., 2007; Wolfenson & Roth, 2019; Ekine-Dzivenu et al., 2020). By contrast, strictly unimodal ", ""),
        ("Holstein-Friesian X", "i"), (" cattle concentrated conceptions in mid-January (calving late October), underscoring acute taurine thermal sensitivity, whereas strictly unimodal ", ""),
        ("Graded Sahiwal", "i"), (" cows conceived successfully during peak pre-monsoon summer heat in early–mid May (calving mid-February), directly validating the superior cellular and physiological thermotolerance of ", ""),
        ("Bos indicus", "i"), (" germplasm under field conditions (Hansen, 2004, 2009; Jeelani et al., 2019). Aligning timed-AI campaigns, cooling advisories, and selective genotyping cohorts with these breed-specific thermal calendars will maximise conception efficiency and capture genuine heat-tolerance variation across seasons.", ""),
    ])

    add_h2(doc, "Forensic digital platform safeguards for smallholder genomic programmes")
    add_body_p(doc, [
        ("As state and national digital dairy registries scale across India, our forensic audit highlights five low-cost engineering safeguards that immediately raise data reliability (Table 5). First, although farmer-recalled birth dates (80.8% of records; 15.8% day-1 heaping) did not significantly bias mean AFC (", ""),
        ("P", "i"), (" = 0.114), mandatory calf ear-tagging at birth and locking exact DOB entry are essential for accurate age-at-calving and genomic-evaluation adjustments. Second, the ", ""),
        ("305_days_milk_value", "i"), (" backend bug—under-reporting annual farm milk value by more than an order of magnitude (median ₹875 vs an expected ~₹43,000–₹48,000 for 1,080 kg of milk) because it sums observed visit revenue rather than scaling projected 305-day yield—must be patched immediately so farmer-facing advisory cards do not erode smallholder trust. Third, enforcing mutually exclusive database constraints between ", ""),
        ("is_dry", "i"), (" and ", ""), ("animal_milking_status", "i"),
        (" (eliminating the 791 contradictory records) alongside automated 305/350-day dry-off prompts will resolve the severe right-censoring observed in lactation durations. Fourth, soft GPS geofencing warnings when capture coordinates exceed 500 m from registered homestead locations (flagging the 22.7% >1 km off-site entries), isolating sandbox accounts (", ""),
        ("Test-CDC", "i"), (") from production exports, enforcing mandatory AI bull-sire IDs, and exporting itemised baseline and herd-management survey responses will directly unlock downstream socio-economic and management-driver modelling.", ""),
    ])

    # CONCLUSION & BACK-MATTER
    add_h1(doc, "Conclusion")
    add_body_p(doc, [
        ("Multi-level auditing of 2,645 households, 5,645 cows, and 6,441 lactation cycles under the PBGSBS Genomic Selection Programme demonstrates that apparent indigenous breed under-recording and breed gaps in inter-calving interval were driven primarily by administrative rollout delays across five stalled LDCs (RE ICC = 0.815) and household clustering rather than intrinsic breed bias. Within operational LDCs, genuine reference-panel selection bias operates through herd scale (+45.8% recording odds per cow) and mature parity (Parity 4+ aOR = 1.33), while women-headed households achieve full adoption parity and 46% higher cow-level recording compliance inside recorded sheds. Addressing the 463.5-day inter-calving interval, 41–44-month age at first calving, parity-driven AI fallback, breed-divergent seasonal conception windows, and five concrete mobile-application validation defects will substantially strengthen the representativeness, fertility, and data integrity of eastern India's smallholder dairy genomic selection pipeline.", ""),
    ])

    add_h1(doc, "Acknowledgements")
    add_body_p(doc, "The authors gratefully acknowledge the field performance recorders, Livestock Development Centre staff, and participating smallholder dairy farmers of Purba Bardhaman and Hooghly districts for their dedicated participation in digital herd registration and performance recording under the PBGSBS Genomic Selection Programme.", space_after=6, line_spacing=1.35)

    add_h1(doc, "Financial support")
    add_body_p(doc, "This work was supported by the Paschimbanga Go-Sampad Bikash Sanstha (PBGSBS) Genomic Selection Programme, Animal Resources Development Department, Government of West Bengal, India. The funder had no commercial interest in the analysis or interpretation of the results.", space_after=6, line_spacing=1.35)

    add_h1(doc, "Competing interests")
    add_body_p(doc, "The authors declare none.", space_after=6, line_spacing=1.35)

    add_h1(doc, "Ethical standards")
    add_body_p(doc, "All household registration, lactation-history documentation, and routine milk-recording activities were non-invasive observational field procedures conducted under the Government of West Bengal state livestock development programme with informed consent from participating farmers; no experimental animal interventions were performed.", space_after=6, line_spacing=1.35)

    add_h1(doc, "Data and code availability")
    add_body_p(doc, "All reproducible Python and R analysis scripts (data harmonisation, multi-level lme4 models, 52-week harmonic seasonality checks, and figure-generation code) and de-identified aggregate summary tables are archived in the project GitHub repository (https://github.com/sshil1/pbgsbs-wb-dairy-quantgen). Raw farm-level records containing personally identifiable farmer information are governed by PBGSBS institutional data-protection policy and are available from the corresponding author upon reasonable request.", space_after=6, line_spacing=1.35)

    add_h1(doc, "Author contributions")
    add_body_p(doc, "Conceptualisation: Sharadindu Shil, Vinod V Potdar; Methodology: Sharadindu Shil, Vinod V Potdar, Yuvaraj Shashikant Gaundare, Biswajit Saha; Software: Sharadindu Shil, Nikhil Punde, Shraboni Sarkar; Data curation: Yuvaraj Shashikant Gaundare, Biswajit Saha, Kaustubh Bhave, Shraboni Sarkar, Nikhil Punde, Sourav Pal; Formal analysis and investigation: Sharadindu Shil, Vinod V Potdar, Akshay Joshi, Sachin Joshi; Writing – original draft: Sharadindu Shil, Ajoy Mandal; Writing – review and editing: Ajoy Mandal, Sachin Joshi; Funding acquisition: Gouri Shankar Koner; Resources: Utpal Kumar Karmakar; Supervision: Ajoy Mandal, Gouri Shankar Koner. All authors read and approved the final manuscript.", space_after=8, line_spacing=1.35)

    # REFERENCES (26 CROSSREF-VERIFIED JDR HARVARD ENTRIES)
    add_h1(doc, "References")
    references_jdr = [
        [("Aliloo H, Mrode R, Okeyo AM, Ni G, Goddard ME and Gibson JP ", "b"), ("(2018) The feasibility of using low-density marker panels for genotype imputation and genomic prediction of crossbred dairy cattle of East Africa. ", ""), ("Journal of Dairy Science", "i"), (" ", ""), ("101", "b"), (", 9108–9127. https://doi.org/10.3168/jds.2018-14621", "")],
        [("Bates D, Mächler M, Bolker B and Walker S ", "b"), ("(2015) Fitting linear mixed-effects models using lme4. ", ""), ("Journal of Statistical Software", "i"), (" ", ""), ("67", "b"), ("(1), 1–48. https://doi.org/10.18637/jss.v067.i01", "")],
        [("Bebe BO, Udo HMJ, Rowlands GJ and Thorpe W ", "b"), ("(2003) Smallholder dairy systems in the Kenya highlands: breed preferences and breeding practices. ", ""), ("Livestock Production Science", "i"), (" ", ""), ("82", "b"), (", 117–127. https://doi.org/10.1016/S0301-6226(03)00029-0", "")],
        [("Bohmanova J, Misztal I and Cole JB ", "b"), ("(2007) Temperature-humidity indices as indicators of milk production losses due to heat stress. ", ""), ("Journal of Dairy Science", "i"), (" ", ""), ("90", "b"), (", 1947–1956. https://doi.org/10.3168/jds.2006-513", "")],
        [("Ducrocq V, Laloë D, Swaminathan M, Rognon X, Tixier-Boichard M and Zerjal T ", "b"), ("(2018) Genomics for ruminants in developing countries: from principles to practice. ", ""), ("Frontiers in Genetics", "i"), (" ", ""), ("9", "b"), (", 251. https://doi.org/10.3389/fgene.2018.00251", "")],
        [("Ekine-Dzivenu CC, Mrode R, Oyieng E, Komwihangilo D, Lyatuu E, Msuta G, Ojango JMK and Okeyo AM ", "b"), ("(2020) Evaluating the impact of heat stress as measured by temperature-humidity index (THI) on test-day milk yield of small holder dairy cattle in a sub-Sahara African climate. ", ""), ("Livestock Science", "i"), (" ", ""), ("242", "b"), (", 104314. https://doi.org/10.1016/j.livsci.2020.104314", "")],
        [("Fisher NI ", "b"), ("(1993) ", ""), ("Statistical Analysis of Circular Data", "i"), (". Cambridge: Cambridge University Press. https://doi.org/10.1017/CBO9780511564345", "")],
        [("Galukande E, Mulindwa H, Wurzinger M, Roschinsky R, Mwai AO and Sölkner J ", "b"), ("(2013) Cross-breeding cattle for milk production in the tropics: achievements, challenges and opportunities. ", ""), ("Animal Genetic Resources", "i"), (" ", ""), ("52", "b"), (", 111–125. https://doi.org/10.1017/S2078633612000471", "")],
        [("Hansen PJ ", "b"), ("(2004) Physiological and cellular adaptations of zebu cattle to thermal stress. ", ""), ("Animal Reproduction Science", "i"), (" ", ""), ("82–83", "b"), (", 349–360. https://doi.org/10.1016/j.anireprosci.2004.04.011", "")],
        [("Hansen PJ ", "b"), ("(2009) Effects of heat stress on mammalian reproduction. ", ""), ("Philosophical Transactions of the Royal Society B: Biological Sciences", "i"), (" ", ""), ("364", "b"), (", 3341–3350. https://doi.org/10.1098/rstb.2009.0131", "")],
        [("ICAR ", "b"), ("(2023) ", ""), ("Guidelines for Dairy Cattle Milk Recording (Section 2)", "i"), (". Utrecht: International Committee for Animal Recording. https://www.icar.org/index.php/icar-recording-guidelines/", "")],
        [("Jeelani R, Konwar D, Khan A, Kumar D, Chakraborty D and Brahma B ", "b"), ("(2019) Reassessment of temperature-humidity index for measuring heat stress in crossbred dairy cattle of a sub-tropical region. ", ""), ("Journal of Thermal Biology", "i"), (" ", ""), ("82", "b"), (", 99–106. https://doi.org/10.1016/j.jtherbio.2019.03.017", "")],
        [("Kristjanson P, Waters-Bayer A, Johnson N, Tipilda A, Njuki J, Baltenweck I, Grace D and MacMillan S ", "b"), ("(2014) Livestock and women's livelihoods. In Quisumbing AR, Meinzen-Dick R, Raney TL, Croppenstedt A, Behrman JA and Peterman A (eds), ", ""), ("Gender in Agriculture: Closing the Knowledge Gap", "i"), (". Dordrecht: Springer, pp. 209–233. https://doi.org/10.1007/978-94-017-8616-4_9", "")],
        [("Marshall K, Gibson JP, Mwai O, Mwacharo JM, Haile A, Getachew T, Mrode R and Kemp SJ ", "b"), ("(2019) Livestock genomics for developing countries – African examples in practice. ", ""), ("Frontiers in Genetics", "i"), (" ", ""), ("10", "b"), (", 297. https://doi.org/10.3389/fgene.2019.00297", "")],
        [("Mrode R, Ojango JMK, Okeyo AM and Mwacharo JM ", "b"), ("(2019) Genomic selection and use of molecular tools in breeding programs for indigenous and crossbred cattle in developing countries: current status and future prospects. ", ""), ("Frontiers in Genetics", "i"), (" ", ""), ("9", "b"), (", 694. https://doi.org/10.3389/fgene.2018.00694", "")],
        [("Msanga YN, Bryant MJ, Rutam IB, Minja FN and Zylstra L ", "b"), ("(2000) Effect of environmental factors and of the proportion of Holstein blood on the milk yield and lactation length of crossbred dairy cattle on smallholder farms in north-east Tanzania. ", ""), ("Tropical Animal Health and Production", "i"), (" ", ""), ("32", "b"), (", 23–31. https://doi.org/10.1023/a:1005288918672", "")],
        [("Nakagawa S, Johnson PCD and Schielzeth H ", "b"), ("(2017) The coefficient of determination R² and intra-class correlation coefficient from generalized linear mixed-effects models revisited and expanded. ", ""), ("Journal of the Royal Society Interface", "i"), (" ", ""), ("14", "b"), (", 20170213. https://doi.org/10.1098/rsif.2017.0213", "")],
        [("Ojango JMK, Mrode R, Rege JEO, Mujibi D, Strucken EM, Gibson J and Mwai O ", "b"), ("(2019) Genetic evaluation of test-day milk yields from smallholder dairy production systems in Kenya using genomic relationships. ", ""), ("Journal of Dairy Science", "i"), (" ", ""), ("102", "b"), (", 5266–5278. https://doi.org/10.3168/jds.2018-15807", "")],
        [("Paul R, Alex R, Narayanaswamy SV, Yadav A, Khan KD, Chavan SP, Vohra V and Gowane GR ", "b"), ("(2026) Exploring genetic diversity and population structure of field crossbred cattle using genome-wide SNP markers in Indian conditions. ", ""), ("The Nucleus", "i"), (" ", ""), ("69", "b"), (", 267–280. https://doi.org/10.1007/s13237-025-00553-2", "")],
        [("Powell O, Mrode R, Gaynor RC, Johnsson M, Gorjanc G and Hickey JM ", "b"), ("(2021) Genomic evaluations using data recorded on smallholder dairy farms in low- to middle-income countries. ", ""), ("JDS Communications", "i"), (" ", ""), ("2", "b"), (", 366–370. https://doi.org/10.3168/jdsc.2021-0092", "")],
        [("R Core Team ", "b"), ("(2025) ", ""), ("R: A Language and Environment for Statistical Computing", "i"), (". Vienna: R Foundation for Statistical Computing. https://www.R-project.org/", "")],
        [("Ravagnolo O and Misztal I ", "b"), ("(2002) Effect of heat stress on nonreturn rate in Holsteins: fixed-model analyses. ", ""), ("Journal of Dairy Science", "i"), (" ", ""), ("85", "b"), (", 3101–3106. https://doi.org/10.3168/jds.S0022-0302(02)74397-X", "")],
        [("Venables WN and Ripley BD ", "b"), ("(2002) ", ""), ("Modern Applied Statistics with S", "i"), (", 4th edn. New York: Springer. https://doi.org/10.1007/978-0-387-21706-2", "")],
        [("Virtanen P, Gommers R, Oliphant TE, Haberland M, Reddy T, Cournapeau D, ... and SciPy 1.0 Contributors ", "b"), ("(2020) SciPy 1.0: fundamental algorithms for scientific computing in Python. ", ""), ("Nature Methods", "i"), (" ", ""), ("17", "b"), (", 261–272. https://doi.org/10.1038/s41592-019-0686-2", "")],
        [("Wilson EB ", "b"), ("(1927) Probable inference, the law of succession, and statistical inference. ", ""), ("Journal of the American Statistical Association", "i"), (" ", ""), ("22", "b"), (", 209–212. https://doi.org/10.1080/01621459.1927.10502953", "")],
        [("Wolfenson D and Roth Z ", "b"), ("(2019) Impact of heat stress on cow reproduction and fertility. ", ""), ("Animal Frontiers", "i"), (" ", ""), ("9", "b"), ("(1), 32–38. https://doi.org/10.1093/af/vfy027", "")],
    ]
    for ref_segs in references_jdr:
        pr = doc.add_paragraph()
        pr.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pr.paragraph_format.left_indent = Cm(0.75); pr.paragraph_format.first_line_indent = Cm(-0.75)
        pr.paragraph_format.space_before = Pt(0); pr.paragraph_format.space_after = Pt(4); pr.paragraph_format.line_spacing = 1.2
        add_formatted_runs(pr, ref_segs, size=9.8, color=BODY_COL)

    # TABLES 1-5
    doc.add_page_break()
    add_h1(doc, "Tables")

    add_styled_table(
        doc, 1,
        "Demographic distribution, artificial insemination (AI) uptake, extended lactations (>350 d), and unadjusted inter-calving interval (ICI) and age at first calving (AFC) across five dairy genetic groups and eight tehsils in Purba Bardhaman and Hooghly districts, West Bengal.",
        ["Genetic Group / Tehsil", "Cycles (n)", "AI Uptake (%)", "Milking >350 d (%)", "ICI Mean ± SD (d) [Median, n]", "AFC Mean ± SD (mo) [Median, n]"],
        [
            ("PANEL", "Panel A. Breed-stratified herd demography, AI uptake, prolonged lactations, and unadjusted reproductive intervals"),
            ["Jersey X", "4,069 (63.2%)", "95.6", "37.7", "450.8 ± 105.1 [431.5, 502]", "43.55 ± 9.38 [43.04, 1,039]"],
            ["Non-Descriptive Cattle", "949 (14.7%)", "76.9", "40.7", "487.7 ± 123.7 [485.0, 116]", "41.67 ± 10.25 [40.92, 266]"],
            ["Graded Sahiwal", "705 (10.9%)", "97.0", "37.9", "511.4 ± 110.1 [511.0, 69]", "41.36 ± 8.51 [40.99, 232]"],
            ["Holstein-Friesian X", "467 (7.3%)", "94.9", "38.5", "458.7 ± 122.7 [432.0, 67]", "42.19 ± 11.11 [40.34, 120]"],
            ["Graded Gir", "251 (3.9%)", "93.2", "41.4", "484.7 ± 94.1 [478.5, 26]", "43.35 ± 9.59 [42.28, 89]"],
            ["**Overall / Omnibus Test**", "**6,441 (100%)**", "**92.9 (P=2.0×10⁻⁹²)**", "**38.4 (P=0.411)**", "**463.5 ± 111.3 (P=1.6×10⁻⁵)**", "**42.8 ± 9.6 (P=0.0029)**"],
            ("PANEL", "Panel B. Spatial gradient of artificial insemination (AI) uptake across eight study tehsils (Purba Bardhaman & Hooghly)"),
            ["Goghat - II (Hooghly)", "827", "99.6", "—", "Goghat - I (Hooghly)", "762 cycles  |  AI: 92.4%"],
            ["Burdwan - I (P. Bardhaman)", "1,275", "98.6", "—", "Purbasthali - I (P. Bardhaman)", "1,275 cycles  |  AI: 87.4%"],
            ["Arambag (Hooghly)", "401", "96.3", "—", "Galsi - I (P. Bardhaman)", "642 cycles  |  AI: 78.5%"],
            ["Raina - II (P. Bardhaman)", "1,250", "95.0", "—", "Galsi - II (P. Bardhaman)", "13 cycles  |  AI: 69.2%"],
        ],
        [3.6, 1.9, 2.2, 2.0, 3.2, 3.1],
        footnote="Harmonised total = 6,441 cycles (excluding 4 Graded Sahiwal sandbox rows from Test-CDC); descriptive unadjusted percentages and Kruskal–Wallis / χ² tests reflect the full 6,445-cycle raw audit (780 valid ICIs; 1,746 valid Parity-1 AFCs). Overall AFC combines 356 exact-DOB heifers (42.2 ± 10.9 mo) and 1,390 tentative-DOB heifers (43.0 ± 9.2 mo).",
    )

    add_styled_table(
        doc, 2,
        "Adjusted multi-level linear mixed-model (R::lme4::lmer) fixed-effect estimates for inter-calving interval (ICI, days) and primiparous age at first calving (AFC, months), accounting for random Livestock Development Centre (LDC) and household intercepts.",
        ["Fixed-Effect Parameter", "Estimate", "SE", "t-value", "Wald P", "Omnibus ML LRT / Note"],
        [
            ("PANEL", "Panel A. Inter-Calving Interval (ICI, days; R::lme4::lmer, n = 779 transitions; Ref = Jersey X, Parity 2, Natural, Hooghly, Male)"),
            ["Intercept", "510.8 d", "31.9", "+16.01", "<0.001", "Baseline P2 natural-service ICI"],
            ["Breed: Non-Descriptive Cattle", "+16.0 d", "11.7", "+1.37", "0.170", "Omnibus Breed LRT: χ² = 5.41, df = 4, P = 0.248"],
            ["Breed: Graded Sahiwal", "+23.9 d", "15.2", "+1.58", "0.115", "Attenuated after LDC + HH adjustment"],
            ["Breed: Graded Gir", "+28.1 d", "20.7", "+1.36", "0.175", "Non-significant vs Jersey X"],
            ["Breed: Holstein-Friesian X", "+10.5 d", "14.1", "+0.75", "0.456", "Non-significant vs Jersey X"],
            ["Conception: Artificial Insemination", "−16.3 d", "22.4", "−0.73", "0.467", "AI vs Natural LRT: χ² = 0.58, P = 0.445 (Parity)"],
            ["**Parity 3 (vs Parity 2 transition)**", "**−27.9 d**", "**9.9**", "**−2.82**", "**0.0048**", "**Faster re-breeding in mature cows**"],
            ["**Parity 4+ (vs Parity 2 transition)**", "**−21.3 d**", "**9.3**", "**−2.29**", "**0.0222**", "**Confirms primiparous ICI bottleneck**"],
            ["District: Purba Bardhaman", "−27.8 d", "27.7", "−1.00", "0.316", "Absorbed by LDC random intercepts"],
            ["Household Head: Female", "+26.3 d", "15.2", "+1.73", "0.084", "Borderline; non-significant"],
            ("PANEL", "Panel B. Age at First Calving (AFC, months; R::lme4::lmer, n = 1,742 Parity-1 heifers; Ref = Jersey X, Exact DOB, Natural, Hooghly, Male)"),
            ["Intercept", "44.89 mo", "2.48", "+18.11", "<0.001", "Baseline Jersey X exact-DOB AFC"],
            ["**Breed: Non-Descriptive Cattle**", "**+1.27 mo**", "**0.64**", "**+1.97**", "**0.0491**", "Omnibus Breed LRT: χ² = 9.28, df = 4, P = 0.0544"],
            ["Breed: Graded Sahiwal", "+1.05 mo", "0.66", "+1.59", "0.111", "Non-significant vs Jersey X"],
            ["Breed: Graded Gir", "+1.63 mo", "0.92", "+1.77", "0.077", "Borderline later calving"],
            ["Breed: Holstein-Friesian X", "−0.82 mo", "0.82", "−1.00", "0.319", "Earliest adjusted heifer maturity"],
            ["DOB Flag: Tentative (Farmer Recall)", "−1.17 mo", "0.74", "−1.59", "0.112", "Tentative DOB LRT: χ² = 2.49, P = 0.114 (Unbiased mean)"],
            ["Conception: Artificial Insemination", "−0.28 mo", "1.02", "−0.28", "0.780", "No conception-mode difference"],
            ["District: Purba Bardhaman", "−1.04 mo", "2.60", "−0.40", "0.691", "No district difference"],
            ["Household Head: Female", "+0.27 mo", "0.74", "+0.36", "0.717", "Full gender parity in heifer rearing"],
        ],
        [4.6, 1.7, 1.3, 1.4, 1.5, 5.5],
        footnote="Random intercepts for LDC and household were fitted in both REML models; omnibus LRTs were evaluated via maximum likelihood refits on identical sample sets. Bold rows indicate statistically significant terms (P < 0.05).",
    )

    add_styled_table(
        doc, 3,
        "Overdispersion-adjusted 52-week harmonic calving seasonality models comparing 1-harmonic (unimodal, H1) versus 2-harmonic (bimodal, H2) periodic fits via Quasi-Poisson (QP) F-tests and Negative Binomial (NB) likelihood-ratio tests across 6,441 harmonised calving dates.",
        ["Stratum", "Calvings (n)", "Disp. (φ)", "Dev. H1 → H2 (%)", "QP F (H2 vs H1)", "QP P / NB P", "Fitted Peaks (Wks)", "Pattern & Back-Projected Conception"],
        [
            ("PANEL", "Panel A. Overall programme and district-stratified 52-week harmonic seasonality (47 residual df)"),
            ["**Overall (All Breeds)**", "**6,441**", "21.27", "8.1 → 19.7", "3.23", "**0.0486 / 0.0304**", "Wks 12 & 41", "**Bimodal** (Conception: Jan & Jun)"],
            ["Hooghly District", "1,986", "5.73", "7.2 → 18.3", "2.90", "0.0650 / **0.0282**", "Wks 12 & 41", "Bimodal (NB significant)"],
            ["Purba Bardhaman", "4,455", "20.37", "7.6 → 16.9", "2.58", "0.0866 / 0.0811", "Wks 42 & 11", "Bimodal trend (high weekly φ)"],
            ("PANEL", "Panel B. Breed-stratified 52-week harmonic seasonality (divergent bimodal vs unimodal thermal calendars)"),
            ["**Jersey X**", "**4,069**", "12.51", "3.3 → 17.8", "4.06", "**0.0236 / 0.0185**", "Wks 12 & 41", "**Strictly Bimodal** (Jan & Jun)"],
            ["**Non-Descriptive**", "**949**", "4.62", "13.2 → 29.0", "5.10", "**0.0099 / 0.0059**", "Wks 12 & 42", "**Strictly Bimodal** (Jan & Jun)"],
            ["Graded Gir", "251", "2.67", "7.2 → 14.0", "1.85", "0.1683 / 0.1399", "Wks 11 & 42", "Bimodal tendency (12-mo P=0.0026)"],
            ["**Graded Sahiwal**", "**705**", "3.38", "27.1 → 27.8", "0.20", "0.8200 / 0.6202", "Wk 7 (Mid-Feb)", "**Strictly Unimodal** (May summer heat)"],
            ["**Holstein-Friesian X**", "**467**", "3.16", "11.4 → 12.4", "0.27", "0.7613 / 0.7642", "Wk 43 (Late Oct)", "**Strictly Unimodal** (Jan winter cool)"],
        ],
        [2.7, 1.3, 1.1, 1.9, 1.4, 2.3, 1.8, 3.5],
        footnote="φ = Quasi-Poisson dispersion parameter on 52 equal-width annual weeks (47 residual df). Conception windows back-projected 280 days (~40 weeks) from fitted calving peak weeks. On the 12-month Poisson grid, H1→H2 deviance rose from 15.4% to 52.2% overall (P = 2.13 × 10⁻³⁴), 4.5% to 46.8% in Jersey X (P = 9.76 × 10⁻²⁴), and 72.2% to 74.3% in Graded Sahiwal (P = 0.513).",
    )

    add_styled_table(
        doc, 4,
        "Multi-level logistic regression (R::lme4::glmer) adjusted odds ratios (aORs), 95% confidence intervals (CIs), and random-effect intra-class correlations (RE ICC) across household enrolment, household and cow recording conversion tiers, within-shed compliance, and artificial insemination uptake.",
        ["Model / Predictor (Ref. Category)", "Sample (n)", "aOR", "95% CI", "P-value", "Model RE ICC / Interpretation"],
        [
            ("PANEL", "Panel A. Household Enrolment Retention (Active vs Non-Participant / In-Active; All 17 Real LDCs)"),
            ["District: Purba Bardhaman (vs Hooghly)", "2,645", "**5.68**", "1.43–22.54", "**0.0135**", "Higher active enrolment in Purba Bardhaman"],
            ["Female HH Head / Farmer Age (+10 yr)", "2,645", "1.02 / 1.00", "0.73–1.42 / 0.89–1.11", "0.907 / 0.967", "Zero socio-demographic attrition"],
            ("PANEL", "Panel B. Household Milk-Recording Conversion (Active HHs; Operational-12 Primary vs Any-13 & All-17 Sensitivity)"),
            ["**Op-12: Herd size 2 cows (vs 1 cow)**", "1,643", "**2.36**", "1.68–3.32", "**8.54×10⁻⁷**", "Op-12 RE ICC = 0.210 (76.0% recorded)"],
            ["**Op-12: Herd size ≥3 cows (vs 1 cow)**", "1,643", "**5.57**", "3.71–8.34", "**9.72×10⁻¹⁷**", "Dominant farm-level scale bias"],
            ["**Op-12 Linear: Per +1 enrolled cow**", "1,643", "**1.46**", "1.30–1.64", "**1.99×10⁻¹⁰**", "RE ICC = 0.200; robust dose-response"],
            ["Op-12: Crossbred herd (vs zebu/ND only)", "1,643", "0.98", "0.69–1.38", "0.886", "No household-level crossbred preference"],
            ["Op-12: Female HH head (vs Male)", "1,643", "1.08", "0.75–1.55", "0.686", "Full gender parity in household conversion"],
            ["Op-12: Farmer age (+10 yr) / District PB", "1,643", "0.96 / 0.54", "0.85–1.07 / 0.23–1.26", "0.452 / 0.154", "No age or district barrier inside Op-12"],
            ["Sensitivity Any-13: ≥3 cows (incl. CDC18)", "1,783", "**5.81**", "3.86–8.73", "**2.78×10⁻¹⁷**", "RE ICC jumps to 0.503 (70.1% recorded)"],
            ["Sensitivity All-17: ≥3 cows (all real LDCs)", "2,155", "**5.82**", "3.86–8.75", "**3.26×10⁻¹⁷**", "RE ICC = 0.815 (stalled-LDC dominance)"],
            ("PANEL", "Panel C. Cow-Level Genomic Reference Selection Bias (Op-12 All Cows vs Within-Recorded-HH Compliance)"),
            ["Op-12 Cows: Breed (4 groups vs Non-Desc.)", "4,335", "0.97–1.23", "0.73–1.80", "LRT 0.748", "Raw breed bias 100% spatial confounding"],
            ["**Op-12 Cows: Parity 4+ (vs Parity 1)**", "4,335", "**1.33**", "1.09–1.62", "**0.0044**", "Modest preference for mature cows"],
            ["Op-12 Cows: Female HH head (vs Male)", "4,335", "1.22", "0.98–1.52", "0.0755", "Positive trend toward women's herds"],
            ["**Within-Recorded-HH: Female HH head**", "3,510", "**1.46**", "1.11–1.92", "**0.0070**", "**RE ICC = 0.070; higher cow compliance**"],
            ["Within-Recorded-HH: Breed (4 vs ND)", "3,510", "0.96–1.42", "0.66–2.28", "0.147–0.867", "Zero within-shed breed cherry-picking"],
            ("PANEL", "Panel D. Multi-Level Artificial Insemination (AI) Uptake Across All Lactation Cycles (LDC + HH Random Intercepts)"),
            ["**Breed: Graded Gir / Graded Sahiwal**", "6,440", "**14.54 / 15.17**", "6.10–34.7 / 7.12–32.3", "**<10⁻⁸**", "Breed LRT χ² = 199.8, P = 4.17 × 10⁻⁴²"],
            ["**Breed: Jersey X / Holstein-Friesian X**", "6,440", "**22.55 / 24.04**", "13.1–38.7 / 10.9–52.9", "**<10⁻¹⁴**", "Steep AI deficit in Non-Descriptive cows"],
            ["**Parity 2 / Parity 3 / Parity 4+ (vs P1)**", "6,440", "**0.60 / 0.37 / 0.39**", "0.38–0.95 / 0.23–0.62", "**≤0.027**", "Natural-bull fallback in repeat breeders"],
            ["Female HH head / Purba Bardhaman", "6,440", "0.48 / **0.084**", "0.22–1.04 / 0.01–0.85", "0.063 / **0.035**", "Spatial gap & borderline gender AI gap"],
        ],
        [4.5, 1.3, 1.8, 2.5, 1.7, 4.2],
        footnote="All models fitted via bobyqa with random LDC + village (Panels A–C) or LDC + household (Within-Recorded-HH and Panel D) intercepts; zero singular fits. Op-12 = 12 operational LDCs (≥39.8% recorded); Any-13 adds nascent CDC18 (0.7%); All-17 includes four 0%-recording Purba Bardhaman LDCs (CDC02–05).",
    )

    add_styled_table(
        doc, 5,
        "Forensic digital field-platform data-quality audit across the PBGSBS Genomic Selection archive (23 March–23 December 2026) and actionable validation safeguards for smallholder dairy recording systems.",
        ["Audit Domain", "Empirical Defect Magnitude", "Operational / Analytical Impact", "Recommended Platform Validation Rule"],
        [
            ["1. Birth-date recall & calendar heaping", "80.8% tentative DOBs (5,209/6,445); day-1 heaping 15.8% vs 5.6% exact; Jan-1 3.9% vs 0.3%", "Inflates AFC variance without shifting mean AFC (LRT P = 0.114); distorts exact age-at-calving curves", "Enforce calf ear-tagging within 30 d of birth; flag day-1/Jan-1 entries for supervisor confirmation"],
            ["2. 305-day milk valuation bug", "Median value ₹875 (₹0.90/kg) vs 1,080 kg yield; scales with visits: ₹431 (1) → ₹7,019 (2) → ₹21,068 (5)", "Severely understates annual farm milk value on farmer feedback cards; unusable for economic selection", "Patch backend formula to multiply projected 305-DMY by district farm-gate milk price; add unit-price bounds (₹25–₹70/kg)"],
            ["3. Dry-off state-machine conflict", "791 / 831 (95.2%) is_dry=True cycles labelled Milking; only 27 Dry; 2,473 cycles >350 d left open", "Breaks lactation-length estimation (85–89% right-censoring) and misclassifies dry cows as eligible for visits", "Enforce mutually exclusive is_dry and status enums; trigger mandatory dry-off confirmation prompt at DIM ≥ 305 d"],
            ["4. GPS capture drift & off-site entry", "Median 44 m (n = 2,403), but 22.7% > 1 km and 3.2% > 5 km between homestead and registration GPS", "Signals batch off-site form entry; degrades village-level spatial and satellite weather linkage", "Add soft geofence warning (>500 m from homestead GPS) requiring recorder justification note"],
            ["5. Governance, pedigree & survey exports", "Test-CDC leaked (1 HH, 4 cycles, 1 milk rec); duplicate HMS zip in Calving Follow-ups; Sire ID 1/5,648 (0.02%); survey headers lack answers", "Contaminates production analytics; blocks pedigree-based BLUP and farm-management variance modelling", "Isolate sandbox tenant from production exports; mandate AI bull-sire IDs; export itemised survey response tables"],
        ],
        [2.7, 4.1, 4.3, 4.9],
        footnote="HMS = Herd Management Surveys; DIM = days in milk; 305-DMY = approximate 305-day milk yield. All defects were diagnosed directly from the 23 December 2026 production archive prior to routine genotyping.",
        alignments=[WD_ALIGN_PARAGRAPH.LEFT] * 4,
    )

    # FIGURE LEGENDS
    doc.add_page_break()
    add_h1(doc, "Figure legends")
    fig_legends = [
        ("Fig. 1. ", "Breed-stratified reproductive performance across Purba Bardhaman and Hooghly smallholder dairy cattle. (A) Violin and box plots of biologically valid inter-calving intervals (ICI, days; n = 779 harmonised consecutive transitions; Kruskal–Wallis P = 1.59 × 10⁻⁵ unadjusted; adjusted lmer Breed LRT P = 0.248) with group means (filled circles) and the 400-day smallholder benchmark (dashed red line). (B) Primiparous age at first calving (AFC, months; n = 1,743 heifers; mean ± SE) contrasting exact documented birth dates (navy) against farmer-recalled tentative birth dates (amber) relative to the 30-month heifer target (dashed teal line)."),
        ("Fig. 2. ", "Bimodal calving seasonality and breed-specific reproductive calendars (n = 6,441 harmonised calvings). (A) Monthly calving counts highlighting bimodal peaks in April (n = 846) and October (n = 734) and the May–July trough (n = 368–397), overlaid with 1-harmonic (dashed) and 2-harmonic (solid) periodic fits (12-month deviance explained 15.4% → 52.2%; overdispersion-adjusted 52-week Negative Binomial P = 0.030, Quasi-Poisson P = 0.049). (B) Polar calving calendar (% annual share per month) illustrating bimodal profiles in Jersey X and Non-Descriptive cattle versus strictly unimodal, thermally opposite peaks in Holstein-Friesian X (late October) and Graded Sahiwal (mid-February)."),
        ("Fig. 3. ", "Artificial insemination (AI) uptake (% ± 95% Wilson score confidence intervals) across (A) five dairy genetic groups (n = 6,441 cycles; overall 92.9%, dipping to 76.9% in Non-Descriptive cattle; adjusted glmer Breed LRT P = 4.17 × 10⁻⁴²) and (B) eight administrative tehsils coloured by district (Purba Bardhaman in navy; Hooghly in teal), highlighting spatial delivery gaps in Galsi - I (78.5%) and Purbasthali - I (87.4%)."),
        ("Fig. 4. ", "Administrative rollout attrition and multi-level cow-level selection-bias audit. (A) Household enrolment-to-recording conversion funnel across all 17 real Livestock Development Centres (LDCs, excluding sandbox Test-CDC), separating 12 operational recording centres (≥39.8% recorded; navy) from five rollout-stalled centres (0.0–0.7% recorded; coral/amber). (B) Forest plot of adjusted odds ratios (aOR, log scale, 95% CI) from the operational-12 cow-level glmer model (n = 4,335 cows), demonstrating null breed selection bias (LRT P = 0.748) and modest positive selection for Parity 4+ cows (aOR = 1.33, P = 0.0044)."),
        ("Fig. 5. ", "Socio-demographic gender and farmer-age equity profile across 2,645 smallholder dairy households. (A) Age distributions of female (n = 389; mean 46.1 years) versus male (n = 2,256; mean 50.7 years) household heads. (B) Gender comparison (% ± 95% Wilson CI) across active enrolment, programme-wide and operational-12 milk recording, crossbred herd share, and AI uptake, illustrating full adoption parity and superior cow-level compliance inside women-headed recorded sheds (adjusted aOR = 1.46, P = 0.007)."),
        ("Fig. 6. ", "Four-panel forensic digital field-platform data-quality audit. (A) Calendar day-of-month heaping in tentative/recalled birth dates (15.8% on day 1 vs 5.6% in exact DOBs; uniform expectation 3.3%). (B) Backend valuation software bug showing implied 305-day milk price (₹/kg, median ± IQR) scaling monotonically with test-day visit count (₹0.26/kg at 1 visit to ₹15.75/kg at 5 visits vs ~₹40/kg farm-gate benchmark). (C) State-machine contradiction showing 791 of 831 is_dry = True cycles simultaneously tagged as Milking. (D) Empirical cumulative distribution of Haversine GPS offsets between homestead and registration-capture coordinates (n = 2,403 pairs; median 44 m; 22.7% > 1 km; 3.2% > 5 km)."),
    ]
    for lbl, txt in fig_legends:
        pf = doc.add_paragraph()
        pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf.paragraph_format.space_before = Pt(2); pf.paragraph_format.space_after = Pt(8); pf.paragraph_format.line_spacing = 1.35
        add_formatted_runs(pf, [(lbl, "b"), (txt, "")], size=10.5, color=BODY_COL)

    doc.save(str(OUT_DOC))

    chk = Document(str(OUT_DOC))
    m_ns = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
    omml_n = len(chk.element.body.findall(f".//{m_ns}oMathPara"))
    abs_w = len(chk.paragraphs[11].text.split())
    bad_md = [c.text for t in chk.tables for r in t.rows for c in r.cells if "**" in c.text]
    assert abs_w <= 250 and omml_n == 3 and len(bad_md) == 0, "Verification failed!"
    print(f"[SAVED] {OUT_DOC} ({OUT_DOC.stat().st_size/1024:.1f} KB)")
    print(f"[VERIFIED] Abstract: {abs_w} words | Native OMML Eqns: {omml_n}/3 | Tables: {len(chk.tables)-3} | Stray '**': {len(bad_md)}")


if __name__ == "__main__":
    build_manuscript()
