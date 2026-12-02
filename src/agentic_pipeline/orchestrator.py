"""
Multi-Agent Video Generation Orchestrator
Inspired by InVideo & Runway architecture with Double Diamond process
"""

from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from enum import Enum
import asyncio
from abc import ABC, abstractmethod
import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class DiamondPhase(Enum):
    """Double Diamond Design Process Phases"""
    DISCOVER = "discover"      # Diverge: Explore problem space
    DEFINE = "define"          # Converge: Define the challenge
    DEVELOP = "develop"        # Diverge: Generate solutions
    DELIVER = "deliver"        # Converge: Finalize solution


@dataclass
class AgentResult:
    """Result from an agent execution"""
    agent_name: str
    phase: DiamondPhase
    success: bool
    output: Any
    metadata: Dict[str, Any]
    consistency_score: float = 1.0
    timestamp: datetime = None
    
    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.utcnow()


class BaseAgent(ABC):
    """Base class for all agents in the system"""
    
    def __init__(self, name: str, phase: DiamondPhase):
        self.name = name
        self.phase = phase
        self.history = []
    
    @abstractmethod
    async def execute(self, context: Dict[str, Any]) -> AgentResult:
        """Execute agent task"""
        pass
    
    def validate_consistency(self, previous_results: List[AgentResult]) -> float:
        """Validate consistency with previous agent results"""
        if not previous_results:
            return 1.0
        
        # Check phase alignment
        phase_consistency = 1.0
        for result in previous_results[-3:]:  # Last 3 results
            if result.phase == self.phase:
                phase_consistency *= result.consistency_score
        
        return phase_consistency


class OrchestratorAgent(BaseAgent):
    """
    Main orchestrator that manages the entire workflow
    Implements Double Diamond process for consistency
    """
    
    def __init__(self):
        super().__init__("Orchestrator", DiamondPhase.DISCOVER)
        self.workflow_templates = self._load_workflow_templates()
    
    def _load_workflow_templates(self) -> Dict[str, Any]:
        """Load predefined workflow templates like InVideo"""
        return {
            "explainer": {
                "phases": ["discover", "define", "develop", "deliver"],
                "agents": ["researcher", "scriptwriter", "asset_generator", "composer"],
                "duration": 60,
                "style": "educational"
            },
            "product_demo": {
                "phases": ["discover", "define", "develop", "deliver"],
                "agents": ["product_analyzer", "scriptwriter", "visual_designer", "composer"],
                "duration": 90,
                "style": "professional"
            },
            "social_ad": {
                "phases": ["discover", "define", "develop", "deliver"],
                "agents": ["audience_researcher", "copywriter", "asset_generator", "composer"],
                "duration": 30,
                "style": "energetic"
            },
            "tutorial": {
                "phases": ["discover", "define", "develop", "deliver"],
                "agents": ["knowledge_extractor", "instructor", "visual_guide", "composer"],
                "duration": 180,
                "style": "step_by_step"
            }
        }
    
    async def execute(self, context: Dict[str, Any]) -> AgentResult:
        """Plan and structure the video generation workflow"""
        
        video_type = context.get('video_type', 'explainer')
        template = self.workflow_templates.get(video_type)
        
        # DISCOVER Phase: Explore all possibilities
        discovery = {
            "target_audience": context.get('audience'),
            "platform": context.get('platform'),
            "goals": context.get('goals'),
            "constraints": context.get('constraints', {}),
            "brand_guidelines": context.get('brand_guidelines', {})
        }
        
        # DEFINE Phase: Converge on specific approach
        workflow_plan = {
            "video_type": video_type,
            "template": template,
            "phases": template['phases'],
            "agents_sequence": template['agents'],
            "estimated_duration": template['duration'],
            "style": template['style'],
            "discovery_insights": discovery,
            "execution_order": self._determine_execution_order(template, context)
        }
        
        return AgentResult(
            agent_name=self.name,
            phase=DiamondPhase.DEFINE,
            success=True,
            output=workflow_plan,
            metadata={"template_used": video_type},
            consistency_score=1.0
        )
    
    def _determine_execution_order(self, template: Dict, context: Dict) -> List[Dict]:
        """Determine optimal agent execution order based on dependencies"""
        
        order = []
        for phase in ["discover", "define", "develop", "deliver"]:
            phase_agents = []
            for agent in template['agents']:
                if self._agent_belongs_to_phase(agent, phase):
                    phase_agents.append({
                        "agent": agent,
                        "phase": phase,
                        "parallel": self._can_run_parallel(agent, phase_agents)
                    })
            order.append({
                "phase": phase,
                "agents": phase_agents
            })
        
        return order
    
    def _agent_belongs_to_phase(self, agent: str, phase: str) -> bool:
        """Map agents to Double Diamond phases"""
        phase_mapping = {
            "discover": ["researcher", "audience_researcher", "knowledge_extractor", "product_analyzer"],
            "define": ["scriptwriter", "copywriter", "instructor"],
            "develop": ["asset_generator", "visual_designer", "visual_guide"],
            "deliver": ["composer", "quality_checker", "finalizer"]
        }
        return agent in phase_mapping.get(phase, [])
    
    def _can_run_parallel(self, agent: str, existing: List) -> bool:
        """Determine if agent can run in parallel with others"""
        # Agents that must run sequentially
        sequential = ["scriptwriter", "composer", "finalizer"]
        return agent not in sequential and len(existing) > 0


