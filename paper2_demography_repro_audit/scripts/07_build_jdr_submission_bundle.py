#!/usr/bin/env python3
r"""
Build the complete Journal of Dairy Research (Cambridge ScholarOne) submission
bundle directly onto ./results/paper2_demography_repro_audit/JDR_Submit/
Generates:
  1. 00_Cover_Letter_JDR.docx (with transparent zero-overlap note for LIVSCI-S-26-02322)
  2. 01_Title_Page_JDR.docx   (standalone title page, 13 co-authors, 5 affiliations)
  3. Copies 02_Manuscript_JDR.docx and Fig1-Fig6 (300 DPI) into JDR_Submit/
"""
import pathlib
import shutil
import sys
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

BASE_DIR = pathlib.Path(
    sys.argv[1]
    if len(sys.argv) > 1
    else "./results/paper2_demography_repro_audit"
)
SUB_DIR = BASE_DIR / "JDR_Submit"
SUB_DIR.mkdir(parents=True, exist_ok=True)

NAVY       = RGBColor(0x1B, 0x36, 0x5D)
SLATE_DARK = RGBColor(0x1E, 0x29, 0x3B)
SLATE_MID  = RGBColor(0x33, 0x41, 0x55)
BODY_COL   = RGBColor(0x11, 0x18, 0x27)

TITLE = (
    "Reproductive demography, artificial insemination dynamics, gender equity, and digital "
    "recording selection bias in tropical smallholder dairy cattle ahead of genomic selection "
    "in eastern India"
)
SHORT_TITLE = "Smallholder dairy demography and bias"

AUTHORS = [
    ("Sharadindu Shil", "1*#"), ("Vinod V Potdar", "4#"), ("Akshay Joshi", "4"),
    ("Yuvaraj Shashikant Gaundare", "4"), ("Nikhil Punde", "4"), ("Sourav Pal", "5"),
    ("Kaustubh Bhave", "4"), ("Gouri Shankar Koner", "1"), ("Biswajit Saha", "1"),
    ("Shraboni Sarkar", "1"), ("Utpal Kumar Karmakar", "2"), ("Sachin Joshi", "4"),
    ("Ajoy Mandal", "3"),
]

AFFILIATIONS = [
    ("1", "Genomics and Molecular Biology Laboratory (GMBL), Paschimbanga Go-Sampad Bikash Sanstha (PBGSBS), Animal Resources Development Department, Government of West Bengal, Kalyani, Nadia, West Bengal 741235, India"),
    ("2", "Centre for Laboratory Animal Research and Training (CLART), West Bengal Livestock Development Corporation Limited, Animal Resources Development Department, Government of West Bengal, Kalyani, Nadia, West Bengal 741235, India"),
    ("3", "ICAR–National Dairy Research Institute, Eastern Regional Station (ERS), Kalyani, Nadia, West Bengal 741235, India"),
    ("4", "BAIF Development Research Foundation, Uruli Kanchan, Pune, Maharashtra 412202, India"),
    ("5", "Bull Mother Farm, Haringhata, Paschimbanga Go-Sampad Bikash Sanstha (PBGSBS), Animal Resources Development Department, Government of West Bengal, Kalyani, Nadia, West Bengal 741235, India"),
]


def setup_page(doc):
    sec = doc.sections[0]
    sec.page_width = Cm(21.0); sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.4); sec.bottom_margin = Cm(2.4)
    sec.left_margin = Cm(2.5); sec.right_margin = Cm(2.5)
    doc.styles["Normal"].font.name = "Times New Roman"
    doc.styles["Normal"].font.size = Pt(11)
    doc.styles["Normal"].font.color.rgb = BODY_COL


def add_runs(p, segs, size=11, color=BODY_COL):
    for seg in segs:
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


def add_p(doc, segs, align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=6, ls=1.35, size=11, color=BODY_COL):
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = ls
    if isinstance(segs, str):
        add_runs(p, [(segs, "")], size=size, color=color)
    else:
        add_runs(p, segs, size=size, color=color)
    return p


def add_bottom_rule(p, color="1B365D", sz="10"):
    pBdr = OxmlElement("w:pBdr")
    btm = OxmlElement("w:bottom")
    btm.set(qn("w:val"), "single"); btm.set(qn("w:sz"), sz); btm.set(qn("w:space"), "6"); btm.set(qn("w:color"), color)
    pBdr.append(btm); p._p.get_or_add_pPr().append(pBdr)


