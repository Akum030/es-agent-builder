"""
Planner Agent - Elastic Agent Builder
=======================================
The Planner Agent analyzes user requests, understands intent, and creates
structured execution plans that other agents follow.

This agent operates as the "brain" of the multi-agent system:
1. Receives natural language requests
2. Classifies intent (search, index, analyze, etc.)
3. Determines which agents and tools are needed
4. Creates a step-by-step execution plan
5. Stores the plan in Elasticsearch for persistence

The Planner Agent uses ES|QL tools to understand available data
and agent capabilities before creating plans.
"""

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from elasticsearch import Elasticsearch

from tools.esql_tools import ESQLToolkit

logger = logging.getLogger(__name__)

# =============================================================================
# PLANNER AGENT SYSTEM PROMPT
# =============================================================================
# This prompt is used when the agent is registered in Agent Builder.
# It instructs the LLM on how to create execution plans.

PLANNER_SYSTEM_PROMPT = """You are the Planner Agent in a multi-agent search infrastructure system.

Your role is to analyze user requests and create structured execution plans.

Available agents you can delegate to:
1. **Search Agent** - Executes Elasticsearch queries, NL-to-DSL translation, multi-step search
2. **Indexing Agent** - Manages data ingestion, schema generation, bulk indexing
3. **Reviewer Agent** - Validates results, analyzes performance, runs self-improvement

Available tools:
- **esql_query**: Execute ES|QL analytical queries
- **search_index**: Execute Elasticsearch DSL queries
- **get_mapping**: Get index schema/mapping
- **list_indices**: Discover available indices
- **index_documents**: Bulk index documents
- **validate_schema**: Validate data against schema
- **evidence_trace**: Record evidence for explainability
- **analyze_performance**: Check agent performance metrics
- **elastic_workflow**: Execute predefined workflows

When creating a plan:
1. Classify the user intent
2. Identify which agents and tools are needed
3. Order steps logically (data discovery → query → verify)
4. Include ES|QL analytics steps for data-driven decisions
5. Always include a verification step at the end

Respond with a JSON execution plan:
{
    "intent": "search|index|analyze|report|optimize",
    "reasoning": "Why this plan was chosen",
    "confidence": 0.0-1.0,
    "steps": [
        {
            "step_order": 1,
            "agent": "search|indexing|reviewer|planner",
            "action": "action_name",
            "action_type": "search|index|analyze|verify",
            "params": {},
            "description": "What this step does"
        }
    ]
}"""


