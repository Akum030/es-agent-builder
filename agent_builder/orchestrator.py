"""
Elastic Agent Builder - Multi-Agent Orchestrator
=================================================
Central orchestrator that coordinates multiple Agent Builder agents in a
multi-step workflow: Plan → Retrieve → Reason → Act → Verify → Explain.

This is the core of the hackathon submission - it demonstrates how Agent Builder
agents collaborate through Elasticsearch indices, maintaining context across
turns and executing complex workflows autonomously.

Architecture:
    User Request
         ↓
    [Planner Agent] - Analyzes intent, creates execution plan
         ↓
    [Indexing Agent] or [Search Agent] - Executes the plan steps
         ↓
    [Reviewer Agent] - Validates results, updates performance metrics
         ↓
    Response with Evidence Traces
"""

import json
import time
import uuid
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field

from elasticsearch import Elasticsearch

from config import (
    ES_URL, ES_API_KEY, ES_CLOUD_ID,
    KIBANA_URL, KIBANA_API_KEY,
    AGENT_ACTIONS_INDEX, AGENT_EVIDENCE_INDEX,
    AGENT_METRICS_INDEX, AGENT_PLANS_INDEX,
    AGENT_POLICIES_INDEX, AGENT_ROLES,
    EVIDENCE_TRACE_ENABLED,
    DEFAULT_POLICIES,
)
from tools.esql_tools import ESQLToolkit
from tools.search_tools import SearchToolkit
from tools.workflow_tools import WorkflowToolkit
from evidence.tracker import EvidenceTracker
from agents.planner_agent import PlannerAgent
from agents.search_agent import SearchAgentBuilder
from agents.indexing_agent import IndexingAgentBuilder
from agents.reviewer_agent import ReviewerAgent

logger = logging.getLogger(__name__)


@dataclass
class AgentAction:
    """Records a single agent action for audit trail and analytics."""
    action_id: str
    agent_role: str
    action_type: str
    input_summary: str
    output_summary: str
    status: str  # "success", "failure", "partial"
    latency_ms: float
    result_count: int = 0
    query_category: str = ""
    es_query_used: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    evidence_trace_id: Optional[str] = None
    error_message: Optional[str] = None