def build_cover_letter(out_path: pathlib.Path):
    doc = Document()
    setup_page(doc)

    p_hd = add_p(doc, [
        ("GENOMICS AND MOLECULAR BIOLOGY LABORATORY (GMBL)\n", "b"),
        ("Paschimbanga Go-Sampad Bikash Sanstha (PBGSBS), Animal Resources Development Department\n", ""),
        ("Government of West Bengal, Kalyani, Nadia, West Bengal 741235, India  |  dr.sharadindu@gmail.com", "i"),
    ], align=WD_ALIGN_PARAGRAPH.LEFT, after=10, ls=1.15, size=9.8, color=NAVY)
    add_bottom_rule(p_hd)

    add_p(doc, "26 December 2026", align=WD_ALIGN_PARAGRAPH.RIGHT, after=8, ls=1.15)
    add_p(doc, [
        ("The Editor-in-Chief\n", "b"),
        ("Journal of Dairy Research", "i"),
        ("\nCambridge University Press", ""),
    ], align=WD_ALIGN_PARAGRAPH.LEFT, after=8, ls=1.2)

    add_p(doc, [
        ("Subject: ", "b"),
        ("Submission of Original Research Paper – “" + TITLE + "”", ""),
    ], align=WD_ALIGN_PARAGRAPH.LEFT, after=8, ls=1.25)

    add_p(doc, "Dear Editor-in-Chief,", align=WD_ALIGN_PARAGRAPH.LEFT, after=6, ls=1.25)

    add_p(doc, [
        ("We are pleased to submit our original Research Paper entitled ", ""),
        ("“" + TITLE + "”", "b"),
        (" for consideration for publication in the ", ""),
        ("Journal of Dairy Research", "i"),
        (". This study evaluates the complete nine-month baseline enrolment, demographic, reproductive, gender-equity, and digital platform integrity archive (2,645 households, 5,645 cows, and 6,441 lactation cycles across 17 Livestock Development Centres and 105 villages) of the PBGSBS Genomic Selection Programme in Purba Bardhaman and Hooghly districts, West Bengal, India.", ""),
    ])

    add_p(doc, [
        ("Key novel contributions of broad relevance to ", ""),
        ("Journal of Dairy Research", "i"),
        (" readership include:", ""),
    ], after=4)

    bullets = [
        ("Untangling administrative rollout from genomic reference selection bias: ",
         "Multi-level logistic modelling (lme4) demonstrates that apparent indigenous breed under-recording (37.8% vs 47.9%; raw P = 1.87 × 10⁻⁶) was 100% spatial confounding across five rollout-stalled centres (RE ICC = 0.815 across 17 LDCs vs 0.210 within 12 operational LDCs; adjusted Breed LRT P = 0.748). Genuine reference-panel bias inside operational centres operates via herd scale (+45.8% recording odds per additional cow; ≥3 cows aOR = 5.57) and mature parity (P4+ aOR = 1.33)."),
        ("Women smallholders as leading adopters of digital recording: ",
         "Despite managing 34% smaller herds, female-headed households (14.7% of farms) achieved full enrolment parity and 46% higher adjusted cow-level recording compliance inside recorded sheds (aOR = 1.46, P = 0.007)."),
        ("Reproductive bottlenecks and breed-divergent thermal calving calendars: ",
         "Artificial insemination achieved complete inter-calving interval parity with natural service (P = 0.445) yet dropped sharply in Non-Descriptive cattle (76.9%; improved-breed aOR = 14.5–24.0) and older parities (P3–P4+ aOR = 0.37–0.39). Overdispersion-adjusted 52-week harmonic models revealed strictly bimodal calving in Jersey X (NB P = 0.019) and Non-Descriptive cattle (P = 0.006) versus strictly unimodal, thermally opposite peaks in Holstein-Friesian X (late October) and Graded Sahiwal (mid-February)."),
        ("Forensic digital platform audit: ",
         "We diagnose five actionable software and capture defects—including day-1 birth-date heaping (15.8%), a visit-scaled 305-day milk valuation bug (median ₹875 vs 1,080 kg yield), 791 conflicting dry-off flags, off-site GPS drift, and sandbox record leakage—yielding immediate validation rules for smallholder dairy registries."),
    ]
    for lead, body in bullets:
        p = doc.add_paragraph(style="List Bullet")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_before = Pt(0); p.paragraph_format.space_after = Pt(4); p.paragraph_format.line_spacing = 1.25
        add_runs(p, [(lead, "b"), (body, "")], size=10.5)

    add_p(doc, [
        ("Transparency regarding companion manuscript (zero overlap): ", "b"),
        ("In the interest of full editorial transparency, we note that a separate companion manuscript from the same state programme is currently under review at ", ""),
        ("Livestock Science", "i"),
        (" (Ref: LIVSCI-S-26-02322). That companion study investigates exclusively test-day milk yield quantitative genetics (repeatability, 6-engine REML/MCMC software concordance, breed residual heteroscedasticity, random-regression lactation persistency, bivariate AM/PM correlations, and NASA POWER biometeorological THI baselines on 3,376 test-day milk records). The present manuscript submitted to ", ""),
        ("Journal of Dairy Research", "i"),
        (" shares zero statistical models, zero outcome traits, zero tables, and zero figures with LIVSCI-S-26-02322, focusing instead on full-programme enrolment attrition, genomic reference selection bias, reproductive demography (ICI, AFC, AI uptake, 52-week seasonality), gender equity, and forensic mobile-platform data quality.", ""),
    ])

    add_p(doc, (
        "All 13 authors have reviewed and approved this manuscript, confirm that it has not been "
        "published previously and is not under consideration elsewhere, and declare no competing "
        "financial or non-financial interests. All data-collection activities were non-invasive "
        "routine state livestock recording procedures conducted with informed farmer consent."
    ))

    add_p(doc, "Thank you for your time and editorial consideration.", after=10)
    add_p(doc, [
        ("Yours sincerely,\n\n", ""),
        ("Dr. Sharadindu Shil", "b"),
        (" (on behalf of all co-authors)\n", ""),
        ("Genomics and Molecular Biology Laboratory (GMBL), PBGSBS\n", ""),
        ("Kalyani, Nadia, West Bengal 741235, India  |  E-mail: dr.sharadindu@gmail.com", "i"),
    ], align=WD_ALIGN_PARAGRAPH.LEFT, after=0, ls=1.2, size=10.5)

    doc.save(str(out_path))


