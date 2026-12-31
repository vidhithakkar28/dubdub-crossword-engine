"""Adaptive news crossword engine: independent creator, fixed retrieval players, referee.
Run: python engine.py train --dates ... ; python engine.py final --dates ... --submission-date ...
No API key/LLM required; lxml only for acquisition. Deterministic seed and cached news."""
from __future__ import annotations
import argparse, collections, dataclasses, hashlib, json, math, pathlib, random, re
from datetime import date, timedelta
from ingest import load_day
from check_puzzle import check

ROOT=pathlib.Path(__file__).parent
TOPICS=('sports','entertainment','current_affairs')
PERSONAS={'sports_fan':('sports',3),'entertainment_fan':('entertainment',4),'current_affairs_fan':('current_affairs',6)}
STOP=set('the and for from with into that this those these there their them then were was been being are has had have its his her our your you she him who how why what when where which will would can could should may might must not all any but yet more most some many much new old first last next only also very just now today yesterday tomorrow about after before during under over between through against amid while since until out off own says said say told tells report reports story latest news live one two three four five six seven eight nine ten month year years day days week weeks time times people man men woman women make made take took get got going go like look top back end set see seen still well even think want right left good best other another both each every same really need help put here such little big way work works thing things second third fourth winner winning because despite than across around down up again comes come away listen later maybe ever thing anyone someone nothing anything something does doing done getting gets went go going could would saying says brought brings thought thinking looked looks held hold played play playing played using used uses thanks really point points become became become remain remains possible probably least enough within without together nearly quite often came back forth take taken made makes standard rather instead side place part issue issues means matter lead leads left right found finds following continue includes including among told already came asked ask question answer able need needs running run runs result results move moves called calling name names once just whole few life light little much many lots plenty things time times really ever never always please person personal'.split())
TOKEN=re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")
def words(s): return [m.group().upper() for m in TOKEN.finditer(s)]
def clean(s): return re.sub('[^A-Z]','',s.upper())
def write(path,obj):
    p=pathlib.Path(path); p.parent.mkdir(exist_ok=True,parents=True)
    p.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n')
def seed(s): return int(hashlib.sha256(s.encode()).hexdigest()[:12],16)
def source(a): return {k:a[k] for k in ('title','url','published_date')}
DOMAIN={
'sports':set('TEAM TEAMS GOAL GOALS MATCH FINAL LEAGUE CLUB CRICKET FOOTBALL SOCCER RUGBY TENNIS WICKET WICKETS TROPHY PLAYER COACH CAPTAIN BATTING BOWLER BATSMAN STADIUM ARENA PITCH RACING HORSE BOXING DARTS SCORE MEDAL OLYMPICS FANS CUP GRAND SLAM TEST SERIES TOUR RECORD STRIKER KEEPER'.split()),
'entertainment':set('FILM CINEMA MOVIE MUSIC SONG ALBUM ACTOR ACTRESS SINGER DIRECTOR ARTIST DRAMA STAGE THEATRE SCREEN SERIES COMEDY NOVEL BOOK POET WRITER AUTHOR BAND ORCHESTRA CONCERT AWARD FESTIVAL OPERA BALLET DESIGN FASHION EXHIBIT STAR GUITAR PIANO LYRICS TRACK RECORD'.split()),
'current_affairs':set('PRESIDENT MINISTER BUDGET COURT PARLIAMENT SENATE POLICY ENERGY POWER CLIMATE MARKET MARKETS STOCK STOCKS BANK BANKS TAX TRADE INFLATION PRICES ECONOMY ECONOMIC TARIFF TARIFFS ELECTION VOTE VOTERS COUNCIL HEALTH HOSPITAL SCHOOL SCHOOLS TECHNOLOGY AI ROBOTS PRIVACY INTERNET HOUSING WAGE WAGES LABOUR UNION MERGER COMPANY COMPANIES MONEY SCIENCE SPACE SATELLITE ROCKET ENERGY'.split())
}
def topical_quality(w,article):
    body=article['body']
    natural=bool(re.search(r'[A-Za-z] +'+re.escape(w.title())+r'\b',body))
    in_domain=w in DOMAIN.get(article['topic'],set())
    # Named people/places and distinctive subject nouns outrank generic verbs.
    return (1.0 if natural else 0)+(1.05 if in_domain else 0)
