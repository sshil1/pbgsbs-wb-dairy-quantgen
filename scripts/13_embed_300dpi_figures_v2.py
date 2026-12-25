import re, sys, pathlib
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.text.paragraph import Paragraph

FIG_DIR = pathlib.Path("/mnt/e/GENOMICSELECTION_DAIRYCATTLE/DATAUPTO_231226/RESULTS_231226/FIGURES_300DPI")
OUT_DIR = pathlib.Path("/mnt/e/GENOMICSELECTION_DAIRYCATTLE/DATAUPTO_231226/RESULTS_231226")
DOC_NAME = "PBGSBS_WestBengal_DairyCattle_Manuscript_TAHP_v2_REVISED.docx"

src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path("/mnt/d/Downloads") / DOC_NAME
if not src.is_file():
    print(f"ERROR: File not found at {src}")
    sys.exit(1)

doc = Document(str(src))
embedded, missing = 0, []

for tbl in list(doc.tables):
    if len(tbl.rows) == 1 and len(tbl.columns) == 1:
        m = re.search(r"300DPI_FILE:\s*(\S+\.png)", tbl.rows[0].cells[0].text)
        if not m:
            continue
        fname = m.group(1).strip()
        img_path = FIG_DIR / fname
        if not img_path.is_file():
            alt = pathlib.Path.home() / "pbgsbs_gs" / "231226" / "11_pub_figures_300dpi" / fname
            img_path = alt if alt.is_file() else img_path
        if not img_path.is_file():
            missing.append(fname)
            continue

        new_p = OxmlElement("w:p")
        tbl._element.addprevious(new_p)
        p_img = Paragraph(new_p, tbl._parent)
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(10)
        p_img.paragraph_format.space_after = Pt(4)
        p_img.paragraph_format.keep_with_next = True
        w = Inches(5.3) if "fig7_" in fname else Inches(6.2)
        p_img.add_run().add_picture(str(img_path), width=w)
        tbl._element.getparent().remove(tbl._element)
        embedded += 1
        print(f"  [+] Embedded 300-DPI {fname}")

out_path = OUT_DIR / "PBGSBS_WestBengal_DairyCattle_Manuscript_TAHP_v2_FINAL_WITH_300DPI_FIGURES.docx"
doc.save(str(out_path))
print(f"\nDone! Embedded {embedded} / 8 figures -> {out_path}")
if missing:
    print("Missing:", missing)
