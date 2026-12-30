# BTC / ETH · simulazione gratuita a regole

Solo Python 3.12 e dati pubblici Hyperliquid. Nessuna chiave, nessun ordine reale. Non sostituire il bot originale.

## Prova senza consumare le ore di Render
Su un computer anche solo temporaneamente acceso, dalla cartella estratta, eseguire `python3 -m unittest` e `python3 agent.py --once`. Il file paper.json contiene saldo simulato, posizioni ed eventi. Per cicli continui durante una sessione usare `python3 agent.py`. CTRL+C termina la prova.

## Render Free per sessioni brevi
Verificare prima le ore disponibili in Billing e quelle necessarie alla V1 fino a fine mese. Se la V1 gira continuamente, evitare un secondo servizio nello stesso workspace. Le 750 ore sono condivise. Esaurirle può sospendere entrambi. Controllare anche traffico e limiti di spesa. https://render.com/docs/free

1. Caricare agent.py e test_agent.py nella radice di un nuovo repository GitHub. Nessuna credenziale.
2. In Render scegliere New > Web Service, collegare il nuovo repository, runtime Python 3 e piano Free. Se Free non compare, fermarsi.
3. Build Command `python -m unittest`, Start Command `python -u agent.py --web`. Una sola istanza. Nessuna variabile richiesta.
4. Guardare Logs per le decisioni. /health indica solo che il processo HTTP risponde. Evitare monitor automatici su questa prova. Sospendere manualmente il servizio a fine test.
5. Dopo 15 minuti senza traffico in ingresso il servizio può fermarsi. Il disco locale è effimero. Sospensioni, riavvii e deploy possono cancellare saldo e storico, facendo ripartire da 1000 USD. Non sommare risultati di sessioni distinte. Se manca oltre un'ora di dati durante una posizione, la simulazione blocca nuovi ingressi dopo una chiusura stimata.

## Criteri sperimentali
Leva simulata 10x. Trend concordi su 15m, 1h e 4h, volume e direzione su 5m. Selezione del margine più alto tra 250, 300, 350 e 400 USD compatibile con rischio iniziale 2,5% e complessivo 4%. Stop a 1,4 ATR con minimo 0,3%, target calcolato all'ingresso. Possibile stop in profitto o uscita anticipata per inversione. Durata massima 6 ore. Controllo candele ogni minuto durante il funzionamento, rivalutazione ogni 5 minuti, ingressi ogni 15. Perdita sul saldo realizzato del 5% giornaliero, 10% settimanale o 8% dal picco blocca ingressi. Pausa 24h dopo tre perdite consecutive.
Costo teorico 0,14% totale sul nozionale. Nessun funding, liquidazione, latenza o esecuzione reale. Stop prioritario se entrambi i livelli sono toccati nella stessa candela. Nessuna AI generativa o Telegram. Redditività non verificata.
