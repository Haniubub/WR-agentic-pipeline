"""
Iterative Human Checkpoint System
Allows multiple review iterations with feedback loops for quality validation
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
from enum import Enum
import json
import uuid

logger = logging.getLogger(__name__)

class CheckpointDecision(Enum):
    """Human checkpoint decisions"""
    APPROVE = "approve"
    REJECT = "reject"
    REVISE = "revise"  # Request specific changes
    ITERATE = "iterate"  # Run another iteration with feedback

class CheckpointPriority(Enum):
    """Checkpoint priority levels"""
    CRITICAL = "critical"  # Must pass before proceeding
    IMPORTANT = "important"  # Should pass, but can proceed with warnings
    OPTIONAL = "optional"  # Nice to have, doesn't block progress

class IterativeCheckpointSystem:
    """
    Advanced checkpoint system with iteration support
    Enables multiple review cycles with human feedback
    """
    
    def __init__(self, redis_client=None, websocket_manager=None,
                 timeout_decision: "CheckpointDecision" = None, poll_interval: float = 2.0):
        self.redis_client = redis_client
        self.websocket_manager = websocket_manager
        self.checkpoint_timeout = 300  # 5 minutes default
        # Fail closed: without a human decision the checkpoint is rejected,
        # never approved. Pass CheckpointDecision.APPROVE explicitly to opt out.
        self.timeout_decision = timeout_decision or CheckpointDecision.REJECT
        self.poll_interval = poll_interval
        self.max_iterations = 5  # Maximum iterations per checkpoint
        
        # Checkpoint configuration
        self.checkpoint_config = {
            "research_review": {
                "priority": CheckpointPriority.CRITICAL,
                "min_quality": 70,  # Minimum 70% quality required
                "max_iterations": 3,
                "timeout": 300
            },
            "concept_review": {
                "priority": CheckpointPriority.CRITICAL,
                "min_quality": 80,
                "max_iterations": 5,
                "timeout": 600
            },
            "asset_review": {
                "priority": CheckpointPriority.IMPORTANT,
                "min_quality": 75,
                "max_iterations": 3,
                "timeout": 300
            }
        }
        
        # Tracking
        self.active_checkpoints = {}
        self.checkpoint_history = {}
    
    async def create_iterative_checkpoint(
        self,
        campaign_id: str,
        checkpoint_type: str,
        data: Dict[str, Any],
        iteration: int = 1,
        previous_feedback: List[Dict] = None
    ) -> Dict[str, Any]:
        """
        Create an iterative checkpoint for human review
        
        Args:
            campaign_id: Campaign identifier
            checkpoint_type: Type of checkpoint
            data: Data to review
            iteration: Current iteration number
            previous_feedback: Feedback from previous iterations
            
        Returns:
            Checkpoint result with decision and feedback
        """
        checkpoint_id = f"{campaign_id}_{checkpoint_type}_{iteration}"
        config = self.checkpoint_config.get(checkpoint_type, {})
        
        logger.info(f"🔍 Creating iterative checkpoint: {checkpoint_id} (iteration {iteration})")
        
        # Prepare checkpoint data
        checkpoint_data = {
            "id": checkpoint_id,
            "campaign_id": campaign_id,
            "type": checkpoint_type,
            "iteration": iteration,
            "max_iterations": config.get("max_iterations", self.max_iterations),
            "priority": config.get("priority", CheckpointPriority.IMPORTANT).value,
            "created_at": datetime.utcnow().isoformat(),
            "data": data,
            "previous_feedback": previous_feedback or [],
            "improvements_made": self._summarize_improvements(previous_feedback),
            "quality_metrics": self._calculate_quality_metrics(data, checkpoint_type),
            "status": "pending"
        }
        
        # Store in Redis
        await self._store_checkpoint(checkpoint_id, checkpoint_data)
        
        # Notify via WebSocket
        await self._notify_checkpoint(campaign_id, checkpoint_data)
        
        # Wait for human decision
        decision = await self._wait_for_decision(
            checkpoint_id,
            timeout=config.get("timeout", self.checkpoint_timeout)
        )
        
        # Process decision
        result = await self._process_decision(
            checkpoint_id,
            decision,
            checkpoint_data,
            config
        )
        
        # Handle iteration if needed
        if result["decision"] == CheckpointDecision.ITERATE.value:
            if iteration < config.get("max_iterations", self.max_iterations):
                logger.info(f"🔄 Iteration requested for {checkpoint_type}")
                
                # Apply feedback and improvements
                improved_data = await self._apply_feedback(
                    data,
                    result.get("feedback", {}),
                    checkpoint_type
                )
                
                # Add to feedback history
                if not previous_feedback:
                    previous_feedback = []
                previous_feedback.append({
                    "iteration": iteration,
                    "feedback": result.get("feedback"),
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                # Recursive call for next iteration
                return await self.create_iterative_checkpoint(
                    campaign_id=campaign_id,
                    checkpoint_type=checkpoint_type,
                    data=improved_data,
                    iteration=iteration + 1,
                    previous_feedback=previous_feedback
                )
            else:
                logger.warning(f"⚠️ Max iterations ({config.get('max_iterations')}) reached for {checkpoint_type}")
                result["max_iterations_reached"] = True
        
        # Store in history
        await self._store_history(campaign_id, checkpoint_type, result)
        
        return result
    
    async def create_research_checkpoint(
        self,
        campaign_id: str,
        research_data: Dict[str, Any],
        completeness_score: float
    ) -> Dict[str, Any]:
        """
        Create checkpoint specifically for research review
        """
        logger.info(f"📊 Creating research checkpoint (completeness: {completeness_score}%)")
        
        # Prepare research-specific data
        checkpoint_data = {
            "completeness_score": completeness_score,
            "research_summary": self._summarize_research(research_data),
            "missing_elements": research_data.get("quality_metrics", {}).get("missing_elements", []),
            "strong_elements": research_data.get("quality_metrics", {}).get("strong_elements", []),
            "insights": research_data.get("insights", []),
            "recommendations": research_data.get("recommendations", []),
            "raw_data": research_data
        }
        
        # Check if meets minimum threshold
        min_quality = self.checkpoint_config["research_review"]["min_quality"]
        if completeness_score < min_quality:
            checkpoint_data["warning"] = f"Research completeness ({completeness_score}%) below minimum ({min_quality}%)"
            checkpoint_data["suggested_action"] = "iterate"
        
        return await self.create_iterative_checkpoint(
            campaign_id=campaign_id,
            checkpoint_type="research_review",
            data=checkpoint_data
        )
    
    async def create_concept_checkpoint(
        self,
        campaign_id: str,
        concepts: List[Dict[str, Any]],
        dialog_history: List[Dict] = None
    ) -> Dict[str, Any]:
        """
        Create checkpoint for concept approval with dialog context
        """
        logger.info(f"💡 Creating concept checkpoint with {len(concepts)} concepts")
        
        # Prepare concept data with dialog context
        checkpoint_data = {
            "concepts": concepts,
            "concept_count": len(concepts),
            "dialog_summary": self._summarize_dialog(dialog_history) if dialog_history else None,
            "iteration_count": len(dialog_history) if dialog_history else 0,
            "quality_assessment": self._assess_concept_quality(concepts),
            "diversity_score": self._calculate_concept_diversity(concepts)
        }
        
        return await self.create_iterative_checkpoint(
            campaign_id=campaign_id,
            checkpoint_type="concept_review",
            data=checkpoint_data
        )
    
    async def create_asset_checkpoint(
        self,
        campaign_id: str,
        assets: List[Dict[str, Any]],
        validation_results: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Create checkpoint for asset approval
        """
        logger.info(f"🎨 Creating asset checkpoint with {len(assets)} assets")
        
        # Prepare asset data
        checkpoint_data = {
            "assets": assets,
            "asset_count": len(assets),
            "validation_results": validation_results,
            "quality_scores": self._calculate_asset_quality(assets),
            "completeness": self._check_asset_completeness(assets)
        }
        
        return await self.create_iterative_checkpoint(
            campaign_id=campaign_id,
            checkpoint_type="asset_review",
            data=checkpoint_data
        )
    
    async def _store_checkpoint(self, checkpoint_id: str, data: Dict):
        """Store checkpoint in memory and, if configured, in Redis"""
        self.active_checkpoints[checkpoint_id] = data
        if self.redis_client:
            key = f"checkpoint:{checkpoint_id}"
            await self.redis_client.set(
                key,
                json.dumps(data),
                ex=3600  # 1 hour expiry
            )
    
    async def _notify_checkpoint(self, campaign_id: str, checkpoint_data: Dict):
        """Notify about checkpoint via WebSocket"""
        if self.websocket_manager:
            await self.websocket_manager.send_to_campaign(
                campaign_id,
                {
                    "type": "checkpoint_created",
                    "data": checkpoint_data
                }
            )
        
        # Also store notification in Redis
        if self.redis_client:
            notification_key = f"campaign:{campaign_id}:checkpoint_notification"
            await self.redis_client.publish(
                notification_key,
                json.dumps({
                    "type": "checkpoint_created",
                    "checkpoint": checkpoint_data
                })
            )
    
    async def _wait_for_decision(
        self, 
        checkpoint_id: str, 
        timeout: int = 300
    ) -> Optional[Dict]:
        """
        Wait for human decision on checkpoint
        """
        logger.info(f"⏳ Waiting for decision on {checkpoint_id} (timeout: {timeout}s)")
        
        start_time = datetime.utcnow()
        response_key = f"checkpoint:{checkpoint_id}:response"
        
        while (datetime.utcnow() - start_time).total_seconds() < timeout:
            # Check Redis for response
            if self.redis_client:
                response_data = await self.redis_client.get(response_key)
                if response_data:
                    response = json.loads(response_data)
                    logger.info(f"✅ Received decision for {checkpoint_id}: {response.get('decision')}")
                    return response
            
            # Check in-memory storage as fallback
            if checkpoint_id in self.active_checkpoints:
                checkpoint = self.active_checkpoints[checkpoint_id]
                if checkpoint.get("status") != "pending":
                    return checkpoint.get("response")
            
            await asyncio.sleep(self.poll_interval)
        
        logger.warning(f"⏱️ Timeout waiting for decision on {checkpoint_id}")
        return {
            "decision": self.timeout_decision.value,
            "auto_approved": self.timeout_decision == CheckpointDecision.APPROVE,
            "reason": "timeout"
        }
    
    async def _process_decision(
        self,
        checkpoint_id: str,
        decision: Dict,
        checkpoint_data: Dict,
        config: Dict
    ) -> Dict:
        """Process human decision and prepare result"""
        
        # No usable decision -> fail closed
        if decision is None:
            decision = {
                "decision": self.timeout_decision.value,
                "auto_approved": self.timeout_decision == CheckpointDecision.APPROVE,
                "reason": "no_response"
            }
        
        result = {
            "checkpoint_id": checkpoint_id,
            "iteration": checkpoint_data["iteration"],
            "decision": decision.get("decision", self.timeout_decision.value),
            "feedback": decision.get("feedback", {}),
            "timestamp": datetime.utcnow().isoformat(),
            "auto_approved": decision.get("auto_approved", False)
        }
        
        # Validate decision against quality requirements
        if result["decision"] == CheckpointDecision.APPROVE.value:
            quality_metrics = checkpoint_data.get("quality_metrics", {})
            min_quality = config.get("min_quality", 0)
            
            if quality_metrics.get("score", 100) < min_quality:
                logger.warning(f"⚠️ Approved despite low quality score: {quality_metrics.get('score')}%")
                result["warning"] = "Approved with quality below threshold"
        
        # Update checkpoint status
        checkpoint_data["status"] = "completed"
        checkpoint_data["result"] = result
        await self._store_checkpoint(checkpoint_id, checkpoint_data)
        
        return result
    
    async def _apply_feedback(
        self,
        data: Dict,
        feedback: Dict,
        checkpoint_type: str
    ) -> Dict:
        """
        Apply feedback to improve data for next iteration
        """
        logger.info(f"🔧 Applying feedback for {checkpoint_type}")
        
        improved_data = data.copy()
        
        # Apply specific improvements based on checkpoint type
        if checkpoint_type == "research_review":
            if feedback.get("missing_data"):
                improved_data["needs_research"] = feedback["missing_data"]
            if feedback.get("focus_areas"):
                improved_data["priority_areas"] = feedback["focus_areas"]
        
        elif checkpoint_type == "concept_review":
            if feedback.get("rejected_concepts"):
                # Filter out rejected concepts
                improved_data["concepts"] = [
                    c for c in data.get("concepts", [])
                    if c.get("id") not in feedback["rejected_concepts"]
                ]
            if feedback.get("requested_changes"):
                improved_data["revision_requests"] = feedback["requested_changes"]
        
        elif checkpoint_type == "asset_review":
            if feedback.get("quality_issues"):
                improved_data["quality_requirements"] = feedback["quality_issues"]
            if feedback.get("missing_assets"):
                improved_data["additional_assets_needed"] = feedback["missing_assets"]
        
        improved_data["feedback_applied"] = True
        improved_data["feedback_timestamp"] = datetime.utcnow().isoformat()
        
        return improved_data
    
    async def _store_history(
        self,
        campaign_id: str,
        checkpoint_type: str,
        result: Dict
    ):
        """Store checkpoint result in history"""
        if campaign_id not in self.checkpoint_history:
            self.checkpoint_history[campaign_id] = {}
        
        if checkpoint_type not in self.checkpoint_history[campaign_id]:
            self.checkpoint_history[campaign_id][checkpoint_type] = []
        
        self.checkpoint_history[campaign_id][checkpoint_type].append(result)
        
        # Also store in Redis for persistence
        if self.redis_client:
            history_key = f"campaign:{campaign_id}:checkpoint_history"
            await self.redis_client.set(
                history_key,
                json.dumps(self.checkpoint_history.get(campaign_id, {})),
                ex=86400  # 24 hour expiry
            )
    
    def _calculate_quality_metrics(self, data: Dict, checkpoint_type: str) -> Dict:
        """Calculate quality metrics for the checkpoint data"""
        metrics = {
            "score": 0,
            "factors": {}
        }
        
        if checkpoint_type == "research_review":
            completeness = data.get("completeness_score", 0)
            metrics["score"] = completeness
            metrics["factors"]["completeness"] = completeness
            metrics["factors"]["insights_count"] = len(data.get("insights", []))
            metrics["factors"]["recommendations_count"] = len(data.get("recommendations", []))
        
        elif checkpoint_type == "concept_review":
            concepts = data.get("concepts", [])
            metrics["score"] = min(100, len(concepts) * 20)  # 5 concepts = 100%
            metrics["factors"]["concept_count"] = len(concepts)
            metrics["factors"]["diversity"] = data.get("diversity_score", 0)
        
        elif checkpoint_type == "asset_review":
            assets = data.get("assets", [])
            metrics["score"] = min(100, len(assets) * 10)  # 10 assets = 100%
            metrics["factors"]["asset_count"] = len(assets)
            metrics["factors"]["validation_pass_rate"] = self._calculate_validation_rate(data)
        
        return metrics
    
    def _summarize_improvements(self, previous_feedback: List[Dict]) -> List[str]:
        """Summarize improvements made based on previous feedback"""
        if not previous_feedback:
            return []
        
        improvements = []
        for feedback in previous_feedback:
            if feedback.get("feedback"):
                improvements.append(
                    f"Iteration {feedback.get('iteration', 0)}: "
                    f"Addressed {len(feedback['feedback'].get('issues', []))} issues"
                )
        
        return improvements
    
    def _summarize_research(self, research_data: Dict) -> Dict:
        """Create a summary of research data for review"""
        summary = {
            "data_sources": len(research_data.get("iterations", [])),
            "key_findings": research_data.get("insights", [])[:5],
            "completeness": research_data.get("completeness_score", 0),
            "categories_covered": research_data.get("quality_metrics", {}).get("strong_elements", []),
            "gaps": research_data.get("quality_metrics", {}).get("missing_elements", [])
        }
        return summary
    
    def _summarize_dialog(self, dialog_history: List[Dict]) -> Dict:
        """Summarize creator-validator dialog"""
        if not dialog_history:
            return {}
        
        return {
            "total_messages": len(dialog_history),
            "iterations": max(msg.get("iteration", 0) for msg in dialog_history),
            "consensus_reached": any(msg.get("consensus") for msg in dialog_history),
            "key_decisions": [
                msg.get("decision") for msg in dialog_history
                if msg.get("decision")
            ][:3]
        }
    
    def _assess_concept_quality(self, concepts: List[Dict]) -> Dict:
        """Assess quality of creative concepts"""
        if not concepts:
            return {"score": 0, "issues": ["No concepts provided"]}
        
        quality = {
            "score": 0,
            "strengths": [],
            "issues": []
        }
        
        # Check for required elements
        for concept in concepts:
            if concept.get("title"):
                quality["score"] += 10
            if concept.get("description"):
                quality["score"] += 10
            if concept.get("target_audience"):
                quality["score"] += 5
            if concept.get("platforms"):
                quality["score"] += 5
        
        quality["score"] = min(100, quality["score"] / len(concepts))
        
        if quality["score"] >= 80:
            quality["strengths"].append("Well-defined concepts")
        elif quality["score"] < 50:
            quality["issues"].append("Concepts lack detail")
        
        return quality
    
    def _calculate_concept_diversity(self, concepts: List[Dict]) -> float:
        """Calculate diversity score for concepts"""
        if not concepts:
            return 0
        
        # Simple diversity based on unique platforms and audiences
        platforms = set()
        audiences = set()
        
        for concept in concepts:
            if concept.get("platforms"):
                platforms.update(concept["platforms"])
            if concept.get("target_audience"):
                audiences.add(str(concept["target_audience"]))
        
        diversity = (len(platforms) + len(audiences)) / (len(concepts) * 2) * 100
        return min(100, diversity)
    
    def _calculate_asset_quality(self, assets: List[Dict]) -> Dict:
        """Calculate quality scores for assets"""
        scores = {}
        
        for asset in assets:
            asset_id = asset.get("id", str(uuid.uuid4()))
            score = 0
            
            # Score based on completeness
            if asset.get("content"):
                score += 40
            if asset.get("visuals"):
                score += 30
            if asset.get("metadata"):
                score += 20
            if asset.get("validated"):
                score += 10
            
            scores[asset_id] = score
        
        return scores
    
    def _check_asset_completeness(self, assets: List[Dict]) -> Dict:
        """Check if all required assets are present"""
        completeness = {
            "complete": True,
            "missing": []
        }
        
        # Define required asset types
        required_types = ["primary_visual", "copy", "cta"]
        present_types = [asset.get("type") for asset in assets]
        
        for req_type in required_types:
            if req_type not in present_types:
                completeness["complete"] = False
                completeness["missing"].append(req_type)
        
        return completeness
    
    def _calculate_validation_rate(self, data: Dict) -> float:
        """Calculate validation pass rate for assets"""
        validation_results = data.get("validation_results", {})
        if not validation_results:
            return 100  # Assume pass if no validation
        
        passed = validation_results.get("passed", 0)
        total = validation_results.get("total", 1)
        
        return (passed / total) * 100 if total > 0 else 0
    
    async def get_checkpoint_history(self, campaign_id: str) -> Dict:
        """Get complete checkpoint history for a campaign"""
        # Try Redis first
        if self.redis_client:
            history_key = f"campaign:{campaign_id}:checkpoint_history"
            history_data = await self.redis_client.get(history_key)
            if history_data:
                return json.loads(history_data)
        
        # Fall back to in-memory
        return self.checkpoint_history.get(campaign_id, {})
    
    async def approve_checkpoint(
        self,
        checkpoint_id: str,
        feedback: Dict = None
    ):
        """Approve a checkpoint with optional feedback"""
        response = {
            "decision": CheckpointDecision.APPROVE.value,
            "feedback": feedback or {},
            "timestamp": datetime.utcnow().isoformat()
        }
        self._record_response(checkpoint_id, response)
        
        if self.redis_client:
            response_key = f"checkpoint:{checkpoint_id}:response"
            await self.redis_client.set(
                response_key,
                json.dumps(response),
                ex=300
            )
        
        return response
    
    async def request_iteration(
        self,
        checkpoint_id: str,
        feedback: Dict
    ):
        """Request another iteration with specific feedback"""
        response = {
            "decision": CheckpointDecision.ITERATE.value,
            "feedback": feedback,
            "timestamp": datetime.utcnow().isoformat()
        }
        self._record_response(checkpoint_id, response)
        
        if self.redis_client:
            response_key = f"checkpoint:{checkpoint_id}:response"
            await self.redis_client.set(
                response_key,
                json.dumps(response),
                ex=300
            )
        
        return response

    async def reject_checkpoint(
        self,
        checkpoint_id: str,
        feedback: Dict = None
    ):
        """Reject a checkpoint with optional feedback"""
        response = {
            "decision": CheckpointDecision.REJECT.value,
            "feedback": feedback or {},
            "timestamp": datetime.utcnow().isoformat()
        }
        self._record_response(checkpoint_id, response)

        if self.redis_client:
            response_key = f"checkpoint:{checkpoint_id}:response"
            await self.redis_client.set(
                response_key,
                json.dumps(response),
                ex=300
            )

        return response

    def _record_response(self, checkpoint_id: str, response: Dict) -> None:
        """Hand a human decision to a waiting checkpoint (in-memory path)"""
        checkpoint = self.active_checkpoints.get(checkpoint_id)
        if checkpoint is None:
            if self.redis_client:
                return  # another process owns it; the Redis key carries the decision
            raise KeyError(f"Unknown checkpoint {checkpoint_id}")
        if checkpoint.get("status") != "pending":
            raise ValueError(f"Checkpoint {checkpoint_id} is already decided")
        checkpoint["status"] = "decided"
        checkpoint["response"] = response

    def get_pending_checkpoints(self, campaign_id: str = None) -> List[str]:
        """Ids of checkpoints that are waiting for a human decision"""
        return [
            cid for cid, data in self.active_checkpoints.items()
            if data.get("status") == "pending"
            and (campaign_id is None or data.get("campaign_id") == campaign_id)
        ]
