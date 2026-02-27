"""
Configuration for Elastic Agent Builder Integration
=====================================================
Central configuration for all agent definitions, Elasticsearch connections,
and Kibana Agent Builder API settings.

This file contains all configurable constants for the multi-agent system.
Modify these values to match your Elasticsearch deployment.
"""

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

# =============================================================================
# ELASTICSEARCH CONNECTION
# =============================================================================

ES_CLOUD_ID = os.getenv("ES_CLOUD_ID", "")
ES_URL = os.getenv("ES_URL", "https://localhost:9200")
ES_API_KEY = os.getenv("ES_API_KEY", "")
ES_USERNAME = os.getenv("ES_USERNAME", "elastic")
ES_PASSWORD = os.getenv("ES_PASSWORD", "changeme")

# Kibana connection for Agent Builder API
KIBANA_URL = os.getenv("KIBANA_URL", "https://localhost:5601")
KIBANA_API_KEY = os.getenv("KIBANA_API_KEY", ES_API_KEY)

# =============================================================================
# LLM CONFIGURATION
# =============================================================================

# Agent Builder uses Elastic's built-in LLM connectors
LLM_CONNECTOR_ID = os.getenv("LLM_CONNECTOR_ID", "")
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o")

# =============================================================================
# INDEX NAMES
# =============================================================================

# Core data indices (populated by ingestion)
DATA_INDEX_PREFIX = "tensile-"
PRODUCTS_INDEX = f"{DATA_INDEX_PREFIX}products"
HOSPITALS_INDEX = f"{DATA_INDEX_PREFIX}hospitals"

# Agent system indices (created automatically)
AGENT_ACTIONS_INDEX = "agent-actions-log"       # Every agent action is logged here
AGENT_EVIDENCE_INDEX = "agent-evidence-traces"   # Evidence traces for explainability
AGENT_METRICS_INDEX = "agent-performance-metrics" # Self-improvement analytics
AGENT_POLICIES_INDEX = "agent-guardrails-policies" # Safety guardrails
AGENT_PLANS_INDEX = "agent-execution-plans"       # Planner agent stores plans here

# =============================================================================
# AGENT ROLES
# =============================================================================

AGENT_ROLES = {
    "planner": {
        "name": "Planner Agent",
        "description": "Analyzes user requests, creates execution plans, and coordinates other agents",
        "tools": ["esql_analytics", "search_index", "create_plan"],
        "priority": "high",
    },
    "indexing": {
        "name": "Indexing Agent",
        "description": "Manages data ingestion: schema generation, field extraction, bulk indexing",
        "tools": ["esql_analytics", "index_documents", "validate_schema"],
        "priority": "medium",
    },
    "search": {
        "name": "Search Agent",
        "description": "Executes multi-step search queries with evidence traces",
        "tools": ["search_index", "esql_query", "get_mapping", "evidence_trace"],
        "priority": "high",
    },
    "reviewer": {
        "name": "Reviewer Agent",
        "description": "Analyzes agent performance, identifies patterns, suggests improvements",
        "tools": ["esql_analytics", "analyze_performance", "update_policies"],
        "priority": "low",
    },
}

# =============================================================================
# ES|QL QUERY TEMPLATES
# =============================================================================

