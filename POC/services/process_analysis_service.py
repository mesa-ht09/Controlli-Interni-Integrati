import anthropic
import json
from datetime import datetime
from db.database import fetchone, execute, audit_log


def extract_markdown_from_pdf(file_path: str) -> str:
    from docling.document_converter import DocumentConverter
    converter = DocumentConverter()
    result = converter.convert(file_path)
    return result.document.export_to_markdown()


def _build_extraction_prompt(markdown_text: str) -> str:
    return f"""You are an expert in internal controls, risk management, and corporate governance (COSO framework, ISO 31000). You will analyze a process description document and perform a structured risk and control mapping.

## DOCUMENT
<document>
{markdown_text}
</document>

## TASK

Analyze the document above and extract the following:

### 1. RISKS

Identify all risks inherent in this process, categorized as:
- **Operational** – execution failures, process gaps, coordination breakdowns
- **Regulatory/Compliance** – violations of law, regulation, or internal policy (including D.Lgs. 231/2001, antitrust, state aid, data protection)
- **Financial** – incorrect valuation, unauthorized commitments, funding issues
- **Reputational** – integrity failures, conflicts of interest, confidentiality breaches

### 2. CONTROLS

Identify control activities that are **explicitly stated** or **clearly implied** by the document as required to mitigate the identified risks.

### 3. RISK-CONTROL GAPS

Identify any risks for which no adequate control is described or implied in the document. Flag these as unmitigated risks and briefly explain why.

## OUTPUT RULES

- Be exhaustive but precise: only include risks and controls that are grounded in the document content. Do not hallucinate controls not present or implied.
- Use the exact role/function names as they appear in the document.
- If a control mitigates multiple risks, list all linked Risk IDs.
- Respond ONLY with a valid JSON object. No explanations, no markdown fences, no extra text.

{{
  "risks": [
    {{
      "id": "R1",
      "category": "Operational|Regulatory|Financial|Reputational",
      "description": "...",
      "process_phase": "...",
      "likelihood_driver": "..."
    }}
  ],
  "controls": [
    {{
      "id": "C1",
      "control_type": "Preventive|Detective|Corrective",
      "description": "...",
      "linked_risk_ids": ["R1"],
      "owner": "..."
    }}
  ],
  "gaps": [
    {{
      "risk_id": "R1",
      "explanation": "..."
    }}
  ]
}}
"""


def analyze_process_document(markdown_text: str) -> dict:
    client = anthropic.Anthropic()
    prompt = _build_extraction_prompt(markdown_text)
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=16000,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = message.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
    return json.loads(raw)


def run_process_analysis(process_id: int, user_id: int):
    proc = fetchone("SELECT * FROM processes WHERE id=?", (process_id,))
    if not proc or not proc["doc_file_path"]:
        raise ValueError("No PDF uploaded for this process.")

    execute(
        "UPDATE processes SET extraction_status='pending', updated_at=?, updated_by=? WHERE id=?",
        (datetime.now().isoformat(), user_id, process_id),
    )

    try:
        markdown = extract_markdown_from_pdf(proc["doc_file_path"])
        result = analyze_process_document(markdown)

        execute(
            """UPDATE processes
               SET doc_markdown=?, extracted_risks=?, extracted_controls=?, extracted_gaps=?,
                   extraction_status='done', extraction_error=NULL, extracted_at=?,
                   updated_at=?, updated_by=?
               WHERE id=?""",
            (
                markdown,
                json.dumps(result.get("risks", []), ensure_ascii=False),
                json.dumps(result.get("controls", []), ensure_ascii=False),
                json.dumps(result.get("gaps", []), ensure_ascii=False),
                datetime.now().isoformat(),
                datetime.now().isoformat(),
                user_id,
                process_id,
            ),
        )
        audit_log("processes", process_id, "UPDATE", user_id,
                  new_value={"extraction_status": "done",
                             "risks_count": len(result.get("risks", [])),
                             "controls_count": len(result.get("controls", [])),
                             "gaps_count": len(result.get("gaps", []))})
    except Exception as e:
        execute(
            "UPDATE processes SET extraction_status='error', extraction_error=?, updated_at=?, updated_by=? WHERE id=?",
            (str(e), datetime.now().isoformat(), user_id, process_id),
        )
        raise
