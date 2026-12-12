---
name: digital-professor
description: Crea una lezione parlata con slide animate (voce di un professore, formule, grafici, dimostrazioni, schemi, grafici 3D) a partire da appunti, un PDF o un argomento. Usala quando l'utente chiede una lezione, una spiegazione guidata, "spiegami X come un professore", o cita /digital-professor. Windows.
---

# Digital Professor

Trasforma appunti, un PDF o un argomento in una **lezione-slide narrata**: tu scrivi solo un file `.dp` compatto, lo strumento `dprof` genera voce, tempi, layout e animazioni. Il risultato è una cartella con `index.html` che l'utente apre con doppio clic.

**Repository dello strumento:** `https://github.com/SimoBolo/digital-professor.git` (pubblico).

## 1. Prepara lo strumento (solo la prima volta, poi riusa)

Lavora dalla **cartella di lavoro corrente** (la chiamo `<WS>`). Lo strumento sta in `<WS>\digital-professor` ed è tutto lì dentro (compreso `.venv`): cancellare quella cartella lo rimuove del tutto. Le lezioni vanno in `<WS>\lezioni`, fuori dallo strumento.

1. Se esiste `<WS>\digital-professor\.venv\Scripts\dprof.exe`: è già installato. Prova un aggiornamento silenzioso (`git -C digital-professor pull --ff-only`); se fallisce (rete assente), vai avanti con la versione che c'è.
2. Altrimenti controlla i prerequisiti: `python --version` (serve 3.11 o più), `git --version`, `ffmpeg -version`. Se ne manca uno, **dillo all'utente e proponi il comando** (`winget install Python.Python.3.12`, `winget install Git.Git`, `winget install Gyan.FFmpeg`), poi installalo solo dopo il suo sì. Per i controlli di layout serve anche Microsoft Edge o Chrome (di solito già presenti).
3. Installa (PowerShell, da `<WS>`):
   ```powershell
   git clone --depth 1 https://github.com/SimoBolo/digital-professor.git digital-professor
   python -m venv digital-professor\.venv
   digital-professor\.venv\Scripts\python -m pip install -e digital-professor
   ```
4. Verifica: `digital-professor\.venv\Scripts\dprof guide` deve stampare la guida. Da qui in poi `dprof` = `digital-professor\.venv\Scripts\dprof.exe`, **sempre lanciato da `<WS>`** (così `work\` e `lezioni\` stanno accanto).

Se il clone fallisce per la rete o per i permessi, spiega il problema all'utente: la sintesi vocale richiede comunque internet.

## 2. Leggi la guida, poi lavora

Esegui `dprof guide` e **leggilo tutto**: contiene la sintassi `.dp` e le regole (è corto, ed è sempre aggiornato alla versione installata, quindi non ricopiare la sintassi da altre parti).

Flusso:
1. **Sorgente:** se l'utente indica un PDF o un file, `dprof ingest <file>` dà l'indice; leggi solo le pagine che servono (`--pages 12-14`). Se avvisa di formule illeggibili, o la pagina è piena di matematica, usa `--png N` e **guarda l'immagine**.
2. **Chiedi cosa lo confonde** e quanto deve durare. Poi `dprof outline`, scaletta di ~10 righe, **fai approvare prima di scrivere**.
3. **Scrivi** `<WS>\work\lezione.dp` (con `durata: N` se l'utente ha un tempo in mente). `dprof estimate work\lezione.dp` stima la durata senza rete: correggi la lunghezza subito.
4. **Costruisci:** `dprof build work\lezione.dp --out lezioni`. Correggi solo ciò che il report segnala (la cache audio riusa le frasi invariate).
5. **Controlla:** `dprof check lezioni\<cartella>` elenca solo i problemi di layout. Per vedere una slide: `dprof shot lezioni\<cartella> --at SECONDI --out lezioni\s.png`.
6. **Consegna:** dì all'utente il percorso di `index.html` (si apre con doppio clic; se l'audio non si sposta cliccando sulla linea del tempo: `dprof preview lezioni\<cartella>`). Elenca in poche righe cosa hai insegnato e chiedi quale slide non torna.

## Regole che contano

- Scrivi **solo contenuto**: mai secondi, coordinate, colori, CSS. Niente SVG a mano se `plot`, `surf` o `diagram` bastano (costa molti token).
- Dopo aver spiegato un oggetto toglilo con `{-nome}` prima di mostrare il successivo: slide piena = testo illeggibile.
- Una lezione si capisce se insegna bene: prerequisiti al momento in cui servono, un'idea per slide, il *perché* a ogni passaggio, una domanda `?` prima di un risultato non ovvio.
- Non inventare formule o numeri: se il PDF è poco leggibile, guardalo come immagine invece di indovinare.
- Non toccare nulla fuori da `<WS>` e non cancellare file dell'utente. Prima di installare programmi, chiedi.
- Lo strumento è scritto per l'italiano (lettura delle formule in italiano, voce `it-IT`). Per altre lingue cambia `lingua:` e `voce:` nell'intestazione, ma la lettura delle formule resta in italiano.
