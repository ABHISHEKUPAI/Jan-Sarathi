"""LangGraph StateGraph for the Jan Sarathi Grievance Pipeline."""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agents.nodes.approval_gate import approval_gate_node
from app.agents.nodes.boundary import out_of_boundary_agent_node
from app.agents.nodes.conversation import conversation_agent_node
from app.agents.nodes.evidence import cv_evidence_agent_node
from app.agents.nodes.formulation import formulation_node
from app.agents.nodes.gov_intel import gov_intelligence_node
from app.agents.nodes.intent import intent_agent_node
from app.agents.nodes.rag_knowledge import rag_knowledge_agent_node
from app.agents.nodes.submission import submission_agent_node
from app.agents.state import JanSarathiGraphState


def supervisor_router(state: JanSarathiGraphState) -> str:
    """Deterministic routing logic directing the flow across specialist nodes."""
    # -2. If unassessed media bytes are present, route to evidence inspection
    if state.get("raw_media_bytes") and state.get("evidence_status") is None:
        return "cv_evidence_agent"

    # If evidence was inspected and found invalid, halt turn with retake instructions
    if state.get("evidence_status") in (
        "blurry",
        "too_dark",
        "overexposed",
        "low_resolution",
        "invalid_empty",
        "invalid_format",
        "defect_unverified",
    ):
        return END

    # -1. If geography is out of boundary, route to boundary protection node
    if state.get("is_out_of_boundary"):
        return "out_of_boundary_agent"

    # 0. If intent is informational/inquiry, route to RAG knowledge retrieval
    if state.get("intent") == "informational":
        return "rag_knowledge_agent"

    # 1. If fields are missing, invoke the conversation agent to ask follow-up
    if state.get("missing_fields"):
        return "conversation_agent"

    # 1b. Offer optional photo proof before drafting (boosts priority; user may decline)
    if (
        state.get("offer_proof")
        and state.get("intent") not in ("informational", "unsupported")
        and not state.get("has_evidence")
        and not state.get("proof_declined")
        and not state.get("draft_description")
    ):
        return "conversation_agent"

    # 2. If authority is not yet resolved, route to government intelligence
    if not state.get("jurisdiction_resolved"):
        return "gov_intelligence_agent"

    # 3. If draft description has not been formulated, route to formulation agent
    if not state.get("draft_description"):
        return "formulation_agent"

    # 4. If draft exists, route to the Human-In-The-Loop approval gate
    if not state.get("citizen_approved"):
        return "approval_gate"

    # 5. If approved, dispatch to official government gateway
    if not state.get("external_grievance_id"):
        return "submission_agent"

    return END


def create_grievance_graph(checkpointer: MemorySaver | None = None):
    """Build and compile the multi-agent grievance StateGraph."""
    workflow = StateGraph(JanSarathiGraphState)

    # Register Nodes
    workflow.add_node("intent_agent", intent_agent_node)
    workflow.add_node("conversation_agent", conversation_agent_node)
    workflow.add_node("gov_intelligence_agent", gov_intelligence_node)
    workflow.add_node("formulation_agent", formulation_node)
    workflow.add_node("approval_gate", approval_gate_node)
    workflow.add_node("submission_agent", submission_agent_node)
    workflow.add_node("rag_knowledge_agent", rag_knowledge_agent_node)
    workflow.add_node("out_of_boundary_agent", out_of_boundary_agent_node)
    workflow.add_node("cv_evidence_agent", cv_evidence_agent_node)

    # Edges from START to intent
    workflow.add_edge(START, "intent_agent")

    # Dynamic conditional edges from intent_agent
    workflow.add_conditional_edges("intent_agent", supervisor_router)

    # Dynamic conditional edges from cv_evidence_agent
    workflow.add_conditional_edges("cv_evidence_agent", supervisor_router)

    # Out of boundary agent ends turn
    workflow.add_edge("out_of_boundary_agent", END)

    # RAG knowledge agent ends turn after providing grounded response
    workflow.add_edge("rag_knowledge_agent", END)

    # Conversation agent ends turn to wait for citizen reply
    workflow.add_edge("conversation_agent", END)

    # Gov intel transitions into formulation
    workflow.add_edge("gov_intelligence_agent", "formulation_agent")

    # Formulation transitions into approval gate
    workflow.add_edge("formulation_agent", "approval_gate")

    # Approval gate: conditional edge to submission if approved, or END if waiting
    def approval_router(state: JanSarathiGraphState) -> str:
        if state.get("citizen_approved", False):
            return "submission_agent"
        return END

    workflow.add_conditional_edges("approval_gate", approval_router)

    # Submission transitions to END
    workflow.add_edge("submission_agent", END)

    # Compile graph with persistence checkpointer
    cp = checkpointer or MemorySaver()
    return workflow.compile(checkpointer=cp)


# Singleton compiled graph instance
grievance_graph = create_grievance_graph()