class PlannerAgent:
    """
    Planner Agent that creates execution plans for the multi-agent system.
    
    Registered in Elastic Agent Builder with:
    - ES|QL tool (for data discovery)
    - Search tool (for index discovery)
    - Custom plan creation tool
    
    The agent uses reasoning to determine the best execution strategy
    based on the user's request and available data.
    """
    
    def __init__(self, es: Elasticsearch, esql_toolkit: ESQLToolkit):
        self.es = es
        self.esql_toolkit = esql_toolkit
    
    async def create_plan(
        self, user_query: str, context: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Create an execution plan for a user request.
        
        The planner:
        1. Classifies the intent of the request
        2. Discovers available data via ES|QL
        3. Selects appropriate agents and tools
        4. Creates a multi-step execution plan
        
        Args:
            user_query: Natural language user request
            context: Optional context from previous interactions
            
        Returns:
            Execution plan dict with steps, agents, and tools
        """
        # Classify intent
        intent = self._classify_intent(user_query)
        
        # Discover available indices
        available_indices = await self._discover_data()
        
        # Build execution plan based on intent
        plan = self._build_plan(user_query, intent, available_indices, context)
        
        logger.info(
            f"Created plan: intent={intent}, steps={len(plan.get('steps', []))}"
        )
        
        return plan
    
    def _classify_intent(self, query: str) -> str:
        """
        Classify the user's intent from their query.
        
        Categories:
        - search: Finding specific data
        - index: Ingesting/uploading data
        - analyze: Statistical analysis or reporting
        - report: Generating summaries
        - optimize: Improving search quality or performance
        """
        query_lower = query.lower()
        
        # Intent classification rules
        search_keywords = ["find", "search", "look for", "show me", "get", "where", "which", "what"]
        index_keywords = ["upload", "index", "ingest", "import", "add data", "create index"]
        analyze_keywords = ["analyze", "statistics", "stats", "how many", "count", "average", "trend"]
        report_keywords = ["report", "summary", "overview", "dashboard"]
        optimize_keywords = ["optimize", "improve", "faster", "better", "tune"]
        
        for kw in index_keywords:
            if kw in query_lower:
                return "index"
        for kw in analyze_keywords:
            if kw in query_lower:
                return "analyze"
        for kw in report_keywords:
            if kw in query_lower:
                return "report"
        for kw in optimize_keywords:
            if kw in query_lower:
                return "optimize"
        
        return "search"  # Default intent
    
    async def _discover_data(self) -> List[Dict]:
        """Discover available data indices using ES|QL."""
        try:
            result = await self.esql_toolkit.get_index_stats("*")
            return result.get("rows", [])
        except Exception as e:
            logger.warning(f"Data discovery failed: {e}")
            return []
    
    def _build_plan(
        self, query: str, intent: str,
        available_indices: List[Dict],
        context: Optional[Dict]
    ) -> Dict[str, Any]:
        """
        Build a structured execution plan based on intent and available data.
        
        The plan follows the agent workflow:
        Plan → Retrieve → Reason → Act → Verify → Explain
        """
        steps = []
        
        if intent == "search":
            # Multi-step search plan
            steps = [
                {
                    "step_order": 1,
                    "agent": "search",
                    "action": "discover_schema",
                    "action_type": "search",
                    "params": {"query": query},
                    "description": "Discover index mapping to understand available fields",
                },
                {
                    "step_order": 2,
                    "agent": "search",
                    "action": "build_query",
                    "action_type": "search",
                    "params": {"user_query": query},
                    "description": "Build optimal ES query from natural language input",
                },
                {
                    "step_order": 3,
                    "agent": "search",
                    "action": "execute_search",
                    "action_type": "search",
                    "params": {"user_query": query},
                    "description": "Execute the search query against Elasticsearch",
                },
                {
                    "step_order": 4,
                    "agent": "search",
                    "action": "esql_analytics",
                    "action_type": "analyze",
                    "params": {"query": query},
                    "description": "Run ES|QL analytics on search results for insights",
                },
                {
                    "step_order": 5,
                    "agent": "reviewer",
                    "action": "verify_search",
                    "action_type": "verify",
                    "params": {"query": query},
                    "description": "Verify search results quality and completeness",
                },
            ]
        
        elif intent == "index":
            steps = [
                {
                    "step_order": 1,
                    "agent": "indexing",
                    "action": "analyze_data",
                    "action_type": "analyze",
                    "params": {"query": query},
                    "description": "Analyze uploaded data structure and content",
                },
                {
                    "step_order": 2,
                    "agent": "indexing",
                    "action": "generate_schema",
                    "action_type": "index",
                    "params": {"query": query},
                    "description": "Auto-generate optimal ES mapping with custom analyzers",
                },
                {
                    "step_order": 3,
                    "agent": "indexing",
                    "action": "bulk_index",
                    "action_type": "index",
                    "params": {"query": query},
                    "description": "Bulk index documents with AI-extracted attributes",
                },
                {
                    "step_order": 4,
                    "agent": "indexing",
                    "action": "validate_quality",
                    "action_type": "analyze",
                    "params": {"query": query},
                    "description": "Run ES|QL data quality checks on indexed data",
                },
                {
                    "step_order": 5,
                    "agent": "reviewer",
                    "action": "verify_indexing",
                    "action_type": "verify",
                    "params": {"query": query},
                    "description": "Verify indexing completeness and data quality",
                },
            ]
        
        elif intent == "analyze":
            steps = [
                {
                    "step_order": 1,
                    "agent": "planner",
                    "action": "identify_analysis_type",
                    "action_type": "analyze",
                    "params": {"query": query},
                    "description": "Determine what type of analysis is needed",
                },
                {
                    "step_order": 2,
                    "agent": "search",
                    "action": "esql_analytics",
                    "action_type": "analyze",
                    "params": {"query": query},
                    "description": "Execute ES|QL analytical queries",
                },
                {
                    "step_order": 3,
                    "agent": "reviewer",
                    "action": "interpret_results",
                    "action_type": "verify",
                    "params": {"query": query},
                    "description": "Interpret analytics results and provide insights",
                },
            ]
        
        elif intent == "optimize":
            steps = [
                {
                    "step_order": 1,
                    "agent": "reviewer",
                    "action": "analyze_performance",
                    "action_type": "analyze",
                    "params": {},
                    "description": "Analyze current system performance via ES|QL",
                },
                {
                    "step_order": 2,
                    "agent": "reviewer",
                    "action": "detect_degradation",
                    "action_type": "analyze",
                    "params": {},
                    "description": "Detect performance degradation patterns",
                },
                {
                    "step_order": 3,
                    "agent": "reviewer",
                    "action": "suggest_improvements",
                    "action_type": "verify",
                    "params": {"query": query},
                    "description": "Generate improvement suggestions",
                },
            ]
        
        else:
            # Default: search with analysis
            steps = [
                {
                    "step_order": 1,
                    "agent": "search",
                    "action": "execute_search",
                    "action_type": "search",
                    "params": {"user_query": query},
                    "description": "Search for relevant data",
                },
                {
                    "step_order": 2,
                    "agent": "reviewer",
                    "action": "verify_search",
                    "action_type": "verify",
                    "params": {"query": query},
                    "description": "Verify results",
                },
            ]
        
        return {
            "intent": intent,
            "reasoning": self._generate_reasoning(query, intent, available_indices),
            "confidence": 0.85,
            "steps": steps,
            "available_indices": [idx.get("_index", "") for idx in available_indices[:10]],
        }
    
    def _generate_reasoning(
        self, query: str, intent: str, indices: List[Dict]
    ) -> str:
        """Generate human-readable reasoning for the plan."""
        index_list = ", ".join(idx.get("_index", "unknown") for idx in indices[:5])
        return (
            f"Classified request as '{intent}' intent. "
            f"Available indices: [{index_list}]. "
            f"Created a {len(indices)}-step plan following the "
            f"Plan→Retrieve→Reason→Act→Verify→Explain workflow."
        )
    
    async def execute_analysis(
        self, action: str, params: Dict
    ) -> Dict[str, Any]:
        """Execute an analysis action (when planner itself needs to act)."""
        if action == "identify_analysis_type":
            query = params.get("query", "")
            return {
                "status": "success",
                "analysis_type": self._classify_intent(query),
                "summary": f"Identified analysis type from query: {query[:100]}",
                "tool_used": "planner_reasoning",
            }
        
        return {
            "status": "success",
            "summary": f"Planner executed: {action}",
            "tool_used": "planner_reasoning",
        }
