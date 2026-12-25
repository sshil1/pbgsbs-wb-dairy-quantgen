import os, html, json, re, pathlib, urllib.request
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.text.paragraph import Paragraph

RES_DIR  = pathlib.Path("/mnt/e/GENOMICSELECTION_DAIRYCATTLE/DATAUPTO_231226/RESULTS_231226")
SRC_DOCX = RES_DIR / "PBGSBS_WestBengal_DairyCattle_Manuscript_TAHP_v2_SUBMISSION_READY.docx"
OUT_DOCX = RES_DIR / "PBGSBS_WestBengal_DairyCattle_Manuscript_TAHP_v3_ALL_REFS_VERIFIED.docx"

p6_doi = os.environ.get("P6_DOI", "10.2508/chikusan.70.181").strip()

SELECTED_DOIS = {
    1: ["10.1007/s13237-025-00553-2"],                                    # Paul et al. (2026), The Nucleus
    2: ["10.33785/ijds.2026.v79i04.006"],                                 # Mandal et al. (2026), IJDS
    3: ["10.18805/ijar.b-4121", "10.1023/a:1005288918672"],               # Behera (2021) + Msanga (2000, TAHP)
    4: ["10.1016/j.jtherbio.2019.03.017", "10.1016/j.livsci.2020.104314"],# Jeelani (2019) + Ekine-Dzivenu (2020)
    5: ["10.1051/rnd:2002032", "10.1016/s0301-6226(02)00153-7"],          # Negrão (2002) + Combellas (2003)
    6: [p6_doi],                                                          # AM/PM daily milk yield estimation
}

def clean_family(fam):
    fam = html.unescape(fam.strip())
    return fam.title() if fam.isupper() and len(fam) > 2 else fam

def fetch_crossref(doi):
    url = f"https://api.crossref.org/works/{urllib.request.quote(doi, safe='/')}"
    req = urllib.request.Request(url, headers={"User-Agent": "PBGSBS-APAPatch/1.1"})
    with urllib.request.urlopen(req, timeout=20) as r:
        m = json.loads(r.read().decode("utf-8"))["message"]
    authors = m.get("author", [])
    def fmt_one(a):
        fam = clean_family(a.get("family", ""))
        given = html.unescape(a.get("given", ""))
        inits = " ".join(f"{part[0].upper()}." for part in re.split(r"[\s\-]+", given) if part)
        return f"{fam}, {inits}".strip(", ")

    if len(authors) == 1:
        intext_a = clean_family(authors[0].get("family", "?"))
    elif len(authors) == 2:
        intext_a = f"{clean_family(authors[0].get('family', '?'))} & {clean_family(authors[1].get('family', '?'))}"
    else:
        intext_a = f"{clean_family(authors[0].get('family', '?'))} et al."

    fmt_all = [fmt_one(a) for a in authors]
    if len(fmt_all) == 1:
        ref_a = fmt_all[0]
    elif len(fmt_all) <= 20:
        ref_a = ", ".join(fmt_all[:-1]) + ", & " + fmt_all[-1]
    else:
        ref_a = ", ".join(fmt_all[:19]) + ", ... " + fmt_all[-1]

    yr = (m.get("published-print") or m.get("published-online") or m.get("issued")).get("date-parts")[0][0]
    title = html.unescape(re.sub(r"<[^>]+>", "", m.get("title", [""])[0]))
    title = re.sub(r"\s+", " ", title).strip().rstrip(".")
    journal = html.unescape(re.sub(r"\s+", " ", m.get("container-title", [""])[0])).strip()
    vol = str(m.get("volume", "")).strip()
    iss = str(m.get("issue", "")).strip()
    pages = str(m.get("page", m.get("article-number", ""))).strip().replace("-", "–")
    doi_url = "https://doi.org/" + m["DOI"]

    return {
        "intext": f"{intext_a}, {yr}",
        "ref_a": ref_a, "yr": yr, "title": title, "journal": journal,
        "vol": vol, "iss": iss, "pages": pages, "doi_url": doi_url,
        "sort_key": f"{ref_a.lower()} {yr}"
    }