def eligible_word(w):
    return 3<=len(w)<=9 and w.isalpha() and w==clean(w) and w.lower() not in STOP and not w.endswith(('ING','LY','ED','NESS')) and len(set(w))>1

@dataclasses.dataclass(frozen=True)
class Entry:
    answer:str; clue:str; topic:str; src:dict; style:str; quality:float

def masked_window(text, answer, head=False):
    """Use a short cloze fragment grounded in source; never insert the answer."""
    toks=list(TOKEN.finditer(text))
    if head:
        idx=next((i for i,m in enumerate(toks) if m.group().upper()==answer),None)
        if idx is None:return None
        # Source title is retained as citation. Keep extracted clue compact.
        maxwords=max(5,min(11,25-len(toks)+1))
        lo=max(0,idx-maxwords//2);hi=min(len(toks),lo+maxwords);lo=max(0,hi-maxwords)
        snippet=text[toks[lo].start():toks[hi-1].end()]
        result=re.sub(r'\b'+re.escape(answer)+r'\b','_____',snippet,flags=re.I)
        return 'News headline: '+('…' if lo else '')+result+('…' if hi<len(toks) else '')
    # Choose a factual fragment (up to 10 words) around the token.
    # Ellipses make omitted context explicit; quote is short and attributable via source.
    for i,m in enumerate(toks):
        if m.group().upper()==answer and i>=3 and i+4<len(toks):
            lo=max(0,i-4); hi=min(len(toks),i+5)
            snip=text[toks[lo].start():toks[hi-1].end()]
            if '\n' in snip or len(snip)>100 or '“' in snip or '”' in snip: continue
            result=re.sub(r'\b'+re.escape(answer)+r'\b','_____',snip,flags=re.I)
            return 'From today’s report: …'+result+'…'
    return None

def pool(articles):
    titles=set(w for a in articles for w in words(a['title']))
    result=[]
    for a in articles:
        title,body=a['title'],a['body']
        bt=words(body); counts=collections.Counter(bt)
        for w in dict.fromkeys(words(title)):
            if not eligible_word(w) or w not in counts or topical_quality(w,a)<1: continue
            clue=masked_window(title,w,True)
            if clue and clue.count('_____')==1 and w not in clean(clue):
                q=1.1 + topical_quality(w,a) + min(counts[w],5)*.08 + (len(w) in range(4,8))*.25
                result.append(Entry(w,clue,a['topic'],source(a),'headline',q))
        # Prefer distinctive repeated terms, named entities and common crossword-length terms.
        # Avoid any headline-visible term in the private-body class, preventing leakage.
        body_candidates=[w for w in counts if eligible_word(w) and w not in titles and counts[w]>=2 and topical_quality(w,a)>=1]
        body_candidates.sort(key=lambda w:(-topical_quality(w,a),-min(counts[w],8),abs(6-len(w)),w))
        for w in body_candidates[:18]:
            clue=masked_window(body,w)
            if clue and clue.count('_____')==1 and w not in clean(clue):
                q=.9 + topical_quality(w,a) + min(counts[w],6)*.11 + (len(w) in range(4,8))*.25
                result.append(Entry(w,clue,a['topic'],source(a),'body',q))
    return result

SIZE=9
def points(w,r,c,d):
    dr,dc=(0,1) if d=='across' else (1,0)
    return [(r+i*dr,c+i*dc,ch) for i,ch in enumerate(w)]
def inside(r,c): return 0<=r<SIZE and 0<=c<SIZE
def placements(grid, dirs, e):
    # Generate positions from crossing letters, no accidental side contacts or merged runs.
    possibles=set()
    for (r,c),ch in grid.items():
        for k,x in enumerate(e.answer):
            if ch!=x: continue
            if 'across' not in dirs[(r,c)]: possibles.add((r,c-k,'across'))
            if 'down' not in dirs[(r,c)]: possibles.add((r-k,c,'down'))
    for r,c,d in sorted(possibles):
        pts=points(e.answer,r,c,d)
        if not all(inside(y,x) for y,x,_ in pts): continue
        dr,dc=(0,1) if d=='across' else (1,0)
        if (r-dr,c-dc) in grid or (r+dr*len(e.answer),c+dc*len(e.answer)) in grid: continue
        crosses=0; valid=True
        for y,x,ch in pts:
            existing=grid.get((y,x))
            if existing is not None:
                if existing!=ch or d in dirs[(y,x)]: valid=False; break
                crosses+=1
            elif (y-dc,x-dr) in grid or (y+dc,x+dr) in grid:
                valid=False;break
        if valid and crosses: yield r,c,d,crosses

def add(grid,dirs,e,r,c,d):
    g=grid.copy(); ds={k:set(v) for k,v in dirs.items()}
    for y,x,ch in points(e.answer,r,c,d):
        g[y,x]=ch;ds.setdefault((y,x),set()).add(d)
    return g,ds

def quota(target,weights):
    q={'headline':target,**{t:0 for t in TOPICS}}
    for _ in range(8-target):
        # Make private clues available to harder-hit personas first, but diversify.
        t=max(TOPICS,key=lambda t: weights[t]/(q[t]+1))
        q[t]+=1
    return q

def make_grid(entries,policy,day):
    rng=random.Random(seed(day+'|'+str(policy['round'])))
    goal=quota(policy['headline_target'],policy['topic_weight'])
    groups=collections.defaultdict(list)
    for e in entries: groups['headline' if e.style=='headline' else e.topic].append(e)
    for k in groups: groups[k].sort(key=lambda e:(-e.quality,e.answer,e.src['url']))
    best=None
    # Randomized bounded constraint search. Exact quota preferred, relax only after restarts.
    for attempt in range(90):
        targets=goal.copy()
        if attempt>=70:
            # A proof-producing fallback for difficult date/corpus. Small quota relaxation.
            t1=rng.choice(list(targets));t2=rng.choice(list(targets))
            if targets[t1]>0:targets[t1]-=1;targets[t2]+=1
        category=max(targets,key=targets.get)
        starters=groups[category][:70]
        if not starters:continue
        e=rng.choice(starters); d=rng.choice(('across','down'))
        r=4 if d=='across' else (9-len(e.answer))//2
        c=(9-len(e.answer))//2 if d=='across' else 4
        g,ds=add({}, {}, e,r,c,d); chosen=[(e,r,c,d)]
        cnt=collections.Counter({category:1}); used={e.answer}; urls={e.src['url']}
        while len(chosen)<8:
            options=[]
            for k in targets:
                if cnt[k]>=targets[k]:continue
                # Strong candidates plus rotating tail to keep variety.
                bank=groups[k]
                candidates=bank[:45]+rng.sample(bank[45:],min(30,len(bank[45:])))
                for x in candidates:
                    if x.answer in used or x.src['url'] in urls:continue
                    for y,z,orient,crosses in placements(g,ds,x):
                        # Favor crosses, centrality, readable terms and some exploration.
                        score=x.quality+crosses*.7-.04*(abs(y-4)+abs(z-4))+rng.random()*.8
                        options.append((score,x,y,z,orient,k))
            if not options:break
            options.sort(key=lambda a:a[0],reverse=True)
            _,e,r,c,d,k=rng.choice(options[:min(8,len(options))])
            g,ds=add(g,ds,e,r,c,d);chosen.append((e,r,c,d));cnt[k]+=1;used.add(e.answer);urls.add(e.src['url'])
        if len(chosen)==8:
            best=(g,chosen,cnt);break
    if not best: raise RuntimeError(f'No connected 8-word grid: {day} quota={goal}')
    g,chosen,cnt=best
    starts=sorted({(r,c) for e,r,c,d in chosen})
    numbers={pt:i+1 for i,pt in enumerate(starts)}
    entries_out=[]; styles={}
    for e,r,c,d in chosen:
        id=f'{numbers[(r,c)]}{d[0].upper()}'
        entries_out.append({'id':id,'direction':d,'row':r+1,'col':c+1,'answer':e.answer,
                     'clue':e.clue,'topic':e.topic,'source':e.src})
        styles[id]=e.style
    entries_out.sort(key=lambda w:(int(w['id'][:-1]),w['id'][-1]))
    return [''.join(g.get((r,c),'#') for c in range(9)) for r in range(9)],entries_out,styles,dict(cnt)

class Creator:
    def __init__(self,policy=None):
        self.policy=policy or {'round':0,'headline_target':2,'topic_weight':{t:1.0 for t in TOPICS}}
    def create(self, day, articles, id):
        grid,entries,styles,actual=make_grid(pool(articles),self.policy,day)
        return {'puzzle_id':id,'news_date':day,'grid':grid,'words':entries},styles,actual
    def learn(self, puzzle):
        # Feedback-only controller: creator observes attempts/results, never hidden player internals.
        scores={p['persona']:p['words_solved'] for p in puzzle['plays']}
        mean=sum(scores.values())/3; error=5.5-mean
        before=json.loads(json.dumps(self.policy))
        target=max(1,min(7,self.policy['headline_target']+round(error)))
        # If mean almost hits target but a persona is outside band, adjust topic allocation.
        weights=self.policy['topic_weight']
        for who,(topic,_) in PERSONAS.items():
            score=scores[who]
            weights[topic]=round(max(.35,min(3.5,weights[topic]*math.exp(.20*(5.5-score)))),3)
        self.policy['headline_target']=target; self.policy['round']+=1
        return {'scores':scores,'mean':round(mean,3),'objective':round(sum(abs(v-5.5) for v in scores.values())/3,3),
                'policy_before':before,'policy_after':json.loads(json.dumps(self.policy)),
                'change':f'Headline clue quota {before["headline_target"]} → {target}; topic weights {before["topic_weight"]} → {weights}. Based only on observed persona scores.'}

def public_view(puzzle):
    return [{'id':w['id'],'direction':w['direction'],'row':w['row'],'col':w['col'],
             'length':len(w['answer']),'clue':w['clue']} for w in puzzle['words']]
def pattern_for(w,known):
    dr,dc=(0,1) if w['direction']=='across' else (1,0)
    return ''.join(known.get((w['row']-1+i*dr,w['col']-1+i*dc),'.') for i in range(w['length']))
def split_clue(clue):
    s=clue.split(': ',1)[-1];left,right=s.split('_____',1)
    return words(left),words(right)
class Player:
    """Fixed retrieval player with no answers, topic metadata, solved grid, or prior-puzzle memory."""
    def __init__(self,persona,articles):
        self.persona=persona; topic, self.limit=PERSONAS[persona]
        # Article body is only read for the favorite topic. Other topics see headline only.
        self.docs=[]
        for a in articles:
            self.docs.append(words(a['title']))
            if a['topic']==topic:self.docs.append(words(a['body']))
    def infer(self,w,known):
        left,right=split_clue(w['clue']); pattern=pattern_for(w,known)
        scores=collections.defaultdict(float)
        # Search context around tokens matching crossword length/crossings.
        for doc in self.docs:
            for i,x in enumerate(doc):
                if len(x)!=w['length'] or not x.isalpha() or not re.fullmatch(pattern,x):continue
                l=0;r=0
                while l<len(left) and l<i and doc[i-l-1]==left[-l-1]:l+=1
                while r<len(right) and i+r+1<len(doc) and doc[i+r+1]==right[r]:r+=1
                exact=l==len(left) and r==len(right)
                if exact and l+r>=3:score=10+l+r
                else:
                    # Conservative contextual retrieval. Crossing matches improve confidence.
                    total=l+r
                    if total<3:continue
                    score=total+pattern.count('.')*.0+sum(c!='.' for c in pattern)*.35
                scores[x]=max(scores[x],score)
        if not scores:return '',0
        ordered=sorted(scores,key=lambda x:(-scores[x],x))
        top=ordered[0]; confidence=scores[top]
        if confidence<4 or (len(ordered)>1 and scores[ordered[1]]==confidence):return '',0
        return top,confidence
    def play(self,view,judge):
        remaining=list(view);known={};attempts=[];streak=0;solved=set()
        while remaining and streak<self.limit:
            possible=[(self.infer(w,known),w) for w in remaining]
            (guess,_),w=max(possible,key=lambda x:(x[0][1],-int(x[1]['id'][:-1]),x[1]['id'][-1]))
            remaining.remove(w); attempts.append({'word':w['id'],'guess':guess})
            ok=judge(w['id'],guess)
            if ok:
                streak=0; solved.add(w['id'])
                for y,x,ch in points(guess,w['row']-1,w['col']-1,w['direction']):known[y,x]=ch
            else: streak+=1
        return {'persona':self.persona,'attempts':attempts,'gave_up':streak>=self.limit,'words_solved':len(solved)}

def run_players(puzzle,articles):
    # The referee alone holds the answer key; guesses are returned as bool only.
    answers={w['id']:w['answer'] for w in puzzle['words']}
    view=public_view(puzzle)
    puzzle['plays']=[Player(who,articles).play(view,lambda id,guess:answers[id]==guess) for who in PERSONAS]
    errs=check(puzzle)
    if errs:raise AssertionError(errs)
    return puzzle

def train(dates,out):
    if len(dates)!=5 or len(set(dates))!=5:raise ValueError('Exactly 5 distinct training dates')
    creator=Creator();log=[]
    for i,day in enumerate(dates,1):
        a=load_day(day);p,styles,actual=creator.create(day,a,f'train-{i}');run_players(p,a)
        result=creator.learn(p)
        log.append({'round':i,'news_date':day,'article_count':len(a),'clue_mix':actual,'styles':styles,**result})
        write(out/f'train-{i}.json',p);print(f'Round {i}: {result["scores"]} | {result["change"]}',flush=True)
    write(out/'improvement_log.json',log)
    write(out/'policy.json',{'training_dates':dates,**creator.policy})
def final(dates,submission_date,out):
    policy=json.loads((out/'policy.json').read_text())
    train_dates=policy.pop('training_dates')
    if len(dates)!=3 or len(set(dates))!=3 or set(dates)&set(train_dates):raise ValueError('Three distinct unseen test dates required')
    if (date.fromisoformat(submission_date)-timedelta(days=1)).isoformat() not in dates:raise ValueError('Require news from day before submission')
    creator=Creator(policy);metrics=[]
    for i,day in enumerate(dates,1):
        a=load_day(day);p,_,mix=creator.create(day,a,f'final-{i}');run_players(p,a)
        write(out/f'final-{i}.json',p)
        scores={x['persona']:x['words_solved'] for x in p['plays']}
        baseline,_,_=Creator().create(day,a,f'baseline-{i}');run_players(baseline,a)
        bscore={x['persona']:x['words_solved'] for x in baseline['plays']}
        metrics.append({'date':day,'scores':scores,'clue_mix':mix,
                        'baseline_scores':bscore,
                        'baseline_mae':sum(abs(v-5.5) for v in bscore.values())/3,
                        'mean_absolute_distance_from_target':sum(abs(v-5.5) for v in scores.values())/3})
        print(f'Final {i}: {scores}',flush=True)
    write(out/'final_metrics.json',metrics)

if __name__=='__main__':
    parser=argparse.ArgumentParser();subs=parser.add_subparsers(dest='mode',required=True)
    tr=subs.add_parser('train');tr.add_argument('--dates',nargs=5,required=True);tr.add_argument('--out',type=pathlib.Path,default=ROOT/'output')
    fn=subs.add_parser('final');fn.add_argument('--dates',nargs=3,required=True);fn.add_argument('--submission-date',required=True);fn.add_argument('--out',type=pathlib.Path,default=ROOT/'output')
    args=parser.parse_args()
    if args.mode=='train':train(args.dates,args.out)
    else: final(args.dates,args.submission_date,args.out)
