"""RAG Knowledge Retrieval Agent Node."""

from typing import Any
from langchain_core.runnables import RunnableConfig

from app.agents.state import JanSarathiGraphState
from app.db.session import SessionLocal
from app.modules.knowledge.schemas import KnowledgeQuery
from app.modules.knowledge.service import answer_citizen_query


def rag_knowledge_agent_node(
    state: JanSarathiGraphState,
    config: RunnableConfig | None = None,
) -> dict[str, Any]:
    """Retrieves verified government rules and procedures to answer citizen queries.

    Reads:
        - raw_input: Spoken/text inquiry from citizen.
        - language_code: Preferred language ('hi' or 'en').

    Writes:
        - knowledge_answer: Grounded explanation synthesized from official docs.
        - citations: Verifiable citations pointing to official government documents.
        - reply_message: Formatted response including answer and citations.
        - next_step: 'completed'.
    """
    raw_input = state.get("raw_input", "").strip()
    language_code = state.get("language_code", "hi")

    # Resolve database session from LangGraph config or create temporary session
    db_from_config = None
    created_local_session = False
    if config and "configurable" in config:
        db_from_config = config["configurable"].get("db")

    if db_from_config is not None:
        db = db_from_config
    else:
        db = SessionLocal()
        created_local_session = True

    try:
        query_payload = KnowledgeQuery(
            query=raw_input or "Citizen grievance procedure",
            state="Rajasthan",
            district="Jaipur",
            language=language_code,
        )

        answer_obj = answer_citizen_query(db=db, query_payload=query_payload)

        # Serialize citations
        citations_list = [
            {
                "document_title": c.document_title,
                "source_url": c.source_url,
                "authority_name": c.authority_name,
                "heading_path": c.heading_path,
                "page_number": c.page_number,
            }
            for c in answer_obj.citations
        ]

        # Format natural reply with citations
        reply = answer_obj.answer
        if citations_list:
            sources_header = "\n\nआधिकारिक संदर्भ (Official Sources):\n" if language_code == "hi" else "\n\nOfficial Citations:\n"
            source_lines = []
            for idx, c in enumerate(citations_list, 1):
                auth = f" ({c['authority_name']})" if c['authority_name'] else ""
                source_lines.append(f"{idx}. {c['document_title']}{auth} - {c['source_url']}")
            reply += sources_header + "\n".join(source_lines)

        return {
            "knowledge_answer": answer_obj.answer,
            "citations": citations_list,
            "reply_message": reply,
            "next_step": "completed",
        }
    finally:
        if created_local_session:
            db.close()
