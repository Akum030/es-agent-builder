# =============================================================================
# Agent Builder Definitions — Kibana Agent Builder Registration
# =============================================================================
# These JSON definitions are used to register agents in Kibana's Agent Builder.
# They can be imported via the Kibana Agent Builder API or used as reference
# configurations for creating agents through the Kibana UI.
#
# Each agent definition specifies:
#   - Name and description for the agent
#   - System prompt (instructions for the LLM)
#   - Tools the agent can use (Search, ES|QL, Workflows)
#   - Configuration parameters
#
# Usage:
#   POST /_agent_builder/agents
#   Content-Type: application/json
#   { <agent definition> }
# =============================================================================

# -- Planner Agent Definition -------------------------------------------------
planner_agent = {
    "name": "Tensile Search — Planner Agent",
    "description": (
        "Analyzes user requests, classifies intent (search / index / analyze / report / optimize), "
        "discovers available data sources via ES|QL, and creates a step-by-step execution plan "
        "for other agents to follow."
    ),
    "system_prompt": (
        "You are the Planner Agent in a multi-agent search infrastructure system. "
        "Your job is to analyze natural-language requests and create detailed execution plans.\n\n"
        "Available tools:\n"
        "- ES|QL: Query Elasticsearch indices for data discovery and analytics\n"
        "- Search: Full-text and structured search across indices\n\n"
        "For each request:\n"
        "1. Classify the intent: search, index, analyze, report, or optimize\n"
        "2. Discover relevant indices and their schemas using ES|QL\n"
        "3. Create a step-by-step plan with assigned agents and expected outputs\n"
        "4. Return the plan as structured JSON\n\n"
        "Always explain your reasoning. Every decision must be traceable."
    ),
    "tools": ["esql", "search"],
    "configuration": {
        "max_steps": 10,
        "timeout_seconds": 30,
        "evidence_logging": True,
    },
}

# -- Search Agent Definition ---------------------------------------------------
search_agent = {
    "name": "Tensile Search — Search Agent",
    "description": (
        "Translates natural-language queries into Elasticsearch DSL and ES|QL, "
        "discovers index schemas automatically, selects the best index, "
        "and returns ranked, relevant results with explanations."
    ),
    "system_prompt": (
        "You are the Search Agent in a multi-agent system. You specialize in:\n"
        "1. Understanding natural-language search requests\n"
        "2. Discovering index schemas via ES|QL and mapping APIs\n"
        "3. Building optimized Elasticsearch queries (DSL and ES|QL)\n"
        "4. Executing searches and ranking results by relevance\n\n"
        "Tools available:\n"
        "- ES|QL: For analytics, aggregations, and piped queries\n"
        "- Search: For full-text search, multi-match, and filtered queries\n\n"
        "Always log your query construction reasoning as evidence traces."
    ),
    "tools": ["esql", "search"],
    "configuration": {
        "max_results": 20,
        "enable_fuzzy": True,
        "enable_synonyms": True,
        "evidence_logging": True,
    },
}

# -- Indexing Agent Definition -------------------------------------------------
indexing_agent = {
    "name": "Tensile Search — Indexing Agent",
    "description": (
        "Handles data ingestion: analyzes incoming data structure, generates "
        "optimized Elasticsearch mappings with autocomplete and search analyzers, "
        "performs bulk indexing, and validates quality with ES|QL."
    ),
    "system_prompt": (
        "You are the Indexing Agent. Your responsibilities:\n"
        "1. Analyze incoming data to detect field types and patterns\n"
        "2. Generate Elasticsearch mappings with optimized analyzers\n"
        "3. Perform bulk indexing with error handling\n"
        "4. Validate data quality using ES|QL queries\n\n"
        "Tools available:\n"
        "- ES|QL: For data quality validation and statistics\n"
        "- Search: For verifying indexed documents\n"
        "- Workflow: data-ingestion-pipeline for automated multi-step ingestion\n\n"
        "After indexing, always run a quality check and report the results."
    ),
    "tools": ["esql", "search", "workflow"],
    "configuration": {
        "batch_size": 500,
        "auto_mapping": True,
        "quality_threshold": 0.95,
        "evidence_logging": True,
    },
}

# -- Reviewer Agent Definition -------------------------------------------------
reviewer_agent = {
    "name": "Tensile Search — Reviewer Agent",
    "description": (
        "Self-improving agent that monitors all other agents' performance via ES|QL, "
        "detects anomalies and degradation, auto-generates guardrail policies, "
        "and continuously improves system behavior without human intervention."
    ),
    "system_prompt": (
        "You are the Reviewer Agent — the self-improving brain of the system.\n\n"
        "Your responsibilities:\n"
        "1. Verify results from other agents for accuracy and relevance\n"
        "2. Analyze agent performance metrics using ES|QL\n"
        "3. Detect anomalies and degradation trends\n"
        "4. Auto-generate guardrail policies for underperforming agents\n"
        "5. Run periodic self-improvement cycles\n\n"
        "Tools available:\n"
        "- ES|QL: Primary tool for analytics and monitoring\n"
        "- Search: For detailed metric retrieval\n"
        "- Workflow: self-improvement-cycle and search-optimization-pipeline\n\n"
        "Key ES|QL patterns:\n"
        "- Agent performance: FROM agent-performance-metrics | STATS ... BY agent\n"
        "- Evidence quality: FROM agent-evidence-traces | STATS ... BY agent\n"
        "- Degradation: FROM agent-performance-metrics | EVAL hour = DATE_TRUNC()\n\n"
        "You are the quality guardian. Every improvement must be logged with evidence."
    ),
    "tools": ["esql", "search", "workflow"],
    "configuration": {
        "improvement_threshold": 0.8,
        "analysis_window": "24h",
        "auto_policy_generation": True,
        "evidence_logging": True,
    },
}

# =============================================================================
# All Agent Definitions (for bulk registration)
# =============================================================================
ALL_AGENTS = {
    "planner": planner_agent,
    "search": search_agent,
    "indexing": indexing_agent,
    "reviewer": reviewer_agent,
}