ESQL_TEMPLATES = {
    # Search analytics - how agents are performing
    "agent_performance": """
        FROM {actions_index}
        | WHERE agent_role == "{role}"
        | WHERE @timestamp > NOW() - {time_range}
        | STATS 
            total_actions = COUNT(*),
            avg_latency_ms = AVG(latency_ms),
            success_rate = AVG(CASE(status == "success", 1, 0)) * 100,
            avg_result_count = AVG(result_count)
        | EVAL performance_grade = CASE(
            success_rate >= 95 AND avg_latency_ms < 500, "excellent",
            success_rate >= 80 AND avg_latency_ms < 1000, "good",
            success_rate >= 60, "needs_improvement",
            "critical"
          )
    """,
    
    # Data quality check after ingestion
    "data_quality_check": """
        FROM {index_name}
        | STATS 
            total_docs = COUNT(*),
            null_fields = SUM(CASE({field_name} IS NULL, 1, 0)),
            unique_values = COUNT_DISTINCT({field_name})
        | EVAL null_percentage = (null_fields * 100.0) / total_docs
        | EVAL quality = CASE(
            null_percentage < 5, "high",
            null_percentage < 20, "medium",
            "low"
          )
    """,
    
    # Search pattern analysis
    "search_patterns": """
        FROM {actions_index}
        | WHERE action_type == "search"
        | WHERE @timestamp > NOW() - {time_range}
        | STATS 
            query_count = COUNT(*),
            avg_results = AVG(result_count),
            zero_result_pct = AVG(CASE(result_count == 0, 1, 0)) * 100
        BY query_category
        | SORT query_count DESC
        | LIMIT 20
    """,
    
    # Evidence trace retrieval
    "evidence_trace": """
        FROM {evidence_index}
        | WHERE action_id == "{action_id}"
        | SORT step_order ASC
        | KEEP step_order, step_name, tool_used, input_summary, output_summary, 
               confidence_score, es_query_used, documents_examined
    """,
    
    # Self-improvement: detect degrading metrics
    "detect_degradation": """
        FROM {metrics_index}
        | WHERE @timestamp > NOW() - 7d
        | STATS 
            recent_success = AVG(CASE(@timestamp > NOW() - 1d AND status == "success", 1, 0)) * 100,
            week_success = AVG(CASE(status == "success", 1, 0)) * 100,
            recent_latency = AVG(CASE(@timestamp > NOW() - 1d, latency_ms, NULL)),
            week_latency = AVG(latency_ms)
        BY agent_role
        | EVAL success_delta = recent_success - week_success
        | EVAL latency_delta = recent_latency - week_latency
        | EVAL needs_attention = CASE(
            success_delta < -10 OR latency_delta > 500, true,
            false
          )
        | WHERE needs_attention == true
    """,
    
    # Guardrails policy check
    "check_policy": """
        FROM {policies_index}
        | WHERE policy_active == true
        | WHERE action_type == "{action_type}"
        | KEEP policy_name, condition, action_on_violation, severity
        | SORT severity DESC
    """,
    
    # Product search with aggregations
    "product_analytics": """
        FROM {index_name}
        | STATS 
            total_products = COUNT(*),
            avg_price = AVG(price),
            brands = COUNT_DISTINCT(brand),
            categories = COUNT_DISTINCT(category)
        | EVAL data_richness = CASE(
            brands > 10 AND categories > 5, "rich",
            brands > 3, "moderate",
            "limited"
          )
    """,
}

# =============================================================================
# WORKFLOW CONFIGURATION
# =============================================================================

WORKFLOW_DIR = os.path.join(os.path.dirname(__file__), "workflows")

# =============================================================================
# EVIDENCE TRACE SETTINGS
# =============================================================================

EVIDENCE_TRACE_ENABLED = True
EVIDENCE_TRACE_DETAIL_LEVEL = "full"  # "minimal", "standard", "full"
MAX_EVIDENCE_DOCS = 10  # Max documents shown per evidence step

# =============================================================================
# SELF-IMPROVEMENT SETTINGS
# =============================================================================

SELF_IMPROVEMENT_ENABLED = True
SELF_IMPROVEMENT_INTERVAL_HOURS = 6  # How often reviewer runs analysis
PERFORMANCE_THRESHOLD_SUCCESS = 0.80  # Below this triggers alert
PERFORMANCE_THRESHOLD_LATENCY = 2000  # ms, above this triggers alert

# =============================================================================
# GUARDRAILS
# =============================================================================

DEFAULT_POLICIES = [
    {
        "policy_name": "max_bulk_operations",
        "description": "Limit bulk indexing to 10000 docs per batch",
        "action_type": "index",
        "condition": "batch_size > 10000",
        "action_on_violation": "reduce_batch",
        "severity": "medium",
        "policy_active": True,
    },
    {
        "policy_name": "require_schema_validation",
        "description": "All indexing must pass schema validation first", 
        "action_type": "index",
        "condition": "schema_validated == false",
        "action_on_violation": "block_and_notify",
        "severity": "high",
        "policy_active": True,
    },
    {
        "policy_name": "sensitive_field_protection",
        "description": "Block modifications to system indices",
        "action_type": "delete",
        "condition": "index_name LIKE '.%' OR index_name LIKE 'agent-%'",
        "action_on_violation": "block_and_log",
        "severity": "critical", 
        "policy_active": True,
    },
    {
        "policy_name": "query_complexity_limit",
        "description": "Limit ES|QL queries to prevent resource exhaustion",
        "action_type": "search",
        "condition": "estimated_scan_docs > 1000000",
        "action_on_violation": "add_limit_clause",
        "severity": "medium",
        "policy_active": True,
    },
]