class ResearchAgent(BaseAgent):
    """
    Research agent for DISCOVER phase
    Gathers context, facts, and insights from RAG system
    """
    
    def __init__(self, rag_system: Any = None):
        super().__init__("Researcher", DiamondPhase.DISCOVER)
        self.rag_system = rag_system
    
    async def execute(self, context: Dict[str, Any]) -> AgentResult:
        """Research and gather relevant information"""
        
        topic = context.get('topic', '')
        audience = context.get('audience', 'general')
        
        # DISCOVER: Divergent research
        research_areas = [
            f"{topic} fundamentals",
            f"{topic} for {audience}",
            f"{topic} trends 2024",
            f"{topic} best practices",
            f"{topic} common mistakes"
        ]
        
        research_results = []
        for area in research_areas:
            if self.rag_system:
                results = self.rag_system.search(area, k=3)
                research_results.extend(results)
        
        # Extract key insights
        insights = {
            "key_facts": self._extract_facts(research_results),
            "statistics": self._extract_statistics(research_results),
            "examples": self._extract_examples(research_results),
            "pain_points": self._extract_pain_points(research_results),
            "solutions": self._extract_solutions(research_results)
        }
        
        return AgentResult(
            agent_name=self.name,
            phase=DiamondPhase.DISCOVER,
            success=True,
            output=insights,
            metadata={"sources_analyzed": len(research_results)},
            consistency_score=0.95
        )
    
    def _extract_facts(self, results: List) -> List[str]:
        """Extract key facts from research"""
        # Simplified extraction - in production use NLP
        facts = []
        for r in results[:5]:
            if hasattr(r, 'content'):
                facts.append(r.content[:200])
        return facts
    
    def _extract_statistics(self, results: List) -> List[str]:
        """Extract statistics and numbers"""
        stats = []
        for r in results:
            if hasattr(r, 'content'):
                # Look for percentages and numbers
                import re
                numbers = re.findall(r'\d+%|\d+\.\d+|\d{2,}', str(r.content))
                stats.extend(numbers[:3])
        return stats[:10]
    
    def _extract_examples(self, results: List) -> List[str]:
        return ["Example 1", "Example 2"]  # Simplified
    
    def _extract_pain_points(self, results: List) -> List[str]:
        return ["Challenge 1", "Challenge 2"]  # Simplified
    
    def _extract_solutions(self, results: List) -> List[str]:
        return ["Solution 1", "Solution 2"]  # Simplified