resolved, all_new_refs = {}, []
for slot, dlist in SELECTED_DOIS.items():
    recs = [fetch_crossref(d) for d in dlist]
    recs.sort(key=lambda x: x["sort_key"])
    resolved[slot] = "; ".join(r["intext"] for r in recs)
    all_new_refs.extend(recs)
    print(f"[P{slot}] In-text -> {resolved[slot]}")
    for r in recs:
        print(f"      Ref -> {r['ref_a']} ({r['yr']}). {r['title']}. {r['journal']}, {r['vol']}({r['iss']}), {r['pages']}. {r['doi_url']}")

doc = Document(str(SRC_DOCX))

# 1. Replace in-text [PLACEHOLDER k: ...] cleanly inside runs (preserving italics/superscripts/subscripts)
ph_pattern = re.compile(r"\[PLACEHOLDER\s+([1-6]):[^\]]+\]")
intext_hits = 0
for p in doc.paragraphs:
    if "[PLACEHOLDER" in p.text and not p.text.startswith("[PLACEHOLDER"):
        replaced_in_run = False
        for r in p.runs:
            if "[PLACEHOLDER" in r.text:
                r.text = ph_pattern.sub(lambda m: resolved[int(m.group(1))], r.text)
                replaced_in_run = True
        if not replaced_in_run:
            p.text = ph_pattern.sub(lambda m: resolved[int(m.group(1))], p.text)
            for r in p.runs:
                r.font.name = "Times New Roman"; r.font.size = Pt(11.5); r.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)
        intext_hits += 1

# 2. Replace [PLACEHOLDER k] reference entries & sort all APA 7 references A-Z
ref_start_idx = next(i for i, p in enumerate(doc.paragraphs) if p.text.strip() == "References")
fig_start_idx = next(i for i, p in enumerate(doc.paragraphs) if i > ref_start_idx and p.text.strip() == "Figures")
ref_paras = doc.paragraphs[ref_start_idx + 1 : fig_start_idx]

insert_before_el = doc.paragraphs[fig_start_idx]._element
for p in reversed(ref_paras):
    if p.text.strip() == "":
        insert_before_el = p._element
    else:
        break

removed_ph = 0
kept_ref_els = []
for p in ref_paras:
    txt = p.text.strip()
    if txt.startswith("[PLACEHOLDER"):
        p._element.getparent().remove(p._element)
        removed_ph += 1
    elif txt != "":
        kept_ref_els.append((txt.lower(), p._element))

for rdata in all_new_refs:
    new_el = OxmlElement("w:p")
    insert_before_el.addprevious(new_el)
    p = Paragraph(new_el, doc)
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Inches(0.35)
    p.paragraph_format.first_line_indent = Inches(-0.35)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.18

    def add_r(txt, italic=False):
        r = p.add_run(txt)
        r.font.name = "Times New Roman"; r.font.size = Pt(9.8)
        r.italic = italic; r.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)

    add_r(f"{rdata['ref_a']} ({rdata['yr']}). {rdata['title']}. ")
    add_r(rdata["journal"], italic=True)
    if rdata["vol"]:
        add_r(", ")
        add_r(rdata["vol"], italic=True)
        if rdata["iss"]:
            add_r(f"({rdata['iss']})")
    if rdata["pages"]:
        add_r(f", {rdata['pages']}")
    add_r(f". {rdata['doi_url']}")
    kept_ref_els.append((rdata["sort_key"], new_el))

kept_ref_els.sort(key=lambda x: x[0])
for _, el in kept_ref_els:
    insert_before_el.addprevious(el)

doc.save(str(OUT_DOCX))

# Final verification pass: ensure ZERO [PLACEHOLDER tokens remain anywhere in the DOCX
chk = Document(str(OUT_DOCX))
rem = [p.text[:90] for p in chk.paragraphs if "PLACEHOLDER" in p.text or "VERIFY JOURNAL" in p.text]
print(f"\nReplaced {intext_hits} in-text slots | Removed {removed_ph} ref placeholders | Total APA 7 refs: {len(kept_ref_els)}")
print(f"Remaining citation placeholders: {len(rem)}")
if rem:
    print("CHECK:", rem)
print(f"Final manuscript saved -> {OUT_DOCX}")
