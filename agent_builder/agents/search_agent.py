"""
Search Agent - Elastic Agent Builder
=======================================
The Search Agent handles all search-related operations:
- Natural language to Elasticsearch DSL translation
- Multi-step search with schema discovery
- ES|QL analytical queries on search results
- Evidence trace generation for every search

This agent demonstrates the core Agent Builder capability:
combining a reasoning model with Search and ES|QL tools
to execute multi-step search workflows autonomously.
"""

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from elasticsearch import Elasticsearch

from tools.esql_tools import ESQLToolkit
from tools.search_tools import SearchToolkit
from config import PRODUCTS_INDEX, HOSPITALS_INDEX

logger = logging.getLogger(__name__)

# =============================================================================
# SEARCH AGENT SYSTEM PROMPT
# =============================================================================

SEARCH_AGENT_SYSTEM_PROMPT = """You are the Search Agent in a multi-agent Elasticsearch system.

Your role is to execute intelligent, multi-step searches:
1. First, discover the index schema (GET mapping)
2. Then, build an optimized Elasticsearch DSL query from natural language
3. Execute the search with appropriate filters, ranges, and boosts
4. Analyze results using ES|QL for statistical insights
5. Provide clear, structured results with evidence traces

You have access to these tools:
- search_index: Execute Elasticsearch DSL queries
- get_mapping: Discover index schema
- esql_query: Run ES|QL analytical queries
- list_indices: Discover available data
- evidence_trace: Record your reasoning at each step

Key rules:
- ALWAYS discover schema before building queries
- Use keyword fields for exact matching (brand, color, category)
- Use text fields for full-text search (descriptions, names)
- Use range for numeric filters (price, ratings, wattage)
- Include confidence scores in your evidence traces
- Format results as structured data (not raw JSON)"""


