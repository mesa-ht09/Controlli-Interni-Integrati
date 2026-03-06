# Specifiche: Gap Survey — Piano di Mitigazione con AI Assistant

**Modulo:** `pages/gaps.py`
**Progetto:** PROCOMP GRC (POC Streamlit + Python + SQLite)
**Fonte prototipo:** `gap-survey.tsx`
**Ruoli interessati:** UACEF, Admin, ControlOwner

---

## 1. Contesto e obiettivo

Il prototipo `gap-survey.tsx` introduce una vista dedicata alla compilazione del **piano di mitigazione** per i gap aperti, arricchita da un **AI Assistant** (Claude API) che genera una bozza del piano in prosa formale a partire dal contesto del gap.

La funzionalità deve essere integrata nell'applicazione Streamlit esistente come nuova tab nella pagina `pages/gaps.py`, rispettando architettura, schema DB e convenzioni di codice già presenti nel POC.

---

## 2. Modifiche allo schema del database

### 2.1 Tabella `gaps` — nuovi campi

Aggiungere due colonne alla tabella esistente:

```sql
ALTER TABLE gaps ADD COLUMN mitigation_plan      TEXT;
ALTER TABLE gaps ADD COLUMN mitigation_deadline  TEXT;
```

**Semantica:**
- `mitigation_plan`: testo libero in prosa, max ~800 caratteri, rappresenta il piano di mitigazione compilato dal UACEF (manualmente o via Copilot).
- `mitigation_deadline`: data ISO 8601 (`YYYY-MM-DD`) entro cui il piano deve essere attuato.

> **Nota:** I campi vengono aggiunti alla tabella `gaps` (non a `mitigation_actions`) perché rappresentano un piano di sintesi a livello di gap, distinto dalle azioni strutturate già presenti in `mitigation_actions`.

### 2.2 Script di migrazione

Creare o aggiornare `db/migrations/001_add_mitigation_plan.sql`:

```sql
PRAGMA foreign_keys = ON;
ALTER TABLE gaps ADD COLUMN mitigation_plan     TEXT;
ALTER TABLE gaps ADD COLUMN mitigation_deadline TEXT;
```

La funzione `init_db()` in `db/database.py` deve eseguire le migrazioni in ordine al primo avvio se i campi non esistono (verificare con `PRAGMA table_info(gaps)`).

---

## 3. Mapping dei campi: prototipo → DB

| Campo prototipo   | Fonte DB                                                                 | Note                                                   |
|-------------------|--------------------------------------------------------------------------|--------------------------------------------------------|
| `campagna`        | `campaigns.name`                                                         | via `campaign_controls.campaign_id`                    |
| `rischio`         | `risks.name`                                                             | via `controls.risk_id → risks.id`                      |
| `controllo`       | `controls.name`                                                          | via `campaign_controls.control_id`                     |
| `frequenza`       | `controls.frequency`                                                     | valori: Daily, Weekly, Decade, Monthly, Quarterly, SemiAnnual, Annual |
| `efficacy`        | `control_validations.efficacy_rating`                                    | vedere mapping label §3.1                              |
| `noteUACEF`       | `control_validations.final_notes`                                        | campo read-only nella vista                            |
| `piano`           | `gaps.mitigation_plan`                                                   | nuovo campo                                            |
| `deadline`        | `gaps.mitigation_deadline`                                               | nuovo campo                                            |

### 3.1 Mapping etichette `efficacy_rating` → italiano

| Valore DB               | Etichetta visualizzata      | Colore badge   |
|-------------------------|-----------------------------|----------------|
| `Ineffective`           | Non efficace                | rosso          |
| `PartiallyIneffective`  | Parzialmente inefficace     | ambra/arancio  |
| `InProgress`            | In corso                    | blu            |
| `PartiallyEffective`    | Parzialmente efficace       | verde chiaro   |
| `Effective`             | Efficace                    | verde          |
| `NotApplicable`         | Non applicabile             | grigio         |
| `NULL` / non presente   | Non valutato                | grigio         |