def build_title_page(out_path: pathlib.Path):
    doc = Document()
    setup_page(doc)

    add_p(doc, "STANDALONE TITLE PAGE  |  JOURNAL OF DAIRY RESEARCH", align=WD_ALIGN_PARAGRAPH.LEFT, after=6, ls=1.15, size=9.5, color=NAVY)
    add_p(doc, [(TITLE, "b")], align=WD_ALIGN_PARAGRAPH.LEFT, after=6, ls=1.25, size=14.5, color=NAVY)
    add_p(doc, [("Short title (37 characters): ", "b"), (SHORT_TITLE, "i")], align=WD_ALIGN_PARAGRAPH.LEFT, after=10, ls=1.2, size=10.5, color=SLATE_MID)

    auth_segs = []
    for idx, (nm, aff) in enumerate(AUTHORS):
        if idx > 0:
            auth_segs.append((" and " if idx == len(AUTHORS) - 1 else ", ", ""))
        auth_segs.append((nm, "b")); auth_segs.append((aff, "sup"))
    add_p(doc, auth_segs, align=WD_ALIGN_PARAGRAPH.LEFT, after=8, ls=1.3, size=11, color=SLATE_DARK)

    for num, addr in AFFILIATIONS:
        add_p(doc, [(num, "sup"), (" " + addr, "i")], align=WD_ALIGN_PARAGRAPH.LEFT, after=3, ls=1.18, size=9.5, color=SLATE_MID)

    p_c = add_p(doc, [
        ("*Corresponding author: ", "b"),
        ("Dr. Sharadindu Shil, Genomics and Molecular Biology Laboratory (GMBL), Paschimbanga Go-Sampad Bikash Sanstha (PBGSBS), Kalyani, Nadia, West Bengal 741235, India. E-mail: dr.sharadindu@gmail.com\n", ""),
        ("# ", "b"), ("These authors contributed equally to this work.", "i"),
    ], align=WD_ALIGN_PARAGRAPH.LEFT, after=10, ls=1.2, size=10, color=SLATE_DARK)
    add_bottom_rule(p_c)

    meta_items = [
        ("Manuscript category: ", "Research Paper (Subscription / Traditional zero-APC publication route)"),
        ("Word counts: ", "Abstract: 245 words (limit ≤250); Main text (Introduction–Conclusion): 5,248 words; Tables: 5; Figures: 6 (300 DPI); References: 26 (24/24 DOIs verified via CrossRef)"),
        ("Keywords: ", "Smallholder dairy systems; genomic reference selection bias; inter-calving interval; bimodal calving seasonality; artificial insemination; women dairy farmers; digital animal recording"),
        ("Financial support: ", "Paschimbanga Go-Sampad Bikash Sanstha (PBGSBS) Genomic Selection Programme, Animal Resources Development Department, Government of West Bengal, India."),
        ("Competing interests: ", "The authors declare none."),
        ("Ethical standards: ", "Non-invasive observational field performance recording under the state livestock development programme with informed consent from participating farmers; no experimental animal interventions were performed."),
        ("Data and code availability: ", "Reproducible R/Python scripts and de-identified aggregate tables archived at https://github.com/sshil1/pbgsbs-wb-dairy-quantgen; raw personally identifiable farmer records available upon reasonable request under PBGSBS governance policy."),
        ("Author contributions: ", "Conceptualisation: Sharadindu Shil, Vinod V Potdar; Methodology: Sharadindu Shil, Vinod V Potdar, Yuvaraj Shashikant Gaundare, Biswajit Saha; Software: Sharadindu Shil, Nikhil Punde, Shraboni Sarkar; Data curation: Yuvaraj Shashikant Gaundare, Biswajit Saha, Kaustubh Bhave, Shraboni Sarkar, Nikhil Punde, Sourav Pal; Formal analysis and investigation: Sharadindu Shil, Vinod V Potdar, Akshay Joshi, Sachin Joshi; Writing – original draft: Sharadindu Shil, Ajoy Mandal; Writing – review and editing: Ajoy Mandal, Sachin Joshi; Funding acquisition: Gouri Shankar Koner; Resources: Utpal Kumar Karmakar; Supervision: Ajoy Mandal, Gouri Shankar Koner. All authors read and approved the final manuscript."),
    ]
    for k, v in meta_items:
        add_p(doc, [(k, "b"), (v, "")], align=WD_ALIGN_PARAGRAPH.JUSTIFY, after=5, ls=1.25, size=10)

    doc.save(str(out_path))


