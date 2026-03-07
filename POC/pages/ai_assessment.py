import streamlit as st
import os
import uuid
import json
from datetime import datetime

# ─── Color indicators (emoji badges — no custom HTML) ─────────────────────────
_CATEGORY_ICON = {
    "operational":   "🟡",
    "regulatory":    "🔴",
    "financial":     "🟢",
    "reputational":  "🟣",
}
_CTRL_TYPE_ICON = {
    "preventive":  "🔵",
    "detective":   "🟠",
    "corrective":  "🟢",
}

def _cat_icon(val: str) -> str:
    return _CATEGORY_ICON.get((val or "").lower(), "⚪")

def _ctrl_icon(val: str) -> str:
    return _CTRL_TYPE_ICON.get((val or "").lower(), "⚪")


def show():
    user = st.session_state["user"]
    if user["role"] not in ("Admin", "UACEF"):
        st.error("Accesso non autorizzato.")
        st.stop()

    st.title("AI Procedure Assessment")
    st.markdown("Carica un documento PDF di processo per identificare automaticamente rischi e controlli.")

    uploaded = st.file_uploader(
        "Trascina qui il documento PDF oppure clicca per selezionarlo",
        type=["pdf"],
        key="ai_assessment_pdf",
    )

    if uploaded is not None:
        if st.button("Analizza con AI", type="primary", use_container_width=True):
            _run_analysis(uploaded)

    result = st.session_state.get("ai_assessment_result")
    if result:
        _render_results(result)