class ScriptWriterAgent(BaseAgent):
    """
    Script writing agent for DEFINE phase
    Creates narrative structure based on research
    """
    
    def __init__(self, prompt_engine: Any = None):
        super().__init__("ScriptWriter", DiamondPhase.DEFINE)
        self.prompt_engine = prompt_engine
    
    async def execute(self, context: Dict[str, Any]) -> AgentResult:
        """Write script based on research and requirements"""
        
        research = context.get('research', {})
        workflow = context.get('workflow', {})
        brand_voice = context.get('brand_voice', {})
        
        # DEFINE: Converge research into structured script
        script_structure = {
            "hook": self._write_hook(research, brand_voice),
            "introduction": self._write_intro(research, workflow),
            "main_points": self._write_main_points(research),
            "examples": self._incorporate_examples(research),
            "conclusion": self._write_conclusion(workflow),
            "cta": self._write_cta(brand_voice)
        }
        
        # Combine into full script
        full_script = self._combine_script_sections(script_structure)
        
        # Validate consistency
        consistency = self.validate_consistency(context.get('previous_results', []))
        
        return AgentResult(
            agent_name=self.name,
            phase=DiamondPhase.DEFINE,
            success=True,
            output={
                "script": full_script,
                "structure": script_structure,
                "word_count": len(full_script.split()),
                "estimated_duration": len(full_script.split()) / 2.5  # words per second
            },
            metadata={"version": 1, "iterations": 0},
            consistency_score=consistency
        )
    
    def _write_hook(self, research: Dict, brand_voice: Dict) -> str:
        """Write attention-grabbing hook"""
        facts = research.get('key_facts', [])
        tone = brand_voice.get('tone', 'professional')
        
        if tone == 'energetic':
            return f"Did you know? {facts[0] if facts else 'Something amazing'}"
        elif tone == 'professional':
            return f"In today's landscape, {facts[0] if facts else 'understanding this is crucial'}"
        else:
            return "Let's explore something interesting."
    
    def _write_intro(self, research: Dict, workflow: Dict) -> str:
        return "This video will show you exactly how to achieve your goals."
    
    def _write_main_points(self, research: Dict) -> List[str]:
        return [
            "First, let's understand the fundamentals.",
            "Next, we'll explore the key concepts.",
            "Finally, we'll see how to apply this."
        ]
    
    def _incorporate_examples(self, research: Dict) -> List[str]:
        examples = research.get('examples', [])
        return [f"For example: {ex}" for ex in examples]
    
    def _write_conclusion(self, workflow: Dict) -> str:
        return "In summary, you've learned the essential concepts."
    
    def _write_cta(self, brand_voice: Dict) -> str:
        cta_style = brand_voice.get('cta_style', 'soft_sell')
        if cta_style == 'hard_sell':
            return "Start now! Visit our website today."
        else:
            return "Learn more at your own pace."
    
    def _combine_script_sections(self, structure: Dict) -> str:
        """Combine all sections into cohesive script"""
        sections = []
        sections.append(structure['hook'])
        sections.append(structure['introduction'])
        sections.extend(structure['main_points'])
        sections.extend(structure['examples'])
        sections.append(structure['conclusion'])
        sections.append(structure['cta'])
        
        return " ".join(sections)