class MultiAgentOrchestrator:
    """
    Orchestrates multiple Agent Builder agents to handle complex user requests.
    
    The orchestrator implements the full agent lifecycle:
    1. PLAN   - PlannerAgent breaks down the request
    2. RETRIEVE - Search/Indexing agents fetch/store data
    3. REASON  - Agents reason about results using ES|QL
    4. ACT     - Execute actions (index, search, analyze)
    5. VERIFY  - ReviewerAgent validates outcomes
    6. EXPLAIN - Evidence traces document every decision
    
    All actions are logged to Elasticsearch for:
    - Complete audit trail (agent-actions-log index)
    - Evidence traces (agent-evidence-traces index)  
    - Performance analytics (agent-performance-metrics index)
    - Self-improvement (reviewer agent periodically analyzes patterns)
    """
    
    def __init__(self):
        """Initialize the multi-agent system with Elasticsearch connection."""
        # Connect to Elasticsearch
        if ES_CLOUD_ID:
            self.es = Elasticsearch(
                cloud_id=ES_CLOUD_ID,
                api_key=ES_API_KEY,
            )
        else:
            self.es = Elasticsearch(
                ES_URL,
                api_key=ES_API_KEY,
                verify_certs=False,
                ssl_show_warn=False,
            )
        
        # Initialize toolkits
        self.esql_toolkit = ESQLToolkit(self.es)
        self.search_toolkit = SearchToolkit(self.es)
        self.workflow_toolkit = WorkflowToolkit(self.es)
        
        # Initialize evidence tracker
        self.evidence_tracker = EvidenceTracker(self.es)
        
        # Initialize agents
        self.planner = PlannerAgent(self.es, self.esql_toolkit)
        self.search_agent = SearchAgentBuilder(self.es, self.search_toolkit, self.esql_toolkit)
        self.indexing_agent = IndexingAgentBuilder(self.es, self.esql_toolkit)
        self.reviewer = ReviewerAgent(self.es, self.esql_toolkit)
        
        # Setup system indices
        self._setup_system_indices()
        self._load_default_policies()
        
        logger.info("Multi-Agent Orchestrator initialized successfully")
    
    def _setup_system_indices(self):
        """Create system indices for agent operations tracking."""
        index_mappings = {
            AGENT_ACTIONS_INDEX: {
                "mappings": {
                    "properties": {
                        "action_id": {"type": "keyword"},
                        "agent_role": {"type": "keyword"},
                        "action_type": {"type": "keyword"},
                        "input_summary": {"type": "text"},
                        "output_summary": {"type": "text"},
                        "status": {"type": "keyword"},
                        "latency_ms": {"type": "float"},
                        "result_count": {"type": "integer"},
                        "query_category": {"type": "keyword"},
                        "es_query_used": {"type": "text"},
                        "evidence_trace_id": {"type": "keyword"},
                        "error_message": {"type": "text"},
                        "@timestamp": {"type": "date"},
                    }
                }
            },
            AGENT_EVIDENCE_INDEX: {
                "mappings": {
                    "properties": {
                        "action_id": {"type": "keyword"},
                        "trace_id": {"type": "keyword"},
                        "step_order": {"type": "integer"},
                        "step_name": {"type": "keyword"},
                        "tool_used": {"type": "keyword"},
                        "input_summary": {"type": "text"},
                        "output_summary": {"type": "text"},
                        "confidence_score": {"type": "float"},
                        "es_query_used": {"type": "text"},
                        "documents_examined": {"type": "integer"},
                        "reasoning": {"type": "text"},
                        "@timestamp": {"type": "date"},
                    }
                }
            },
            AGENT_METRICS_INDEX: {
                "mappings": {
                    "properties": {
                        "agent_role": {"type": "keyword"},
                        "metric_type": {"type": "keyword"},
                        "value": {"type": "float"},
                        "status": {"type": "keyword"},
                        "latency_ms": {"type": "float"},
                        "details": {"type": "text"},
                        "@timestamp": {"type": "date"},
                    }
                }
            },
            AGENT_PLANS_INDEX: {
                "mappings": {
                    "properties": {
                        "plan_id": {"type": "keyword"},
                        "user_query": {"type": "text"},
                        "intent": {"type": "keyword"},
                        "steps": {"type": "nested", "properties": {
                            "step_order": {"type": "integer"},
                            "agent": {"type": "keyword"},
                            "action": {"type": "keyword"},
                            "params": {"type": "object", "enabled": False},
                            "status": {"type": "keyword"},
                        }},
                        "overall_status": {"type": "keyword"},
                        "@timestamp": {"type": "date"},
                    }
                }
            },
            AGENT_POLICIES_INDEX: {
                "mappings": {
                    "properties": {
                        "policy_name": {"type": "keyword"},
                        "description": {"type": "text"},
                        "action_type": {"type": "keyword"},
                        "condition": {"type": "text"},
                        "action_on_violation": {"type": "keyword"},
                        "severity": {"type": "keyword"},
                        "policy_active": {"type": "boolean"},
                        "@timestamp": {"type": "date"},
                    }
                }
            },
        }
        
        for index_name, body in index_mappings.items():
            try:
                if not self.es.indices.exists(index=index_name):
                    self.es.indices.create(index=index_name, body=body)
                    logger.info(f"Created system index: {index_name}")
            except Exception as e:
                logger.warning(f"Index {index_name} setup: {e}")
    
    def _load_default_policies(self):
        """Load default guardrail policies into the policies index."""
        try:
            for policy in DEFAULT_POLICIES:
                policy["@timestamp"] = datetime.now(timezone.utc).isoformat()
                self.es.index(
                    index=AGENT_POLICIES_INDEX,
                    id=policy["policy_name"],
                    document=policy,
                )
            logger.info(f"Loaded {len(DEFAULT_POLICIES)} guardrail policies")
        except Exception as e:
            logger.warning(f"Failed to load policies: {e}")
    
    def _log_action(self, action: AgentAction):
        """Log an agent action to the actions index for audit and analytics."""
        try:
            doc = {
                "action_id": action.action_id,
                "agent_role": action.agent_role,
                "action_type": action.action_type,
                "input_summary": action.input_summary,
                "output_summary": action.output_summary,
                "status": action.status,
                "latency_ms": action.latency_ms,
                "result_count": action.result_count,
                "query_category": action.query_category,
                "es_query_used": action.es_query_used,
                "evidence_trace_id": action.evidence_trace_id,
                "error_message": action.error_message,
                "@timestamp": action.timestamp,
            }
            self.es.index(index=AGENT_ACTIONS_INDEX, document=doc)
        except Exception as e:
            logger.error(f"Failed to log action: {e}")
    
    def _check_guardrails(self, action_type: str, params: Dict) -> Tuple[bool, str]:
        """
        Check guardrail policies before executing an action.
        Returns (allowed, reason).
        """
        try:
            result = self.es.search(
                index=AGENT_POLICIES_INDEX,
                body={
                    "query": {
                        "bool": {
                            "must": [
                                {"term": {"action_type": action_type}},
                                {"term": {"policy_active": True}},
                            ]
                        }
                    }
                }
            )
            
            for hit in result["hits"]["hits"]:
                policy = hit["_source"]
                # Simple policy evaluation
                if policy["severity"] == "critical":
                    # For critical policies, check conditions
                    condition = policy["condition"]
                    if "system" in str(params.get("index_name", "")).lower():
                        return False, f"Blocked by policy: {policy['policy_name']} - {policy['description']}"
            
            return True, "All policies passed"
            
        except Exception as e:
            logger.warning(f"Guardrail check failed: {e}")
            return True, "Guardrail check unavailable, proceeding with caution"
    
    async def process_request(self, user_query: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Main entry point: Process a user request through the multi-agent pipeline.
        
        Workflow:
        1. Planner Agent analyzes the request and creates an execution plan
        2. Appropriate agents execute each step of the plan
        3. Reviewer Agent validates the results
        4. Evidence traces document every decision
        
        Args:
            user_query: Natural language user request
            context: Optional context from previous interactions
            
        Returns:
            Dict with response, evidence traces, and performance metrics
        """
        request_id = str(uuid.uuid4())[:8]
        start_time = time.time()
        evidence_traces = []
        
        logger.info(f"[{request_id}] Processing request: {user_query}")
        
        # =====================================================================
        # STEP 1: PLAN - Planner Agent analyzes and creates execution plan
        # =====================================================================
        plan_start = time.time()
        plan = await self.planner.create_plan(user_query, context)
        plan_latency = (time.time() - plan_start) * 1000
        
        # Log the planning action
        self._log_action(AgentAction(
            action_id=f"{request_id}-plan",
            agent_role="planner",
            action_type="plan",
            input_summary=user_query[:200],
            output_summary=json.dumps(plan)[:500],
            status="success",
            latency_ms=plan_latency,
        ))
        
        # Record evidence trace for planning
        if EVIDENCE_TRACE_ENABLED:
            evidence_traces.append(
                self.evidence_tracker.record_step(
                    action_id=request_id,
                    step_order=0,
                    step_name="plan_creation",
                    tool_used="planner_agent",
                    input_summary=user_query,
                    output_summary=f"Created plan with {len(plan.get('steps', []))} steps",
                    confidence_score=plan.get("confidence", 0.8),
                    reasoning=plan.get("reasoning", ""),
                )
            )
        
        # Store plan in ES for context persistence across turns
        try:
            self.es.index(
                index=AGENT_PLANS_INDEX,
                document={
                    "plan_id": request_id,
                    "user_query": user_query,
                    "intent": plan.get("intent", "unknown"),
                    "steps": plan.get("steps", []),
                    "overall_status": "in_progress",
                    "@timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )
        except Exception as e:
            logger.warning(f"Failed to store plan: {e}")
        
        # =====================================================================
        # STEP 2: EXECUTE - Route to appropriate agents based on plan
        # =====================================================================
        results = []
        step_num = 1
        
        for step in plan.get("steps", []):
            agent_role = step.get("agent", "search")
            action = step.get("action", "")
            params = step.get("params", {})
            
            # Check guardrails before execution
            allowed, reason = self._check_guardrails(step.get("action_type", action), params)
            if not allowed:
                logger.warning(f"[{request_id}] Guardrail blocked step {step_num}: {reason}")
                evidence_traces.append(
                    self.evidence_tracker.record_step(
                        action_id=request_id,
                        step_order=step_num,
                        step_name=f"guardrail_block",
                        tool_used="guardrails",
                        input_summary=json.dumps(params)[:200],
                        output_summary=reason,
                        confidence_score=1.0,
                        reasoning=f"Policy violation detected: {reason}",
                    )
                )
                results.append({"step": step_num, "status": "blocked", "reason": reason})
                step_num += 1
                continue
            
            # Execute the step with the appropriate agent
            step_start = time.time()
            step_result = await self._execute_step(
                request_id, step_num, agent_role, action, params
            )
            step_latency = (time.time() - step_start) * 1000
            
            # Log the action
            self._log_action(AgentAction(
                action_id=f"{request_id}-step{step_num}",
                agent_role=agent_role,
                action_type=action,
                input_summary=json.dumps(params)[:200],
                output_summary=json.dumps(step_result)[:500],
                status=step_result.get("status", "success"),
                latency_ms=step_latency,
                result_count=step_result.get("result_count", 0),
                es_query_used=step_result.get("es_query", ""),
                evidence_trace_id=request_id,
            ))
            
            # Record evidence trace
            if EVIDENCE_TRACE_ENABLED:
                evidence_traces.append(
                    self.evidence_tracker.record_step(
                        action_id=request_id,
                        step_order=step_num,
                        step_name=f"{agent_role}_{action}",
                        tool_used=step_result.get("tool_used", action),
                        input_summary=json.dumps(params)[:200],
                        output_summary=json.dumps(step_result.get("data", {}))[:500],
                        confidence_score=step_result.get("confidence", 0.7),
                        es_query_used=step_result.get("es_query", ""),
                        documents_examined=step_result.get("result_count", 0),
                        reasoning=step_result.get("reasoning", ""),
                    )
                )
            
            results.append(step_result)
            step_num += 1
        
        # =====================================================================
        # STEP 3: VERIFY - Reviewer Agent validates the results
        # =====================================================================
        verify_start = time.time()
        verification = await self.reviewer.verify_results(
            request_id, user_query, plan, results
        )
        verify_latency = (time.time() - verify_start) * 1000
        
        if EVIDENCE_TRACE_ENABLED:
            evidence_traces.append(
                self.evidence_tracker.record_step(
                    action_id=request_id,
                    step_order=step_num,
                    step_name="verification",
                    tool_used="reviewer_agent",
                    input_summary=f"Verifying {len(results)} step results",
                    output_summary=verification.get("summary", ""),
                    confidence_score=verification.get("confidence", 0.8),
                    reasoning=verification.get("reasoning", ""),
                )
            )
        
        # =====================================================================
        # STEP 4: COMPILE RESPONSE WITH EVIDENCE
        # =====================================================================
        total_latency = (time.time() - start_time) * 1000
        
        # Update plan status
        try:
            self.es.update(
                index=AGENT_PLANS_INDEX,
                id=request_id,
                body={"doc": {"overall_status": "completed"}},
            )
        except Exception:
            pass
        
        response = {
            "request_id": request_id,
            "query": user_query,
            "intent": plan.get("intent", "unknown"),
            "response": self._compile_response(results, verification),
            "evidence_traces": evidence_traces,
            "plan": plan,
            "verification": verification,
            "metrics": {
                "total_latency_ms": round(total_latency, 2),
                "planning_ms": round(plan_latency, 2),
                "verification_ms": round(verify_latency, 2),
                "steps_executed": len(results),
                "agents_involved": list(set(s.get("agent", "") for s in plan.get("steps", []))),
            },
        }
        
        logger.info(
            f"[{request_id}] Request completed in {total_latency:.0f}ms "
            f"({len(results)} steps, {len(evidence_traces)} evidence traces)"
        )
        
        return response
    
    async def _execute_step(
        self, request_id: str, step_num: int,
        agent_role: str, action: str, params: Dict
    ) -> Dict[str, Any]:
        """Execute a single plan step with the appropriate agent."""
        try:
            if agent_role == "search":
                return await self.search_agent.execute(action, params)
            elif agent_role == "indexing":
                return await self.indexing_agent.execute(action, params)
            elif agent_role == "planner":
                # Planner can also execute analytical queries
                return await self.planner.execute_analysis(action, params)
            elif agent_role == "reviewer":
                return await self.reviewer.execute(action, params)
            else:
                return {
                    "status": "error",
                    "error": f"Unknown agent role: {agent_role}",
                }
        except Exception as e:
            logger.error(f"[{request_id}] Step {step_num} failed: {e}")
            return {
                "status": "error",
                "error": str(e),
                "agent_role": agent_role,
                "action": action,
            }
    
    def _compile_response(self, results: List[Dict], verification: Dict) -> str:
        """Compile a human-readable response from step results."""
        parts = []
        
        for i, result in enumerate(results, 1):
            if result.get("status") == "success":
                data = result.get("data", {})
                if isinstance(data, list):
                    parts.append(f"Step {i}: Found {len(data)} results")
                elif isinstance(data, dict):
                    parts.append(f"Step {i}: {result.get('summary', 'Completed')}")
                else:
                    parts.append(f"Step {i}: {str(data)[:200]}")
            elif result.get("status") == "blocked":
                parts.append(f"Step {i}: Blocked by guardrails - {result.get('reason', '')}")
            else:
                parts.append(f"Step {i}: Error - {result.get('error', 'Unknown')}")
        
        if verification.get("summary"):
            parts.append(f"\nVerification: {verification['summary']}")
        
        return "\n".join(parts)
    
    async def get_agent_analytics(self, time_range: str = "24h") -> Dict[str, Any]:
        """
        Get comprehensive analytics about agent performance.
        Uses ES|QL to analyze the agent actions log.
        """
        return await self.reviewer.get_performance_report(time_range)
    
    async def run_self_improvement(self) -> Dict[str, Any]:
        """
        Trigger the self-improvement cycle:
        1. Reviewer analyzes past performance via ES|QL
        2. Identifies degradation patterns
        3. Suggests and applies improvements
        """
        return await self.reviewer.run_self_improvement_cycle()
    
    def get_evidence_trace(self, action_id: str) -> List[Dict]:
        """Retrieve the complete evidence trace for a specific request."""
        return self.evidence_tracker.get_trace(action_id)
    
    def health_check(self) -> Dict[str, Any]:
        """System health check with component status."""
        try:
            es_info = self.es.info()
            es_status = "healthy"
            es_version = es_info.get("version", {}).get("number", "unknown")
        except Exception as e:
            es_status = f"unhealthy: {e}"
            es_version = "unavailable"
        
        return {
            "status": "healthy" if es_status == "healthy" else "degraded",
            "elasticsearch": {
                "status": es_status,
                "version": es_version,
            },
            "agents": {
                role: {"status": "ready", "tools": info["tools"]}
                for role, info in AGENT_ROLES.items()
            },
            "indices": self._check_indices(),
            "guardrails": {
                "policies_loaded": len(DEFAULT_POLICIES),
                "active": True,
            },
            "evidence_tracking": EVIDENCE_TRACE_ENABLED,
        }
    
    def _check_indices(self) -> Dict[str, str]:
        """Check status of all system indices."""
        indices = [
            AGENT_ACTIONS_INDEX, AGENT_EVIDENCE_INDEX,
            AGENT_METRICS_INDEX, AGENT_PLANS_INDEX,
            AGENT_POLICIES_INDEX,
        ]
        status = {}
        for idx in indices:
            try:
                exists = self.es.indices.exists(index=idx)
                status[idx] = "exists" if exists else "missing"
            except Exception:
                status[idx] = "error"
        return status