class SearchAgentBuilder:
    """
    Search Agent powered by Elastic Agent Builder.
    
    Implements the multi-step search workflow:
    1. Schema Discovery - GET _mapping to understand available fields
    2. Query Construction - Build ES DSL from natural language
    3. Query Execution - Execute against Elasticsearch
    4. ES|QL Analytics - Analyze results for insights
    5. Evidence Generation - Document every decision
    """
    
    def __init__(
        self, es: Elasticsearch,
        search_toolkit: SearchToolkit,
        esql_toolkit: ESQLToolkit
    ):
        self.es = es
        self.search_toolkit = search_toolkit
        self.esql_toolkit = esql_toolkit
    
    async def execute(self, action: str, params: Dict) -> Dict[str, Any]:
        """
        Execute a search action as part of the orchestrated plan.
        
        Actions:
        - discover_schema: Get index mapping
        - build_query: Construct ES DSL from NL
        - execute_search: Run the search
        - esql_analytics: Run ES|QL analysis
        """
        if action == "discover_schema":
            return await self._discover_schema(params)
        elif action == "build_query":
            return await self._build_query(params)
        elif action == "execute_search":
            return await self._execute_search(params)
        elif action == "esql_analytics":
            return await self._esql_analytics(params)
        else:
            return {"status": "error", "error": f"Unknown action: {action}"}
    
    async def _discover_schema(self, params: Dict) -> Dict[str, Any]:
        """
        Step 1: Discover index schema to understand available fields.
        
        This is the critical first step - the agent must know what
        fields exist before it can build meaningful queries.
        """
        # Try to find the most relevant index
        indices = await self.search_toolkit.list_indices()
        available = indices.get("indices", [])
        
        # Find the best matching index
        target_index = self._find_best_index(params.get("query", ""), available)
        
        if not target_index:
            return {
                "status": "success",
                "tool_used": "list_indices",
                "summary": f"Found {len(available)} indices",
                "data": {"indices": available},
                "result_count": len(available),
            }
        
        # Get the mapping
        mapping = await self.search_toolkit.get_index_mapping(target_index)
        
        return {
            "status": "success",
            "tool_used": "get_mapping",
            "summary": f"Discovered schema for index '{target_index}'",
            "data": {
                "index": target_index,
                "mapping": mapping.get("mapping", {}),
            },
            "result_count": 1,
            "reasoning": f"Selected index '{target_index}' based on query relevance",
            "confidence": 0.9,
        }
    
    async def _build_query(self, params: Dict) -> Dict[str, Any]:
        """
        Step 2: Build an Elasticsearch DSL query from natural language.
        
        The agent reasons about the user's intent and constructs
        an optimal query with:
        - Boolean clauses (must, should, filter)
        - Field-specific matching (text vs keyword)
        - Range filters for numeric fields
        - Aggregations for analytics
        """
        user_query = params.get("user_query", "")
        
        # Discover available indices and schema
        indices = await self.search_toolkit.list_indices()
        available = indices.get("indices", [])
        target_index = self._find_best_index(user_query, available)
        
        if not target_index:
            return {
                "status": "error",
                "error": "No suitable index found for query",
            }
        
        # Get mapping for query construction
        mapping = await self.search_toolkit.get_index_mapping(target_index)
        
        # Build smart query based on mapping
        query_result = await self.search_toolkit.build_smart_query(
            target_index, user_query, mapping.get("mapping", {})
        )
        
        return {
            "status": "success",
            "tool_used": "query_builder",
            "summary": f"Built query for '{user_query}' on index '{target_index}'",
            "data": {
                "index": target_index,
                "query_body": query_result.get("query_body", {}),
                "fields_used": query_result.get("fields_used", []),
            },
            "es_query": json.dumps(query_result.get("query_body", {})),
            "confidence": 0.85,
            "reasoning": (
                f"Analyzed mapping and user intent to construct bool query. "
                f"Using fields: {query_result.get('fields_used', [])}"
            ),
        }
    
    async def _execute_search(self, params: Dict) -> Dict[str, Any]:
        """
        Step 3: Execute the search query against Elasticsearch.
        
        Runs the constructed query and returns formatted results
        with metadata for the evidence trace.
        """
        user_query = params.get("user_query", "")
        
        # Full pipeline: discover → build → execute
        indices = await self.search_toolkit.list_indices()
        available = indices.get("indices", [])
        target_index = self._find_best_index(user_query, available)
        
        if not target_index:
            # Fallback: search all indices
            target_index = "*"
        
        # Get mapping and build query
        mapping = await self.search_toolkit.get_index_mapping(target_index)
        query_result = await self.search_toolkit.build_smart_query(
            target_index, user_query, mapping.get("mapping", {})
        )
        query_body = query_result.get("query_body", {"query": {"match_all": {}}})
        
        # Execute search with explain for evidence traces
        result = await self.search_toolkit.search_index(
            index_name=target_index,
            query_body=query_body,
            size=20,
            explain=True,
        )
        
        return {
            "status": result.get("status", "error"),
            "tool_used": "elasticsearch_search",
            "summary": f"Found {result.get('total_hits', 0)} results in '{target_index}'",
            "data": result.get("data", []),
            "result_count": result.get("result_count", 0),
            "es_query": json.dumps(query_body),
            "confidence": 0.8 if result.get("result_count", 0) > 0 else 0.4,
            "reasoning": (
                f"Executed search on '{target_index}' index. "
                f"Query matched {result.get('total_hits', 0)} documents. "
                f"Returning top {result.get('result_count', 0)} results."
            ),
        }
    
    async def _esql_analytics(self, params: Dict) -> Dict[str, Any]:
        """
        Step 4: Run ES|QL analytics on search results.
        
        Uses ES|QL to provide statistical insights about the
        data, such as distributions, averages, and patterns.
        This is a key differentiator - agents don't just search,
        they analyze.
        """
        query = params.get("query", "")
        
        # Find target index
        indices = await self.search_toolkit.list_indices()
        available = indices.get("indices", [])
        target_index = self._find_best_index(query, available)
        
        if not target_index:
            return {
                "status": "success",
                "tool_used": "esql_query",
                "summary": "No specific index found for analytics",
                "data": {},
            }
        
        # Run ES|QL analytics
        esql_query = f"""
            FROM {target_index}
            | STATS 
                total_docs = COUNT(*),
                unique_fields = COUNT_DISTINCT(_id)
            | LIMIT 1
        """
        
        result = await self.esql_toolkit.execute_esql(esql_query)
        
        return {
            "status": "success",
            "tool_used": "esql_query",
            "summary": f"ES|QL analytics on '{target_index}'",
            "data": result.get("rows", []),
            "result_count": len(result.get("rows", [])),
            "es_query": esql_query,
            "confidence": 0.9,
            "reasoning": f"Ran ES|QL aggregation to provide statistical context for the search results",
        }
    
    def _find_best_index(self, query: str, indices: List[Dict]) -> Optional[str]:
        """
        Find the most relevant index for a query.
        
        Uses simple keyword matching to select the best index.
        In Agent Builder, this would be enhanced with the LLM's
        reasoning capabilities.
        """
        query_lower = query.lower()
        
        # Priority keywords for index matching
        index_keywords = {
            "product": ["product", "item", "buy", "price", "brand", "led", "bulb", "watt"],
            "hospital": ["hospital", "doctor", "health", "medical", "patient", "bed"],
        }
        
        for idx in indices:
            idx_name = idx.get("index", "")
            
            # Check keyword matches
            for category, keywords in index_keywords.items():
                if any(kw in query_lower for kw in keywords):
                    if category in idx_name.lower():
                        return idx_name
            
            # Check if index name appears in query
            if idx_name.lower() in query_lower:
                return idx_name
        
        # Return first non-system index if available
        for idx in indices:
            idx_name = idx.get("index", "")
            if not idx_name.startswith(".") and not idx_name.startswith("agent-"):
                return idx_name
        
        return None