class AssetGeneratorAgent(BaseAgent):
    """
    Asset generation agent for DEVELOP phase
    Creates or selects visual and audio assets
    """
    
    def __init__(self):
        super().__init__("AssetGenerator", DiamondPhase.DEVELOP)
    
    async def execute(self, context: Dict[str, Any]) -> AgentResult:
        """Generate or select assets for the video"""
        
        script = context.get('script', {})
        style = context.get('style', 'professional')
        platform = context.get('platform', 'youtube')
        
        # DEVELOP: Diverge into multiple asset options
        assets = {
            "visuals": self._generate_visuals(script, style),
            "audio": self._generate_audio(script),
            "transitions": self._select_transitions(style),
            "overlays": self._create_overlays(platform),
            "background_music": self._select_music(style)
        }
        
        # Ensure consistency across assets
        assets = self._ensure_visual_consistency(assets)
        
        return AgentResult(
            agent_name=self.name,
            phase=DiamondPhase.DEVELOP,
            success=True,
            output=assets,
            metadata={"total_assets": self._count_assets(assets)},
            consistency_score=0.9
        )
    
    def _generate_visuals(self, script: Dict, style: str) -> List[Dict]:
        """Generate visual assets for each scene"""
        visuals = []
        scenes = script.get('structure', {}).get('main_points', [])
        
        for i, scene in enumerate(scenes):
            visual = {
                "scene_id": f"scene_{i}",
                "type": "generated",
                "prompt": f"{style} style visual for: {scene[:50]}",
                "alternatives": [
                    {"type": "stock", "query": scene[:30]},
                    {"type": "animation", "style": style}
                ]
            }
            visuals.append(visual)
        
        return visuals
    
    def _generate_audio(self, script: Dict) -> Dict:
        """Generate audio narration"""
        return {
            "narration": {
                "text": script.get('script', ''),
                "voice": "professional_male",
                "speed": 1.0,
                "emotion": "confident"
            }
        }
    
    def _select_transitions(self, style: str) -> List[str]:
        """Select appropriate transitions"""
        if style == 'energetic':
            return ["zoom", "slide", "bounce"]
        elif style == 'professional':
            return ["fade", "dissolve", "wipe"]
        else:
            return ["cut", "fade"]
    
    def _create_overlays(self, platform: str) -> List[Dict]:
        """Create platform-specific overlays"""
        overlays = []
        
        if platform == 'youtube':
            overlays.append({"type": "subscribe_button", "position": "bottom_right"})
        elif platform == 'instagram':
            overlays.append({"type": "username", "position": "top_left"})
        
        return overlays
    
    def _select_music(self, style: str) -> Dict:
        """Select background music"""
        music_styles = {
            'professional': 'corporate_ambient',
            'energetic': 'upbeat_electronic',
            'educational': 'soft_instrumental',
            'emotional': 'cinematic_strings'
        }
        
        return {
            "track": music_styles.get(style, 'neutral'),
            "volume": 0.3,
            "fade_in": True,
            "fade_out": True
        }
    
    def _ensure_visual_consistency(self, assets: Dict) -> Dict:
        """Ensure visual consistency across all assets"""
        # Apply consistent color palette, style, etc.
        assets['consistency_metadata'] = {
            'color_palette': ['#1a1a1a', '#ffffff', '#0066cc'],
            'font_family': 'Inter',
            'animation_speed': 'normal'
        }
        return assets
    
    def _count_assets(self, assets: Dict) -> int:
        """Count total number of assets"""
        count = 0
        for category in assets.values():
            if isinstance(category, list):
                count += len(category)
            elif isinstance(category, dict):
                count += 1
        return count


