import re, sys, pathlib
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement

RES_DIR = pathlib.Path("/mnt/e/GENOMICSELECTION_DAIRYCATTLE/DATAUPTO_231226/RESULTS_231226")
DOC_NAME = "PBGSBS_WestBengal_DairyCattle_Manuscript_TAHP.docx"

# 1. Locate the downloaded manuscript .docx (CLI arg -> RESULTS_231226 -> Windows Downloads)
candidates = []
if len(sys.argv) > 1:
    candidates.append(pathlib.Path(sys.argv[1]))
candidates.append(RES_DIR / DOC_NAME)
candidates.extend(sorted(pathlib.Path("/mnt/c/Users").glob(f"*/Downloads/{DOC_NAME}")))
candidates.extend(sorted(pathlib.Path("/mnt/c/Users").glob(f"*/Downloads/PBGSBS_WestBengal_DairyCattle_Manuscript_TAHP*.docx")))

src_docx = next((p for p in candidates if p.is_file()), None)
if src_docx is None:
    print(f"ERROR: Could not find {DOC_NAME} in {RES_DIR} or Windows Downloads.")
    print(f"Download it first or pass its exact path: python3 {sys.argv[0]} /path/to/{DOC_NAME}")
    sys.exit(1)

print(f">>> Loading manuscript: {src_docx}")
doc = Document(str(src_docx))

# 2. Find every 1x1 figure placeholder box, insert the matching PNG above it, and remove the box
embedded = 0
missing = []

for tbl in list(doc.tables):
    if len(tbl.rows) == 1 and len(tbl.columns) == 1:
        cell_txt = tbl.rows[0].cells[0].text
        m = re.search(r"Source file in RESULTS_231226:\s*(\S+\.png)", cell_txt)
        if not m:
            continue
        fname = m.group(1).strip()
        img_path = RES_DIR / fname
        if not img_path.is_file():
            # Fallback to native Linux comparison directory
            alt = pathlib.Path.home() / "pbgsbs_gs" / "231226" / "08_comparison" / fname
            img_path = alt if alt.is_file() else img_path

        if not img_path.is_file():
            missing.append(fname)
            continue

        # Create a clean centered paragraph directly before the placeholder table
        new_p_el = OxmlElement("w:p")
        tbl._element.addprevious(new_p_el)

        # Wrap the new paragraph XML via python-docx to insert the image cleanly
        from docx.text.paragraph import Paragraph
        p_img = Paragraph(new_p_el, tbl._parent)
        p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_img.paragraph_format.space_before = Pt(10)
        p_img.paragraph_format.space_after = Pt(4)
        p_img.paragraph_format.keep_with_next = True  # Keep figure glued to its Fig. X legend

        # Use slightly narrower width for portrait-ish map (Fig 7) so it fits cleanly with its caption
        img_width = Inches(5.3) if "fig7_" in fname else Inches(6.2)
        p_img.add_run().add_picture(str(img_path), width=img_width)

        # Delete the dashed placeholder box completely
        tbl._element.getparent().remove(tbl._element)
        embedded += 1
        print(f"  [+] Embedded {fname} (width={img_width.inches:.1f} in)")

out_docx = RES_DIR / "PBGSBS_WestBengal_DairyCattle_Manuscript_TAHP_WITH_FIGURES.docx"
doc.save(str(out_docx))

print(f"\nDone! Embedded {embedded} / 8 figures.")
if missing:
    print("WARNING — Missing PNG files:", missing)
print(f"Final manuscript saved to: {out_docx}")