def main():
    cl_path = SUB_DIR / "00_Cover_Letter_JDR.docx"
    tp_path = SUB_DIR / "01_Title_Page_JDR.docx"
    build_cover_letter(cl_path)
    build_title_page(tp_path)

    ms_src = BASE_DIR / "Paper2_JDR_Manuscript_JDR_Submission.docx"
    if ms_src.exists():
        shutil.copy2(ms_src, SUB_DIR / "02_Manuscript_JDR.docx")

    fig_src_dir = BASE_DIR / "FIGURES_300DPI"
    fig_map = {
        "Fig1_ICI_AFC_Breed_Distributions_300dpi.png": "Fig1_ICI_AFC.png",
        "Fig2_Bimodal_Calving_Conception_Seasonality_300dpi.png": "Fig2_Seasonality.png",
        "Fig3_AI_Uptake_Breed_Tehsil_300dpi.png": "Fig3_AI_Uptake.png",
        "Fig4_LDC_Funnel_and_Selection_Bias_aOR_300dpi.png": "Fig4_Selection_Bias.png",
        "Fig5_Gender_Age_Equity_Profile_300dpi.png": "Fig5_Gender_Equity.png",
        "Fig6_Digital_Platform_Data_Quality_Audit_300dpi.png": "Fig6_Data_Audit.png",
    }
    copied_figs = 0
    for src_name, dst_name in fig_map.items():
        sp = fig_src_dir / src_name
        if sp.exists():
            shutil.copy2(sp, SUB_DIR / dst_name)
            copied_figs += 1

    print(f"[JDR SUBMISSION BUNDLE READY] -> {SUB_DIR}")
    for p in sorted(SUB_DIR.glob("*")):
        print(f"  {p.name:<32s} ({p.stat().st_size/1024:6.1f} KB)")
    print(f"[SUMMARY] Cover letter + Title page built; Manuscript copied={ms_src.exists()}; Figures copied={copied_figs}/6")


if __name__ == "__main__":
    main()
