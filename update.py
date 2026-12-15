import json, urllib.request, urllib.parse, datetime, re, html, pathlib
p=pathlib.Path(__file__).with_name('reports.json'); data=json.loads(p.read_text()); today=datetime.date.today(); start=today-datetime.timedelta(days=6)
terms={'Resuscitation':'cardiac arrest OR resuscitation OR vasopressor OR shock','Toxicology':'poisoning OR overdose OR antidote','Cardiology':'atrial fibrillation OR cardioversion OR heart failure','Neurology':'stroke OR seizure OR migraine','Infectious disease':'sepsis OR antibiotic','Trauma':'trauma OR hemorrhage OR anticoagulation reversal','Sedation & RSI':'intubation OR sedation OR analgesia','Endocrine':'ketoacidosis OR hypoglycemia','Medication safety':'medication safety OR clinical pharmacist','Pediatrics':'pediatric emergency','Psychiatry':'agitation OR psychiatric emergency'}
def get(q):
 url='https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urllib.parse.urlencode({'query':q,'format':'json','resultType':'core','pageSize':100}); return json.load(urllib.request.urlopen(url,timeout=60))['resultList']['result']
seen={k for r in data['reports'] if r['date']!=str(today) for a in r['articles'] for k in [a.get('pmid'),a.get('doi')] if k}; articles=[]; failures=[]
for topic,term in terms.items():
 q=f'({term}) AND (emergency OR critical care OR intensive care OR acute) AND (drug OR pharmacotherapy OR treatment OR medication OR randomized) AND (FIRST_PDATE:[{start} TO {today}] OR FIRST_IDATE:[{start} TO {today}]) AND SRC:MED'
 try: results=get(q)
 except Exception as e: failures.append(topic); continue
 for x in results:
  pmid=x.get('pmid'); doi=x.get('doi'); title=x.get('title',''); abstract=html.unescape(re.sub('<[^>]+>',' ',x.get('abstractText',''))); types=' '.join(x.get('pubTypeList',{}).get('pubType',[])).lower()
  if not pmid or pmid in seen or (doi and doi in seen):continue
  score=45+ (15 if 'emergency' in (title+' '+abstract).lower() else 0)+(15 if any(t in types for t in ['randomized','meta-analysis','systematic review','guideline']) else 0)+(5 if abstract else 0)
  articles.append(dict(title=title,abstract=abstract,pmid=pmid,doi=doi,journal=x.get('journalTitle') or x.get('journalInfo',{}).get('journal',{}).get('title',''),date=x.get('firstPublicationDate',''),topic=topic,score=score,design=types));seen.add(pmid);seen.add(doi)
if len(failures)==len(terms): raise RuntimeError('All searches failed; preserving archive')
articles.sort(key=lambda a:(a['score'],a['date']),reverse=True);data['reports']=[dict(date=str(today),articles=articles,note='Europe PMC / MEDLINE screening; up to 100 results per topic. No independent full-text appraisal. '+('Failed topics: '+', '.join(failures) if failures else 'All topic requests succeeded.'))]+[r for r in data['reports'] if r['date']!=str(today)];p.write_text(json.dumps(data,ensure_ascii=False))
