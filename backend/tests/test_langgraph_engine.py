"""Tests for Jan Sarathi LangGraph Multi-Agent Architecture."""

import pytest
from app.agents.graphs.grievance_graph import grievance_graph
from app.agents.nodes.approval_gate import approval_gate_node
from app.agents.nodes.conversation import conversation_agent_node
from app.agents.nodes.formulation import formulation_node
from app.agents.nodes.gov_intel import gov_intelligence_node
from app.agents.nodes.intent import intent_agent_node
from app.agents.nodes.submission import submission_agent_node
from app.agents.service import execute_agentic_case_turn
from app.modules.cases.models import Case
from app.modules.complaints.models import ComplaintStatus
from sqlalchemy.orm import Session


def test_intent_node_extracts_category_and_detects_missing_fields():
    """Verify intent node classifies streetlight grievance and flags missing ward."""
    state = {
        "raw_input": "मानसरोवर में स्ट्रीट लाइट बंद है",
        "messages": [],
        "language_code": "hi",
    }
    result = intent_agent_node(state)
    assert result["intent"] == "grievance_filing"
    assert result["category"] == "street_lighting"
    assert "ward" not in result["extracted_entities"]
    assert "location_ward" in result["missing_fields"]
    assert result["next_step"] == "conversation_agent"


def test_conversation_node_asks_for_missing_ward():
    """Verify conversation node asks targeted question for missing ward."""
    state = {
        "missing_fields": ["location_ward"],
        "language_code": "hi",
        "category": "street_lighting",
    }
    result = conversation_agent_node(state)
    assert "वार्ड नंबर" in result["reply_message"] or "कॉलोनी" in result["reply_message"]
    assert result["next_step"] == "wait_for_user_input"


def test_gov_intel_resolves_jmc_greater_and_sla():
    """Verify government intelligence node deterministically assigns authority and statutory SLA."""
    state = {
        "category": "street_lighting",
        "extracted_entities": {
            "address": "Mansarovar Sector 3",
            "ward": "104",
        },
    }
    result = gov_intelligence_node(state)
    assert result["jurisdiction_resolved"] is True
    assert "Greater" in result["authority_name"]
    assert result["expected_days"] == 3  # Statutory SLA for streetlights under Rajasthan 2011 Act
    assert "Junior Engineer" in result["assigned_officer_tier"]


def test_formulation_node_generates_draft_and_checksum():
    """Verify formulation node creates legal draft, stamps escalation rights, and computes SHA-256 consent hash."""
    state = {
        "category": "street_lighting",
        "extracted_entities": {"address": "Mansarovar", "ward": "104"},
        "authority_name": "Jaipur Municipal Corporation (Greater)",
        "channel_name": "Jaipur Samadhan Portal",
        "expected_days": 3,
        "assigned_officer_tier": "Junior Engineer (Electrical)",
        "first_appellate_authority": "Executive Engineer (Public Lighting)",
        "control_room_helpline": "0141-2747400",
        "language_code": "hi",
    }
    result = formulation_node(state)
    assert "राजस्थान लोक सेवा गारंटी अधिनियम 2011" in result["draft_description"]
    assert "प्रथम अपीलीय अधिकारी" in result["draft_description"]
    assert "Executive Engineer" in result["draft_description"]
    assert "0141-2747400" in result["draft_description"]
    assert result["payload_checksum_sha256"] is not None
    assert len(result["payload_checksum_sha256"]) == 64  # Valid 64-char hex SHA-256
    assert result["next_step"] == "human_approval_gate"


def test_approval_gate_halts_execution_without_citizen_consent():
    """Verify Human-in-the-loop gate strictly stops autonomous submission."""
    unapproved_state = {
        "citizen_approved": False,
        "payload_checksum_sha256": "abc123hash",
    }
    result = approval_gate_node(unapproved_state)
    assert result["interrupt_reason"] == "awaiting_citizen_approval"
    assert result["next_step"] == "halt_for_human"


def test_submission_node_generates_official_receipt():
    """Verify submission node dispatches and generates 15-char official ID."""
    approved_state = {
        "citizen_approved": True,
        "channel_name": "Jaipur Samadhan Portal",
        "authority_name": "Jaipur Municipal Corporation",
        "expected_days": 3,
        "assigned_officer_tier": "Junior Engineer (Electrical)",
        "language_code": "hi",
        "payload_checksum_sha256": "verified_hash_123",
    }
    result = submission_agent_node(approved_state)
    assert result["external_grievance_id"].startswith("RJ26JMC")
    assert len(result["external_grievance_id"]) == 15
    assert result["dispatch_receipt"] is not None
    assert result["next_step"] == "completed"