def _run_analysis(uploaded_file):
    from services.process_analysis_service import extract_markdown_from_pdf, analyze_process_document

    tmp_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads", "tmp")
    os.makedirs(tmp_dir, exist_ok=True)
    tmp_path = os.path.join(tmp_dir, f"{uuid.uuid4().hex}_{uploaded_file.name}")

    log = st.empty()
    progress = st.progress(0)

    def log_step(msg, pct):
        log.info(msg)
        progress.progress(pct)

    try:
        log_step(f"Salvataggio file temporaneo: {uploaded_file.name} ({uploaded_file.size // 1024} KB)...", 5)
        with open(tmp_path, "wb") as f:
            f.write(uploaded_file.getbuffer())

        log_step("Avvio estrazione testo con Docling (conversione PDF → Markdown)...", 20)
        markdown = extract_markdown_from_pdf(tmp_path)
        word_count = len(markdown.split())
        log_step(f"Testo estratto: ~{word_count} parole. Invio al modello AI per l'analisi...", 60)

        result = analyze_process_document(markdown)

        risks_n = len(result.get("risks", []))
        controls_n = len(result.get("controls", []))
        gaps_n = len(result.get("gaps", []))
        log_step(
            f"Analisi completata: {risks_n} rischi, {controls_n} controlli, {gaps_n} gap identificati.",
            100,
        )

        st.session_state["ai_assessment_result"] = result
        st.session_state["ai_assessment_filename"] = uploaded_file.name
        st.rerun()

    except Exception as e:
        log.empty()
        progress.empty()
        st.error(f"Errore durante l'analisi: {e}")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def _render_ctrl_risk_tree(result):
    try:
        import plotly.graph_objects as go
    except ImportError:
        st.warning("Plotly non disponibile per la visualizzazione.")
        return

    controls = result.get("controls", [])
    risks    = result.get("risks", [])

    if not controls:
        st.info("Nessun controllo disponibile per la visualizzazione.")
        return

    # Collect all risk IDs referenced by controls, preserving order
    risk_by_id = {r.get("id", ""): r for r in risks}
    seen, ordered_risk_ids = set(), []
    for r in risks:
        rid = r.get("id", "")
        if rid and rid not in seen:
            seen.add(rid)
            ordered_risk_ids.append(rid)
    for ctrl in controls:
        for rid in ctrl.get("linked_risk_ids", []):
            if rid and rid not in seen:
                seen.add(rid)
                ordered_risk_ids.append(rid)

    n_ctrl = len(controls)
    n_risk = len(ordered_risk_ids)

    if n_risk == 0:
        st.info("Nessun rischio collegato trovato.")
        return

    ctrl_pos = {c.get("id", ""): i for i, c in enumerate(controls)}
    risk_pos = {rid: i for i, rid in enumerate(ordered_risk_ids)}

    def cx(cid):
        return ctrl_pos[cid] / max(n_ctrl - 1, 1) if n_ctrl > 1 else 0.5

    def rx(rid):
        return risk_pos[rid] / max(n_risk - 1, 1) if n_risk > 1 else 0.5

    CTRL_NODE_COLOR = {
        "preventive": "#1565C0",
        "detective":  "#BF360C",
        "corrective": "#2E7D32",
    }
    RISK_NODE_COLOR = {
        "operational":  "#F57F17",
        "regulatory":   "#C62828",
        "financial":    "#1B5E20",
        "reputational": "#6A1B9A",
    }

    def hex_rgba(hex_col, alpha):
        h = hex_col.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return f"rgba({r},{g},{b},{alpha})"

    # ── Selection state ─────────────────────────────────────────────────────
    selected_ctrl = st.session_state.get("ctrl_risk_selected")
    if selected_ctrl:
        sel_data = next((c for c in controls if c.get("id") == selected_ctrl), None)
        connected_risks = set(sel_data.get("linked_risk_ids", [])) if sel_data else set()
    else:
        sel_data = None
        connected_risks = None  # None = all visible

    fig = go.Figure()

    # ── Edges: dim first, bright on top ────────────────────────────────────
    dim_ex, dim_ey, bright_ex, bright_ey = [], [], [], []
    for ctrl in controls:
        cid = ctrl.get("id", "")
        if cid not in ctrl_pos:
            continue
        is_relevant = (selected_ctrl is None or selected_ctrl == cid)
        for rid in ctrl.get("linked_risk_ids", []):
            if rid not in risk_pos:
                continue
            if is_relevant:
                bright_ex += [cx(cid), rx(rid), None]
                bright_ey += [1, 0, None]
            else:
                dim_ex += [cx(cid), rx(rid), None]
                dim_ey += [1, 0, None]

    if dim_ex:
        fig.add_trace(go.Scatter(
            x=dim_ex, y=dim_ey, mode="lines",
            line=dict(color="rgba(176,190,197,0.2)", width=1),
            hoverinfo="none", showlegend=False,
        ))
    if bright_ex:
        fig.add_trace(go.Scatter(
            x=bright_ex, y=bright_ey, mode="lines",
            line=dict(color="#78909C", width=2),
            hoverinfo="none", showlegend=False,
        ))

    # ── Control nodes ───────────────────────────────────────────────────────
    cx_v, cy_v, c_text, c_colors, c_tcolors, c_hover, c_cd = [], [], [], [], [], [], []
    for ctrl in controls:
        cid = ctrl.get("id", "")
        if cid not in ctrl_pos:
            continue
        base = CTRL_NODE_COLOR.get((ctrl.get("control_type") or "").lower(), "#546E7A")
        dimmed = selected_ctrl is not None and selected_ctrl != cid
        color = hex_rgba(base, 0.18 if dimmed else 1.0)
        desc = ctrl.get("description", "")
        desc_s = (desc[:160] + "…") if len(desc) > 160 else desc
        cx_v.append(cx(cid))
        cy_v.append(1)
        c_text.append(cid)
        c_colors.append(color)
        c_tcolors.append(f"rgba(255,255,255,{'0.25' if dimmed else '1'})")
        c_cd.append([cid, "control"])
        c_hover.append(
            f"<b>{cid}</b><br>{desc_s}<br>"
            f"<i>Tipo: {ctrl.get('control_type', '—')}</i><br>"
            f"<i>Owner: {ctrl.get('owner', '—')}</i><br>"
            f"<i>Rischi: {', '.join(ctrl.get('linked_risk_ids', [])) or '—'}</i>"
        )

    fig.add_trace(go.Scatter(
        x=cx_v, y=cy_v, mode="markers+text",
        marker=dict(size=38, color=c_colors, symbol="square",
                    line=dict(color="#ECEFF1", width=2)),
        text=c_text, textposition="middle center",
        textfont=dict(color=c_tcolors, size=11),
        hovertext=c_hover, hoverinfo="text",
        customdata=c_cd, name="Controlli",
    ))

    # ── Risk nodes ──────────────────────────────────────────────────────────
    rx_v, ry_v, r_text, r_colors, r_tcolors, r_hover, r_cd = [], [], [], [], [], [], []
    for rid in ordered_risk_ids:
        r = risk_by_id.get(rid, {})
        base = RISK_NODE_COLOR.get((r.get("category") or "").lower(), "#546E7A")
        dimmed = connected_risks is not None and rid not in connected_risks
        color = hex_rgba(base, 0.18 if dimmed else 1.0)
        desc = r.get("description", "")
        desc_s = (desc[:160] + "…") if len(desc) > 160 else (desc or "—")
        rx_v.append(rx(rid))
        ry_v.append(0)
        r_text.append(rid)
        r_colors.append(color)
        r_tcolors.append(f"rgba(255,255,255,{'0.25' if dimmed else '1'})")
        r_cd.append([rid, "risk"])
        r_hover.append(
            f"<b>{rid}</b><br>{desc_s}<br>"
            f"<i>Categoria: {r.get('category', '—')}</i><br>"
            f"<i>Fase: {r.get('process_phase', '—')}</i>"
        )

    fig.add_trace(go.Scatter(
        x=rx_v, y=ry_v, mode="markers+text",
        marker=dict(size=38, color=r_colors, symbol="circle",
                    line=dict(color="#ECEFF1", width=2)),
        text=r_text, textposition="middle center",
        textfont=dict(color=r_tcolors, size=11),
        hovertext=r_hover, hoverinfo="text",
        customdata=r_cd, name="Rischi",
    ))

    fig.update_layout(
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False, range=[-0.12, 1.12]),
        yaxis=dict(
            tickvals=[0, 1],
            ticktext=["<b>Rischi</b>", "<b>Controlli</b>"],
            range=[-0.45, 1.45],
            showgrid=False, zeroline=False,
            tickfont=dict(size=14, color="#37474F"),
        ),
        plot_bgcolor="#F5F7FA",
        paper_bgcolor="#F5F7FA",
        font_color="#37474F",
        height=420,
        margin=dict(l=80, r=40, t=50, b=40),
        hovermode="closest",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        clickmode="event+select",
    )

    # ── Render + click handling ─────────────────────────────────────────────
    event = st.plotly_chart(
        fig, on_select="rerun", key="ctrl_risk_chart", use_container_width=True,
    )
    try:
        pts = event.selection.points if (event and hasattr(event, "selection")) else []
        if pts:
            pt = pts[0]
            cd = getattr(pt, "customdata", None)
            if cd and len(cd) >= 2 and cd[1] == "control":
                new_sel = cd[0]
                # clicking the already-selected control deselects it
                if new_sel == st.session_state.get("ctrl_risk_selected"):
                    st.session_state.pop("ctrl_risk_selected", None)
                else:
                    st.session_state["ctrl_risk_selected"] = new_sel
                st.rerun()
    except Exception:
        pass

    # ── Selection info bar + reset ──────────────────────────────────────────
    if selected_ctrl and sel_data:
        col_info, col_btn = st.columns([5, 1])
        col_info.info(
            f"Selezionato **{selected_ctrl}** · "
            f"{len(connected_risks)} rischi collegati: "
            f"{', '.join(sorted(connected_risks)) or '—'}  ·  "
            f"Clicca di nuovo sul nodo per deselezionare."
        )
        if col_btn.button("✕ Reset", key="reset_ctrl_sel"):
            st.session_state.pop("ctrl_risk_selected", None)
            st.rerun()
    else:
        st.caption(
            "Clicca su un Controllo per evidenziare i rischi collegati · "
            "Clicca di nuovo per deselezionare · "
            "□ Controlli · ○ Rischi · "
            "🔵 Preventive · 🟠 Detective · 🟢 Corrective  |  "
            "🟡 Operational · 🔴 Regulatory · 🟢 Financial · 🟣 Reputational · "
            "Passa il cursore per la descrizione completa."
        )


