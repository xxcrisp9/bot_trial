# BTC / ETH · simulazione gratuita a regole

Solo Python 3.12 e dati pubblici Hyperliquid. Nessuna chiave, nessun ordine reale. Non sostituire il bot originale.

## GitHub Actions

[Simulated account and decisions](https://github.com/xxcrisp9/bot_trial/tree/paper-state) · [Runs and logs](https://github.com/xxcrisp9/bot_trial/actions/workflows/paper.yml)

The workflow requests a run every five minutes. GitHub may delay or skip runs and may disable inactive schedules. Entry checks use 15-minute windows. Missed entries are not replayed. Each run checks the previous hour of minute candles for stops and targets. An unresolvable gap during a position pauses entries. Failed runs retain the previous checkpoint.

Simulated data and logs are public. The account lives in paper-state/state.json (branch paper-state, file state.json). Keep that branch intact. No wallet, API key or Render service is required. To pause, open Actions, select the workflow and choose Disable workflow in the menu.

## Criteri sperimentali
Leva simulata 10x. Trend concordi su 15m, 1h e 4h, volume e direzione su 5m. Selezione del margine più alto tra 250, 300, 350 e 400 USD compatibile con rischio iniziale 2,5% e complessivo 4%. Stop a 1,4 ATR con minimo 0,3%, target calcolato all'ingresso. Possibile stop in profitto o uscita anticipata per inversione. Durata massima 6 ore. Controllo candele ogni minuto durante il funzionamento, rivalutazione ogni 5 minuti, ingressi ogni 15. Perdita sul saldo realizzato del 5% giornaliero, 10% settimanale o 8% dal picco blocca ingressi. Pausa 24h dopo tre perdite consecutive.
Costo teorico 0,14% totale sul nozionale. Nessun funding, liquidazione, latenza o esecuzione reale. Stop prioritario se entrambi i livelli sono toccati nella stessa candela. Nessuna AI generativa o Telegram. Redditività non verificata.
