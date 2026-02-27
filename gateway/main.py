"""
Gateway API — FastAPI server for Elastic Agent Builder
=======================================================
Exposes the multi-agent orchestrator as a REST API that can be called
by Kibana Agent Builder, MCP clients, or any HTTP consumer.

Endpoints:
  POST /query          — Process a natural-language request through the agent pipeline
  POST /ingest         — Ingest data into Elasticsearch via the Indexing Agent
  GET  /analytics      — Retrieve agent performance analytics (ES|QL powered)
  GET  /evidence/{id}  — Fetch an evidence trace by trace_id
  POST /self-improve   — Trigger the self-improvement cycle manually
  GET  /health         — Health check for the gateway and Elasticsearch
  GET  /agents         — List registered agents and their status
  GET  /workflows      — List available Elastic Workflows

Run:
  uvicorn gateway.main:app --host 0.0.0.0 --port 8000 --reload
"""

import os
import sys
import time
import uuid
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Ensure the agent-builder package is importable
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from agent_builder.orchestrator import MultiAgentOrchestrator
from agent_builder.config import (
    ES_URL,
    ES_API_KEY,
    KIBANA_URL,
    AGENT_ROLES,
    DATA_INDEX_PREFIX,
)

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger("gateway")

# ---------------------------------------------------------------------------
# FastAPI Application
# ---------------------------------------------------------------------------
app = FastAPI(
    title="Elastic Agent Builder — Multi-Agent Gateway",
    description=(
        "REST API exposing a self-improving multi-agent system built on "
        "Elastic Agent Builder.  Agents coordinate via an orchestrator to "
        "plan, search, index, and review — logging every step as an "
        "evidence trace in Elasticsearch."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Orchestrator singleton (initialized on first request)
# ---------------------------------------------------------------------------
_orchestrator: Optional[MultiAgentOrchestrator] = None


def get_orchestrator() -> MultiAgentOrchestrator:
    """Lazy-init the orchestrator so startup is fast even if ES is slow."""
    global _orchestrator
    if _orchestrator is None:
        logger.info("Initializing MultiAgentOrchestrator …")
        _orchestrator = MultiAgentOrchestrator()
        logger.info("Orchestrator ready.")
    return _orchestrator


# ===========================================================================
# Request / Response Models
# ===========================================================================

class QueryRequest(BaseModel):
    """Natural-language request processed by the multi-agent pipeline."""
    query: str = Field(..., description="Natural-language request", min_length=1)
    context: Dict[str, Any] = Field(default_factory=dict, description="Optional context hints")
    trace: bool = Field(default=True, description="Whether to return the full evidence trace")


class QueryResponse(BaseModel):
    """Response from the multi-agent pipeline."""
    request_id: str
    status: str
    plan: Dict[str, Any] = {}
    results: Dict[str, Any] = {}
    evidence_trace: List[Dict[str, Any]] = []
    execution_time_ms: float = 0


class IngestRequest(BaseModel):
    """Bulk data ingestion request."""
    index_name: str = Field(..., description="Target Elasticsearch index")
    records: List[Dict[str, Any]] = Field(..., description="Documents to ingest")
    generate_schema: bool = Field(default=True, description="Auto-generate optimized mapping")


class IngestResponse(BaseModel):
    """Ingestion result."""
    request_id: str
    status: str
    index_name: str
    records_ingested: int
    quality_score: Optional[float] = None
    evidence_trace: List[Dict[str, Any]] = []


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    elasticsearch: str
    timestamp: str
    version: str = "1.0.0"


class AgentInfo(BaseModel):
    """Agent metadata."""
    name: str
    role: str
    description: str
    tools: List[str]


class WorkflowInfo(BaseModel):
    """Workflow metadata."""
    name: str
    description: str
    triggers: List[str]


# ===========================================================================
# Endpoints
# ===========================================================================

@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    """
    Health check — verifies gateway is running and Elasticsearch is reachable.
    Returns 200 if healthy, 503 if ES is unreachable.
    """
    es_status = "unknown"
    try:
        orch = get_orchestrator()
        info = orch.es.info()
        es_status = "connected"
    except Exception as exc:
        es_status = f"error: {exc}"
        raise HTTPException(status_code=503, detail={"elasticsearch": es_status})

    return HealthResponse(
        status="healthy",
        elasticsearch=es_status,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@app.post("/query", response_model=QueryResponse, tags=["Agents"])
async def process_query(req: QueryRequest):
    """
    Process a natural-language request through the full agent pipeline:
      Planner → Search/Index Agent → Reviewer → Evidence Trace

    This is the primary endpoint demonstrating Elastic Agent Builder's
    multi-agent coordination with ES|QL tools and evidence logging.
    """
    request_id = str(uuid.uuid4())
    start = time.time()

    try:
        orch = get_orchestrator()
        result = orch.process_request(req.query, context=req.context)

        elapsed_ms = (time.time() - start) * 1000

        # Fetch evidence trace if requested
        trace = []
        if req.trace and "trace_id" in result:
            trace = orch.evidence_tracker.get_trace(result["trace_id"])

        return QueryResponse(
            request_id=request_id,
            status=result.get("status", "completed"),
            plan=result.get("plan", {}),
            results=result.get("results", {}),
            evidence_trace=trace,
            execution_time_ms=round(elapsed_ms, 2),
        )
    except Exception as exc:
        logger.exception("Query processing failed")
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/ingest", response_model=IngestResponse, tags=["Agents"])
async def ingest_data(req: IngestRequest):
    """
    Ingest data through the Indexing Agent pipeline:
      Schema Detection → Bulk Index → ES|QL Quality Validation → Evidence Trace
    """
    request_id = str(uuid.uuid4())
    try:
        orch = get_orchestrator()
        result = orch.process_request(
            f"Index {len(req.records)} records into {req.index_name}",
            context={
                "intent": "index",
                "index_name": req.index_name,
                "records": req.records,
                "generate_schema": req.generate_schema,
            },
        )

        trace = []
        if "trace_id" in result:
            trace = orch.evidence_tracker.get_trace(result["trace_id"])

        return IngestResponse(
            request_id=request_id,
            status=result.get("status", "completed"),
            index_name=req.index_name,
            records_ingested=len(req.records),
            quality_score=result.get("quality_score"),
            evidence_trace=trace,
        )
    except Exception as exc:
        logger.exception("Ingestion failed")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/analytics", tags=["Analytics"])
async def get_analytics(
    agent: Optional[str] = Query(None, description="Filter by agent name"),
    window: str = Query("24h", description="Lookback window (e.g. 1h, 24h, 7d)"),
):
    """
    Retrieve agent performance analytics powered by ES|QL.
    Demonstrates the self-monitoring capability of the system.
    """
    try:
        orch = get_orchestrator()
        analytics = orch.get_agent_analytics(agent_name=agent, window=window)
        return {"status": "ok", "window": window, "analytics": analytics}
    except Exception as exc:
        logger.exception("Analytics retrieval failed")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/evidence/{trace_id}", tags=["Evidence"])
async def get_evidence_trace(trace_id: str):
    """
    Retrieve a full evidence trace by ID.
    Every agent action is recorded with reasoning, inputs, outputs,
    and timestamps — providing complete explainability.
    """
    try:
        orch = get_orchestrator()
        trace = orch.evidence_tracker.get_trace(trace_id)
        summary = orch.evidence_tracker.get_summary(trace_id)
        return {"trace_id": trace_id, "steps": trace, "summary": summary}
    except Exception as exc:
        logger.exception("Evidence retrieval failed")
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/self-improve", tags=["Self-Improvement"])
async def trigger_self_improvement():
    """
    Manually trigger the self-improvement cycle.
    The Reviewer Agent uses ES|QL to analyze all agents' performance,
    detect anomalies, and auto-generate guardrail policies.
    """
    try:
        orch = get_orchestrator()
        result = orch.run_self_improvement()
        return {"status": "completed", "improvements": result}
    except Exception as exc:
        logger.exception("Self-improvement failed")
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/agents", response_model=List[AgentInfo], tags=["System"])
async def list_agents():
    """List all registered agents and their capabilities."""
    agents = []
    for role, meta in AGENT_ROLES.items():
        agents.append(
            AgentInfo(
                name=meta["name"],
                role=role,
                description=meta["description"],
                tools=meta.get("tools", []),
            )
        )
    return agents


@app.get("/workflows", response_model=List[WorkflowInfo], tags=["System"])
async def list_workflows():
    """List available Elastic Workflows."""
    try:
        orch = get_orchestrator()
        wf_list = orch.workflow_toolkit.list_workflows()
        return [
            WorkflowInfo(
                name=wf["name"],
                description=wf.get("description", ""),
                triggers=[t.get("type", "manual") for t in wf.get("triggers", [])],
            )
            for wf in wf_list
        ]
    except Exception as exc:
        return []


# ===========================================================================
# Startup / Shutdown hooks
# ===========================================================================

@app.on_event("startup")
async def on_startup():
    logger.info("Gateway starting — Elastic Agent Builder Multi-Agent System")
    logger.info(f"Elasticsearch: {ES_URL}")
    logger.info(f"Kibana:        {KIBANA_URL}")


@app.on_event("shutdown")
async def on_shutdown():
    logger.info("Gateway shutting down")
