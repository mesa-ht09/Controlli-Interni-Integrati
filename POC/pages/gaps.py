import streamlit as st
import pandas as pd
from datetime import datetime
from db.database import fetchall, fetchone, execute, audit_log


def show():
    user = st.session_state["user"]
    if user["role"] not in ("UACEF", "Admin", "ControlOwner"):
        st.error("Accesso non autorizzato.")
        st.stop()

    st.title("⚡ Gap Management")
    tab1, tab2 = st.tabs(["📋 Lista Gap", "📝 Piano di Mitigazione"])

    with tab1:
        _gap_list(user)
    with tab2:
        if user["role"] in ("UACEF", "Admin"):
            _mitigation_plan_tab(user)
        else:
            st.error("Accesso non autorizzato.")


def _gap_list(user):
    st.subheader("Gap aperti")

    rows = fetchall("""
        SELECT g.id, g.title, g.status, g.opened_at, g.closed_at,
               c.code as ctrl_code, c.name as ctrl_name,
               le.name as le_name, camp.name as camp_name,
               u.full_name as opened_by_name,
               (SELECT COUNT(*) FROM mitigation_actions ma WHERE ma.gap_id=g.id AND ma.is_deleted=0) as action_count
        FROM gaps g
        JOIN campaign_controls cc ON cc.id = g.campaign_control_id
        JOIN controls c ON c.id = cc.control_id
        JOIN legal_entities le ON le.id = cc.legal_entity_id
        JOIN campaigns camp ON camp.id = cc.campaign_id
        LEFT JOIN users u ON u.id = g.opened_by
        WHERE g.is_deleted=0
        ORDER BY g.opened_at DESC
    """)

    if not rows:
        st.info("Nessun gap aperto.")
        return

    df = pd.DataFrame([dict(r) for r in rows])
    st.dataframe(
        df[["id", "camp_name", "le_name", "ctrl_code", "ctrl_name", "title",
            "status", "opened_at", "closed_at", "action_count"]],
        use_container_width=True, hide_index=True,
    )

    # Close gap
    open_gaps = [r for r in rows if r["status"] != "Closed"]
    if open_gaps and user["role"] in ("UACEF", "Admin"):
        st.markdown("---")
        opts = {r["id"]: f"[{r['status']}] {r['title']} — {r['ctrl_code']}" for r in open_gaps}
        gap_sel = st.selectbox("Chiudi gap", list(opts.keys()), format_func=lambda x: opts[x], key="close_gap_sel")
        if st.button("✅ Chiudi gap selezionato"):
            execute(
                "UPDATE gaps SET status='Closed', closed_at=?, closed_by=?, updated_at=?, updated_by=? WHERE id=?",
                (datetime.now().isoformat(), user["id"],
                 datetime.now().isoformat(), user["id"], gap_sel),
            )
            audit_log("gaps", gap_sel, "UPDATE", user["id"], new_value={"status": "Closed"})
            st.success("Gap chiuso.")
            st.rerun()


def _open_gap(user):
    st.subheader("Apri nuovo gap")
    st.info("Un gap può essere aperto solo su un controllo in stato Validating o Closed.")

    eligible_ccs = fetchall("""
        SELECT cc.id,
               c.code as ctrl_code, c.name as ctrl_name,
               le.name as le_name, camp.name as camp_name, cc.status
        FROM campaign_controls cc
        JOIN controls c ON c.id = cc.control_id
        JOIN legal_entities le ON le.id = cc.legal_entity_id
        JOIN campaigns camp ON camp.id = cc.campaign_id
        WHERE cc.status IN ('Validating','Closed')
        ORDER BY camp.name, le.name, c.code
    """)

    if not eligible_ccs:
        st.warning("Nessun controllo in stato Validating o Closed disponibile.")
        return

    opts = {r["id"]: f"{r['ctrl_code']} | {r['le_name']} | {r['camp_name']} [{r['status']}]"
            for r in eligible_ccs}
    with st.form("open_gap"):
        cc_id = st.selectbox("Controllo *", list(opts.keys()), format_func=lambda x: opts[x])
        title = st.text_input("Titolo gap *")
        description = st.text_area("Descrizione")
        if st.form_submit_button("Apri gap"):
            if not title:
                st.error("Il titolo è obbligatorio.")
            else:
                cur = execute(
                    """INSERT INTO gaps
                       (campaign_control_id, title, description, status, opened_by, opened_at, created_by)
                       VALUES (?,?,?,?,?,?,?)""",
                    (cc_id, title.strip(), description.strip() or None,
                     "Open", user["id"], datetime.now().isoformat(), user["id"]),
                )
                audit_log("gaps", cur.lastrowid, "INSERT", user["id"],
                          new_value={"title": title, "campaign_control_id": cc_id})
                st.success(f"Gap aperto: {title}")
                st.rerun()