---

## 4. Query principale della vista

La query deve recuperare un record per ogni gap che soddisfi le seguenti condizioni:

- `gaps.is_deleted = 0`
- il `campaign_control` associato è in stato `Validating` o `Closed`
- esiste una `control_validations` con `final_notes` non nullo (il UACEF ha espresso un giudizio)

```sql
SELECT
    g.id                        AS gap_id,
    g.title                     AS gap_title,
    g.mitigation_plan,
    g.mitigation_deadline,
    camp.name                   AS campagna,
    r.name                      AS rischio,
    c.name                      AS controllo,
    c.frequency                 AS frequenza,
    cv.efficacy_rating,
    cv.final_notes              AS note_uacef
FROM gaps g
JOIN campaign_controls cc   ON cc.id = g.campaign_control_id
JOIN campaigns camp         ON camp.id = cc.campaign_id
JOIN controls c             ON c.id = cc.control_id
LEFT JOIN risks r           ON r.id = c.risk_id
LEFT JOIN control_validations cv ON cv.campaign_control_id = cc.id
WHERE g.is_deleted = 0
  AND cc.status IN ('Validating', 'Closed')
ORDER BY camp.name, c.code, g.opened_at DESC
```

---

## 5. Struttura UI nella pagina `pages/gaps.py`

Aggiungere una nuova tab alla funzione `show()`:

```text
tab1: Lista Gap
tab2: Piano di Mitigazione
```

La tab 2 è accessibile ai ruoli: `UACEF`, `Admin`.

> **Nota:** Le tab "Apri Gap" e "Azioni di Mitigazione" sono state rimosse dall'interfaccia nella versione implementata.

### 5.1 Header / Barra di progresso

In cima alla tab visualizzare:
- Numero di gap con piano compilato su totale (`N/M`)
- Barra di avanzamento lineare (percentuale completamento)

Esempio di calcolo:
```python
compilati = sum(1 for r in rows if r["mitigation_plan"])
pct = round(compilati / len(rows) * 100) if rows else 0
```

### 5.2 Filtri

Sopra la lista di gap esporre due controlli:
- **Campo testo** — cerca in `campagna`, `rischio`, `controllo` (case-insensitive, filtro lato Python dopo il fetchall)
- **Selectbox campagna** — valori unici da `campagna`; opzione default "Tutte"

### 5.3 Lista gap — accordion per ogni riga

Ogni gap viene rappresentato come un **expander** Streamlit (`st.expander`).

Titolo dell'expander:
```
[<badge efficacy>] <campagna> · <controllo> · <frequenza>   [• piano OK / vuoto]
```

All'interno dell'expander, layout a due colonne (`st.columns(2)`):

#### Colonna sinistra — Note UACEF (read-only)

- Sottotitolo: "Note UACEF"
- Corpo: testo `note_uacef` in un `st.info()` o in un box con stile corsivo
- Badge `efficacy_rating` (etichetta italiana, colore corrispondente — usare `st.markdown` con HTML inline o `st.badge` se disponibile)
- Testo secondario: frequenza del controllo

#### Colonna destra — Piano di Mitigazione

- Sottotitolo: "Piano di Mitigazione"
- `st.text_area` per il testo del piano (`mitigation_plan`), `height=160`
- `st.date_input` per la `mitigation_deadline`
- Pulsante "Salva piano" — chiama `_save_mitigation_plan(gap_id, piano, deadline, user)`
- Pulsante "AI Assistant" — apre la sezione AI Assistant inline sotto il form (§6)

---

## 6. Integrazione AI Assistant

### 6.1 Funzionamento

L'AI Assistant chiama l'API Anthropic (`/v1/messages`) per generare una bozza del piano di mitigazione. L'interazione si svolge in un dialogo multi-turno, permettendo all'utente di raffinare la bozza prima di salvarla.

### 6.2 Implementazione in Streamlit

