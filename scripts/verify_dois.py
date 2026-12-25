import json, urllib.request, urllib.error

DOIS = [
    ("Aliloo 2018",            "10.3168/jds.2018-14621"),
    ("Bates 2015",             "10.18637/jss.v067.i01"),
    ("Bohmanova 2007",         "10.3168/jds.2006-513"),
    ("Covarrubias 2016",       "10.1371/journal.pone.0156744"),
    ("Ducrocq 2018",           "10.3389/fgene.2018.00251"),
    ("Hadfield 2010",          "10.18637/jss.v033.i02"),
    ("Kirkpatrick 1990",       "10.1093/genetics/124.4.979"),
    ("Legarra 2018",           "10.1186/s12711-018-0426-6"),
    ("Lourenco 2022 (CHECK)",  "10.3920/978-90-8686-940-4_370"),
    ("Mader 2006",             "10.2527/2006.843712x"),
    ("Moran 1950",             "10.1093/biomet/37.1-2.17"),
    ("Mrode 2019 (CHECK YR)",  "10.3389/fgene.2018.00694"),
    ("Pinheiro 2000",          "10.1007/b98882"),
    ("Powell 2021 (CHECK)",    "10.1186/s12711-021-00637-y"),
    ("Ravagnolo 2000",         "10.3168/jds.S0022-0302(00)75095-8"),
    ("Schaeffer 2004",         "10.1016/S0301-6226(03)00151-9"),
    ("Seabold 2010 (CHECK)",   "10.25080/Majora-92bf1922-011"),
    ("Wood 1967",              "10.1038/216164a0"),
]

for label, doi in DOIS:
    url = f"https://api.crossref.org/works/{doi}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "PBGSBS-CitationCheck/1.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            m = json.loads(r.read().decode("utf-8"))["message"]
        title = m.get("title", ["?"])[0][:75]
        yr = (m.get("published-print") or m.get("published-online") or m.get("issued") or {}).get("date-parts", [[None]])[0][0]
        vol = m.get("volume", "-")
        pg  = m.get("page", m.get("article-number", "-"))
        auth0 = m.get("author", [{}])[0].get("family", "?")
        print(f"[OK]   {label:22s} | {auth0} ({yr}) | vol={vol} pg={pg} | {title}")
    except urllib.error.HTTPError as e:
        print(f"[FAIL] {label:22s} | HTTP {e.code} for DOI {doi}")
    except Exception as e:
        print(f"[ERR]  {label:22s} | {e}")
