"""Date-indexed PDF library; only original, redistributable PMC PDFs are hosted.

PMC Cloud Service: https://pmc.ncbi.nlm.nih.gov/tools/pmcaws/
Dataset specification: https://pmc-oa-opendata.s3.amazonaws.com/README.txt
The old PMC FTP/OA API was retired in August 2026. No scraping of article pages.
"""
from __future__ import annotations
import argparse
import concurrent.futures
import datetime as dt
import hashlib
import html
import json
import pathlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent
MANIFEST = ROOT / "data" / "pdf_manifest.json"
FILES = ROOT / "pdfs" / "files"
BUCKET = "pmc-oa-opendata"
HOST = BUCKET + ".s3.amazonaws.com"
BASE = "https://" + HOST + "/"
MIB = 1024 * 1024
MAX_PDF = 25*MIB
ACCEPT_LICENSE = re.compile(r"^(?:CC0|CC-BY(?:-SA|-ND)?)(?:-[1-4]\.0)?$")
PMCID = re.compile(r"PMC[0-9]+$")
PMID = re.compile(r"[0-9]+$")

def esc(v):
    return html.escape(str(v if v is not None else ""), quote=True)

def load(path, default):
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else default

def manifest():
    return load(MANIFEST, {"schema":1,"articles":{}})

def dated_issues():
    hist = load(ROOT/"data/historical.json", {"days":[]})
    reports = load(ROOT/"reports.json", {"reports":[]})
    days = {r["date"]:r for r in hist["days"]}
    days.update({r["date"]:r for r in reports["reports"]})
    return days

def articles_for(r):
    result = {}
    for a in r.get("articles", []) + r.get("secondary_articles", []):
        pmid = str(a.get("pmid") or "")
        if PMID.fullmatch(pmid):
            result.setdefault(pmid, a)
    return list(result.values())

def all_articles(days):
    seen = {}
    for date in sorted(days,reverse=True):
        for a in articles_for(days[date]):
            pmid = str(a["pmid"])
            if pmid not in seen:
                seen[pmid] = dict(a)
            elif not seen[pmid].get("pmcid") and a.get("pmcid"):
                seen[pmid].update({k:a.get(k) for k in ("pmcid","pdf_url","full_text_url","doi") if a.get(k)})
    return seen

def is_yes(value):
    return value is True or str(value).strip().lower() in ("yes","y","true","1")

def license_code(value):
    return re.sub(r"[ _]+","-",str(value or "").strip().upper())

def permitted(meta):
    return is_yes(meta.get("is_pmc_openaccess")) and not is_yes(meta.get("is_retracted")) and bool(ACCEPT_LICENSE.fullmatch(license_code(meta.get("license_code"))))

def validated_pdf_url(value, version):
    """Accept only the official dataset object and its published MD5."""
    u = urllib.parse.urlsplit(str(value or ""))
    if u.scheme == "s3" and u.netloc == BUCKET:
        u = u._replace(scheme="https",netloc=HOST)
    path = urllib.parse.unquote(u.path)
    parts = path.split("/")
    if u.scheme != "https" or u.netloc != HOST or len(parts)!=3 or parts[1]!=version or not parts[2].lower().endswith(".pdf") or parts[2] in (".","..") or "\\" in path:
        return None
    md5 = urllib.parse.parse_qs(u.query).get("md5",[""])[0].lower()
    if not re.fullmatch(r"[0-9a-f]{32}",md5):
        return None
    return urllib.parse.urlunsplit(u._replace(fragment="")),md5

class SizeLimit(ValueError):
    pass

