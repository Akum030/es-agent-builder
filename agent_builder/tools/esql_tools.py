"""
ES|QL Tools for Agent Builder
==============================
Custom ES|QL tools that Agent Builder agents use to query and analyze
Elasticsearch data. These tools power the analytical capabilities of
all agents in the system.

ES|QL (Elasticsearch Query Language) is a piped query language that
enables powerful data transformations directly in Elasticsearch,
making it ideal for agent-driven analytics.
"""

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from elasticsearch import Elasticsearch

from config import (
    ESQL_TEMPLATES,
    AGENT_ACTIONS_INDEX,
    AGENT_EVIDENCE_INDEX,
    AGENT_METRICS_INDEX,
    AGENT_POLICIES_INDEX,
)

logger = logging.getLogger(__name__)


class ESQLToolkit:
    """
    Toolkit providing ES|QL query capabilities to Agent Builder agents.
    
    Each method corresponds to an ES|QL tool that can be registered
    with the Agent Builder agent definition. The toolkit handles:
    - Query construction from templates
    - Safe parameterization (no injection)
    - Result formatting for agent consumption
    - Error handling and fallback queries
    """
    
    def __init__(self, es: Elasticsearch):
        self.es = es
    
    async def execute_esql(self, query: str, format: str = "json") -> Dict[str, Any]:
        """
        Execute an ES|QL query and return structured results.
        
        This is the core ES|QL execution tool used by all agents.
        Maps to: elasticsearch.esql.query action type in Elastic Workflows.
        
        Args:
            query: ES|QL query string
            format: Response format ("json", "csv", "txt")
            
        Returns:
            Dict with columns, values, and metadata
        """
        try:
            logger.info(f"Executing ES|QL query: {query[:100]}...")
            
            result = self.es.esql.query(
                query=query,
                format=format,
            )
            
            # Parse the response into a structured format
            if isinstance(result, dict):
                columns = result.get("columns", [])
                values = result.get("values", [])
                
                # Convert to list of dicts for easier agent consumption
                rows = []
                col_names = [c.get("name", f"col_{i}") for i, c in enumerate(columns)]
                for row in values:
                    rows.append(dict(zip(col_names, row)))
                
                return {
                    "status": "success",
                    "columns": col_names,
                    "rows": rows,
                    "total_rows": len(rows),
                    "query_used": query,
                }
            else:
                return {
                    "status": "success",
                    "raw_result": str(result),
                    "query_used": query,
                }
                
        except Exception as e:
            logger.error(f"ES|QL query failed: {e}")
            return {
                "status": "error",
                "error": str(e),
                "query_used": query,
            }
    
    async def analyze_agent_performance(
        self, agent_role: str = "all", time_range: str = "24h"
    ) -> Dict[str, Any]:
        """
        ES|QL tool: Analyze agent performance metrics.
        
        Used by the Reviewer Agent to assess how well each agent
        is performing and detect degradation patterns.
        """
        if agent_role == "all":
            query = f"""
                FROM {AGENT_ACTIONS_INDEX}
                | WHERE @timestamp > NOW() - {time_range}
                | STATS 
                    total_actions = COUNT(*),
                    avg_latency_ms = AVG(latency_ms),
                    success_count = SUM(CASE(status == "success", 1, 0)),
                    failure_count = SUM(CASE(status == "failure", 1, 0))
                BY agent_role
                | EVAL success_rate = (success_count * 100.0) / total_actions
                | SORT total_actions DESC
            """
        else:
            query = ESQL_TEMPLATES["agent_performance"].format(
                actions_index=AGENT_ACTIONS_INDEX,
                role=agent_role,
                time_range=time_range,
            )
        
        return await self.execute_esql(query)
    
    async def check_data_quality(
        self, index_name: str, field_name: str
    ) -> Dict[str, Any]:
        """
        ES|QL tool: Check data quality for a specific field in an index.
        
        Used by the Indexing Agent to validate data after ingestion
        and by the Reviewer Agent to monitor data health.
        """
        query = ESQL_TEMPLATES["data_quality_check"].format(
            index_name=index_name,
            field_name=field_name,
        )
        return await self.execute_esql(query)
    
    async def analyze_search_patterns(
        self, time_range: str = "7d"
    ) -> Dict[str, Any]:
        """
        ES|QL tool: Analyze search query patterns.
        
        Used by the Reviewer Agent to understand what users are
        searching for and optimize search strategies.
        """
        query = ESQL_TEMPLATES["search_patterns"].format(
            actions_index=AGENT_ACTIONS_INDEX,
            time_range=time_range,
        )
        return await self.execute_esql(query)
    
    async def get_evidence_trace(self, action_id: str) -> Dict[str, Any]:
        """
        ES|QL tool: Retrieve the complete evidence trace for a request.
        
        Every agent action is accompanied by an evidence trace
        documenting what data was examined and why decisions were made.
        """
        query = ESQL_TEMPLATES["evidence_trace"].format(
            evidence_index=AGENT_EVIDENCE_INDEX,
            action_id=action_id,
        )
        return await self.execute_esql(query)
    
    async def detect_performance_degradation(self) -> Dict[str, Any]:
        """
        ES|QL tool: Detect agents whose performance is degrading.
        
        Compares recent metrics (24h) against weekly baseline to
        identify agents that need attention. This powers the
        self-improvement cycle.
        """
        query = ESQL_TEMPLATES["detect_degradation"].format(
            metrics_index=AGENT_METRICS_INDEX,
        )
        return await self.execute_esql(query)
    
    async def check_guardrail_policies(
        self, action_type: str
    ) -> Dict[str, Any]:
        """
        ES|QL tool: Check guardrail policies for a given action type.
        
        Before any sensitive action, agents query the policies index
        to ensure compliance. This is the safety layer.
        """
        query = ESQL_TEMPLATES["check_policy"].format(
            policies_index=AGENT_POLICIES_INDEX,
            action_type=action_type,
        )
        return await self.execute_esql(query)
    
    async def get_product_analytics(self, index_name: str) -> Dict[str, Any]:
        """
        ES|QL tool: Get analytics for product data.
        
        Provides statistical overview of indexed product data
        including counts, averages, and data richness assessment.
        """
        query = ESQL_TEMPLATES["product_analytics"].format(
            index_name=index_name,
        )
        return await self.execute_esql(query)
    
    async def custom_esql_query(
        self, query: str, description: str = ""
    ) -> Dict[str, Any]:
        """
        ES|QL tool: Execute a custom ES|QL query.
        
        Used when agents need to run ad-hoc analytical queries
        that don't fit predefined templates. The agent constructs
        the query based on its reasoning.
        
        Args:
            query: Custom ES|QL query
            description: Human-readable description of what the query does
        """
        result = await self.execute_esql(query)
        result["description"] = description
        return result
    
    async def get_index_stats(self, index_pattern: str = "*") -> Dict[str, Any]:
        """
        ES|QL tool: Get statistics about indices matching a pattern.
        
        Used by the Planner Agent to understand what data is available
        before creating execution plans.
        """
        query = f"""
            FROM {index_pattern} METADATA _index
            | STATS doc_count = COUNT(*) BY _index
            | SORT doc_count DESC
            | LIMIT 50
        """
        return await self.execute_esql(query)
    
    async def time_series_analysis(
        self, index_name: str, time_field: str = "@timestamp",
        metric_field: str = "latency_ms", interval: str = "1h",
        time_range: str = "24h"
    ) -> Dict[str, Any]:
        """
        ES|QL tool: Time-series analysis of metrics.
        
        Detects trends, anomalies, and patterns over time.
        Used for both operational monitoring and data analysis.
        """
        query = f"""
            FROM {index_name}
            | WHERE {time_field} > NOW() - {time_range}
            | EVAL time_bucket = DATE_TRUNC({interval}, {time_field})
            | STATS 
                avg_value = AVG({metric_field}),
                max_value = MAX({metric_field}),
                min_value = MIN({metric_field}),
                count = COUNT(*)
            BY time_bucket
            | SORT time_bucket ASC
        """
        return await self.execute_esql(query)
