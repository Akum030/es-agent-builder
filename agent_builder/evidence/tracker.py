"""
Evidence Tracker - Explainable Agent Actions
==============================================
Every important agent action is accompanied by an "evidence trace"
that documents:
- What data was examined
- What queries were executed  
- Why a decision was taken
- What confidence level the agent had

This creates a complete audit trail stored in Elasticsearch,
queryable via ES|QL, and displayable in the demo.
"""

import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from elasticsearch import Elasticsearch

from config import AGENT_EVIDENCE_INDEX

logger = logging.getLogger(__name__)


class EvidenceTracker:
    """
    Tracks evidence traces for agent actions.
    
    Every agent step produces an evidence trace that is:
    1. Stored in Elasticsearch (agent-evidence-traces index)
    2. Queryable via ES|QL for analysis
    3. Returned to the user for transparency
    4. Used by the Reviewer Agent for verification
    
    Evidence traces include:
    - The tool used
    - Input/output summaries
    - ES queries executed
    - Number of documents examined
    - Confidence scores
    - Human-readable reasoning
    """
    
    def __init__(self, es: Elasticsearch):
        self.es = es
    
    def record_step(
        self,
        action_id: str,
        step_order: int,
        step_name: str,
        tool_used: str,
        input_summary: str,
        output_summary: str,
        confidence_score: float = 0.0,
        es_query_used: str = "",
        documents_examined: int = 0,
        reasoning: str = "",
    ) -> Dict[str, Any]:
        """
        Record a single evidence trace step.
        
        Called by the orchestrator after each agent action to
        create a permanent record of the decision-making process.
        
        Returns the evidence document for inclusion in the response.
        """
        trace_id = str(uuid.uuid4())[:8]
        
        trace_doc = {
            "action_id": action_id,
            "trace_id": trace_id,
            "step_order": step_order,
            "step_name": step_name,
            "tool_used": tool_used,
            "input_summary": input_summary[:500],
            "output_summary": output_summary[:500],
            "confidence_score": confidence_score,
            "es_query_used": es_query_used[:1000],
            "documents_examined": documents_examined,
            "reasoning": reasoning[:500],
            "@timestamp": datetime.now(timezone.utc).isoformat(),
        }
        
        # Store in Elasticsearch
        try:
            self.es.index(
                index=AGENT_EVIDENCE_INDEX,
                document=trace_doc,
            )
        except Exception as e:
            logger.warning(f"Failed to store evidence trace: {e}")
        
        return trace_doc
    
    def get_trace(self, action_id: str) -> List[Dict]:
        """
        Retrieve the complete evidence trace for a request.
        
        Returns all evidence steps ordered by step_order,
        providing a complete audit trail of agent decisions.
        """
        try:
            result = self.es.search(
                index=AGENT_EVIDENCE_INDEX,
                body={
                    "query": {"term": {"action_id": action_id}},
                    "sort": [{"step_order": "asc"}],
                    "size": 100,
                }
            )
            
            traces = []
            for hit in result.get("hits", {}).get("hits", []):
                traces.append(hit.get("_source", {}))
            
            return traces
            
        except Exception as e:
            logger.error(f"Failed to retrieve evidence trace: {e}")
            return []
    
    def get_summary(self, action_id: str) -> str:
        """
        Get a human-readable summary of the evidence trace.
        
        Used for the demo to show clear reasoning paths.
        """
        traces = self.get_trace(action_id)
        
        if not traces:
            return "No evidence trace available."
        
        summary_parts = [f"Evidence Trace ({len(traces)} steps):"]
        
        for trace in traces:
            step = trace.get("step_order", "?")
            name = trace.get("step_name", "unknown")
            tool = trace.get("tool_used", "unknown")
            confidence = trace.get("confidence_score", 0)
            reasoning = trace.get("reasoning", "")
            docs = trace.get("documents_examined", 0)
            
            summary_parts.append(
                f"  Step {step}: [{name}] using {tool} "
                f"(confidence: {confidence:.0%}, docs: {docs})"
            )
            if reasoning:
                summary_parts.append(f"    → {reasoning}")
        
        return "\n".join(summary_parts)
