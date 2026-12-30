"""CallMeBot outbound paper alerts. Never print URLs, responses or credentials."""
import http.client
import re
from urllib.parse import urlencode
import json
import os
import subprocess

from pathlib import Path


def message(old, state, manual=False):
    events = state['events']
    previous = old.get('events', [])
    # Retained history is capped at 500 entries.
    n = min(len(previous), len(events))
    while n and previous[-n:] != events[:n]:
        n -= 1
    changes = [e for e in events[n:] if e['action'] in ('LONG','SHORT','CLOSE','UPDATE')]
    daily = old.get('last_tick', 0)//86400 != state['last_tick']//86400
    if not (manual or daily or changes or (state.get('gap') and not old.get('gap'))):
        return ''
    lines = ['🧪 BOT TRIAL · SIMULATION ONLY']
    for e in changes[-8:]:
        lines.append(f"{e['coin']} {e['action']} · {e['why']}")
        if e['action']=='CLOSE':
            lines.append(f"Exit ${e['price']:,.2f} · Net P&L ${e['pnl']:+,.2f}")
    lines.append(f"Virtual balance ${state['balance']:,.2f} · Realized P&L ${state['balance']-1000:+,.2f}")
    for coin,p in state['positions'].items():
        side = 'LONG' if p['side']==1 else 'SHORT'
        lines.append(f"{coin} {side} 10x · Margin ${p['margin']:.0f}\nEntry ${p['entry']:,.2f} · SL ${p['stop']:,.2f} · TP ${p['target']:,.2f}")
    if not state['positions']:
        lines.append('No open positions')
    if state.get('gap'):
        lines.append('Data gap. New entries paused.')
    lines.append('https://github.com/xxcrisp9/bot_trial/tree/paper-state')
    return '\n'.join(lines)


def send(phone,key,text):
    if not re.fullmatch(r'[1-9][0-9]{6,14}',phone):
        raise ValueError()
    query=urlencode(dict(phone=phone,text=text,apikey=key))
    conn=http.client.HTTPSConnection('api.callmebot.com',timeout=15)
    try:
        conn.request('GET','/whatsapp.php?'+query)
        result=conn.getresponse()
        body=result.read(32768).lower()
        if result.status!=200 or not any(x in body for x in (b'message queued',b'message sent',b'successfully queued')):
            raise ValueError()
    finally:
        conn.close()


def main():
    phone=os.getenv('WHATSAPP_PHONE','').strip().removeprefix('+')
    key=os.getenv('CALLMEBOT_API_KEY','').strip()
    if not phone or not key:
        print('WhatsApp inactive. Both Actions secrets required.')
        return
    prior = subprocess.run(['git','-C','account','show','HEAD^:state.json'],
                           capture_output=True)
    state = json.loads(Path('account/state.json').read_text())
    old = json.loads(prior.stdout) if prior.returncode == 0 else state
    text = message(old,state,os.getenv('GITHUB_EVENT_NAME') in ('workflow_dispatch','push'))
    if not text:
        return
    send(phone,key,text)
    print('WhatsApp request accepted by gateway. Delivery unconfirmed.')


if __name__=='__main__':
    try:
        main()
    except Exception:
        raise SystemExit('WhatsApp request unconfirmed. Check gateway and secrets.')