class ComposerAgent(BaseAgent):
    """
    Composition agent for DELIVER phase
    Assembles all elements into final video
    """
    
    def __init__(self):
        super().__init__("Composer", DiamondPhase.DELIVER)
    
    async def execute(self, context: Dict[str, Any]) -> AgentResult:
        """Compose final video from all elements"""
        
        script = context.get('script', {})
        assets = context.get('assets', {})
        workflow = context.get('workflow', {})
        
        # DELIVER: Converge all elements into final product
        composition = {
            "timeline": self._create_timeline(script, assets),
            "scenes": self._compose_scenes(script, assets),
            "audio_tracks": self._mix_audio(assets),
            "visual_effects": self._apply_effects(assets),
            "final_output": self._render_settings(workflow)
        }
        
        # Quality check
        quality_score = self._quality_check(composition)
        
        return AgentResult(
            agent_name=self.name,
            phase=DiamondPhase.DELIVER,
            success=True,
            output=composition,
            metadata={
                "quality_score": quality_score,
                "duration": self._calculate_duration(composition)
            },
            consistency_score=quality_score
        )
    
    def _create_timeline(self, script: Dict, assets: Dict) -> List[Dict]:
        """Create video timeline"""
        timeline = []
        duration = script.get('estimated_duration', 60)
        scenes = script.get('structure', {}).get('main_points', [])
        
        time_per_scene = duration / max(1, len(scenes))
        current_time = 0
        
        for i, scene in enumerate(scenes):
            timeline.append({
                "start": current_time,
                "end": current_time + time_per_scene,
                "scene_id": f"scene_{i}",
                "content": scene,
                "visuals": assets.get('visuals', [])[i] if i < len(assets.get('visuals', [])) else None
            })
            current_time += time_per_scene
        
        return timeline
    
    def _compose_scenes(self, script: Dict, assets: Dict) -> List[Dict]:
        """Compose individual scenes"""
        scenes = []
        for i, point in enumerate(script.get('structure', {}).get('main_points', [])):
            scene = {
                "id": f"scene_{i}",
                "narration": point,
                "visual": assets.get('visuals', [])[i] if i < len(assets.get('visuals', [])) else None,
                "duration": 10,  # seconds
                "transition_in": assets.get('transitions', ['fade'])[0],
                "transition_out": assets.get('transitions', ['fade'])[-1]
            }
            scenes.append(scene)
        
        return scenes
    
    def _mix_audio(self, assets: Dict) -> Dict:
        """Mix audio tracks"""
        return {
            "narration": assets.get('audio', {}),
            "music": assets.get('background_music', {}),
            "effects": [],
            "master_volume": 1.0
        }
    
    def _apply_effects(self, assets: Dict) -> List[Dict]:
        """Apply visual effects and filters"""
        return [
            {"type": "color_correction", "intensity": 0.2},
            {"type": "stabilization", "enabled": True},
            {"type": "noise_reduction", "level": "low"}
        ]
    
    def _render_settings(self, workflow: Dict) -> Dict:
        """Define render settings"""
        platform = workflow.get('discovery_insights', {}).get('platform', 'youtube')
        
        settings = {
            'youtube': {"resolution": "1920x1080", "fps": 30, "codec": "h264"},
            'instagram': {"resolution": "1080x1080", "fps": 30, "codec": "h264"},
            'tiktok': {"resolution": "1080x1920", "fps": 30, "codec": "h264"}
        }
        
        return settings.get(platform, settings['youtube'])
    
    def _quality_check(self, composition: Dict) -> float:
        """Perform quality check on composition"""
        checks = [
            len(composition.get('timeline', [])) > 0,
            len(composition.get('scenes', [])) > 0,
            'narration' in composition.get('audio_tracks', {}),
            'final_output' in composition
        ]
        
        return sum(checks) / len(checks)
    
    def _calculate_duration(self, composition: Dict) -> float:
        """Calculate total video duration"""
        timeline = composition.get('timeline', [])
        if timeline:
            return timeline[-1].get('end', 0)
        return 0