L'AI Assistant è implementato come **sezione inline** che appare sotto il form del piano quando l'utente clicca il pulsante "AI Assistant". La visibilità è controllata da `st.session_state[f"copilot_open_{gap_id}"]`.

La funzione `_render_copilot_section(row, label)` viene chiamata condizionalmente alla fine di `_render_gap_row`:

```python
if st.session_state.get(f"copilot_open_{gap_id}"):
    _render_copilot_section(row, label)
```

### 6.3 Gestione stato chat

Usare `st.session_state` per mantenere la cronologia messaggi per ogni gap:

```python
# Chiave univoca per gap
chat_key = f"copilot_chat_{row['gap_id']}"
if chat_key not in st.session_state:
    st.session_state[chat_key] = []   # lista di {"role": str, "content": str}
```

### 6.4 System prompt

```
Sei un assistente GRC per istituzioni finanziarie regolamentate (L.262, L.272, CSRD, EU Taxonomy).
Genera piani di mitigazione in italiano formale, in prosa continua, senza elenchi puntati, max 800 caratteri.
Il piano deve indicare: azioni concrete da intraprendere, processi da attivare, verifiche di chiusura attese.
Rispondi sempre e solo con il testo del piano. Niente intestazioni, disclaimer o firme.
Nei turni successivi puoi raffinare il piano su richiesta dell'utente, mantenendo sempre il formato prosa e il limite di caratteri.
```

### 6.5 Primo messaggio (auto-generato all'apertura del dialog)

```python
def build_first_prompt(row: dict) -> str:
    return (
        f"Genera un piano di mitigazione per la seguente carenza:\n"
        f"Controllo: {row['controllo']} | Frequenza: {row['frequenza']} | Campagna: {row['campagna']}\n"
        f"Rischio: {row['rischio']}\n"
        f"Valutazione efficacia: {row['efficacy_label']}\n"
        f"Note UACEF: {row['note_uacef']}"
    )
```

Se la lista messaggi per quel gap è vuota all'apertura, inviare automaticamente il primo prompt e mostrare la risposta.

### 6.6 Chiamata API

```python
import anthropic

def call_claude(messages: list[dict], system: str) -> str:
    client = anthropic.Anthropic()  # legge ANTHROPIC_API_KEY da env
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1000,
        system=system,
        messages=messages,
    )
    return response.content[0].text
```

La API key deve essere letta da variabile d'ambiente `ANTHROPIC_API_KEY`. Non deve mai essere hardcoded.

### 6.7 Gestione errori

Se la chiamata API fallisce, l'eccezione viene salvata in `st.session_state[f"copilot_error_{gap_id}"]` e mostrata con `st.error(...)` al render successivo. La sezione espone un pulsante "Riprova" (che pulisce il flag e ritenta) e un pulsante "Annulla".

L'errore non blocca l'applicazione: il messaggio non viene aggiunto alla cronologia e il form del piano rimane modificabile.

### 6.8 Azzeramento dell'input dopo invio

Streamlit non permette di modificare la chiave di session state di un widget già istanziato nello stesso run. Per azzerare il campo di testo dopo il click su "Invia" si usa un **flag di clear**:

```python
# Nel button handler "Invia":
st.session_state[f"copilot_input_clear_{gap_id}"] = True
st.rerun()

# Prima di istanziare st.text_input:
if st.session_state.pop(f"copilot_input_clear_{gap_id}", False):
    st.session_state[f"copilot_input_{gap_id}"] = ""
```

### 6.9 Azioni nella sezione AI Assistant

- **Text input** per il messaggio di raffinamento (placeholder: "Raffina il piano… (es. 'Rendi più specifico il secondo punto')")
- **Pulsante "Invia"** — aggiunge il messaggio utente e ottiene la nuova risposta
- **Pulsante "Salva nel piano →"** — chiude la sezione e inserisce l'ultimo messaggio `assistant` nel `st.text_area` del piano (tramite `st.session_state[f"copilot_draft_{gap_id}"]`)
- **Pulsante "Annulla"** — chiude la sezione senza modifiche