def _mitigation_actions(user):
    st.subheader("Azioni di mitigazione")

    gaps = fetchall("""
        SELECT g.id, g.title, g.status,
               c.code as ctrl_code, le.name as le_name
        FROM gaps g
        JOIN campaign_controls cc ON cc.id=g.campaign_control_id
        JOIN controls c ON c.id=cc.control_id
        JOIN legal_entities le ON le.id=cc.legal_entity_id
        WHERE g.is_deleted=0
        ORDER BY g.opened_at DESC
    """)

    if not gaps:
        st.info("Nessun gap disponibile.")
        return

    opts = {r["id"]: f"[{r['status']}] {r['title']} — {r['ctrl_code']} | {r['le_name']}" for r in gaps}
    gap_sel = st.selectbox("Gap", list(opts.keys()), format_func=lambda x: opts[x], key="ma_gap_sel")

    actions = fetchall("""
        SELECT ma.*, u.full_name as owner_name
        FROM mitigation_actions ma
        LEFT JOIN users u ON u.id=ma.owner_id
        WHERE ma.gap_id=? AND ma.is_deleted=0
        ORDER BY ma.due_date
    """, (gap_sel,))

    if actions:
        df = pd.DataFrame([dict(r) for r in actions])
        st.dataframe(df[["id", "title", "status", "due_date", "owner_name"]], use_container_width=True, hide_index=True)

        # Update status of existing actions
        act_opts = {r["id"]: f"{r['title']} [{r['status']}]" for r in actions}
        act_sel = st.selectbox("Aggiorna stato azione", list(act_opts.keys()),
                               format_func=lambda x: act_opts[x], key="upd_ma_sel")
        col1, col2 = st.columns(2)
        if col1.button("▶️ InProgress", key="ma_inprog"):
            execute("UPDATE mitigation_actions SET status='InProgress', updated_at=?, updated_by=? WHERE id=?",
                    (datetime.now().isoformat(), user["id"], act_sel))
            st.rerun()
        if col2.button("✅ Closed", key="ma_close"):
            execute("UPDATE mitigation_actions SET status='Closed', closed_at=?, updated_at=?, updated_by=? WHERE id=?",
                    (datetime.now().isoformat(), datetime.now().isoformat(), user["id"], act_sel))
            st.rerun()
    else:
        st.info("Nessuna azione di mitigazione per questo gap.")

    st.markdown("---")
    users_all = fetchall("SELECT id, full_name FROM users WHERE is_deleted=0 ORDER BY full_name")
    user_opts = {r["id"]: r["full_name"] for r in users_all}

    with st.expander("➕ Aggiungi azione di mitigazione"):
        with st.form("add_ma"):
            title = st.text_input("Titolo *")
            description = st.text_area("Descrizione")
            due_date = st.date_input("Scadenza")
            owner_id = st.selectbox("Responsabile", list(user_opts.keys()),
                                    format_func=lambda x: user_opts[x]) if user_opts else None
            if st.form_submit_button("Aggiungi"):
                if not title:
                    st.error("Il titolo è obbligatorio.")
                else:
                    cur = execute(
                        """INSERT INTO mitigation_actions
                           (gap_id, title, description, due_date, owner_id, status, created_by)
                           VALUES (?,?,?,?,?,?,?)""",
                        (gap_sel, title.strip(), description.strip() or None,
                         due_date.isoformat() if due_date else None,
                         owner_id, "Open", user["id"]),
                    )
                    audit_log("mitigation_actions", cur.lastrowid, "INSERT", user["id"],
                              new_value={"gap_id": gap_sel, "title": title})
                    st.success("Azione aggiunta.")
                    st.rerun()


