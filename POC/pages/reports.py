import streamlit as st
import pandas as pd
from data.ma_analysis_data import (
    RISKS, CONTROLS, GAPS, REGULATORY,
    RISK_BY_ID, GAP_RISKS, CAT_COLOR, CAT_BG, TYPE_COLOR,
)


def show():
    user = st.session_state["user"]
    if user["role"] not in ("UACEF", "Admin"):
        st.error("Accesso non autorizzato.")
        st.stop()

    st.title("📊 Report")

    tab4, tab5, tab6, tab7, tab8 = st.tabs([
        "📊 Dashboard M&A",
        "⚠️ Risk Register",
        "🛡️ Controls",
        "🔍 Gaps",
        "📋 Regulatory",
    ])

    with tab4:
        _ma_overview()
    with tab5:
        _ma_risk_register()
    with tab6:
        _ma_controls()
    with tab7:
        _ma_gaps()
    with tab8:
        _ma_regulatory()


# ── M&A Analysis tabs ─────────────────────────────────────────────────────────

def _badge(label: str, color: str, bg: str) -> str:
    return (
        f'<span style="background:{bg};color:{color};padding:2px 8px;'
        f'border-radius:12px;font-size:11px;font-weight:600;'
        f'white-space:nowrap;margin:2px 2px;">{label}</span>'
    )


def _risk_badge(risk_id: str) -> str:
    r = RISK_BY_ID.get(risk_id)
    if not r:
        return _badge(risk_id, "#374151", "#F3F4F6")
    return _badge(risk_id, CAT_COLOR[r["cat"]], CAT_BG[r["cat"]])


def _controls_for_risk(risk_id: str):
    return [c for c in CONTROLS if risk_id in c["risks"]]


def _gaps_for_risk(risk_id: str):
    return [g for g in GAPS if risk_id in g["risk_ids"]]


