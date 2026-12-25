import json, urllib.request, urllib.parse

QUERIES = [
    ("Lourenco 2022", "Recent updates in the BLUPF90 software suite Lourenco"),
    ("Powell 2021",   "Genomic data enables genetic evaluation using data recorded on LMIC smallholder dairy farms Powell"),
    ("Virtanen 2020", "SciPy 1.0 fundamental algorithms for scientific computing in Python Virtanen"),
    ("Self 1987",     "Asymptotic properties of maximum likelihood estimators and likelihood ratio tests under nonstandard conditions Self Liang"),
    ("Mader 2006",    "Environmental factors influencing heat stress in feedlot cattle Mader"),
]

for label, q in QUERIES:
    url = "https://api.crossref.org/works?" + urllib.parse.urlencode({"query.bibliographic": q, "rows": 1})
    req = urllib.request.Request(url, headers={"User-Agent": "PBGSBS-CitationFix/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        item = json.loads(r.read().decode("utf-8"))["message"]["items"][0]
    doi   = item.get("DOI", "-")
    title = item.get("title", ["?"])[0]
    yr    = (item.get("published-print") or item.get("published-online") or item.get("issued") or {}).get("date-parts", [[None]])[0][0]
    vol   = item.get("volume", "-")
    iss   = item.get("issue", "-")
    pg    = item.get("page", item.get("article-number", "-"))
    auths = ", ".join(f"{a.get('family','')}, {a.get('given','')}" for a in item.get("author", [])[:6])
    print(f"\n[{label}]")
    print(f"  Authors : {auths}")
    print(f"  Year    : {yr} | Vol={vol}({iss}) | Pages/Art={pg}")
    print(f"  Title   : {title}")
    print(f"  DOI     : https://doi.org/{doi}")