# ── Piano di Mitigazione + AI Copilot ──────────────────────────────────────

_EFFICACY_LABELS = {
    "Effective":            ("Efficace",                "#16a34a"),
    "PartiallyEffective":   ("Parzialmente efficace",   "#65a30d"),
    "PartiallyIneffective": ("Parzialmente inefficace", "#d97706"),
    "Ineffective":          ("Non efficace",            "#dc2626"),
    "InProgress":           ("In corso",                "#2563eb"),
    "NotApplicable":        ("Non applicabile",         "#6b7280"),
}

_FREQ_LABELS = {
    "Daily":      "Giornaliero",
    "Weekly":     "Settimanale",
    "Decade":     "Decadale",
    "Monthly":    "Mensile",
    "Quarterly":  "Trimestrale",
    "SemiAnnual": "Semestrale",
    "Annual":     "Annuale",
}

_COPILOT_SYSTEM = (
    "Sei un assistente GRC per istituzioni finanziarie regolamentate (L.262, L.272, CSRD, EU Taxonomy).\n"
    "Genera piani di mitigazione in italiano formale, in prosa continua, senza elenchi puntati, max 800 caratteri.\n"
    "Il piano deve indicare: azioni concrete da intraprendere, processi da attivare, verifiche di chiusura attese.\n"
    "Rispondi sempre e solo con il testo del piano. Niente intestazioni, disclaimer o firme.\n"
    "Nei turni successivi puoi raffinare il piano su richiesta dell'utente, "
    "mantenendo sempre il formato prosa e il limite di caratteri."
)


def _build_first_prompt(row: dict, efficacy_label: str) -> str:
    freq_ita = _FREQ_LABELS.get(row["frequenza"] or "", row["frequenza"] or "—")
    return (
        f"Genera un piano di mitigazione per la seguente carenza:\n"
        f"Controllo: {row['controllo']} | Frequenza: {freq_ita} | Campagna: {row['campagna']}\n"
        f"Rischio: {row['rischio'] or '—'}\n"
        f"Valutazione efficacia: {efficacy_label}\n"
        f"Note UACEF: {row['note_uacef'] or 'Nessuna nota disponibile'}"
    )


def _call_claude(messages: list) -> str:
    import anthropic
    client = anthropic.Anthropic()
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1000,
        system=_COPILOT_SYSTEM,
        messages=messages,
    )
    return response.content[0].text


def _save_mitigation_plan(gap_id: int, plan: str, deadline, user: dict):
    from datetime import date as date_type
    deadline_str = deadline.isoformat() if isinstance(deadline, date_type) else (deadline or None)
    execute(
        """UPDATE gaps
           SET mitigation_plan=?, mitigation_deadline=?, updated_at=?, updated_by=?
           WHERE id=?""",
        (plan.strip() or None, deadline_str, datetime.now().isoformat(), user["id"], gap_id),
    )
    snippet = plan[:80] + "..." if len(plan) > 80 else plan
    audit_log("gaps", gap_id, "UPDATE", user["id"],
              new_value={"mitigation_plan": snippet, "mitigation_deadline": deadline_str})


def _copilot_generate_if_needed(row: dict, label: str):
    gap_id = row["gap_id"]
    chat_key = f"copilot_chat_{gap_id}"
    error_key = f"copilot_error_{gap_id}"
    if st.session_state.get(chat_key):
        return
    with st.spinner("Generazione in corso…"):
        try:
            msgs = [{"role": "user", "content": _build_first_prompt(row, label)}]
            reply = _call_claude(msgs)
            st.session_state[chat_key] = msgs + [{"role": "assistant", "content": reply}]
            st.session_state.pop(error_key, None)
        except Exception as e:
            st.session_state[error_key] = str(e)


