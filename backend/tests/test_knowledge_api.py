"""Integration tests for JanSaarthi Knowledge & RAG API."""

import uuid

from fastapi.testclient import TestClient


def test_ask_streetlight_procedural_en(client: TestClient):
    payload = {
        "query": "How many days does it take to repair a broken streetlight in Jaipur?",
        "state": "Rajasthan",
        "district": "Jaipur",
        "language": "en",
    }
    response = client.post("/api/v1/knowledge/ask", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["confidence"] in ("high", "medium")
    assert data["matched_chunk_count"] > 0
    assert "3 working days" in data["answer"] or "72 hours" in data["answer"]
    assert "0141-2742823" in data["answer"]

    # Check verified citations
    assert len(data["citations"]) > 0
    first_cit = data["citations"][0]
    assert "Jaipur Municipal Corporation" in first_cit["document_title"]
    assert first_cit["source_url"].startswith("http")


def test_ask_sanitation_procedural_hi(client: TestClient):
    payload = {
        "query": "कचरा उठाने की शिकायत कितने समय में हल होती है?",
        "state": "Rajasthan",
        "district": "Jaipur",
        "language": "hi",
    }
    response = client.post("/api/v1/knowledge/ask", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["confidence"] in ("high", "medium")
    assert "24 घंटे" in data["answer"] or "सफाई" in data["answer"]
    assert len(data["citations"]) > 0


def test_ask_road_potholes(client: TestClient):
    payload = {
        "query": "What is the procedure and timeline for repairing potholes on colony roads?",
        "state": "Rajasthan",
        "district": "Jaipur",
        "language": "en",
    }
    response = client.post("/api/v1/knowledge/ask", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert "7 working days" in data["answer"] or "pothole" in data["answer"]
    assert len(data["citations"]) > 0


def test_ask_sampark_escalation(client: TestClient):
    payload = {
        "query": "How can I escalate my grievance on Rajasthan Sampark 181 if not resolved?",
        "state": "Rajasthan",
        "district": "Jaipur",
        "language": "en",
    }
    response = client.post("/api/v1/knowledge/ask", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert "181" in data["answer"]
    assert "Appellate Authority" in data["answer"] or "reminder" in data["answer"].lower()
    assert len(data["citations"]) > 0


def test_ask_out_of_jurisdiction_abstention(client: TestClient):
    payload = {
        "query": "How to repair a streetlight in Mumbai?",
        "state": "Maharashtra",
        "district": "Mumbai",
        "language": "en",
    }
    response = client.post("/api/v1/knowledge/ask", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["confidence"] == "insufficient_evidence"
    assert data["matched_chunk_count"] == 0
    assert data["citations"] == []
    assert "Jaipur, Rajasthan" in data["answer"]


def test_ask_unsupported_topic_insufficient_evidence(client: TestClient):
    payload = {
        "query": "How do I apply for a commercial space rocket launching license?",
        "state": "Rajasthan",
        "district": "Jaipur",
        "language": "en",
    }
    response = client.post("/api/v1/knowledge/ask", json=payload)
    assert response.status_code == 200

    data = response.json()
    assert data["confidence"] == "insufficient_evidence"
    assert data["matched_chunk_count"] == 0
    assert "181" in data["answer"]


def test_list_and_get_documents(client: TestClient):
    response = client.get("/api/v1/knowledge/documents")
    assert response.status_code == 200

    docs = response.json()
    assert len(docs) >= 4

    doc_ids = [d["source_id"] for d in docs]
    assert "RJ_SAMPARK_CITIZEN_MANUAL" in doc_ids
    assert "JMC_CITIZEN_CHARTER_LIGHTING" in doc_ids

    # Check first document details
    target_id = docs[0]["id"]
    get_res = client.get(f"/api/v1/knowledge/documents/{target_id}")
    assert get_res.status_code == 200
    assert get_res.json()["id"] == target_id
    assert get_res.json()["chunk_count"] > 0

    # Check chunks endpoint
    chunks_res = client.get(f"/api/v1/knowledge/documents/{target_id}/chunks")
    assert chunks_res.status_code == 200
    chunks = chunks_res.json()
    assert len(chunks) > 0
    assert chunks[0]["document_id"] == target_id
    assert "text" in chunks[0]


def test_get_document_not_found(client: TestClient):
    random_id = uuid.uuid4()
    response = client.get(f"/api/v1/knowledge/documents/{random_id}")
    assert response.status_code == 404
    assert response.json()["detail"] == "Government document not found"


def test_ingest_curated_corpus(client: TestClient):
    response = client.post("/api/v1/knowledge/ingest-curated")
    assert response.status_code == 201

    docs = response.json()
    assert len(docs) >= 4
    for doc in docs:
        assert doc["chunk_count"] > 0
        assert doc["verification_status"] == "verified"
