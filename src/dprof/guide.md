# dprof — guida per agenti (leggi tutto, è corta)

Tu scrivi **solo contenuto** in `lesson.dp`. `dprof build` genera voce, tempi, layout, animazioni e player.
Mai scrivere secondi, coordinate, colori, CSS.

## Flusso
1. `dprof ingest <pdf|txt>` → indice (poi `--pages 12-14` per leggere solo ciò che serve).
   Se avvisa «formule illeggibili» (o la pagina è piena di formule): `--png 24` salva la pagina come immagine
   piccola, **guardala** invece di fidarti del testo.
2. Chiedi all'utente **cosa lo confonde**. `dprof outline` → scaletta di ~10 righe, falla approvare.
3. Scrivi `lesson.dp` (con `durata: 15` se l'utente ha un tempo in mente). `dprof estimate lesson.dp` → durata
   stimata (±10%) **prima** di sintetizzare: correggi la lunghezza subito. Poi `dprof build lesson.dp`.
4. `dprof check` (browser senza interfaccia) elenca solo le slide troppo piene/sovrapposte/con formule rotte:
   non serve guardare screenshot. Correggi **solo** ciò che segnala (la cache audio riusa le frasi invariate).
   Se proprio devi vedere una slide: `dprof shot --at 135 --out s.png` (secondi).
5. L'utente guarda con `dprof preview` e ti dice quale slide non gli torna.

## Forma dello script
```
lezione: Dalla secante alla tangente      # intestazione (facoltativa: lingua, voce, previsione: off, velocita: +10%, durata: 15 = minuti obiettivo)

# Titolo slide                             # ogni # = una slide = un capitolo
@g = plot x^2/4  x:[-1,5]  A=(1) B=(3)  secante:A-B     # oggetti: si dichiarano, non si posizionano
@d = def "Rapporto incrementale" $\frac{f(x+h)-f(x)}{h}$

Partiamo da {g.A}questo punto, e prendiamo {g.B}un secondo punto.   # parlato
La secante {g.secante}ha pendenza $\frac{f(x+h)-f(x)}{h}${d}.
? Cosa succede a $h$ quando B arriva su A? = tende a zero          # prova a prevedere (facoltativa)
```
- Una riga di testo = parlato. Riga vuota = pausa più lunga. Una frase ogni ~15-25 parole.
- **`{nome}` subito prima della parola** su cui deve comparire/evidenziarsi l'oggetto. Un oggetto non ancora
  visibile compare; già visibile, si evidenzia. `{nome.parte}` evidenzia una parte. `{-nome}` lo toglie.
- Nel parlato scrivi la formula **una volta** come `$latex$`: viene letta in italiano ("x al quadrato").
  Se la lettura è sbagliata: `$x^2|x al quadrato$`. Parole difficili: `pronuncia.txt` accanto allo script (`Taylor = Tèilor`).
- Max 3 oggetti visibili insieme; nomi oggetto unici in tutta la lezione; un oggetto si usa nella sua scena.
- **Slide piena?** Appena un oggetto è spiegato, toglilo con `{-nome}` prima di mostrare il successivo
  (`{-pr}{bs}Da qui…`). Il player rimpicciolisce da solo, ma sotto ~65% si legge male: `dprof check` lo segnala.
  Formule lunghe: accorciale o spezzale (una `proof` con formule larghe si impagina da sola formula sopra, motivo sotto).

## Oggetti
| tipo | scrittura | riferimenti |
|---|---|---|
| `def` | `@d = def "Termine" $latex$ testo facoltativo` | `{d}` |
| `formula` | `@f = formula $E = \part{m}{m}\part{c}{c^2}$ \| m: massa; c: velocità della luce` | `{f}` poi `{f.m}` `{f.c}` (evidenzia la parte e mostra la legenda) |
| `proof` | `@p = proof "Titolo"` + righe rientrate `LaTeX \| motivazione` | ogni `{p}` rivela il passo dopo; `{p.3}` salta al 3° |
| `plot` | vedi sotto | `{g.P}` mostra il punto; `{g.retta}`; `{g.Q->P}` **sposta** Q fino a P (anima) |
| `surf` | grafico 3D, vedi sotto | `{w.P}`, `{w.v}` |
| `diagram` | `@s = diagram tx[Trasmettitore] -> ch(+) -> rx[Ricevitore]` (altre righe rientrate: `A -> D`) | `{s.tx}` evidenzia; `{s.tx->ch}` disegna la freccia |
| `compare` | `@c = compare "X" \| "Y"` + righe rientrate `voce \| a \| b` | ogni `{c}` rivela la riga dopo |
| `punti` | `@l = punti "Titolo"` + righe rientrate `- testo` | ogni `{l}` rivela il punto dopo |
| `figura` | SVG libero rientrato (**evitalo**: costa molti token; per vettori/cerchi/campi usa `plot`) | `{fig.id}` evidenzia l'elemento con quell'id |

**`plot`** — `@g = plot MODO  x:[a,b]  y:[c,d]  equal  xl:tempo  yl:ampiezza  ...elementi...` (le `_` nelle etichette diventano spazi)
- Modi: `sin(x)` (y=f(x); variabile `x`) · `param:(cos(t),sin(t)) t:[0,6.28]` · `polar:1+cos(t) t:[0,6.28]` (r(t), antenne) ·
  `campo:(-y,x) x:[-2,2] y:[-2,2]` (campo vettoriale a frecce) · `none` (solo elementi).
- Dominio: `t:[a,b]` per param/polar, `x:[a,b]` altrimenti; `equal` = stessa scala su x e y (cerchi tondi).
- Elementi (ognuno ha un nome = `{g.nome}`): curve extra `c2~cos(t)` · punti `P=(x)` o `P=(x,y)` ·
  vettori `v:(0,0)->(1,2)` · segmenti `s:(0,0)--(2,1)` · cerchi `o:circle(cx,cy,r)` · `retta:P-Q` secante · `tg:P` tangente ·
  `area:a..b` · `as:y=0` asintoto. Nome che inizia con `_` = niente etichetta.
- Funzioni: `+ - * / ^ ( )`, `sin cos tan asin acos atan sinh cosh tanh exp ln log10 log2 sqrt abs sgn floor min max atan2`,
  segnali `step rect tri sinc`, `pi e`, moltiplicazione implicita (`2x`). `sinc(x)=sin(πx)/(πx)`, `rect` = finestra [-½,½], `tri` = triangolo [-1,1].

**`surf`** — `@w = surf sin(x)*cos(y) x:[-3,3] y:[-3,3] [z:[a,b]] vista:32,-55 ruota` (elevazione, azimut; `ruota` = gira piano piano).
`surf none …` per soli elementi 3D. Elementi: punti `P=(x,y,z)`, vettori `v:(0,0,0)->(1,1,1)`, curve `E~(t,0,sin(t)) t:[0,6.28]`
(es. onda piana: `E~(t,0,sin(t)) H~(t,sin(t),0) k:(0,0,0)->(6.28,0,0)`).

**`diagram`** — `id[Etichetta lunga]` = riquadro, `id(+)` = cerchio (sommatore/mixer); senza parentesi l'etichetta è l'id.

Errori nelle espressioni sono segnalati al build con la posizione. Un `proof` che non nomini mai nel parlato viene narrato da solo con le sue motivazioni: scrivi bene le motivazioni.
Nei testi di oggetti puoi usare `$...$`.

Etichetta facoltativa per la linea del tempo: `@g = plot x^2 x:[0,3] // Grafico: la parabola` (altrimenti il nome è generico, es. «Grafico»).

## Telecomunicazioni e campi (sintassi pronta)
- Fasore/esponenziale complesso: `plot param:(cos(t),sin(t)) t:[0,6.28] equal  _o:circle(0,0,1)  a:(0,0)->(0.8,0.6)  b:(0,0)--(0.8,0)`.
- Segnali e spettri: `plot rect(t)*cos(2*pi*4*t) t:[-1,1]`, `sinc(t)`, `tri(t)`; più curve con `g2~…`.
- Costellazioni/spazio dei segnali: punti `P=(1,1)` e vettori `v:(0,0)->(1,1)` in un `plot none x:[-2,2] y:[-2,2] equal`.
- Diagrammi d'antenna: `plot polar:abs(cos(2*t)) t:[0,6.28] equal`. Campi: `plot campo:(x,y) …` (sorgente) o `(-y,x)` (rotante).
- Onde: curve 3D in `surf none` (E e H perpendicolari, `k` lungo la propagazione). Catene (TX→canale→RX): `diagram`.
- Formule: Σ, ∫, derivate parziali, ∇·, ∇×, \|x\|, ⟨a,b⟩, x*, dB, GHz, lettere greche, \vec/\hat sono lette in italiano
  correttamente; leggi comunque le frasi tipo «sommatoria per k da 1 a J» nel report se hai dubbi, e usa `$…|come si legge$` per i casi strani.

## Come insegnare bene (il tool non lo fa per te)
- Prima i **prerequisiti** che servono, ciascuno al momento in cui serve (una `def` subito prima del passaggio che la usa).
- Due concetti che si confondono → `compare` con un esempio numerico concreto.
- Un'idea per slide. Mostra il ragionamento: a ogni passaggio di una `proof` dì *perché*, non solo *cosa*.
- Una `? domanda = risposta` prima di un risultato non ovvio; se l'utente non le vuole: `previsione: off`.

## Errori comuni
- `oggetto «x» non dichiarato in questa scena` → `@x = ...` va nella stessa slide (stessa `#`).
- `«g» non ha «Z»` → il nome della parte non esiste (punto/retta/id).
- `oggetto «x» mai mostrato` → nessun `{x}` nel parlato.
- Avviso `parola non trovata nei tempi` → l'effetto parte a inizio frase: sposta il `{...}` su una parola più semplice.
- `Durata fuori obiettivo` → taglia/aggiungi la percentuale indicata di parlato (non cambiare la velocità per rimediare).
- `slide «…» troppo piena` (build) / `riduzione automatica` (check) → `{-nome}` sugli oggetti già spiegati, o spezza la slide.
- Sintesi fallita → serve la rete (Edge TTS); rilancia, riparte dalla cache.
