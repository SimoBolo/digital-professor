# Digital Professor (`dprof`)

Strumento **per agenti AI** che trasforma appunti, un PDF o un argomento in una **lezione a slide con voce di un professore**: formule LaTeX che compaiono a pezzi, punti evidenziati sui grafici, frecce, dimostrazioni passo-passo, tutto sincronizzato con quello che la voce sta dicendo in quel momento. Si guarda dall'inizio alla fine, oppure ci si ferma e si rivede il passaggio (tasto **R**).

L'agente scrive **solo il contenuto** (parlato, formule, grafici) in un file `.dp` compatto. Audio, tempi, impaginazione e animazioni sono automatici.

## Come usarlo con un agente AI (consigliato)

Copia la cartella [`skill/digital-professor`](skill/digital-professor) tra le skill del tuo agente (per Claude Code: `%USERPROFILE%\.claude\skills\digital-professor`). Poi scrivi `/digital-professor` seguito dall'argomento o dal file da trasformare in lezione. La prima volta la skill scarica questo repository nella cartella di lavoro (`digital-professor\`, con il proprio `.venv`: per rimuoverlo basta cancellare la cartella) e installa tutto da sola; le lezioni finiscono in `lezioni\`. Per ora solo Windows.

## Installazione manuale

Richiede Python ≥ 3.11 e `ffmpeg` nel PATH. Per leggere i PDF serve `pdftotext` (incluso in MiKTeX o poppler; `pdftoppm` per `--png`). Per `dprof check`/`shot` serve Microsoft Edge o Google Chrome; i `.txt`/`.md` funzionano senza.

```powershell
pip install -e .
```

## Uso

```powershell
dprof ingest dispensa.pdf                 # indice del documento (poche righe)
dprof ingest dispensa.pdf --pages 12-14   # legge solo le pagine che servono
dprof ingest dispensa.pdf --png 24        # una pagina come immagine piccola (formule che il testo perde)
dprof estimate lezione.dp                 # durata stimata (±10%) prima di sintetizzare, senza rete
dprof outline                             # modello di scaletta da far approvare
dprof guide                               # sintassi dello script, per l'agente
dprof build lezione.dp                    # genera out/<titolo>/index.html (report di <=12 righe)
dprof check                               # controlla il layout di ogni slide (Edge/Chrome senza interfaccia)
dprof shot --at 135 --out s.png           # schermata della lezione a un dato secondo
dprof preview                             # apre l'ultima lezione nel browser
dprof study lezione.dp                    # solo termini e formule
dprof voices                              # voci italiane disponibili
```

Senza installare: `python -m dprof <comando>`.

La lezione è una cartella statica (`index.html`, `audio.mp3`, `study.md`): si apre con doppio clic o si condivide così com'è. Un esempio completo (~3 minuti, ~500 parole di script) è in [`examples/secante.dp`](examples/secante.dp).

### Il player

Aspetto da presentazione: slide 16:9 bianca, titolo, numero slide, copertina, **schermo intero** (**F**). Comandi: **Spazio** play/pausa, **←/→** passaggio precedente/successivo, **R** ripeti il passaggio, **S** sottotitoli, **T** termini e formule, menu *Slide* e velocità 0,75×–2×.

### Grafici e schemi

`plot` (funzioni, curve parametriche, polari, campi vettoriali, vettori, segmenti, cerchi, curve multiple), `surf` (grafici 3D con rotazione, punti, vettori e curve 3D), `diagram` con riquadri/cerchi ed etichette, frecce che si disegnano dalla coda alla punta. Pensati per telecomunicazioni e campi elettromagnetici: fasori, spettri (`rect`, `sinc`, `tri`), costellazioni, antenne, onde piane. Sintassi completa: `dprof guide`; scelte di progetto in [`docs/ottimizzazioni-v2.md`](docs/ottimizzazioni-v2.md); esempio in [`examples/segnali-e-campi.dp`](examples/segnali-e-campi.dp).

### Velocità di build

Ogni frase viene sintetizzata una volta sola e conservata in `out/.cache`. L'esempio: prima build ~14 s (35 frasi), build successive < 1 s; se modifichi una frase, solo quella viene risintetizzata.

## Cambiare voce o pronuncia

- Voce: nell'intestazione dello script, `voce: it-IT-DiegoNeural` (`dprof voices` per l'elenco). La voce è dietro un'interfaccia sostituibile (`dprof/tts.py`).
- Parole pronunciate male: file `pronuncia.txt` accanto allo script, una riga per parola, `Taylor = Tèilor`.
- Previsioni ("prova a prevedere") disattivabili con `previsione: off`.

## Problemi noti

- **Antivirus che intercetta l'HTTPS (es. Avast "Web Shield")**: Edge TTS può fallire con `CERTIFICATE_VERIFY_FAILED`. `dprof` usa l'archivio certificati di Windows (la verifica resta attiva), quindi di norma funziona senza interventi; se il tuo antivirus non installa il suo certificato in Windows, disattiva la scansione HTTPS per Python.
- La sintesi richiede la **rete** (Edge TTS, gratuito, senza crediti). Se cade a metà, rilancia il comando: riparte dalla cache.
- La sincronia è calcolata dai tempi delle parole restituiti dalla voce; l'effetto parte ~120 ms prima della parola. Se un effetto ti sembra spostato, sposta `{...}` su una parola vicina.
- Output web, non `.pptx` né video: esportazioni MP4/PowerPoint non sono previste nella v1.
- Formule parlate: la lettura delle formule complesse è un'approssimazione; usa `$latex|come si legge$` quando serve.

## Sviluppo

```powershell
python -m pytest -q                # test Python (il test con la rete vera: -m live)
node --test tests/js/*.test.mjs    # test del motore di animazione
```