def test_full_langgraph_flow_with_missing_field_and_approval():
    """Test full LangGraph state machine with thread persistence."""
    thread_id = "test-thread-graph-001"
    config = {"configurable": {"thread_id": thread_id}}

    # Turn 1: Citizen provides incomplete complaint
    state_turn_1 = {
        "case_id": "case-uuid-1",
        "user_id": "user-uuid-1",
        "raw_input": "मालवीय नगर में कचरा फैला हुआ है",
        "language_code": "hi",
        "messages": [{"role": "user", "content": "मालवीय नगर में कचरा फैला हुआ है"}],
    }
    out_1 = grievance_graph.invoke(state_turn_1, config=config)
    assert out_1["intent"] == "grievance_filing"
    assert out_1["category"] == "sanitation_garbage"
    assert "location_ward" in out_1["missing_fields"]
    assert "वार्ड" in out_1["reply_message"] or "कॉलोनी" in out_1["reply_message"]

    # Turn 2: Citizen provides ward
    state_turn_2 = {
        "raw_input": "वार्ड 74",
        "extracted_entities": {"address": "Malviya Nagar", "ward": "74"},
        "citizen_approved": False,
    }
    out_2 = grievance_graph.invoke(state_turn_2, config=config)
    assert len(out_2.get("missing_fields", [])) == 0
    assert out_2["jurisdiction_resolved"] is True
    assert out_2["draft_description"] is not None
    assert out_2["payload_checksum_sha256"] is not None
    assert out_2.get("external_grievance_id") is None  # Blocked at approval gate!

    # Turn 3: Citizen grants explicit approval
    state_turn_3 = {
        "citizen_approved": True,
    }
    out_3 = grievance_graph.invoke(state_turn_3, config=config)
    assert out_3.get("external_grievance_id") is not None
    assert out_3["external_grievance_id"].startswith("RJ26")


def test_execute_agentic_case_turn_db_integration(test_engine):
    """Test high-level service wrapper that updates database case and complaint models."""
    from app.modules.auth.models import User

    with Session(test_engine) as session:
        # Create test user
        user = User(
            email="agenttest@example.com",
            full_name="Agent Tester",
            hashed_password="pw",
        )
        session.add(user)
        session.flush()

        # Create test case
        case = Case(
            user_id=user.id,
            title="Streetlight Test Case",
            service_type="grievance",
        )
        session.add(case)
        session.commit()

        # Turn 1: Incomplete complaint
        turn_1_res = execute_agentic_case_turn(
            db=session,
            user=user,
            case_id=case.id,
            user_input="मानसरोवर में स्ट्रीट लाइट बंद है",
        )
        assert turn_1_res["category"] == "street_lighting"
        assert "location_ward" in turn_1_res["missing_fields"]

        # Turn 2: Complete complaint
        turn_2_res = execute_agentic_case_turn(
            db=session,
            user=user,
            case_id=case.id,
            user_input="वार्ड 104 मानसरोवर",
        )
        assert turn_2_res["requires_approval"] is True
        assert turn_2_res["draft_description"] is not None
        assert turn_2_res["approval_hash"] is not None

        # Turn 3: Citizen approval
        turn_3_res = execute_agentic_case_turn(
            db=session,
            user=user,
            case_id=case.id,
            user_input="हाँ, मैं सहमत हूँ और शिकायत दर्ज करना चाहता हूँ।",
            citizen_approved=True,
        )
        assert turn_3_res["external_grievance_id"] is not None
        assert turn_3_res["external_grievance_id"].startswith("RJ26")


def test_rag_knowledge_agent_node_procedural_inquiry(test_engine):
    """Test RAG knowledge agent node retrieves verified citations for citizen inquiries."""
    from app.agents.nodes.rag_knowledge import rag_knowledge_agent_node

    with Session(test_engine) as session:
        state = {
            "raw_input": "स्ट्रीट लाइट ठीक कराने के नियम और समय सीमा क्या है?",
            "language_code": "hi",
            "intent": "informational",
        }
        config = {"configurable": {"db": session}}
        result = rag_knowledge_agent_node(state, config=config)

        assert result["knowledge_answer"] is not None
        assert len(result["citations"]) > 0
        assert "आधिकारिक संदर्भ" in result["reply_message"] or "Official" in result["reply_message"]
        assert result["next_step"] == "completed"