def fetch(url, maximum=1*MIB, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent":"PushDoseEvidence-PDF-Library/1.0 (NLM open datasets)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if urllib.parse.urlsplit(resp.geturl()).hostname != HOST:
            raise ValueError("Dataset redirected outside approved bucket")
        length = resp.headers.get("Content-Length")
        if length and int(length) > maximum:
            raise SizeLimit("File exceeds configured limit")
        data = resp.read(maximum+1)
        if len(data)>maximum:
            raise SizeLimit("File exceeds configured limit")
        return data

def lookup(article):
    pmid = str(article.get("pmid") or "")
    pmcid = str(article.get("pmcid") or "").upper()
    if not PMCID.fullmatch(pmcid):
        return {"status":"no_pmc_identifier"}
    query = urllib.parse.urlencode({"list-type":"2","prefix":pmcid+".","delimiter":"/"})
    tree = ET.fromstring(fetch(BASE+"?"+query))
    if str(tree.findtext("{*}IsTruncated") or "").lower()=="true":
        raise ValueError("Unexpected truncated article-version listing")
    versions = []
    for p in tree.findall(".//{*}CommonPrefixes/{*}Prefix"):
        m = re.fullmatch(re.escape(pmcid)+r"\.(\d+)/",p.text or "")
        if m: versions.append((int(m.group(1)),p.text[:-1]))
    if not versions:
        return {"status":"not_in_dataset","pmcid":pmcid}
    available=[]; linked=[]; any_license=""; any_retracted=False; matched=False
    for n,version in sorted(set(versions),reverse=True):
        meta=json.loads(fetch(BASE+"metadata/"+version+".json"))
        if str(meta.get("pmcid") or "").upper()!=pmcid or str(meta.get("pmid") or "")!=pmid:
            continue
        doi=str(article.get("doi") or "").lower().strip()
        source_doi=str(meta.get("doi") or "").lower().strip()
        if doi and source_doi and doi!=source_doi:
            continue
        matched=True
        any_retracted=any_retracted or is_yes(meta.get("is_retracted"))
        any_license=license_code(meta.get("license_code")) or any_license
        verified=validated_pdf_url(meta.get("pdf_url"),version)
        if verified:
            linked.append((is_yes(meta.get("is_manuscript")), -n, {"source_pdf":verified[0],"license":license_code(meta.get("license_code"))}))
        if permitted(meta) and verified:
            available.append((is_yes(meta.get("is_manuscript")), -n, {
                "status":"eligible","pmcid":pmcid,"version":version,
                "license":license_code(meta.get("license_code")),"source_pdf":verified[0],
                "md5":verified[1],"manuscript":is_yes(meta.get("is_manuscript"))}))
    if any_retracted:
        return {"status":"retracted","pmcid":pmcid}
    if available:
        return min(available,key=lambda i:i[:2])[2]
    link_info=min(linked,key=lambda i:i[:2])[2] if linked else {}
    return {"status":"not_redistributable" if matched else "identity_unverified","pmcid":pmcid,"license":any_license,"source_checked":True,**link_info}

def checked_lookup(article):
    try:
        return lookup(article)
    except Exception as e:
        print(f"WARNING PMID {article.get('pmid')}: {type(e).__name__}: {str(e)[:140]}",flush=True)
        return {"status":"lookup_failed"}

def valid_pdf(data,md5):
    return len(data)>100 and data.startswith(b"%PDF-") and b"%%EOF" in data[-4096:] and hashlib.md5(data).hexdigest()==md5

def file_for(pmid):
    assert PMID.fullmatch(str(pmid))
    return FILES/(str(pmid)+".pdf")

def stored(record,pmid):
    f=file_for(pmid)
    return record.get("status")=="stored" and bool(ACCEPT_LICENSE.fullmatch(record.get("license",""))) and f.is_file() and f.stat().st_size==record.get("bytes") and bool(record.get("sha256"))

def refresh(days, max_lookups=320, max_files=150, total_mib=360, new_mib=230, time_limit=450):
    """Newest issues first; retry expired, incomplete or failed entries in future runs."""
    doc=manifest(); entries=doc.setdefault("articles",{})
    all_papers=all_articles(days)
    FILES.mkdir(parents=True,exist_ok=True);MANIFEST.parent.mkdir(parents=True,exist_ok=True)
    now=dt.datetime.now(dt.timezone.utc); deadline=time.monotonic()+time_limit
    def due(pmid,a):
        old=entries.get(pmid,{})
        if not PMCID.fullmatch(str(a.get("pmcid") or "").upper()): return False
        if old.get("status")=="not_redistributable" and not old.get("source_checked"): return True
        if old.get("status") in (None,"queued","lookup_failed","download_failed","no_pmc_identifier") or (old.get("status")=="stored" and not stored(old,pmid)):
            return True
        try: return (now-dt.datetime.fromisoformat(old["checked_at"])).days>=14
        except (KeyError,ValueError,TypeError): return True
    pending=[(pmid,a) for pmid,a in all_papers.items() if due(pmid,a)][:max_lookups]
    size=sum(p.stat().st_size for p in FILES.glob("*.pdf")); added=0; written=0; checked=0
    failures=0; running_errors=0
    # Small batches allow a circuit-breaker if the upstream service is unreachable.
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for offset in range(0,len(pending),12):
            if time.monotonic()>=deadline or running_errors>=12: break
            batch=pending[offset:offset+12]
            results=list(pool.map(checked_lookup,[a for _,a in batch]))
            running_errors=running_errors+len(batch) if all(r["status"]=="lookup_failed" for r in results) else 0
            for (pmid,a),r in zip(batch,results):
                checked+=1
                old=entries.get(pmid,{})
                f=file_for(pmid);prior_size=f.stat().st_size if f.exists() else 0
                if r["status"]=="lookup_failed":
                    failures+=1
                    # Keep a prior valid, explicitly licensed snapshot on temporary network errors.
                    if stored(old,pmid): continue
                r["checked_at"]=now.isoformat()
                if r["status"]=="eligible":
                    if stored(old,pmid) and r["md5"]==old.get("md5"):
                        entries[pmid]={**r,"status":"stored","bytes":old["bytes"],"sha256":old["sha256"],"downloaded_at":old.get("downloaded_at")};continue
                    if written>=max_files or size>=total_mib*MIB or added>=new_mib*MIB or time.monotonic()>=deadline:
                        r["status"]="queued"
                    else:
                        try:
                            limit=min(MAX_PDF,(total_mib*MIB-size+prior_size),(new_mib*MIB-added))
                            data=fetch(r["source_pdf"],limit,timeout=25)
                            if not valid_pdf(data,r["md5"]): raise ValueError("PDF signature or source checksum mismatch")
                            tmp=f.with_suffix(".tmp");tmp.write_bytes(data);tmp.replace(f)
                            size+=len(data)-prior_size;added+=len(data);written+=1
                            r.update(status="stored",bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),downloaded_at=now.isoformat())
                        except SizeLimit:
                            r["status"]="queued" if limit<MAX_PDF else "file_too_large"
                        except Exception as e:
                            print(f"WARNING download PMID {pmid}: {type(e).__name__}: {str(e)[:100]}",flush=True)
                            r["status"]="download_failed";failures+=1
                if r["status"]!="stored" and f.exists():
                    # A changed/withdrawn license or version cannot remain a public copy.
                    f.unlink();size-=prior_size
                entries[pmid]=r
    doc["last_attempt"]=now.isoformat();doc["last_run"]={"checked":checked,"new_pdfs":written,"errors":failures,"pending_checks":len(pending)-checked}
    MANIFEST.write_text(json.dumps(doc,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print(json.dumps({"checked":checked,"new_pdfs":written,"errors":failures,"stored_total":sum(stored(r,p) for p,r in entries.items() if PMID.fullmatch(p)),"library_mib":round(size/MIB,2),"pending_checks":len(pending)-checked}),flush=True)

def safe_external(url):
    u=urllib.parse.urlsplit(str(url or ""))
    return str(url) if u.scheme=="https" and u.netloc and not u.username and not u.password else ""

def source_links(a,r):
    """An indexed link is a reading option; it is NOT proof of a downloadable file."""
    pmid=str(a["pmid"]);pmcid=str(a.get("pmcid") or "")
    pdf=safe_external(r.get("source_pdf")) or safe_external(a.get("pdf_url"))
    full=safe_external(a.get("full_text_url")) or ("https://pmc.ncbi.nlm.nih.gov/articles/"+pmcid+"/" if PMCID.fullmatch(pmcid) else "")
    doi=str(a.get("doi") or "")
    publisher="https://doi.org/"+urllib.parse.quote(doi,safe="/") if re.match(r"^10\.\d{4,9}/\S+$",doi) else ""
    return pdf,full,publisher,"https://pubmed.ncbi.nlm.nih.gov/"+pmid+"/"

def file_state(a,entry):
    pmid=str(a["pmid"])
    if stored(entry,pmid): return "stored","Stored PDF"
    pdf,full,_,_=source_links(a,entry)
    state=entry.get("status","")
    if state=="retracted": return "record","Retracted · original record"
    if pdf: return "linked","Source PDF link"
    if full: return "linked","Full-text link"
    return "record","Publisher / PubMed"

def card(a,entries,primary_ids):
    pmid=str(a["pmid"]);r=entries.get(pmid,{})
    state,label=file_state(a,r);pdf,full,publisher,pubmed=source_links(a,r)
    def outgoing(url,label):
        return '<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+esc(label)+' ↗</a>' if url else ""
    actions=[]
    details=""
    if state=="stored":
        actions.append('<a class="pdf-download" href="files/'+pmid+'.pdf" download>Download PDF</a>')
        actions.append('<a href="files/'+pmid+'.pdf" target="_blank" rel="noopener noreferrer">Open PDF ↗</a>')
        details='<p class="pdf-file-detail">'+esc(r.get("license"))+' · '+str(round(r["bytes"]/MIB,2))+' MB · '+('Author manuscript' if r.get("manuscript") else 'Publication version')+' · NLM/PMC copy checked '+esc(str(r.get("checked_at",""))[:10])+'</p>'
    elif pdf and r.get("status")!="retracted":
        actions.append(outgoing(pdf,"Open source PDF"))
    if full: actions.append(outgoing(full,"Full text"))
    if publisher: actions.append(outgoing(publisher,"Publisher"))
    actions.append(outgoing(pubmed,"PubMed"))
    if state!="stored" and PMCID.fullmatch(str(a.get("pmcid") or "").upper()):
        reason={"not_redistributable":"No verified permissive redistribution license and PDF combination.",
                "not_in_dataset":"No file version located in the PMC dataset.",
                "queued":"Eligible copy awaiting storage/retrieval capacity.",
                "file_too_large":"File exceeds the local hosting limit; use the source link.",
                "lookup_failed":"License lookup temporarily unavailable; retry scheduled.",
                "download_failed":"PDF retrieval or validation did not complete; retry scheduled.",
                "identity_unverified":"Dataset identity could not be matched.",
                "retracted":"Retraction flagged by the dataset; no copy hosted."}.get(r.get("status"),"Local-copy eligibility not yet verified.")
        details='<p class="pdf-file-detail">'+esc(reason)+'</p>'
    return ('<article class="pdf-entry" data-pdf-state="'+state+'" data-pdf-search="'+esc(" ".join(str(a.get(k,"")) for k in ("title","journal","topic","date","pmid","doi"))).lower()+'">'
            '<div class="pdf-entry-copy"><div class="pdf-entry-meta"><span>'+esc(a.get("topic") or "Clinical research")+'</span> · '+("Selected study" if pmid in primary_ids else "Additional research")+'</div>'
            '<h3><a href="../study/?pmid='+pmid+'">'+esc(a.get("title") or "Untitled publication")+'</a></h3>'
            '<p class="journal">'+esc(a.get("journal") or "Journal not listed")+' · Published '+esc(a.get("date") or "Date not listed")+'</p>'+details+'</div>'
            '<div class="pdf-entry-actions"><strong class="pdf-state">'+esc(label)+'</strong>'+''.join(actions)+'</div></article>')

def build_page(days,shell):
    doc=manifest();entries=doc.get("articles",{});papers=all_articles(days)
    date_list=sorted(days,reverse=True);latest=date_list[0]
    total_stored=sum(file_state(a,entries.get(p,{}))[0]=="stored" for p,a in papers.items())
    total_linked=sum(file_state(a,entries.get(p,{}))[0]=="linked" for p,a in papers.items())
    options=''.join('<option value="'+esc(d)+'">'+esc(d)+' ('+str(len(articles_for(days[d])))+' articles)</option>' for d in date_list)
    blocks=[]
    for date in date_list:
        r=days[date];rows=articles_for(r);primary={str(a.get("pmid")) for a in r.get("articles",[])}
        count=sum(file_state(a,entries.get(str(a["pmid"]),{}))[0]=="stored" for a in rows)
        labels={"retrospective_reconstruction":"Retrospective reconstruction","missed_run_recovery":"Recovered missed issue"}
        label=labels.get(r.get("issue_type"),"Published daily issue")
        blocks.append('<details class="pdf-day" id="date-'+esc(date)+'" data-date="'+esc(date)+'"'+(' open' if date==latest else '')+'>'
                      '<summary><span>'+esc(dt.date.fromisoformat(date).strftime("%B %d, %Y").replace(" 0"," "))+'</span><small>'+str(len(rows))+' articles · '+str(count)+' stored PDFs</small></summary>'
                      '<p class="pdf-day-provenance">'+esc(label)+' · <a href="../issues/'+esc(date)+'/">Read original issue →</a></p>'
                      +(''.join(card(a,entries,primary) for a in rows) if rows else '<p class="empty-state">No articles were recorded in this edition.</p>')+'</details>')
    note=esc(str(doc.get("last_attempt") or "Not yet run")[:10]) if doc.get("last_attempt") else "First retrieval pending"
    body=('<div class="archive-intro pdf-intro"><h1>PDF library</h1><p>Original research files, organized by the date they appeared in Push Dose Evidence. Selected and additional articles are included.</p></div>'
          '<div class="pdf-overview"><div><strong>'+str(total_stored)+'</strong><span>Unique stored PDFs</span></div><div><strong>'+str(total_linked)+'</strong><span>Source PDF / full-text links</span></div><div><strong>'+str(len(papers))+'</strong><span>Unique article records</span></div></div>'
          '<form class="pdf-filters" id="pdf-filters"><label>Issue date<select id="pdf-date"><option value="">All issue dates</option>'+options+'</select></label>'
          '<label>Find an article<input id="pdf-search" type="search" placeholder="Title, medication, journal or PMID"></label><label>Availability<select id="pdf-availability"><option value="">All records</option><option value="stored">Stored PDF</option><option value="linked">Source PDF / full text</option><option value="record">Publisher / PubMed</option></select></label></form>'
          '<p id="pdf-results" class="source-note" aria-live="polite"></p><div id="pdf-days">'+"\n".join(blocks)+'</div>'
          '<p class="archive-disclaimer">PDFs are unmodified article copies from the National Library of Medicine (NLM) PMC Article Datasets, where a permissive machine-readable license and source checksum allow hosting. Copies are snapshots; verify the current source and copyright notice. Publisher links can require institutional access. No paywalls are bypassed. Last retrieval attempt: '+note+'. <a href="https://pmc.ncbi.nlm.nih.gov/tools/pmcaws/">PMC dataset information</a>. <a href="https://pmc.ncbi.nlm.nih.gov/about/copyright/">Copyright and reuse</a>.</p>'
          '<script src="../pdfs.js?v=1" defer></script>')
    target=ROOT/"pdfs"/"index.html";target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(shell("PDF library",body,"../"),encoding="utf8")
    print(f"PDF library: {len(date_list)} dates, {len(papers)} unique article records, {total_stored} stored PDFs, {total_linked} source links.")

if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--refresh",action="store_true")
    args=parser.parse_args()
    days=dated_issues()
    if args.refresh: refresh(days)
    from build_archive import shell
    build_page(days,shell)
