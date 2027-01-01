"""Proef, publiceert niets: bij welke club zet de databron elke speler uit players.json?"""
import json,os,time,urllib.request,urllib.parse
B='https://sports.bzzoiro.com'; K=os.environ['BSD_KEY']
def bsd(p,n=3):
    for i in range(n):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(B+p,headers={'Authorization':'Token '+K}),timeout=60))
        except Exception as e:
            if getattr(e,'code',0)==404: return None
            if i==n-1: print('FAAL',p,e); return None
            time.sleep(2)
P=json.load(open('players.json'))['players']; S=json.load(open('playerstats.json'))['spelers']
m={i:sum((t or {}).get('minuten') or 0 for t in v.values()) for i,v in S.items()}
eerste=True
for n,(i,v) in enumerate(sorted(P.items(),key=lambda x:(x[1]['club'],x[1]['naam']))):
    d=bsd('/api/v2/players/%s/'%i)
    if d is None:
        r=(bsd('/api/v2/players/?name='+urllib.parse.quote(v['naam'].split()[-1])+'&limit=200') or {}).get('results') or []
        d=next((x for x in r if str(x['id'])==i),None)
    if d and eerste: print('VELDEN',json.dumps({k:(w if not isinstance(w,(list,dict)) or k=='current_team' else '...') for k,w in d.items()},ensure_ascii=False)); eerste=False
    t=((d or {}).get('current_team') or {}); t=t.get('name') if isinstance(t,dict) else t
    print('RIJ\t'+'\t'.join(str(x) for x in (i,v['naam'],v['club'],v['pos'],v['fm'],v['soort'],m.get(i,0),'?' if d is None else (t or 'geen club'),(d or {}).get('availability'),(d or {}).get('contract_until') or (d or {}).get('contract_end') or '')),flush=True)
    time.sleep(.1)