def _render_copilot_section(row: dict, label: str):
    gap_id = row["gap_id"]
    chat_key = f"copilot_chat_{gap_id}"
    error_key = f"copilot_error_{gap_id}"
    chat = st.session_state.get(chat_key, [])

    st.markdown("---")
    st.markdown("#### ✨ AI Assistant — Piano di Mitigazione")
    st.caption(f"Controllo: {row['controllo']} · Rischio: {row['rischio'] or '—'}")

    if error_key in st.session_state:
        st.error(f"Errore nella generazione: {st.session_state[error_key]}")
        col_r, col_x = st.columns(2)
        with col_r:
            if st.button("Riprova", key=f"copilot_retry_{gap_id}"):
                st.session_state.pop(error_key, None)
                _copilot_generate_if_needed(row, label)
                st.rerun()
        with col_x:
            if st.button("Annulla", key=f"copilot_close_{gap_id}"):
                st.session_state[f"copilot_open_{gap_id}"] = False
                st.rerun()
        return

    # Show messages; skip the first user message (auto-generated verbose prompt)
    for i, msg in enumerate(chat):
        if msg["role"] == "assistant":
            with st.chat_message("assistant"):
                st.write(msg["content"])
        elif i > 0:
            with st.chat_message("user"):
                st.write(msg["content"])

    input_key = f"copilot_input_{gap_id}"
    if st.session_state.pop(f"copilot_input_clear_{gap_id}", False):
        st.session_state[input_key] = ""

    user_input = st.text_input(
        "Raffina il piano…",
        placeholder="es. 'Rendi più specifico il secondo punto'",
        key=input_key,
        label_visibility="collapsed",
    )

    col_a, col_b, col_c = st.columns(3)
    with col_a:
        if st.button("Invia", key=f"copilot_send_{gap_id}", disabled=not user_input.strip()):
            chat.append({"role": "user", "content": user_input.strip()})
            try:
                reply = _call_claude(chat)
                chat.append({"role": "assistant", "content": reply})
            except Exception as e:
                st.session_state[error_key] = str(e)
            st.session_state[chat_key] = chat
            st.session_state[f"copilot_input_clear_{gap_id}"] = True
            st.rerun()
    with col_b:
        last_assistant = next(
            (m["content"] for m in reversed(chat) if m["role"] == "assistant"), None
        )
        if st.button("Salva nel piano →", key=f"copilot_save_{gap_id}", disabled=not last_assistant):
            st.session_state[f"copilot_draft_{gap_id}"] = last_assistant
            st.session_state[f"copilot_open_{gap_id}"] = False
            st.rerun()
    with col_c:
        if st.button("Annulla", key=f"copilot_close_{gap_id}"):
            st.session_state[f"copilot_open_{gap_id}"] = False
            st.rerun()