def _ma_overview():
    import plotly.express as px

    st.markdown(
        '<div style="background:linear-gradient(135deg,#1E3A5F 0%,#2D5A8E 100%);'
        'color:#fff;padding:16px 20px;border-radius:10px;margin-bottom:20px;">'
        '<div style="font-size:10px;opacity:.7;letter-spacing:1px;text-transform:uppercase;">'
        'Ferrovie dello Stato Italiane SpA · GR_LG_P_n.46_v.02</div>'
        '<div style="font-size:18px;font-weight:700;margin:4px 0 2px;">M&A Risk &amp; Control Analysis</div>'
        '<div style="font-size:12px;opacity:.8;">Administration, Finance &amp; Control / M&A Process · COSO + ISO 31000:2018 · v2</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Risks", 27, help="27 rischi identificati")
    c2.metric("Total Controls", 33, help="Preventive: 30 · Detective: 3")
    c3.metric("Control Gaps", 8, help="Priority remediation areas")
    c4.metric("Unmitigated Risks", 8, help="Require immediate action")

    st.divider()

    col_left, col_right = st.columns(2)

    with col_left:
        cat_counts = {}
        for r in RISKS:
            cat_counts[r["cat"]] = cat_counts.get(r["cat"], 0) + 1

        st.markdown("**Risks by Category**")
        for cat, n in cat_counts.items():
            pct = n / 27
            col_a, col_b = st.columns([3, 1])
            col_a.markdown(
                f'<span style="color:{CAT_COLOR[cat]};font-weight:600;font-size:13px;">{cat}</span>',
                unsafe_allow_html=True,
            )
            col_b.markdown(
                f'<span style="font-size:12px;color:#374151;">{n} / 27</span>',
                unsafe_allow_html=True,
            )
            st.progress(pct)

    with col_right:
        type_counts = {}
        for c in CONTROLS:
            type_counts[c["type"]] = type_counts.get(c["type"], 0) + 1

        st.markdown("**Controls by Type**")
        for ctype, n in type_counts.items():
            pct = n / 33
            col_a, col_b = st.columns([3, 1])
            col_a.markdown(
                f'<span style="color:{TYPE_COLOR[ctype]};font-weight:600;font-size:13px;">{ctype}</span>',
                unsafe_allow_html=True,
            )
            col_b.markdown(
                f'<span style="font-size:12px;color:#374151;">{n} / 33</span>',
                unsafe_allow_html=True,
            )
            st.progress(pct)

    st.divider()

    phases = [
        "Origination",
        "Feasibility Analysis",
        "Gate 1 / Gate 2",
        "Due Diligence / Gate 2",
        "Signing / Closing",
        "Monitoring",
    ]
    phase_counts = []
    for ph in phases:
        count = sum(
            1 for r in RISKS
            if r["phase"] == "All phases"
            or ph in r["phase"]
            or r["phase"].startswith(ph.split(" ")[0])
        )
        phase_counts.append(count)

    df_phase = pd.DataFrame({"Phase": phases, "Risks": phase_counts})
    fig = px.bar(
        df_phase, x="Phase", y="Risks",
        title="Risks Along Process Phases",
        color_discrete_sequence=["#1E3A5F"],
        text="Risks",
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(
        plot_bgcolor="white",
        yaxis_title="# Risks",
        xaxis_title="",
        margin=dict(t=40, b=0),
        height=320,
    )
    st.plotly_chart(fig, use_container_width=True)


def _ma_risk_register():
    st.subheader("Risk Register — 27 Identified Risks")

    col1, col2, col3 = st.columns([2, 2, 1])
    with col1:
        cat_filter = st.multiselect(
            "Category",
            options=["Operational", "Regulatory", "Financial", "Reputational"],
            default=[],
            key="rr_cat",
        )
    with col2:
        phases = sorted({r["phase"] for r in RISKS})
        phase_filter = st.multiselect("Process Phase", options=phases, default=[], key="rr_phase")
    with col3:
        gaps_only = st.checkbox("Gaps only", key="rr_gaps")

    search = st.text_input("Search description / regulatory", key="rr_search", placeholder="es. antitrust, GDPR...")

    filtered = RISKS
    if cat_filter:
        filtered = [r for r in filtered if r["cat"] in cat_filter]
    if phase_filter:
        filtered = [r for r in filtered if r["phase"] in phase_filter]
    if gaps_only:
        filtered = [r for r in filtered if r["id"] in GAP_RISKS]
    if search:
        s = search.lower()
        filtered = [r for r in filtered if s in r["desc"].lower() or s in r["reg"].lower()]

    st.caption(f"{len(filtered)} risk{'s' if len(filtered) != 1 else ''} shown")

    for r in filtered:
        gap_label = " ⚠️ GAP" if r["id"] in GAP_RISKS else ""
        ctrl_list = _controls_for_risk(r["id"])
        n_ctrl = len(ctrl_list)

        with st.expander(
            f"**{r['id']}** — {r['cat']} · {r['phase']}{gap_label}  ·  {n_ctrl} control{'s' if n_ctrl != 1 else ''}",
            expanded=False,
        ):
            badges_html = (
                _badge(r["cat"], CAT_COLOR[r["cat"]], CAT_BG[r["cat"]])
                + "&nbsp;"
                + _badge("📍 " + r["phase"], "#374151", "#F3F4F6")
            )
            if r["id"] in GAP_RISKS:
                badges_html += "&nbsp;" + _badge("⚠ GAP", "#fff", "#EF4444")
            st.markdown(badges_html, unsafe_allow_html=True)

            st.markdown("**Description**")
            st.write(r["desc"])

            st.markdown("**Regulatory Framework**")
            if r["reg"] == "N/A":
                st.markdown("*N/A — Operational risk*")
            else:
                st.markdown(
                    f'<span style="color:#1E3A5F;font-size:13px;">{r["reg"]}</span>',
                    unsafe_allow_html=True,
                )

            if ctrl_list:
                st.markdown("**Mitigating Controls**")
                ctrl_html = " ".join(
                    _badge(
                        f"{c['id']} — {c['type']}",
                        TYPE_COLOR[c["type"]],
                        "#F9FAFB",
                    )
                    for c in ctrl_list
                )
                st.markdown(ctrl_html, unsafe_allow_html=True)
                st.markdown("")
                for c in ctrl_list:
                    st.caption(f"**{c['id']}**: {c['desc']}")

            gap_list = _gaps_for_risk(r["id"])
            if gap_list:
                st.markdown("**⚠️ Associated Gaps**")
                for g in gap_list:
                    st.warning(f"**{g['id']}**: {g['title']}")

    df_export = pd.DataFrame([
        {
            "Risk ID": r["id"],
            "Category": r["cat"],
            "Phase": r["phase"],
            "Description": r["desc"],
            "Regulatory Framework": r["reg"],
            "Has Gap": r["id"] in GAP_RISKS,
            "Controls Count": len(_controls_for_risk(r["id"])),
        }
        for r in filtered
    ])
    st.download_button(
        "⬇️ Scarica CSV",
        df_export.to_csv(index=False).encode("utf-8"),
        "risk_register.csv",
        "text/csv",
    )


def _ma_controls():
    import plotly.express as px

    st.subheader("Control Activities — 33 Controls")

    covered_risks = {rid for c in CONTROLS for rid in c["risks"]}
    coverage_pct = len(covered_risks) / 27 * 100
    col_m1, col_m2, col_m3 = st.columns(3)
    col_m1.metric("Total Controls", 33)
    col_m2.metric("Risks Covered", f"{len(covered_risks)} / 27")
    col_m3.metric("Coverage", f"{coverage_pct:.0f}%")

    st.divider()

    col1, col2, col3 = st.columns(3)
    type_filter = col1.multiselect("Type", ["Preventive", "Detective", "Corrective"], default=[], key="ctrl_type")
    risk_filter = col2.selectbox("Linked to Risk", ["All"] + [r["id"] for r in RISKS], key="ctrl_risk")
    search = col3.text_input("Search description", key="ctrl_search", placeholder="es. Clean Team, WACC...")

    filtered = CONTROLS
    if type_filter:
        filtered = [c for c in filtered if c["type"] in type_filter]
    if risk_filter != "All":
        filtered = [c for c in filtered if risk_filter in c["risks"]]
    if search:
        s = search.lower()
        filtered = [c for c in filtered if s in c["desc"].lower()]

    st.caption(f"{len(filtered)} control{'s' if len(filtered) != 1 else ''} shown")

    type_counts = {}
    for c in CONTROLS:
        type_counts[c["type"]] = type_counts.get(c["type"], 0) + 1
    df_types = pd.DataFrame({"Type": list(type_counts.keys()), "Count": list(type_counts.values())})
    fig = px.bar(
        df_types, x="Type", y="Count",
        color="Type",
        color_discrete_map=TYPE_COLOR,
        title="Controls by Type",
        text="Count",
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(showlegend=False, plot_bgcolor="white", height=260, margin=dict(t=40, b=0))
    st.plotly_chart(fig, use_container_width=True)

    cols = st.columns(3)
    for i, c in enumerate(filtered):
        with cols[i % 3]:
            risk_badges = " ".join(_risk_badge(rid) for rid in c["risks"])
            st.markdown(
                f'<div style="background:#fff;border-radius:10px;padding:14px 16px;'
                f'box-shadow:0 1px 3px rgba(0,0,0,.08);'
                f'border-top:3px solid {TYPE_COLOR[c["type"]]};margin-bottom:12px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">'
                f'<span style="font-weight:800;color:#1E3A5F;font-size:14px;">{c["id"]}</span>'
                f'&nbsp;{_badge(c["type"], TYPE_COLOR[c["type"]], "#F9FAFB")}'
                f'</div>'
                f'<div style="font-size:12px;color:#374151;line-height:1.5;margin-bottom:10px;">{c["desc"]}</div>'
                f'<div style="margin-top:6px;">{risk_badges}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    df_export = pd.DataFrame([
        {
            "Control ID": c["id"],
            "Type": c["type"],
            "Description": c["desc"],
            "Linked Risks": ", ".join(c["risks"]),
        }
        for c in filtered
    ])
    st.download_button(
        "⬇️ Scarica CSV",
        df_export.to_csv(index=False).encode("utf-8"),
        "controls.csv",
        "text/csv",
    )


def _ma_gaps():
    import plotly.express as px

    st.subheader("Risk-Control Gaps — Priority Areas")

    st.warning(
        "**8 control gaps identified** — these represent priority areas where the procedure "
        "should be strengthened. 8 risks remain inadequately mitigated."
    )

    col1, col2 = st.columns(2)
    cat_filter = col1.multiselect(
        "Category", ["Operational", "Regulatory", "Financial", "Reputational"],
        default=[], key="gap_cat",
    )
    search = col2.text_input("Search", key="gap_search", placeholder="es. GDPR, funding, antitrust...")

    filtered = GAPS
    if cat_filter:
        filtered = [
            g for g in filtered
            if any(RISK_BY_ID[rid]["cat"] in cat_filter for rid in g["risk_ids"])
        ]
    if search:
        s = search.lower()
        filtered = [
            g for g in filtered
            if s in g["title"].lower() or s in g["desc"].lower() or s in g["rec"].lower()
        ]

    st.caption(f"{len(filtered)} gap{'s' if len(filtered) != 1 else ''} shown")

    gap_phases = []
    for g in GAPS:
        for rid in g["risk_ids"]:
            r = RISK_BY_ID.get(rid)
            if r:
                gap_phases.append(r["phase"])
    phase_counts = {}
    for ph in gap_phases:
        phase_counts[ph] = phase_counts.get(ph, 0) + 1
    df_ph = pd.DataFrame({"Phase": list(phase_counts.keys()), "Gaps": list(phase_counts.values())})
    fig = px.bar(df_ph, x="Phase", y="Gaps", color_discrete_sequence=["#EF4444"],
                 title="Gaps by Process Phase", text="Gaps")
    fig.update_traces(textposition="outside")
    fig.update_layout(showlegend=False, plot_bgcolor="white", height=240,
                      margin=dict(t=40, b=0), xaxis_title="")
    st.plotly_chart(fig, use_container_width=True)

    for g in filtered:
        risk_badges = " ".join(_risk_badge(rid) for rid in g["risk_ids"])
        cat_of_risks = ", ".join({RISK_BY_ID[rid]["cat"] for rid in g["risk_ids"] if rid in RISK_BY_ID})

        with st.expander(f"**{g['id']}** — {g['title']}", expanded=False):
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">'
                f'<span style="font-weight:800;color:#EF4444;font-size:13px;">{g["id"]}</span>'
                f'&nbsp;{risk_badges}'
                f'&nbsp;{_badge(cat_of_risks, "#374151", "#F3F4F6")}'
                f'</div>',
                unsafe_allow_html=True,
            )
            st.markdown("**Gap Description**")
            st.write(g["desc"])

            st.markdown(
                '<div style="background:#F0FDF4;border:1px solid #86EFAC;border-radius:8px;'
                'padding:12px 14px;margin-top:8px;">'
                '<div style="font-size:11px;font-weight:700;color:#166534;margin-bottom:4px;">✅ RECOMMENDED ACTION</div>'
                f'<div style="font-size:13px;color:#14532D;line-height:1.5;">{g["rec"]}</div>'
                '</div>',
                unsafe_allow_html=True,
            )

    df_export = pd.DataFrame([
        {
            "Gap ID": g["id"],
            "Risk ID(s)": ", ".join(g["risk_ids"]),
            "Title": g["title"],
            "Gap Description": g["desc"],
            "Recommended Action": g["rec"],
        }
        for g in filtered
    ])
    st.download_button(
        "⬇️ Scarica CSV",
        df_export.to_csv(index=False).encode("utf-8"),
        "gaps.csv",
        "text/csv",
    )


def _ma_regulatory():
    import plotly.express as px

    st.subheader("Regulatory Framework Reference Guide")

    search = st.text_input("Search reference / scope", key="reg_search", placeholder="es. GDPR, 231, antitrust...")

    all_refs = []
    for grp in REGULATORY:
        for item in grp["items"]:
            all_refs.append({"ref": item["ref"], "n_risks": len(item["risks"])})
    df_refs = pd.DataFrame(all_refs).sort_values("n_risks", ascending=True).tail(10)
    fig = px.bar(
        df_refs, x="n_risks", y="ref", orientation="h",
        color_discrete_sequence=["#1E3A5F"],
        title="Top Frameworks by Number of Linked Risks",
        text="n_risks",
    )
    fig.update_traces(textposition="outside")
    fig.update_layout(
        plot_bgcolor="white", height=360,
        margin=dict(t=40, b=0, l=10),
        xaxis_title="# Risks", yaxis_title="",
    )
    st.plotly_chart(fig, use_container_width=True)

    st.divider()

    for grp in REGULATORY:
        items = grp["items"]
        if search:
            s = search.lower()
            items = [i for i in items if s in i["ref"].lower() or s in i["scope"].lower()]
        if not items:
            continue

        st.markdown(
            f'<h4 style="color:#1E3A5F;border-bottom:2px solid #E5E7EB;padding-bottom:6px;">'
            f'{grp["group"]}</h4>',
            unsafe_allow_html=True,
        )

        for item in items:
            risk_badges = " ".join(_risk_badge(rid) for rid in item["risks"])
            st.markdown(
                f'<div style="background:#fff;border-radius:8px;padding:12px 16px;'
                f'box-shadow:0 1px 3px rgba(0,0,0,.07);margin-bottom:8px;'
                f'display:flex;gap:16px;align-items:flex-start;">'
                f'<div style="flex:1;">'
                f'<div style="font-weight:700;font-size:13px;color:#1E3A5F;margin-bottom:3px;">{item["ref"]}</div>'
                f'<div style="font-size:12px;color:#6B7280;">{item["scope"]}</div>'
                f'</div>'
                f'<div style="display:flex;gap:4px;flex-wrap:wrap;justify-content:flex-end;">'
                f'{risk_badges}'
                f'</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    rows = [
        {
            "Group": grp["group"],
            "Reference": item["ref"],
            "Scope": item["scope"],
            "Linked Risks": ", ".join(item["risks"]),
            "N° Risks": len(item["risks"]),
        }
        for grp in REGULATORY
        for item in grp["items"]
    ]
    st.download_button(
        "⬇️ Scarica CSV",
        pd.DataFrame(rows).to_csv(index=False).encode("utf-8"),
        "regulatory.csv",
        "text/csv",
    )