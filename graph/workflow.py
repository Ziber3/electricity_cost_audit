from __future__ import annotations

from sqlalchemy.orm import Session

from electricity_cost_audit_v1.graph.state import AuditState
from electricity_cost_audit_v1.nodes.anomaly_reasoner import anomaly_reasoner_node
from electricity_cost_audit_v1.nodes.compile_rule_set import compile_rule_set_node
from electricity_cost_audit_v1.nodes.evidence_agent import evidence_agent_node
from electricity_cost_audit_v1.nodes.ingest import ingest_node
from electricity_cost_audit_v1.nodes.load_base_rules import load_base_rules_node
from electricity_cost_audit_v1.nodes.load_temporal_rules import load_temporal_rules_node
from electricity_cost_audit_v1.nodes.report import report_node
from electricity_cost_audit_v1.nodes.review_gate import review_gate_node
from electricity_cost_audit_v1.nodes.rule_engine import rule_engine_node
from electricity_cost_audit_v1.nodes.rule_identifier import rule_identifier_node
from electricity_cost_audit_v1.nodes.triage import triage_node

try:
    from langgraph.graph import END, START, StateGraph
except Exception:  # pragma: no cover
    END = "END"
    START = "START"
    StateGraph = None


def _route_after_triage(state: AuditState) -> str:
    if state.get("needs_agent_review", False):
        return "anomaly_reasoner"
    return "report"


def _fallback_result(initial_state: AuditState, *, db: Session) -> AuditState:
    state = ingest_node(initial_state)
    state = load_base_rules_node(state, db=db)
    state = rule_identifier_node(state, db=db)
    state = load_temporal_rules_node(state, db=db)
    state = compile_rule_set_node(state)
    state = rule_engine_node(state, db=db)
    state = triage_node(state)
    state = review_gate_node(state)
    if state.get("needs_agent_review", False):
        state = anomaly_reasoner_node(state)
        state = evidence_agent_node(state)
    state = report_node(state)
    return state


def build_audit_graph(*, db: Session):
    if StateGraph is None:
        return None

    graph = StateGraph(AuditState)
    graph.add_node("ingest", ingest_node)
    graph.add_node("load_base_rules", lambda state: load_base_rules_node(state, db=db))
    graph.add_node("load_policy_candidates", lambda state: rule_identifier_node(state, db=db))
    graph.add_node("load_temporal_rules", lambda state: load_temporal_rules_node(state, db=db))
    graph.add_node("compile_rule_set", compile_rule_set_node)
    graph.add_node("run_rule_checks", lambda state: rule_engine_node(state, db=db))
    graph.add_node("triage", triage_node)
    graph.add_node("review_gate", review_gate_node)
    graph.add_node("anomaly_reasoner", anomaly_reasoner_node)
    graph.add_node("evidence_agent", evidence_agent_node)
    graph.add_node("report", report_node)

    graph.add_edge(START, "ingest")
    graph.add_edge("ingest", "load_base_rules")
    graph.add_edge("load_base_rules", "load_policy_candidates")
    graph.add_edge("load_policy_candidates", "load_temporal_rules")
    graph.add_edge("load_temporal_rules", "compile_rule_set")
    graph.add_edge("compile_rule_set", "run_rule_checks")
    graph.add_edge("run_rule_checks", "triage")
    graph.add_edge("triage", "review_gate")
    graph.add_conditional_edges(
        "review_gate",
        _route_after_triage,
        {
            "anomaly_reasoner": "anomaly_reasoner",
            "report": "report",
        },
    )
    graph.add_edge("anomaly_reasoner", "evidence_agent")
    graph.add_edge("evidence_agent", "report")
    graph.add_edge("report", END)
    return graph.compile()


def run_audit_workflow(initial_state: AuditState, *, db: Session) -> AuditState:
    workflow = build_audit_graph(db=db)
    if workflow is None:
        return _fallback_result(initial_state, db=db)
    return workflow.invoke(initial_state)
