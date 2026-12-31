"""News acquisition. Fetches real, dated Guardian articles once per day.
Raw pages stay in the local ignored cache. No article corpus is redistributed."""
from __future__ import annotations
import argparse, concurrent.futures, datetime as dt, json, pathlib, re, urllib.request, time
from zoneinfo import ZoneInfo
from lxml import html

CACHE=pathlib.Path(__file__).parent/'.cache'
SECTIONS={'sports':('sport','football'), 'entertainment':('film','music','culture','tv-and-radio'), 'current_affairs':('world','business','technology','politics')}
UA='Mozilla/5.0 (compatible; crossword-research/1.0; educational prototype)'
def fetch(url):
    req=urllib.request.Request(url,headers={'User-Agent':UA})
    for i in range(2):
        try:
            with urllib.request.urlopen(req,timeout=20) as r: return r.read()
        except Exception:
            if i==1: raise
            time.sleep(.4)
def articles_for(date, section):
    path=dt.date.fromisoformat(date).strftime('%Y/%b/%d').lower()
    doc=html.fromstring(fetch(f'https://www.theguardian.com/{section}/{path}/all').decode('utf-8','replace'))
    found={}
    for a in doc.xpath('//a[@href]'):
        u=a.get('href'); title=' '.join(a.text_content().split())
        if f'/{path}/' in u and u.startswith('https://www.theguardian.com/') and title and '/live/' not in u and not u.endswith('/all') and '/gallery/' not in u:
            found.setdefault(u,title)
    return list(found)
def get_article(job):
    day,topic,url=job
    try:
        doc=html.fromstring(fetch(url).decode('utf-8','replace'))
        published=doc.xpath('//meta[@property="article:published_time"]/@content')
        if not published: return None
        # UTC news-day convention, consistently enforced for all articles.
        if dt.datetime.fromisoformat(published[0].replace('Z','+00:00')).date().isoformat()!=day: return None
        title=' '.join(' '.join(doc.xpath('//h1//text()')).split())
        ps=[' '.join(x.text_content().split()) for x in doc.xpath('//*[@data-gu-name="body"]//p')]
        if len(ps)<3: ps=[' '.join(x.text_content().split()) for x in doc.xpath('//article//p') if x.get('class')]
        body='\n'.join(p for p in ps if len(p)>45)
        if len(body)<350 or not title: return None
        return {'title':title,'url':url,'published_date':day,'topic':topic,'body':body}
    except Exception as e:
        print(f'Skip {url}: {type(e).__name__}')
        return None
def load_day(day, refresh=False):
    CACHE.mkdir(exist_ok=True)
    path=CACHE/f'{day}.json'
    if path.exists() and not refresh:
        records=json.loads(path.read_text())
        # Decode any legacy local cache from an HTML page lacking explicit encoding.
        for a in records:
            for key in ('title','body'):
                try: a[key]=a[key].encode('latin-1').decode('utf-8')
                except (UnicodeEncodeError,UnicodeDecodeError):
                    a[key]=(a[key].replace('â','’').replace('â','‘')
                            .replace('â','“').replace('â','”')
                            .replace('â','–').replace('â','—'))
        return records
    jobs=[]
    manifest=pathlib.Path(__file__).parent/'sources_manifest.json'
    known=json.loads(manifest.read_text()).get(day,[]) if manifest.exists() and not refresh else []
    if known:
        # Replay the same dated article set; do not swap in newer/higher-scoring content.
        with concurrent.futures.ThreadPoolExecutor(max_workers=9) as ex:
            records=[r for r in ex.map(get_article,[(day,x['topic'],x['url']) for x in known]) if r]
        if len(records)!=len(known):
            print(f'Warning: {len(known)-len(records)} replay sources unavailable for {day}',flush=True)
        if len(records)<8: raise RuntimeError(f'Insufficient replay sources for {day}')
        path.write_text(json.dumps(records,ensure_ascii=False));return records
    with concurrent.futures.ThreadPoolExecutor(max_workers=9) as ex:
        futures={ex.submit(articles_for,day,s):(t,s) for t,ss in SECTIONS.items() for s in ss}
        grouped={t:[] for t in SECTIONS}
        for f in concurrent.futures.as_completed(futures):
            topic,section=futures[f]
            try: grouped[topic].extend(f.result()[:8])
            except Exception as e: print('Archive unavailable',day,section,str(e)[:80])
        for topic in SECTIONS:
            # Stable sorted order, up to 14 articles per topic.
            urls=sorted(set(grouped[topic]))[:14]
            jobs.extend((day,topic,u) for u in urls)
        records=[r for r in ex.map(get_article,jobs) if r]
    print(day, {t:sum(a['topic']==t for a in records) for t in SECTIONS}, flush=True)
    if len(records)<8 or any(not any(a['topic']==t for a in records) for t in SECTIONS):
        raise RuntimeError(f'Insufficient dated articles for {day}: {len(records)}') 
    path.write_text(json.dumps(records,ensure_ascii=False))
    return records

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('dates',nargs='+'); p.add_argument('--refresh',action='store_true')
    a=p.parse_args()
    for d in a.dates: load_day(d,a.refresh)
