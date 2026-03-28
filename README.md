# electricity_cost_audit_v1

Research-oriented multi-agent electricity bill audit prototype.

This project focuses on one concrete audit path: take a structured electricity bill, match applicable policies, assemble deterministic rules, run the audit workflow, escalate complex findings to agent-style reasoning nodes, and persist the full execution history.

It is intentionally positioned as a prototype for agent workflow design and rule-driven audit research, not as a production-grade billing system.

## What the project does

Current capabilities:

1. Two audit entry paths:
   - standardized bill JSON -> audit workflow
   - structured Excel file -> parser -> standardized bill -> audit workflow
2. Database-driven rule loading:
   - base rules
   - temporal / policy-sensitive rules
   - event-driven rules
3. Workflow-based audit orchestration with role-oriented nodes:
   - policy matching
   - rule loading
   - rule compilation
   - deterministic rule execution
   - triage
   - anomaly reasoning
   - evidence collection
   - report generation
4. Full execution persistence:
   - audit request record
   - audit run record
   - step-by-step workflow trace
   - rule hit results
   - business findings
   - parser jobs
5. Reliability support:
   - transaction retry
   - deadlock / lock-wait retry

## Current audit workflow

Main workflow:

```text
standardized bill
  -> ingest
  -> load_base_rules
  -> load_policy_candidates
  -> load_temporal_rules
  -> compile_rule_set
  -> run_rule_checks
  -> triage
  -> review_gate
  -> anomaly_reasoner? 
  -> evidence_agent?
  -> report
```

Parser workflow:

```text
Excel / PDF
  -> detect document type
  -> choose extractor
  -> raw extraction result
  -> normalize to standardized schema
  -> schema + business validation
  -> parser job persistence
  -> optional audit execution
```

## Rule system

The rule engine now prefers database-backed configuration instead of reading directly from the local JSON file.

Current demo rule library:

- 8 base rules
- 3 temporal / policy demo rules
- 1 event rule

Covered example categories:

- bill total and line-item consistency
- TOU subtotal consistency
- outstanding amount consistency
- two-part billing mode checks
- max-demand-over-contract
- power factor threshold
- settlement mode vs. market status consistency
- meter data quality
- policy branch mismatch after a given effective date
- active reduce-capacity / suspend event conflict

Rule source behavior:

1. `rule_definitions` stores the reusable rule definition.
2. `policy_rule_bindings` decides where and when the rule applies.
3. The JSON demo library is used as a seed / fallback source, not the preferred runtime source.

## Agent-style decomposition

This repository uses role-oriented workflow nodes rather than a fully autonomous general agent.

Current role split:

- `rule_identifier_agent`: match applicable policies
- `anomaly_reasoner_agent`: turn abnormal rule hits into issue hypotheses
- `evidence_agent`: attach policy and evidence references
- `report_agent`: build the final audit report

The core design idea is:

- deterministic checks stay in code and rules
- complex explanation and evidence synthesis are delegated to agent-style nodes

## Persistence model

The project persists both outcome and process, not just the final result.

Main persisted objects:

- audit request / task
- audit run
- audit run step
- parser job
- rule check result
- audit finding
- policy version
- rule definition
- policy-rule binding

This allows the prototype to answer:

- what was audited
- which policies were matched
- which rules were executed
- which step failed
- why the bill was flagged
- whether agent review or human review was required

## Demo input and output

Sample standardized bill:

- file: `examples/standardized_bill_sample.json`
- scenario:
  - Zhejiang industrial / commercial user
  - grid-agent purchase
  - two-part billing
  - max demand above contract
  - low average power factor
  - active reduce-capacity event

Typical output shape:

```json
{
  "overall_result": "need_agent_review",
  "risk_level": "high",
  "needs_human_review": true,
  "applied_policy_set": [
    "zj_grid_tou_2025_v2",
    "national_two_part_basic_2016_1583"
  ],
  "failed_or_warning_rules": [
    "MAX_DEMAND_OVER_CONTRACT",
    "POWER_FACTOR_THRESHOLD",
    "ACTIVE_REDUCE_CAPACITY_EVENT_CONFLICT"
  ]
}
```

Important note:

- current outputs are already structured and partly quantifiable at the rule level
- financial impact estimation is still incomplete for most findings
- most demo data is scenario-driven mock data built around rule validation

## Repository layout

- `app/`: FastAPI app, config, DB setup, startup sync
- `models/`: SQLAlchemy models
- `schemas/`: request / response schemas and standardized bill schema
- `parser/`: document parsing contracts, registry, extractors, normalizers, validators
- `rules/`: deterministic rule engine and rule compilation
- `nodes/`: workflow nodes
- `graph/`: workflow state and orchestration
- `services/`: application services and rule-library sync
- `examples/`: sample standardized bill and demo rule library
- `docs/`: refactor blueprint and rule-library notes
- `scripts/`: smoke tests and demo regressions
- `sql/`: bootstrap SQL
- `frontend/` + `static/`: lightweight demo UI

## Environment

Read from project root `.env`:

```env
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=123456
ELECTRICITY_AUDIT_MYSQL_DATABASE=electricity_cost_audit_v1
MYSQL_ECHO=false
ELECTRICITY_AUDIT_UPLOAD_DIR=E:/summer_development_internship/agent/my_rag_project/electricity_cost_audit_v1/uploads
ELECTRICITY_AUDIT_OCR_PROVIDER=
ELECTRICITY_AUDIT_OCR_ENDPOINT=
ELECTRICITY_AUDIT_OCR_API_KEY=
```

## Install

Run from the parent directory of this repository:

```powershell
pip install -r electricity_cost_audit_v1/requirements.txt
```

## Start the service

Run from the parent directory of this repository:

```powershell
uvicorn electricity_cost_audit_v1.app.main:app --reload
```

Persistent local startup:

```powershell
powershell -ExecutionPolicy Bypass -File electricity_cost_audit_v1/scripts/start_web.ps1
```

Stop it with:

```powershell
powershell -ExecutionPolicy Bypass -File electricity_cost_audit_v1/scripts/stop_web.ps1
```

Frontend entry:

- `GET /`

## API overview

- `GET /health`
- `GET /api/v1/demo/standardized-bill`
- `POST /api/v1/demo/init-policies`
- `POST /api/v1/policies`
- `POST /api/v1/audit/standardized-bill`
- `POST /api/v1/parser/parse`
- `POST /api/v1/audit/from-file`

## Demo scripts

Standardized JSON audit:

```powershell
python -m electricity_cost_audit_v1.scripts.smoke_test
```

Parser + audit from generated Excel:

```powershell
python -m electricity_cost_audit_v1.scripts.parser_smoke_test
```

Rule regression demo cases:

```powershell
python -m electricity_cost_audit_v1.scripts.demo_rule_cases_test
```

Current regression scenarios:

- pass case
- amount mismatch case
- max-demand agent-review case

## Current limitations

- Structured Excel is the strongest parser path; PDF support is still baseline-level.
- OCR interface is reserved, but no production OCR provider is enabled.
- Demo policy coverage is intentionally selective and not meant to represent full real-world regulation coverage.
- Agent nodes are role-oriented workflow units, not a fully autonomous planning agent system.
- Most estimated amount impacts are not yet fully computed.
- Parser fallback mode still uses permissive default values in some paths.

## Roadmap

1. Add stronger parser confidence control and manual correction flow.
2. Add richer finding-level amount impact estimation.
3. Add structured evidence items instead of simple evidence references.
4. Add replay and comparison views for multiple audit runs of the same case.
5. Add optional online policy retrieval and controlled temporal-rule refresh workflow.
