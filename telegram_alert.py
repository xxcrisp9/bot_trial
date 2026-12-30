"""Outbound only. Never log the Telegram URL, credentials or response."""
import json
import os
import subprocess
import urllib.request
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


def main():
    token = os.getenv('TELEGRAM_TOKEN','').strip()
    chat = os.getenv('TELEGRAM_CHAT_ID','').strip()
    if not token or not chat:
        print('Telegram inactive. Both repository secrets are required.')
        return
    if not chat.isdecimal() or ',' in token:
        raise ValueError('Expected one private chat and one bot')
    prior = subprocess.run(['git','-C','account','show','HEAD^:state.json'],
                           capture_output=True)
    state = json.loads(Path('account/state.json').read_text())
    old = json.loads(prior.stdout) if prior.returncode == 0 else state
    text = message(old,state,os.getenv('GITHUB_EVENT_NAME') in ('workflow_dispatch','push'))
    if not text:
        return
    request = urllib.request.Request('https://api.telegram.org/bot'+token+'/sendMessage',
        json.dumps(dict(chat_id=chat,text=text,disable_web_page_preview=True)).encode(),
        {'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=12) as response:
        if not json.load(response).get('ok'):
            raise ValueError('Delivery rejected')
    print('Telegram accepted the simulated account update.')


if __name__=='__main__':
    try:
        main()
    except Exception:
        raise SystemExit('Telegram delivery failed. Check private chat ID, bot token and Start.')
