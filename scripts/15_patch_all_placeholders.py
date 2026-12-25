import html, json, re, pathlib, urllib.request
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.text.paragraph import Paragraph

RES_DIR  = pathlib.Path("/mnt/e/GENOMICSELECTION_DAIRYCATTLE/DATAUPTO_231226/RESULTS_231226")
SRC_DOCX = RES_DIR / "PBGSBS_WestBengal_DairyCattle_Manuscript_TAHP_v2_SUBMISSION_READY.docx"
OUT_DOCX = RES_DIR / "PBGSBS_WestBengal_DairyCattle_Manuscript_TAHP_v3_ALL_REFS_VERIFIED.docx"

SELECTED_DOIS = {
    1: ["10.1007/s13237-025-00553-2"],                                                     # Paul et al. (2026), The Nucleus
    2: ["10.33785/ijds.2026.v79i04.006"],                                                  # Mandal et al. (2026), IJDS
    3: ["10.18805/ijar.b-4121", "10.1023/a:1005288918672"],                                # Behera (2021) + Msanga (2000, TAHP)
    4: ["10.1016/j.jtherbio.2019.03.017", "10.1016/j.livsci.2020.104314"],                 # Jeelani (2019) + Ekine-Dzivenu (2020)
    5: ["10.1051/rnd:2002032", "10.1016/s0301-6226(02)00153-7"],                           # Negrão & Marnet (2002) + Combellas (2003)
    6: ["10.3168/jds.s0022-0302(86)80678-6", "10.3168/jds.s0022-0302(00)75161-7"],         # DeLorenzo & Wiggans (1986) + Liu et al. (2000), JDS
}

SURNAME_FIX = {
    "delorenzo": "DeLorenzo",
}

PRESERVE_CASE = {
    "India": "India", "Indian": "Indian", "Jersey": "Jersey", "Holstein": "Holstein",
    "Gir": "Gir", "Sahiwal": "Sahiwal", "Tanzania": "Tanzania", "African": "African",
    "sub-Sahara": "sub-Sahara", "North-east": "North-east", "Bos": "Bos",
    "SNP": "SNP", "THI": "THI", "(THI)": "(THI)", "a.m.": "a.m.", "p.m.": "p.m.",
    "a.m.–p.m.": "a.m.–p.m.", "a.m.-p.m.": "a.m.–p.m.", "AM": "AM", "PM": "PM",
}

def clean_family(fam):
    fam = html.unescape(fam.strip())
    if fam.lower() in SURNAME_FIX:
        return SURNAME_FIX[fam.lower()]
    return fam.title() if fam.isupper() and len(fam) > 2 else fam

def to_apa_sentence_case(title):
    # Scrub raw LaTeX/HTML artifacts first
    t = html.unescape(re.sub(r"<[^>]+>", "", title))
    t = re.sub(r"\$\\times\$", "×", t)
    t = re.sub(r"\s*×\s*", " × ", t)
    t = re.sub(r"\s+", " ", t).strip().rstrip(".")

    # Detect Title-Case strings (>40% of non-initial alpha words start uppercase)
    words = t.split(" ")
    non_init = [w for w in words[1:] if re.match(r"^[A-Za-z]", w)]
    cap_ratio = sum(1 for w in non_init if w[0].isupper()) / max(len(non_init), 1)
    if cap_ratio > 0.40:
        out = []
        cap_next = True
        for w in words:
            bare = w.strip(".,;:()")
            if bare in PRESERVE_CASE:
                w_out = w.replace(bare, PRESERVE_CASE[bare])
            elif cap_next:
                w_out = w[0].upper() + w[1:].lower() if len(w) > 1 else w.upper()
            else:
                w_out = w.lower()
            out.append(w_out)
            cap_next = w.endswith(":")
        t = " ".join(out)

    # Restore standard proper nouns & binomial casing in any title
    t = re.sub(r"\bbos indicus\b", "Bos indicus", t, flags=re.IGNORECASE)
    t = re.sub(r"\bbos taurus\b", "Bos taurus", t, flags=re.IGNORECASE)
    t = re.sub(r"\bjersey crossbred\b", "Jersey crossbred", t, flags=re.IGNORECASE)
    return t

def fetch_crossref(doi):
    url = f"https://api.crossref.org/works/{urllib.request.quote(doi, safe='/')}"
    req = urllib.request.Request(url, headers={"User-Agent": "PBGSBS-APAPatch/1.2"})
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
    title = to_apa_sentence_case(m.get("title", [""])[0])
    journal = html.unescape(re.sub(r"\s+", " ", m.get("container-title", [""])[0])).strip()
    vol = str(m.get("volume", "")).strip()
    iss = str(m.get("issue", "")).strip()
    if iss.lower() in ("of", "online first"):
        iss = ""
    else:
        iss = iss.replace("-", "–")
    pages = str(m.get("page", m.get("article-number", ""))).strip().replace("-", "–")
    doi_url = "https://doi.org/" + m["DOI"]

    return {
        "intext": f"{intext_a}, {yr}",
        "ref_a": ref_a, "yr": yr, "title": title, "journal": journal,
        "vol": vol, "iss": iss, "pages": pages, "doi_url": doi_url,
        "sort_key": f"{ref_a.lower()} {yr}"
    }

def fmt_preview(r):
    vol_part = f", {r['vol']}" + (f"({r['iss']})" if r["iss"] else "") if r["vol"] else ""
    pg_part  = f", {r['pages']}" if r["pages"] else ""
    return f"{r['ref_a']} ({r['yr']}). {r['title']}. {r['journal']}{vol_part}{pg_part}. {r['doi_url']}"

resolved, all_new_refs = {}, []
for slot, dlist in SELECTED_DOIS.items():
    recs = [fetch_crossref(d) for d in dlist]
    recs.sort(key=lambda x: x["sort_key"])
    resolved[slot] = "; ".join(r["intext"] for r in recs)
    all_new_refs.extend(recs)
    print(f"[P{slot}] In-text -> {resolved[slot]}")
    for r in recs:
        print(f"      Ref -> {fmt_preview(r)}")

doc = Document(str(SRC_DOCX))

# 1. Replace in-text [PLACEHOLDER k: ...] cleanly inside runs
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

# 2. Replace [PLACEHOLDER k] reference entries, format species italics, & sort A-Z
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

SPECIES_RE = re.compile(r"(Bos indicus|Bos taurus)")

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
        if not txt:
            return
        r = p.add_run(txt)
        r.font.name = "Times New Roman"; r.font.size = Pt(9.8)
        r.italic = italic; r.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)

    add_r(f"{rdata['ref_a']} ({rdata['yr']}). ")
    # Italicise Latin binomials inside the article title
    pos = 0
    for sm in SPECIES_RE.finditer(rdata["title"]):
        add_r(rdata["title"][pos:sm.start()], italic=False)
        add_r(sm.group(0), italic=True)
        pos = sm.end()
    add_r(rdata["title"][pos:] + ". ", italic=False)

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

# Final hygiene audit: zero placeholders, zero LaTeX leaks, zero empty parens
chk = Document(str(OUT_DOCX))
bad = [
    p.text[:90] for p in chk.paragraphs
    if any(tok in p.text for tok in ("PLACEHOLDER", "VERIFY JOURNAL", "$\\times$", "()", "(Of)"))
]
print(f"\nReplaced {intext_hits} in-text slots | Removed {removed_ph} ref placeholders | Total APA 7 refs: {len(kept_ref_els)}")
print(f"Hygiene audit issues detected: {len(bad)}")
if bad:
    print("ISSUES:", bad)
print(f"Clean final manuscript saved -> {OUT_DOCX}")
