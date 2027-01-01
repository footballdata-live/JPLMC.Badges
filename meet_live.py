"""Meting, leest enkel: geeft /player-stats/ spelerscijfers TIJDENS een match?
Zoekt tot 3 lopende matchen en vraagt hun cijfers 4 keer op, met 3 minuten ertussen."""
import json,os,sys,time,urllib.request
B='https://sports.bzzoiro.com'; K=os.environ['BSD_KEY']; WACHT=int(os.environ.get('WACHT','180'))
def bsd(p):
    try: return json.load(urllib.request.urlopen(urllib.request.Request(B+p,headers={'Authorization':'Token '+K}),timeout=60))
    except Exception as e: print('  FAAL',p,e); return None
VELDEN=('minutes_played','rating','goals','goal_assist','total_passes','total_pass','accurate_pass','duel_won','duels_won','total_tackle','saves','touches')
def zoek():
    d=bsd('/api/v2/next-goal/') or {}
    l=d if isinstance(d,list) else next((v for v in d.values() if isinstance(v,list)),[])
    ids=[]
    for x in l:
        e=x.get('event') or x; i=e.get('id') if isinstance(e,dict) else e
        i=i or x.get('event_id')
        if i and i not in ids: ids.append(i)
    print(time.strftime('%H:%M UTC',time.gmtime()),'lopend:',len(ids),'' if l or isinstance(d,list) else 'sleutels: %s'%list(d)[:10],flush=True)
    uit=[]
    for i in ids[:12]:
        e=bsd('/api/v2/events/%s/'%i) or {}
        s=(e.get('status') or '').lower()
        if s in('notstarted','finished','ft','postponed','cancelled',''): continue
        uit.append(i); print('MATCH',i,e.get('home_team'),'-',e.get('away_team'),s,e.get('current_minute') or e.get('minute'),flush=True)
        if len(uit)==3: break
    return uit
# wacht tot er een match bezig is, hooguit 5 uur
gekozen=[]; einde=time.time()+5*3600
while True:
    gekozen=zoek()
    if gekozen or time.time()>einde: break
    time.sleep(WACHT*2)
if not gekozen: print('GEEN LOPENDE MATCH'); sys.exit(0)
for ronde in range(4):
    if ronde: time.sleep(WACHT)
    for i in gekozen:
        e=bsd('/api/v2/events/%s/'%i) or {}; r=(bsd('/api/v2/events/%s/player-stats/'%i) or {}).get('player_stats') or []
        speel=[p for p in r if (p.get('minutes_played') or 0)>0]
        gevuld=sorted({k for p in r for k,v in p.items() if isinstance(v,(int,float)) and not isinstance(v,bool) and v and not k.endswith('id')})
        print('METING %d match %s %s min %s: %d spelers, %d met minuten, %d gevulde velden'%(ronde+1,i,e.get('status'),e.get('current_minute') or e.get('minute'),len(r),len(speel),len(gevuld)),flush=True)
        if r and ronde in(0,3): print('   velden:',', '.join(gevuld)[:900]); p=max(r,key=lambda p:p.get('minutes_played') or 0); print('   voorbeeld:',json.dumps({k:p.get(k) for k in VELDEN if k in p}))
