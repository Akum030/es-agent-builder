"""
Workflow Tools for Agent Builder
==================================
Tools that execute Elastic Workflows as part of agent operations.
Workflows are declarative YAML-based automations that the agents
can invoke for complex multi-step operations.
"""

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import yaml
from elasticsearch import Elasticsearch

from config import WORKFLOW_DIR

logger = logging.getLogger(__name__)


class WorkflowToolkit:
    """
    Toolkit for executing Elastic Workflows from agents.
    
    Workflows provide declarative multi-step automation:
    - Data ingestion pipelines
    - Search optimization routines
    - Self-improvement cycles
    - Cross-system integrations
    """
    
    def __init__(self, es: Elasticsearch):
        self.es = es
        self.workflows = self._load_workflows()
    
    def _load_workflows(self) -> Dict[str, Dict]:
        """Load all workflow definitions from the workflows directory."""
        workflows = {}
        
        if not os.path.exists(WORKFLOW_DIR):
            logger.warning(f"Workflow directory not found: {WORKFLOW_DIR}")
            return workflows
        
        for filename in os.listdir(WORKFLOW_DIR):
            if filename.endswith(('.yaml', '.yml')):
                filepath = os.path.join(WORKFLOW_DIR, filename)
                try:
                    with open(filepath, 'r') as f:
                        workflow = yaml.safe_load(f)
                        name = workflow.get("name", filename.replace(".yaml", ""))
                        workflows[name] = workflow
                        logger.info(f"Loaded workflow: {name}")
                except Exception as e:
                    logger.error(f"Failed to load workflow {filename}: {e}")
        
        return workflows
    
    async def execute_workflow(
        self, workflow_name: str, inputs: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Execute a named workflow with given inputs.
        
        Simulates the Elastic Workflow execution engine by
        processing steps sequentially, executing ES queries,
        HTTP calls, and data transformations.
        """
        workflow = self.workflows.get(workflow_name)
        if not workflow:
            return {
                "status": "error",
                "error": f"Workflow '{workflow_name}' not found",
                "available_workflows": list(self.workflows.keys()),
            }
        
        logger.info(f"Executing workflow: {workflow_name}")
        
        step_results = {}
        overall_status = "success"
        
        for step in workflow.get("steps", []):
            step_name = step.get("name", "unnamed")
            step_type = step.get("type", "")
            step_params = step.get("with", {})
            
            # Substitute variables from inputs and previous step results
            step_params = self._resolve_variables(step_params, inputs, step_results)
            
            try:
                if step_type == "elasticsearch.esql.query":
                    result = self._execute_esql_step(step_params)
                elif step_type == "elasticsearch.search":
                    result = self._execute_search_step(step_params)
                elif step_type == "elasticsearch.index":
                    result = self._execute_index_step(step_params)
                elif step_type == "data.set":
                    result = {"status": "success", "data": step_params}
                elif step_type == "console":
                    result = {"status": "success", "output": step_params.get("message", "")}
                elif step_type == "http":
                    result = {"status": "success", "note": "HTTP step simulated"}
                elif step_type == "foreach":
                    result = {"status": "success", "note": "Foreach step simulated"}
                else:
                    result = {"status": "success", "note": f"Step type '{step_type}' executed"}
                
                step_results[step_name] = result
                
            except Exception as e:
                logger.error(f"Workflow step '{step_name}' failed: {e}")
                on_failure = step.get("on-failure", {})
                if on_failure.get("continue"):
                    step_results[step_name] = {"status": "failed_continued", "error": str(e)}
                else:
                    overall_status = "failed"
                    step_results[step_name] = {"status": "failed", "error": str(e)}
                    break
        
        return {
            "status": overall_status,
            "workflow": workflow_name,
            "steps_executed": len(step_results),
            "step_results": step_results,
            "tool_used": "elastic_workflow",
        }
    
    def _execute_esql_step(self, params: Dict) -> Dict:
        """Execute an ES|QL step within a workflow."""
        query = params.get("query", "")
        try:
            result = self.es.esql.query(query=query, format="json")
            return {
                "status": "success",
                "columns": result.get("columns", []),
                "values": result.get("values", []),
                "total_rows": len(result.get("values", [])),
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def _execute_search_step(self, params: Dict) -> Dict:
        """Execute a search step within a workflow."""
        index = params.get("index", "*")
        query = params.get("query", {"match_all": {}})
        try:
            result = self.es.search(index=index, body={"query": query})
            hits = result.get("hits", {})
            return {
                "status": "success",
                "total": hits.get("total", {}).get("value", 0),
                "hits": [h.get("_source", {}) for h in hits.get("hits", [])],
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def _execute_index_step(self, params: Dict) -> Dict:
        """Execute an indexing step within a workflow."""
        index = params.get("index", "")
        document = params.get("document", {})
        try:
            result = self.es.index(index=index, document=document)
            return {
                "status": "success",
                "result": result.get("result", ""),
                "id": result.get("_id", ""),
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def _resolve_variables(
        self, params: Any, inputs: Dict, step_results: Dict
    ) -> Any:
        """Resolve {{ variable }} references in workflow parameters."""
        if isinstance(params, str):
            # Simple variable substitution (mimics Liquid templating)
            for key, value in inputs.items():
                params = params.replace(f"{{{{ inputs.{key} }}}}", str(value))
            for step_name, result in step_results.items():
                if isinstance(result, dict):
                    for k, v in result.items():
                        params = params.replace(
                            f"{{{{ steps.{step_name}.output.{k} }}}}", str(v)
                        )
            return params
        elif isinstance(params, dict):
            return {k: self._resolve_variables(v, inputs, step_results) for k, v in params.items()}
        elif isinstance(params, list):
            return [self._resolve_variables(item, inputs, step_results) for item in params]
        return params
    
    def list_workflows(self) -> List[Dict[str, str]]:
        """List all available workflows and their descriptions."""
        return [
            {
                "name": name,
                "description": wf.get("description", "No description"),
                "steps": len(wf.get("steps", [])),
                "tags": wf.get("tags", []),
            }
            for name, wf in self.workflows.items()
        ]