def _render_gap_row(row: dict, user: dict):
    from datetime import date as date_type

    gap_id = row["gap_id"]
    rating = row["efficacy_rating"] or ""
    label, color = _EFFICACY_LABELS.get(rating, ("Non valutato", "#6b7280"))
    freq_ita = _FREQ_LABELS.get(row["frequenza"] or "", row["frequenza"] or "—")
    dot = "🟢" if row["mitigation_plan"] else "⚪"

    with st.expander(f"{dot}  {row['campagna']} · {row['controllo']} · {freq_ita}"):
        col_left, col_right = st.columns(2)

        with col_left:
            st.markdown("**Note UACEF**")
            if row["note_uacef"]:
                st.info(row["note_uacef"])
            else:
                st.markdown("*Nessuna nota UACEF disponibile.*")
            if row["rischio"]:
                st.caption(f"Rischio: {row['rischio']}")
            st.markdown(
                f'<span style="background:{color};color:white;padding:2px 10px;'
                f'border-radius:12px;font-size:12px;font-weight:600">{label}</span>'
                f'&nbsp;&nbsp;<span style="color:#6b7280;font-size:12px">{freq_ita}</span>',
                unsafe_allow_html=True,
            )

        with col_right:
            st.markdown("**Piano di Mitigazione**")

            ta_key = f"piano_ta_{gap_id}"
            draft_key = f"copilot_draft_{gap_id}"
            if ta_key not in st.session_state:
                st.session_state[ta_key] = row["mitigation_plan"] or ""
            if draft_key in st.session_state:
                st.session_state[ta_key] = st.session_state.pop(draft_key)

            st.text_area(
                "Testo piano", height=160, key=ta_key,
                placeholder="Scrivi il piano oppure usa AI Assistant per generare una bozza…",
                label_visibility="collapsed",
            )

            deadline_val = None
            if row["mitigation_deadline"]:
                try:
                    deadline_val = date_type.fromisoformat(row["mitigation_deadline"])
                except ValueError:
                    pass
            deadline = st.date_input("Deadline", value=deadline_val, key=f"deadline_{gap_id}")

            col_btn1, col_btn2 = st.columns(2)
            with col_btn1:
                piano_current = st.session_state.get(ta_key, "")
                if st.button("Salva piano", key=f"save_plan_{gap_id}",
                             disabled=not piano_current.strip()):
                    _save_mitigation_plan(gap_id, piano_current, deadline, user)
                    st.success("Piano salvato.")
                    st.rerun()
            with col_btn2:
                if st.button("✨ AI Assistant", key=f"copilot_btn_{gap_id}"):
                    st.session_state[f"copilot_open_{gap_id}"] = True
                    _copilot_generate_if_needed(row, label)
                    st.rerun()

        if st.session_state.get(f"copilot_open_{gap_id}"):
            _render_copilot_section(row, label)


def _mitigation_plan_tab(user: dict):
    rows = fetchall("""
        SELECT
            g.id                AS gap_id,
            g.title             AS gap_title,
            g.mitigation_plan,
            g.mitigation_deadline,
            camp.name           AS campagna,
            r.name              AS rischio,
            c.name              AS controllo,
            c.frequency         AS frequenza,
            cv.efficacy_rating,
            cv.final_notes      AS note_uacef
        FROM gaps g
        JOIN campaign_controls cc   ON cc.id = g.campaign_control_id
        JOIN campaigns camp         ON camp.id = cc.campaign_id
        JOIN controls c             ON c.id = cc.control_id
        LEFT JOIN risks r           ON r.id = c.risk_id
        LEFT JOIN control_validations cv ON cv.campaign_control_id = cc.id
        WHERE g.is_deleted = 0
          AND cc.status IN ('Validating', 'Closed')
        ORDER BY camp.name, c.code, g.opened_at DESC
    """)

    if not rows:
        st.info("Nessun gap con validazione disponibile.")
        return

    rows = [dict(r) for r in rows]

    compilati = sum(1 for r in rows if r["mitigation_plan"])
    pct = compilati / len(rows)
    col_p1, col_p2 = st.columns([5, 1])
    col_p1.progress(pct, text=f"Piani compilati: {compilati}/{len(rows)}")
    col_p2.markdown(f"**{round(pct * 100)}%**")

    st.markdown("---")

    col_f1, col_f2 = st.columns([2, 2])
    search = col_f1.text_input("Cerca…", placeholder="Campagna, rischio, controllo",
                               key="mp_search")
    campagne = ["Tutte"] + sorted(set(r["campagna"] for r in rows))
    filter_camp = col_f2.selectbox("Campagna", campagne, key="mp_filter_camp")

    q = search.lower()
    filtered = [
        r for r in rows
        if (not q
            or q in (r["campagna"] or "").lower()
            or q in (r["rischio"] or "").lower()
            or q in (r["controllo"] or "").lower())
        and (filter_camp == "Tutte" or r["campagna"] == filter_camp)
    ]

    st.caption(f"{len(filtered)} gap")

    if not filtered:
        st.info("Nessun gap trovato.")
        return

    for row in filtered:
        _render_gap_row(row, user)