### 6.9 Dipendenza da aggiungere a `requirements.txt`

```
anthropic>=0.27
```

---

## 7. Funzione di salvataggio

```python
def _save_mitigation_plan(gap_id: int, plan: str, deadline: str | None, user: dict):
    execute(
        """UPDATE gaps
           SET mitigation_plan=?, mitigation_deadline=?, updated_at=?, updated_by=?
           WHERE id=?""",
        (plan.strip() or None, deadline or None,
         datetime.now().isoformat(), user["id"], gap_id),
    )
    audit_log("gaps", gap_id, "UPDATE", user["id"],
              new_value={"mitigation_plan": plan[:80] + "..." if len(plan) > 80 else plan,
                         "mitigation_deadline": deadline})
```

Il salvataggio deve essere seguito da `st.rerun()` per aggiornare il badge di avanzamento.

---

## 8. Controlli di accesso

| Azione                              | Ruoli abilitati          |
|-------------------------------------|--------------------------|
| Visualizzare la tab                 | UACEF, Admin             |
| Leggere note UACEF e efficacy       | UACEF, Admin             |
| Compilare/modificare il piano       | UACEF, Admin             |
| Usare l'AI Assistant                | UACEF, Admin             |
| Salvare piano e deadline            | UACEF, Admin             |

---

## 9. Variabili d'ambiente richieste

| Variabile           | Descrizione                              | Obbligatoria |
|---------------------|------------------------------------------|--------------|
| `ANTHROPIC_API_KEY` | API key Anthropic per l'AI Assistant     | Sì           |
| `UPLOAD_DIR`        | Directory upload allegati (già presente) | No           |

---

## 10. File da modificare / creare

| File                                      | Tipo modifica          | Descrizione                                         |
|-------------------------------------------|------------------------|-----------------------------------------------------|
| `db/schema.sql`                           | Modifica               | Aggiungere i due nuovi campi a `gaps`               |
| `db/migrations/001_add_mitigation_plan.sql` | Creazione            | Script ALTER TABLE per DB già esistenti             |
| `db/database.py`                          | Modifica               | Eseguire migrazioni al `init_db()` se non applicate |
| `pages/gaps.py`                           | Modifica               | Aggiungere tab4 con tutta la logica descritta       |
| `requirements.txt`                        | Modifica               | Aggiungere `anthropic>=0.27`                        |

---

## 11. Comportamenti edge-case

- **Nessun gap disponibile:** mostrare `st.info("Nessun gap con validazione disponibile.")`.
- **Note UACEF assenti** (`final_notes IS NULL`): mostrare il testo "Nessuna nota UACEF disponibile" in corsivo.
- **Rischio non presente** (`risks.name IS NULL`): visualizzare "—".
- **Piano già compilato:** il `text_area` viene pre-popolato con il valore esistente; il salvataggio sovrascrive.
- **AI Assistant aperto su più gap contemporaneamente:** la cronologia messaggi è isolata per `gap_id` (`copilot_chat_{gap_id}`), non si mescola tra gap diversi.
- **Azzeramento input dopo invio:** usare il pattern flag `copilot_input_clear_{gap_id}` (§6.8) per evitare `StreamlitAPIException` su widget già istanziati.

---

## 12. Comportamento atteso end-to-end

1. L'utente UACEF naviga alla pagina Gap > tab "Piano di Mitigazione".
2. Vede la barra di avanzamento e la lista dei gap filtrabili.
3. Espande un gap: a sinistra legge le note UACEF e il rating di efficacia; a destra trova il text area del piano vuoto.
4. Clicca "AI Assistant": si apre la sezione inline con la bozza generata automaticamente da Claude.
5. Raffina la bozza con uno o più messaggi di follow-up.
6. Clicca "Salva nel piano": la bozza viene copiata nel text area.
7. Imposta la deadline e clicca "Salva piano": il DB viene aggiornato, la barra di avanzamento si aggiorna.
8. Il dot di stato (verde = compilato, grigio = mancante) nella lista gap riflette il nuovo stato.
