"""Extract the requirements of the X-38 FTSS SRS/IRS (PURE, '2000 - nasa x38.doc') as raw records.

Usage: python extract.py <document.txt> <out.json>
SRS statements: lines with 'shall [SRSnnn]' (+ following lettered sub-items).
FTPP statements: rows of Table 5-1 (section, name, requirement text, SRS trace).
"""
import json, re, sys

text = open(sys.argv[1], encoding="utf-8", errors="replace").read().replace("�", "°")
lines = text.splitlines()
start_trace = next(i for i, l in enumerate(lines) if l.strip().startswith("5. Requirements traceability"))
start_notes = next(i for i, l in enumerate(lines) if l.strip().startswith("6.1 List of Acronyms"))

srs = []
SRS_TAG = re.compile(r"\[SRS(\d{3})\]")
SUB = re.compile(r"^\s*[a-z]\)\s|^\s*[ivx]+\)\s")
i = 0
section = ""
while i < start_trace:
    l = lines[i]
    m_sec = re.match(r"^\s*(\d+(?:\.\d+)+)\s+(.+)$", l)
    if m_sec and "shall" not in l:
        section = m_sec.group(1) + " " + m_sec.group(2).strip()
    tags = SRS_TAG.findall(l)
    if tags:
        body = re.sub(r"^\s*\d+\.\s+", "", l.strip())
        j = i + 1
        while j < start_trace and SUB.match(lines[j]) and not SRS_TAG.search(lines[j]):
            body += " " + lines[j].strip()
            j += 1
        srs.append({"orig_ids": ["SRS" + t for t in tags], "section": section, "text": body})
        i = j
        continue
    i += 1

ftpp = []
REQ = re.compile(r"shall(?: not)?\s*\((\d+(?:\.\d+)+)\)")
TRACE = re.compile(r"^(NA|hw|SRS\d{3}.*|TBD.*)$")
k = start_trace
while k < start_notes:
    l = lines[k].strip()
    m = REQ.search(l)
    if m and k >= 2:
        sec, name = lines[k - 2].strip(), lines[k - 1].strip()
        body = l
        j = k + 1
        while j < start_notes and not TRACE.match(lines[j].strip()):
            body += " " + lines[j].strip()
            j += 1
        trace = lines[j].strip() if j < start_notes else ""
        ftpp.append({"orig_id": m.group(1), "section": sec + " " + name, "text": re.sub(r"\s+", " ", body), "trace": trace})
        k = j + 1
        continue
    k += 1

json.dump({"srs": srs, "ftpp": ftpp}, open(sys.argv[2], "w"), indent=1, ensure_ascii=False)
print(len(srs), "SRS records,", len(ftpp), "FTPP records")
multi = [r for r in srs if len(r["orig_ids"]) > 1]
print("SRS lines with several tags:", [r["orig_ids"] for r in multi])
