"""One scheduled paper cycle. Public market data only."""
import datetime as dt
import json
import os
from pathlib import Path
import time
import agent

folder = Path('account')
agent.FILE = folder / 'state.json'
state = json.loads(agent.FILE.read_text()) if agent.FILE.exists() else agent.fresh()
now = int(time.time())
delay = now - state.get('last_tick', now)
if now % 60 > 40:
    time.sleep(64 - now % 60)
original_market = agent.market
received = set()
def checked_market(coin, timestamp):
    result = original_market(coin, timestamp)
    received.add(coin)
    return result
agent.market = checked_market
agent.cycle(state)
if len(received) != 2:
    raise RuntimeError('Incomplete price feed. Previous checkpoint retained.')
if not agent.FILE.exists():
    raise RuntimeError('No market data on first run')
state['last_tick'] = int(time.time())
agent.save(state)
lines = ['# BTC / ETH · Paper trading', '',
         'Virtual funds only. Starting balance $1,000. No live orders.', '',
         f"Last attempt {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M UTC} · {delay}s since previous run",
         '', f"Realized balance **${state['balance']:.2f}** · Peak ${state['peak']:.2f}", '']
if state.get('gap'):
    lines.append('**Data gap during a position. Results uncertain. Entries paused.**')
if delay > 600:
    lines.append('Schedule delayed. Missed entry decisions were not replayed.')
for coin, p in state['positions'].items():
    lines.append(f"- {coin} {'LONG' if p['side']==1 else 'SHORT'} · margin ${p['margin']} · entry {p['entry']:.2f} · stop {p['stop']:.2f} · target {p['target']:.2f}")
lines += ['', '## Latest decisions', '', '| UTC | Asset | Action | Reason | Net realized USD |','|---|---|---|---|---|']
for e in reversed(state['events'][-20:]):
    stamp = dt.datetime.fromtimestamp(e['utc'],dt.timezone.utc)
    lines.append(f"| {stamp:%m-%d %H:%M} | {e['coin']} | {e['action']} | {e['why']} | {e.get('pnl','')} |")
report = '\n'.join(lines)+'\n'
(folder / 'README.md').write_text(report)
if 'GITHUB_STEP_SUMMARY' in os.environ:
    Path(os.environ['GITHUB_STEP_SUMMARY']).write_text(report)