def test_langgraph_routes_informational_query_to_rag(test_engine):
    """Verify that when a citizen asks an informational question, the supervisor routes to RAG without asking for ward."""
    with Session(test_engine) as session:
        thread_id = "test-rag-inquiry-thread"
        config = {"configurable": {"thread_id": thread_id, "db": session}}

        state = {
            "case_id": "case-rag-uuid",
            "user_id": "user-rag-uuid",
            "raw_input": "What are the rules and deadline for fixing broken streetlights?",
            "language_code": "en",
            "messages": [{"role": "user", "content": "What are the rules and deadline for fixing broken streetlights?"}],
        }

        output = grievance_graph.invoke(state, config=config)
        assert output["intent"] == "informational"
        assert output.get("knowledge_answer") is not None
        assert len(output.get("citations", [])) > 0
        assert output.get("draft_description") is None  # Must NOT formulate grievance draft!


def test_multi_turn_slot_accumulation():
    """Verify slots are incrementally preserved and enriched across multiple conversational turns."""
    thread_id = "test-multi-turn-slots"
    config = {"configurable": {"thread_id": thread_id}}

    # Turn 1: Only category provided
    t1 = grievance_graph.invoke(
        {
            "case_id": "c1",
            "user_id": "u1",
            "raw_input": "Street light is not working",
            "language_code": "en",
            "messages": [{"role": "user", "content": "Street light is not working"}],
        },
        config=config,
    )
    assert t1["category"] == "street_lighting"
    assert "location_address" in t1["missing_fields"]

    # Turn 2: Address added
    t2 = grievance_graph.invoke(
        {
            "raw_input": "Near Gaurav Tower, Malviya Nagar",
            "messages": [{"role": "user", "content": "Near Gaurav Tower, Malviya Nagar"}],
        },
        config=config,
    )
    assert t2["category"] == "street_lighting"  # Preserved from Turn 1!
    assert "malviya nagar" in t2["extracted_entities"]["address"].lower()
    assert "location_ward" in t2["missing_fields"]

    # Turn 3: Ward and pole number added
    t3 = grievance_graph.invoke(
        {
            "raw_input": "Ward 104, pole number 28",
            "messages": [{"role": "user", "content": "Ward 104, pole number 28"}],
        },
        config=config,
    )
    assert t3["category"] == "street_lighting"
    assert "104" in t3["extracted_entities"]["ward"]
    assert t3["extracted_entities"]["pole_number"] == "28"
    assert len(t3.get("missing_fields", [])) == 0
    assert t3["draft_description"] is not None


def test_ambiguity_detection_and_disambiguation():
    """Verify ambiguous corridors (e.g. MI Road) prompt the citizen with options and resolve correctly."""
    thread_id = "test-ambiguity-corridor"
    config = {"configurable": {"thread_id": thread_id}}

    # Turn 1: MI Road without ward triggers ambiguity
    t1 = grievance_graph.invoke(
        {
            "case_id": "c-ambig",
            "user_id": "u-ambig",
            "raw_input": "एमआई रोड पर कचरा फैला हुआ है",
            "language_code": "hi",
            "messages": [{"role": "user", "content": "एमआई रोड पर कचरा फैला हुआ है"}],
        },
        config=config,
    )
    assert t1["is_ambiguous"] is True
    assert len(t1["ambiguity_options"]) == 2
    assert "सीमा पर स्थित" in t1["reply_message"]

    # Turn 2: Citizen chooses Option 1 (Heritage / Ajmeri Gate)
    t2 = grievance_graph.invoke(
        {
            "raw_input": "1",
            "messages": [{"role": "user", "content": "1"}],
        },
        config=config,
    )
    assert t2["is_ambiguous"] is False
    assert t2["extracted_entities"]["ward"] == "68"
    assert "Heritage" in t2["authority_name"]
    assert t2["draft_description"] is not None


def test_out_of_boundary_detection():
    """Verify non-pilot cities (e.g. Delhi) are handled gracefully without filing invalid tickets."""
    thread_id = "test-out-of-boundary"
    config = {"configurable": {"thread_id": thread_id}}

    res = grievance_graph.invoke(
        {
            "case_id": "c-oob",
            "user_id": "u-oob",
            "raw_input": "There is a severe pothole in Connaught Place, Delhi",
            "language_code": "en",
            "messages": [{"role": "user", "content": "There is a severe pothole in Connaught Place, Delhi"}],
        },
        config=config,
    )
    assert res["is_out_of_boundary"] is True
    assert res["intent"] == "unsupported"
    assert "exclusively in Jaipur, Rajasthan" in res["reply_message"]
    assert res.get("draft_description") is None


