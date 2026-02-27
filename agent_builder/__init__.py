"""
agent_builder — Elastic Agent Builder Multi-Agent Package
==========================================================
This package implements a self-improving multi-agent system using
Elastic Agent Builder, ES|QL, and Elastic Workflows.

Agents:
  - PlannerAgent:   Analyzes requests and creates execution plans
  - SearchAgent:    Translates NL → ES DSL/ES|QL and retrieves results
  - IndexingAgent:  Ingests data with auto-schema and quality checks
  - ReviewerAgent:  Self-improving agent that monitors and optimizes

Tools:
  - ESQLToolkit:     ES|QL query execution and analytics
  - SearchToolkit:   Elasticsearch search and aggregation
  - WorkflowToolkit: Elastic Workflow execution engine

Evidence:
  - EvidenceTracker: Records every agent action for full explainability
"""

from agent_builder.orchestrator import MultiAgentOrchestrator

__all__ = ["MultiAgentOrchestrator"]
__version__ = "1.0.0"