def _render_results(result):
    filename = st.session_state.get("ai_assessment_filename", "")
    st.markdown("---")
    st.markdown(f"#### Risultati analisi: `{filename}`")

    col_r, col_c = st.columns(2)

    with col_r:
        risks = result.get("risks", [])
        st.markdown(f"#### Rischi identificati ({len(risks)})")
        for risk in risks:
            with st.container(border=True):
                label = risk.get("id", "")
                desc = risk.get("description", "")
                cat = risk.get("category", "")
                icon = _cat_icon(cat)
                st.markdown(f"{icon} **{label}** — {desc}" if label else f"{icon} {desc}")
                cols = st.columns(2)
                if cat:
                    cols[0].caption(f"Categoria: {icon} {cat}")
                if risk.get("process_phase"):
                    cols[1].caption(f"Fase: {risk['process_phase']}")
                if risk.get("likelihood_driver"):
                    st.caption(f"Driver: {risk['likelihood_driver']}")

    with col_c:
        controls = result.get("controls", [])
        st.markdown(f"#### Controlli ({len(controls)})")
        for ctrl in controls:
            with st.container(border=True):
                label = ctrl.get("id", "")
                desc = ctrl.get("description", "")
                ctype = ctrl.get("control_type", "")
                icon = _ctrl_icon(ctype)
                st.markdown(f"{icon} **{label}** — {desc}" if label else f"{icon} {desc}")
                cols = st.columns(2)
                if ctype:
                    cols[0].caption(f"Tipo: {icon} {ctype}")
                if ctrl.get("owner"):
                    cols[1].caption(f"Owner: {ctrl['owner']}")
                if ctrl.get("linked_risk_ids"):
                    st.caption(f"Rischi collegati: {', '.join(ctrl['linked_risk_ids'])}")

    gaps = result.get("gaps", [])
    if gaps:
        st.markdown(f"#### Gap rischio-controllo ({len(gaps)})")
        for gap in gaps:
            with st.container(border=True):
                st.markdown(f"**{gap.get('risk_id', '')}** — {gap.get('explanation', '')}")

    st.markdown("---")
    tree_visible = st.session_state.get("show_ctrl_risk_tree", False)
    btn_label = "▲ Nascondi mappa Controlli → Rischi" if tree_visible else "🌐 Genera mappa Controlli → Rischi"
    if st.button(btn_label, use_container_width=True, type="secondary"):
        st.session_state["show_ctrl_risk_tree"] = not tree_visible
        st.rerun()

    if tree_visible:
        _render_ctrl_risk_tree(result)

    st.markdown("---")
    if st.button("Nuova analisi", use_container_width=True):
        st.session_state.pop("ai_assessment_result", None)
        st.session_state.pop("ai_assessment_filename", None)
        st.session_state.pop("show_ctrl_risk_tree", None)
        st.session_state.pop("ctrl_risk_selected", None)
        st.rerun()
