# Ottimizzazioni v2 — dal test sul campo (FdT, cap. 4.1–4.2)

Obiettivo: meno token per l'agente, meno giri di correzione, materie tecniche (telecomunicazioni,
campi elettromagnetici) coperte senza SVG scritti a mano. Il nucleo funziona: si aggiunge, non si riscrive.

## Cosa è andato storto nel test e come lo si risolve

| # | Problema osservato | Costo | Soluzione |
|---|---|---|---|
| 1 | Freccia dei diagrammi: la punta compare subito, la linea si disegna dopo | estetica | La punta è un elemento separato che segue la punta della linea durante il disegno |
| 2 | Sottotitoli che «ballano» | estetica | (a) la parola corrente era in grassetto: cambiava la larghezza e faceva riflettere il testo → solo sfondo e colore; (b) evidenziazione che si spegneva negli spazi tra le parole → resta sull'ultima parola iniziata; (c) `audio.currentTime` a scatti → orologio interpolato e monotono; (d) frasi lunghe su 4 righe → spezzate in blocchi da ≤ 14 parole |
| 3 | Formule fuori slide, oggetti sovrapposti | 4 giri di rifacimento | Adattamento automatico: ogni oggetto si riduce per stare nella sua colonna, il palco si riduce se l'altezza non basta; i passi non ancora mostrati riservano lo spazio (niente salti) |
| 4 | Formule dette male («fi 1», barre del modulo ignorate) e soluzioni a mano | attenzione dell'agente | Parlato esteso: modulo, norma, prodotto scalare, sommatorie e integrali con estremi, vettori, greche, esponenti negativi, derivate |
| 5 | Figure SVG scritte a mano (vettori, costellazioni, forme d'onda) | **la voce di costo più alta dopo il parlato** | `plot` esteso: più curve, curve parametriche e polari, segmenti, cerchi, campi vettoriali, asse y e proporzioni libere, funzioni a tratti (`step rect tri sinc sgn min max`) |
| 6 | Nessun grafico 3D | assente | Blocco `surf`: superficie `z=f(x,y)`, curve e vettori 3D, punti, rotazione lenta opzionale |
| 7 | Nomi di nodo di una sola parola negli schemi | etichette storte | `id[Testo lungo]` per i riquadri, `id(Σ)` per i cerchi |
| 8 | Durata non prevedibile: 21 min scritti, 15 chiesti | riscrittura | `durata: 15` nell'intestazione; `dprof estimate` stima prima della voce; la build avvisa se si sfora |
| 9 | Slide troppo piene scoperte solo guardando | screenshot a ripetizione | Avviso statico nel lint + `dprof check` (Edge headless) che misura ogni slide e stampa solo i problemi |
| 10 | `pdftotext` illeggibile sulle formule | pagine buttate | `ingest` segnala le pagine con glifi illeggibili e suggerisce `--png` (pdftoppm) |

## Scelte di progetto (e rinunce)

- **Niente auto-nascondere oggetti**: potrebbe togliere ciò che si commenta dopo. Il lint suggerisce `{-nome}`.
- **Nessuna libreria 3D**: proiezione ortografica ruotabile + algoritmo del pittore in JS puro, testabile in Node.
- **Una sola grammatica di espressioni** per Python (validazione) e JS (calcolo); test di parità sugli esempi.
- **Nessuna modifica al formato `.dp` esistente**: ogni novità è un'aggiunta; le lezioni già scritte restano valide.
- **Fuori scopo**: export MP4/pptx, matematica simbolica, mesh 3D arbitrarie.

## Grammatica nuova (riassunto)

```
@g = plot sin(t) t:[0,6.28] y:[-2,2] equal  c2~cos(t) A=(1,0) v:(0,0)->(1,1) s:(0,0)--(2,1) o:circle(0,0,1)
@p = plot polar:1+cos(t) t:[0,6.28]
@c = plot param:(cos(t),sin(t)) t:[0,6.28] x:[-1.5,1.5] y:[-1.5,1.5] equal
@f = plot campo:(-y,x) x:[-2,2] y:[-2,2]
@s = surf sin(x)*cos(y) x:[-3,3] y:[-3,3] vista:35,-60 ruota  P=(1,1,0.5) v:(0,0,0)->(1,1,1) h~(cos(t),sin(t),t/4) t:[0,12]
@d = diagram tx[Trasmettitore] -> ch(+) -> rx[Ricevitore]
```
