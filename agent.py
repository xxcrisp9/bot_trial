"""BTC/ETH paper worker. No signing or exchange execution endpoints."""
import datetime as dt
import json, math, os, sys, time, urllib.request
from pathlib import Path

COINS = ('BTC','ETH')
COST = .0014  # round-trip fraction of notional
FILE = Path(os.getenv('PAPER_STATE','paper.json'))

def fresh():
    return dict(balance=1000., peak=1000., positions={}, losses=0, pause=0,
                last={}, events=[], cooldown={})

def post(url, data, headers=None):
    request = urllib.request.Request(url,json.dumps(data).encode(),
        {'Content-Type':'application/json', **(headers or {})})
    with urllib.request.urlopen(request,timeout=20) as r:
        return json.load(r)

def market(coin, now):
    result={}
    for label,minutes in [('1m',1),('5m',5),('15m',15),('1h',60),('4h',240),('1d',1440)]:
        step=minutes*60000
        end=now*1000//step*step
        rows=post('https://api.hyperliquid.xyz/info',dict(type='candleSnapshot',
            req=dict(coin=coin,interval=label,startTime=end-65*step,endTime=end-1)))
        bars={r['t']:[float(r[k]) for k in 'ohlcv'] for r in rows if r['s']==coin}
        seq=[bars[t] for t in range(end-60*step,end,step)]
        if any(not all(math.isfinite(x) for x in b) or min(b[:4])<=0 or
               b[2]>min(b[0],b[3]) or b[1]<max(b[0],b[3]) or b[4]<0 for b in seq):
            raise ValueError('invalid candle')
        if minutes==1:
            result['bars']=[(end//1000-(59-i)*60,b) for i,b in enumerate(seq)]
            continue
        closes=[b[3] for b in seq]
        result[label]=dict(ohlcv=seq[-6:],sma20=sum(closes[-20:])/20,
            sma50=sum(closes[-50:])/50,low=min(b[2] for b in seq[:-1]),
            high=max(b[1] for b in seq[:-1]),volume20=sum(b[4] for b in seq[-20:])/20,
            atr14=sum(max(b[1],prev)-min(b[2],prev)
                      for b,prev in zip(seq[-14:],closes[-15:-1]))/14)
    return result

def event(s,t,c,action,**data):
    row=dict(utc=t,coin=c,action=action,**data)
    s['events']=(s['events']+[row])[-500:]
    print(json.dumps(row,ensure_ascii=False),flush=True)

def close(s,c,px,t,why):
    p=s['positions'].pop(c)
    pnl=p['margin']*10*(p['side']*(px/p['entry']-1)-COST)
    s['balance']+=pnl
    s['peak']=max(s['peak'],s['balance'])
    s['losses']=s['losses']+1 if pnl<0 else 0
    if s['losses']>=3:
        s['pause']=t+86400
        s['losses']=0
    s['cooldown'][c]=t+900
    event(s,t,c,'CLOSE',price=px,pnl=round(pnl,2),why=why)

def monitor(s,c,bars):
    p=s['positions'].get(c)
    if not p: return
    for t,(o,h,l,x,v) in bars:
        if t<=p['checked']: continue
        if t-p['checked']>60:
            s['gap']=True
            return close(s,c,o,t,'gap dati, esito incerto')
        long=p['side']==1
        if (l<=p['stop'] if long else h>=p['stop']):
            return close(s,c,(min if long else max)(p['stop'],o),t,'stop')
        if (h>=p['target'] if long else l<=p['target']):
            return close(s,c,p['target'],t,'target')
        if t-p['start']>=6*3600:
            return close(s,c,x,t,'6h')
        p['checked']=t

def budget(s,t):
    date=dt.datetime.fromtimestamp(t,dt.timezone.utc)
    for key,val in [('day',date.date().isoformat()),('week',date.strftime('%G-%V'))]:
        if s.get(key)!=val:
            s[key]=val
            s[key+'Base']=s['balance']
    b=s['balance']
    if s.get('gap') or t<s['pause']: return 0
    return min(.04*b,b-.95*s['dayBase'],b-.90*s['weekBase'],b-.92*s['peak'])

def apply(s,c,x,t,d):
    a=d['action']
    why=str(d['reason'])[:300]
    pos=s['positions']
    p=pos.get(c)
    if a=='WAIT': return event(s,t,c,a,why=why)
    if p and a=='CLOSE': return close(s,c,x,t,why)
    sl,tp,m=[float(d[k]) for k in ('stop','target','margin')]
    if not all(math.isfinite(z) and z>0 for z in (sl,tp,x)): raise ValueError('prices')
    if p and a=='UPDATE':
        sign=p['side']
        if sign*(sl-p['stop'])<0 or sign*(x-sl)<=0 or sign*(tp-x)<=0:
            raise ValueError('invalid update')
        p.update(stop=sl,target=tp)
        return event(s,t,c,a,stop=sl,target=tp,why=why)
    if p or a not in ('LONG','SHORT') or not 250<=m<=400 or t<s['cooldown'].get(c,0):
        raise ValueError('entry')
    sign=1 if a=='LONG' else -1
    loss=sign*(1-sl/x)
    risk=m*10*(loss+COST)
    used=sum(q['margin'] for q in pos.values())
    reserved=sum(q['risk'] for q in pos.values())
    if loss<=0 or sign*(tp/x-1)-COST<1.5*(loss+COST):
        raise ValueError('reward/risk')
    if used+m+reserved+risk>s['balance'] or risk>.025*s['balance'] or reserved+risk>budget(s,t):
        raise ValueError('risk')
    pos[c]=dict(entry=x,margin=m,side=sign,stop=sl,target=tp,start=t,checked=t,risk=risk)
    event(s,t,c,a,why=why,position=pos[c].copy())

def decide(context):
    c=context['coin']
    f=context['market'][c]
    x=f['price']
    fast=f['5m']
    mid=f['15m']
    last=fast['ohlcv'][-1]
    atr=mid['atr14']
    def wait(reason):
        return dict(action='WAIT',reason=reason)
    p=context['positions'].get(c)
    if p:
        side=p['side']
        if side*(x-mid['sma20'])<0 and side*(last[3]-fast['ohlcv'][-3][3])<0:
            return dict(action='CLOSE',reason='Persa la media 15m con momentum contrario')
        trail=x-side*atr
        if atr>0 and side*(trail-p['stop'])>0 and side*(trail/p['entry']-1)>COST:
            return dict(action='UPDATE',margin=p['margin'],stop=trail,target=p['target'],
                        reason='Stop in profitto a un ATR dal prezzo')
        return wait('Tesi ancora valida')
    side=1 if x>mid['sma20'] else -1
    for label in ('15m','1h','4h'):
        frame=f[label]
        if min(side*(frame['sma20']-frame['sma50']),side*(x-frame['sma20']))<=0:
            return wait('Trend discordanti')
    if last[4]<=fast['volume20'] or side*(last[3]-last[0])<=0:
        return wait('Conferma 5m insufficiente')
    if atr<=0 or abs(x-mid['sma20'])>2*atr:
        return wait('Movimento troppo esteso o ATR nullo')
    distance=max(1.4*atr/x,.003)
    limit=min(context['availableRisk'],.025*context['balance'])
    for margin in (400,350,300,250):
        if margin*10*(distance+COST)<=limit:
            return dict(action='LONG' if side==1 else 'SHORT',margin=margin,
                        stop=x*(1-side*distance),target=x*(1+side*(2*distance+3*COST)),
                        reason='Trend concordi e volume 5m sopra media')
    return wait('Rischio eccessivo anche con 250 USD')


def save(s):
    tmp=FILE.with_suffix('.tmp')
    tmp.write_text(json.dumps(s,indent=2,allow_nan=False))
    tmp.replace(FILE)

def cycle(s):
    now=int(time.time())
    t=now//60*60
    budget(s,t)
    frames={}
    for c in COINS:
        try:
            data=market(c,now)
            bars=data.pop('bars')
            monitor(s,c,bars)
            frames[c]=dict(price=bars[-1][1][3],**data)
            save(s)
        except (OSError,ValueError,KeyError,TypeError) as e:
            print(c,'feed/state error',type(e).__name__,str(e)[:90],flush=True)
            if isinstance(e,OSError) and getattr(e,'filename',None): raise
    if len(frames)!=2: return
    for c in sorted(COINS,key=lambda k:k not in s['positions']):
        pos=s['positions']
        free=budget(s,t)-sum(q['risk'] for q in pos.values())
        interval=300 if c in pos else 900
        if s['last'].get(c,0)//interval>=t//interval: continue
        if c not in pos and (free<=0 or t<s['cooldown'].get(c,0)): continue
        if time.time()-t>=60: break
        s['last'][c]=t
        save(s)
        try:
            d=decide(dict(coin=c,utc=t,market=frames,positions=pos,availableRisk=free,
                          balance=s['balance'],entryAllowed=c not in pos,recent=s['events'][-4:]))
            if time.time()-t>=60: raise ValueError('stale')
            apply(s,c,frames[c]['price'],t,d)
        except Exception as e:
            event(s,t,c,'BLOCK',why=type(e).__name__+' '+str(e)[:100])
        save(s)


def run():
    state=json.loads(FILE.read_text()) if FILE.exists() else fresh()
    print("Sessione simulata",state["balance"],flush=True)
    while True:
        cycle(state)
        if '--once' in sys.argv: break
        time.sleep(65-time.time()%60)

if __name__=='__main__':
    if '--web' in sys.argv:
        import threading
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        class Health(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path not in ('/', '/health'):
                    return self.send_error(404)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"BTC ETH paper simulator - process online")
        server=ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8080'))),Health)
        threading.Thread(target=server.serve_forever,daemon=True).start()
    run()
