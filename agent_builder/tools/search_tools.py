"""
Search Tools for Agent Builder
================================
Custom search tools that Agent Builder agents use to query Elasticsearch
indices with various strategies: DSL queries, semantic search, and
filtered aggregations.
"""

import json
import logging
from typing import Any, Dict, List, Optional

from elasticsearch import Elasticsearch

logger = logging.getLogger(__name__)


class SearchToolkit:
    """
    Toolkit providing Elasticsearch search capabilities to agents.
    
    Supports multiple search strategies:
    - Full-text search with custom analyzers
    - Filtered boolean queries
    - Aggregation queries for analytics
    - Semantic/vector search (when configured)
    - Multi-index search
    """
    
    def __init__(self, es: Elasticsearch):
        self.es = es
    
    async def search_index(
        self,
        index_name: str,
        query_body: Dict[str, Any],
        size: int = 20,
        explain: bool = False,
    ) -> Dict[str, Any]:
        """
        Search tool: Execute an Elasticsearch DSL query.
        
        This is the primary search tool used by the Search Agent.
        It executes a full Elasticsearch query DSL body against
        the specified index and returns formatted results.
        
        Args:
            index_name: Target Elasticsearch index
            query_body: Complete ES query DSL body
            size: Maximum results to return
            explain: Include scoring explanation for evidence traces
        """
        try:
            result = self.es.search(
                index=index_name,
                body=query_body,
                size=size,
                explain=explain,
            )
            
            hits = result.get("hits", {})
            total = hits.get("total", {}).get("value", 0)
            documents = []
            
            for hit in hits.get("hits", []):
                doc = hit.get("_source", {})
                doc["_id"] = hit.get("_id")
                doc["_score"] = hit.get("_score")
                if explain and "_explanation" in hit:
                    doc["_explanation"] = hit["_explanation"]
                documents.append(doc)
            
            return {
                "status": "success",
                "tool_used": "elasticsearch_search",
                "total_hits": total,
                "result_count": len(documents),
                "data": documents,
                "es_query": json.dumps(query_body),
                "aggregations": result.get("aggregations", {}),
            }
            
        except Exception as e:
            logger.error(f"Search failed on {index_name}: {e}")
            return {
                "status": "error",
                "error": str(e),
                "es_query": json.dumps(query_body),
            }
    
    async def get_index_mapping(self, index_name: str) -> Dict[str, Any]:
        """
        Search tool: Get the mapping (schema) of an Elasticsearch index.
        
        The Search Agent uses this to understand what fields are
        available before constructing queries. Critical for the
        multi-step reasoning process.
        """
        try:
            mapping = self.es.indices.get_mapping(index=index_name)
            return {
                "status": "success",
                "tool_used": "get_mapping",
                "mapping": mapping,
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    async def list_indices(self, pattern: str = "*") -> Dict[str, Any]:
        """
        Search tool: List available Elasticsearch indices.
        
        Used by the Planner Agent to discover what data is
        available in the system.
        """
        try:
            indices = self.es.cat.indices(
                index=pattern, format="json", h="index,docs.count,store.size,health"
            )
            
            # Filter out system indices
            user_indices = [
                idx for idx in indices
                if not idx.get("index", "").startswith(".")
            ]
            
            return {
                "status": "success",
                "tool_used": "list_indices",
                "indices": user_indices,
                "count": len(user_indices),
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    async def aggregate(
        self,
        index_name: str,
        aggs: Dict[str, Any],
        query: Optional[Dict] = None,
    ) -> Dict[str, Any]:
        """
        Search tool: Execute aggregation queries for analytics.
        
        Agents use this for data summarization, statistical
        analysis, and pattern detection.
        """
        try:
            body = {"size": 0, "aggs": aggs}
            if query:
                body["query"] = query
            
            result = self.es.search(index=index_name, body=body)
            
            return {
                "status": "success",
                "tool_used": "aggregation",
                "aggregations": result.get("aggregations", {}),
                "total_docs": result.get("hits", {}).get("total", {}).get("value", 0),
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    async def multi_search(
        self, searches: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Search tool: Execute multiple searches in a single request.
        
        Efficient for parallel data retrieval across multiple
        indices or with different query strategies.
        """
        try:
            body = []
            for search in searches:
                body.append({"index": search.get("index", "*")})
                body.append(search.get("body", {"query": {"match_all": {}}}))
            
            result = self.es.msearch(body=body)
            
            responses = []
            for resp in result.get("responses", []):
                hits = resp.get("hits", {})
                responses.append({
                    "total": hits.get("total", {}).get("value", 0),
                    "hits": [h.get("_source", {}) for h in hits.get("hits", [])],
                })
            
            return {
                "status": "success",
                "tool_used": "multi_search",
                "responses": responses,
                "search_count": len(responses),
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    async def build_smart_query(
        self,
        index_name: str,
        user_query: str,
        mapping: Dict,
    ) -> Dict[str, Any]:
        """
        Search tool: Build an intelligent ES query from natural language.
        
        Analyzes the index mapping and user query to construct
        an optimal Elasticsearch DSL query with:
        - Appropriate field matching (text vs keyword)
        - Range filters for numeric fields
        - Boosting for relevant fields
        
        This is the core NL→DSL translation used by the Search Agent.
        """
        # Extract field info from mapping
        fields = self._extract_fields(mapping)
        
        # Build a bool query that covers text and filters
        bool_query = {"bool": {"must": [], "should": [], "filter": []}}
        
        # Add multi-match for text fields
        text_fields = [f["name"] for f in fields if f["type"] in ("text", "match_only_text")]
        if text_fields:
            bool_query["bool"]["should"].append({
                "multi_match": {
                    "query": user_query,
                    "fields": text_fields,
                    "type": "best_fields",
                    "fuzziness": "AUTO",
                }
            })
            bool_query["bool"]["minimum_should_match"] = 1
        
        query_body = {"query": bool_query}
        
        return {
            "status": "success",
            "query_body": query_body,
            "fields_used": [f["name"] for f in fields[:10]],
        }
    
    def _extract_fields(self, mapping: Dict) -> List[Dict]:
        """Extract field information from an ES mapping."""
        fields = []
        
        def _traverse(properties, prefix=""):
            for name, config in properties.items():
                full_name = f"{prefix}.{name}" if prefix else name
                field_type = config.get("type", "object")
                fields.append({
                    "name": full_name,
                    "type": field_type,
                    "has_keyword": "keyword" in str(config.get("fields", {})),
                })
                if "properties" in config:
                    _traverse(config["properties"], full_name)
        
        # Navigate through the mapping structure
        for idx_name, idx_config in mapping.items():
            props = idx_config.get("mappings", {}).get("properties", {})
            _traverse(props)
        
        return fields