class MultiAgentOrchestrator:
    """
    Main orchestrator implementing Double Diamond process
    Manages all agents and ensures consistency
    """
    
    def __init__(self):
        self.agents = {}
        self.results_history = []
        self.consistency_threshold = 0.8
        self._initialize_agents()
    
    def _initialize_agents(self):
        """Initialize all agents"""
        self.agents['orchestrator'] = OrchestratorAgent()
        self.agents['researcher'] = ResearchAgent()
        self.agents['scriptwriter'] = ScriptWriterAgent()
        self.agents['asset_generator'] = AssetGeneratorAgent()
        self.agents['composer'] = ComposerAgent()
    
    async def generate_video(
        self,
        request: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Main entry point for video generation
        Implements full Double Diamond process
        """
        
        context = {
            'topic': request.get('topic'),
            'video_type': request.get('video_type', 'explainer'),
            'platform': request.get('platform', 'youtube'),
            'audience': request.get('audience', 'general'),
            'brand_voice': request.get('brand_voice', {}),
            'goals': request.get('goals', []),
            'constraints': request.get('constraints', {})
        }
        
        # Phase 1: DISCOVER (Divergent)
        logger.info("DISCOVER phase: exploring possibilities")
        orchestrator_result = await self.agents['orchestrator'].execute(context)
        self.results_history.append(orchestrator_result)
        context['workflow'] = orchestrator_result.output
        
        research_result = await self.agents['researcher'].execute(context)
        self.results_history.append(research_result)
        context['research'] = research_result.output
        
        # Phase 2: DEFINE (Convergent)
        logger.info("DEFINE phase: defining the approach")
        context['previous_results'] = self.results_history
        script_result = await self.agents['scriptwriter'].execute(context)
        self.results_history.append(script_result)
        context['script'] = script_result.output
        
        # Consistency check
        if script_result.consistency_score < self.consistency_threshold:
            logger.warning("Consistency below threshold: %.2f", script_result.consistency_score)
            # Retry with adjustments
            script_result = await self._retry_with_consistency(
                self.agents['scriptwriter'],
                context
            )
        
        # Phase 3: DEVELOP (Divergent)
        logger.info("DEVELOP phase: generating solutions")
        assets_result = await self.agents['asset_generator'].execute(context)
        self.results_history.append(assets_result)
        context['assets'] = assets_result.output
        
        # Phase 4: DELIVER (Convergent)
        logger.info("DELIVER phase: finalizing output")
        composition_result = await self.agents['composer'].execute(context)
        self.results_history.append(composition_result)
        
        # Final consistency validation
        final_consistency = self._calculate_overall_consistency()
        
        return {
            'success': True,
            'video': composition_result.output,
            'metadata': {
                'consistency_score': final_consistency,
                'phases_completed': 4,
                'agents_used': len(self.agents),
                'total_processing_time': self._calculate_processing_time(),
                'workflow_type': request.get('video_type')
            },
            'history': [r.output for r in self.results_history]
        }
    
    async def _retry_with_consistency(
        self,
        agent: BaseAgent,
        context: Dict
    ) -> AgentResult:
        """Retry agent execution with consistency improvements"""
        
        # Add consistency hints to context
        context['consistency_hints'] = {
            'maintain_style': True,
            'use_previous_vocabulary': True,
            'follow_brand_voice': True
        }
        
        # Re-execute with enhanced context
        return await agent.execute(context)
    
    def _calculate_overall_consistency(self) -> float:
        """Calculate overall consistency score across all phases"""
        if not self.results_history:
            return 0.0
        
        scores = [r.consistency_score for r in self.results_history]
        
        # Weighted average (later phases more important)
        weights = [0.1, 0.2, 0.3, 0.3, 0.4][:len(scores)]
        weighted_sum = sum(s * w for s, w in zip(scores, weights))
        total_weight = sum(weights)
        
        return weighted_sum / total_weight if total_weight > 0 else 0.0
    
    def _calculate_processing_time(self) -> float:
        """Calculate total processing time"""
        if len(self.results_history) < 2:
            return 0.0
        
        start = self.results_history[0].timestamp
        end = self.results_history[-1].timestamp
        
        return (end - start).total_seconds()


# Export
__all__ = [
    'MultiAgentOrchestrator',
    'DiamondPhase',
    'BaseAgent',
    'OrchestratorAgent',
    'ResearchAgent',
    'ScriptWriterAgent',
    'AssetGeneratorAgent',
    'ComposerAgent'
]