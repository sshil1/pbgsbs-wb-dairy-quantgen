import os, json, pathlib, urllib.request
from docx import Document
from docx.shared import Pt, RGBColor

zenodo_doi = os.environ.get("ZENODO_DOI", "").strip()
if "YOUR_ZENODO_ID" in zenodo_doi or not zenodo_doi:
    raise SystemExit("ERROR: Set ZENODO_DOI to your actual minted Zenodo DOI before running.")

# 1. Fetch exact CrossRef fields for Powell et al. (2021)
req = urllib.request.Request(
    "https://api.crossref.org/works/10.3168/jdsc.2021-0092",
    headers={"User-Agent": "PBGSBS-Patch/1.0"}
)
with urllib.request.urlopen(req, timeout=20) as r:
    m = json.loads(r.read().decode("utf-8"))["message"]

def fmt_author(a):
    initials = " ".join(f"{part[0]}." for part in a.get("given", "").split() if part)
    return f"{a.get('family', '')}, {initials}"

auth_list = [fmt_author(a) for a in m.get("author", [])]
auth_str  = ", ".join(auth_list[:-1]) + ", & " + auth_list[-1] if len(auth_list) > 1 else auth_list[0]
yr        = (m.get("published-print") or m.get("published-online") or m.get("issued")).get("date-parts")[0][0]
title     = m["title"][0].rstrip(".")
journal   = m["container-title"][0]
vol       = m.get("volume", "")
iss       = m.get("issue", "")
pages     = m.get("page", "").replace("-", "–")
doi_url   = "https://doi.org/" + m["DOI"]

print("Verified APA 7 citation:")
print(f"  {auth_str} ({yr}). {title}. {journal}, {vol}({iss}), {pages}. {doi_url}")

# 2. Patch Manuscript (.docx with embedded 300-DPI figures)
RES_DIR = pathlib.Path("/mnt/e/GENOMICSELECTION_DAIRYCATTLE/DATAUPTO_231226/RESULTS_231226")
ms_path = RES_DIR / "PBGSBS_WestBengal_DairyCattle_Manuscript_TAHP_v2_FINAL_WITH_300DPI_FIGURES.docx"
cl_candidates = [
    RES_DIR / "Cover_Letter_TAHP_PBGSBS_DairyCattle_v2_REVISED.docx",
    pathlib.Path("/mnt/d/Downloads/Cover_Letter_TAHP_PBGSBS_DairyCattle_v2_REVISED.docx"),
]
cl_path = next((p for p in cl_candidates if p.is_file()), None)

def replace_zenodo_in_doc(doc_obj, doi_str):
    count = 0
    placeholder = "[INSERT ZENODO DOI: https://doi.org/10.5281/zenodo.XXXXXXX]"
    for p in doc_obj.paragraphs:
        if placeholder in p.text:
            for run in p.runs:
                if placeholder in run.text:
                    run.text = run.text.replace(placeholder, doi_str)
                    count += 1
            if placeholder in p.text:
                full = p.text.replace(placeholder, doi_str)
                p.text = full
                for r in p.runs:
                    r.font.name = "Times New Roman"
                    r.font.size = Pt(11)
                count += 1
    return count

# Patch manuscript
ms_doc = Document(str(ms_path))
z_hits = replace_zenodo_in_doc(ms_doc, zenodo_doi)

powell_fixed = False
for p in ms_doc.paragraphs:
    if p.text.startswith("Powell, O.") and "VERIFY JOURNAL" in p.text:
        p.clear()
        def add_r(txt, italic=False):
            r = p.add_run(txt)
            r.font.name = "Times New Roman"
            r.font.size = Pt(9.8)
            r.italic = italic
            r.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)
        add_r(f"{auth_str} ({yr}). {title}. ")
        add_r(f"{journal}", italic=True)
        add_r(", ")
        add_r(f"{vol}", italic=True)
        if iss:
            add_r(f"({iss})")
        add_r(f", {pages}. {doi_url}")
        powell_fixed = True
        break

ms_out = RES_DIR / "PBGSBS_WestBengal_DairyCattle_Manuscript_TAHP_v2_SUBMISSION_READY.docx"
ms_doc.save(str(ms_out))
print(f"\nManuscript patched (Zenodo hits={z_hits}, Powell fixed={powell_fixed}) -> {ms_out}")

# Patch cover letter if present locally
if cl_path:
    cl_doc = Document(str(cl_path))
    cz_hits = replace_zenodo_in_doc(cl_doc, zenodo_doi)
    cl_out = RES_DIR / "Cover_Letter_TAHP_PBGSBS_DairyCattle_v2_SUBMISSION_READY.docx"
    cl_doc.save(str(cl_out))
    print(f"Cover letter patched (Zenodo hits={cz_hits}) -> {cl_out}")
else:
    print("Note: Download Cover_Letter_TAHP_PBGSBS_DairyCattle_v2_REVISED.docx to D:\\Downloads\\ or RESULTS_231226 to auto-patch it too.")
