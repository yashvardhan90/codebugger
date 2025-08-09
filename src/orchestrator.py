"""
Main Orchestrator - Coordinates the multi-agent debugging system
"""
import asyncio
import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path

from .models.model_factory import ModelFactory
from .agents import (
    IssueReader, PlanningAgent, DataCollector, 
    HypothesisAgent, TournamentAgent, CodeGenerationAgent
)
from .core.data_structures import Issue, DebugSession, Hypothesis, CodeFix
from .storage.session_storage import SessionStorage


class DebugOrchestrator:
    """Main orchestrator that coordinates all agents in the debugging process"""
    
    def __init__(self, config_path: str = "config.yaml", storage_dir: str = "./results"):
        # Initialize model provider
        self.llm_provider = ModelFactory.create_from_config(config_path)
        
        # Initialize storage
        self.storage = SessionStorage(storage_dir)
        
        # Initialize agents
        self.issue_reader = IssueReader(self.llm_provider)
        self.planning_agent = PlanningAgent(self.llm_provider)
        self.data_collector = DataCollector(self.llm_provider)
        self.hypothesis_agent = HypothesisAgent(self.llm_provider)
        self.tournament_agent = TournamentAgent(self.llm_provider, self.storage)
        self.code_generator = CodeGenerationAgent(self.llm_provider)
        
        # Configuration
        self.config = ModelFactory.load_config(config_path)
    
    async def debug_issue(
        self,
        issue_input: str,
        codebase_path: str,
        developer_context: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> DebugSession:
        """Complete debugging workflow from issue to code fix"""
        
        print("🚀 Starting multi-agent debugging session...")
        
        # Step 1: Parse and understand the issue
        print("📖 Reading and parsing issue...")
        issue = await self.issue_reader.parse_issue(issue_input, developer_context)
        
        # Create session
        if not session_id:
            session_id = str(uuid.uuid4())
        
        session_id = self.storage.create_session(issue, session_id)
        session = DebugSession(session_id=session_id, issue=issue)
        session.add_log("Debugging session started")
        
        try:
            # Step 2: Create debugging plan
            print("📋 Creating debugging plan...")
            session.plan = await self.planning_agent.create_debugging_plan(issue)
            session.add_log(f"Debugging plan created with {len(session.plan.steps)} steps")
            
            # Step 3: Collect relevant data
            print("🔍 Collecting source code and external data...")
            data_results = await self.data_collector.collect_all_data(
                issue, 
                codebase_path,
                include_external=self.config.get('data_collection', {}).get('include_external', True),
                max_files=self.config.get('data_collection', {}).get('max_files', 20)
            )
            
            session.source_files = data_results['source_files']
            session.external_sources = data_results['external_sources']
            session.add_log(f"Collected {len(session.source_files)} source files and {len(session.external_sources)} external sources")
            
            # Step 4: Generate hypotheses
            print("💡 Generating debugging hypotheses...")
            max_hypotheses = self.config.get('hypothesis_generation', {}).get('max_hypotheses', 5)
            hypotheses = await self.hypothesis_agent.generate_hypotheses(
                issue,
                session.source_files,
                session.external_sources,
                session.plan,
                max_hypotheses
            )
            
            session.hypotheses = hypotheses
            session.add_log(f"Generated {len(hypotheses)} initial hypotheses")
            
            # Step 5: Run tournament to determine best hypothesis
            if len(hypotheses) > 1:
                print("🏆 Running hypothesis tournament...")
                tournament_config = self.config.get('tournament', {})
                
                if tournament_config.get('type', 'swiss') == 'single_elimination':
                    winning_hypothesis = await self.tournament_agent.run_single_elimination(
                        hypotheses, 
                        issue, 
                        session_id,
                        tournament_config.get('debate_turns', 5)
                    )
                else:
                    ranked_hypotheses = await self.tournament_agent.run_tournament(
                        hypotheses,
                        issue,
                        session_id,
                        tournament_config.get('rounds', 3),
                        tournament_config.get('debate_turns', 5)
                    )
                    winning_hypothesis = ranked_hypotheses[0] if ranked_hypotheses else hypotheses[0]
                
                session.winning_hypothesis = winning_hypothesis
                session.add_log(f"Tournament complete. Winning hypothesis: {winning_hypothesis.title}")
                
                # Generate meta-analysis if configured
                if tournament_config.get('generate_meta_analysis', False):
                    tournament_results = self.storage.get_tournament_history(session_id)
                    meta_analysis = await self.tournament_agent.generate_meta_analysis(
                        hypotheses, tournament_results, issue
                    )
                    session.add_log("Tournament meta-analysis generated")
            else:
                session.winning_hypothesis = hypotheses[0] if hypotheses else None
                session.add_log("Single hypothesis - no tournament needed")
            
            # Step 6: Generate code fixes
            if session.winning_hypothesis:
                print("🔧 Generating code fixes...")
                code_generation_config = self.config.get('code_generation', {})
                
                if code_generation_config.get('generate_multiple_fixes', False):
                    code_fixes = await self.code_generator.generate_multiple_fixes(
                        session.winning_hypothesis,
                        issue,
                        session.source_files,
                        code_generation_config.get('max_fixes', 3)
                    )
                else:
                    fix = await self.code_generator.generate_code_fix(
                        session.winning_hypothesis,
                        issue,
                        session.source_files
                    )
                    code_fixes = [fix]
                
                session.generated_fixes = code_fixes
                session.add_log(f"Generated {len(code_fixes)} code fixes")
                
                # Validate fixes if configured
                if code_generation_config.get('validate_fixes', True):
                    print("✅ Validating generated fixes...")
                    for fix in code_fixes:
                        validation = await self.code_generator.validate_code_fix(fix, issue)
                        session.add_log(f"Fix validation - Score: {validation['quality_score']:.2f}, Recommendation: {validation['approval_recommendation']}")
                
                # Generate tests if configured
                if code_generation_config.get('generate_tests', False):
                    print("🧪 Generating test code...")
                    for fix in code_fixes:
                        try:
                            test_code = await self.code_generator.generate_test_code(fix, issue)
                            session.add_log(f"Generated tests for {fix.file_path}")
                        except Exception as e:
                            session.add_log(f"Warning: Could not generate tests for {fix.file_path}: {e}")
            else:
                session.add_log("Warning: No winning hypothesis found - cannot generate code fixes")
            
            # Complete session
            session.completed_at = datetime.now()
            session.add_log("Debugging session completed successfully")
            
            # Save session
            self.storage.save_session(session)
            
            # Generate summary
            await self._generate_session_summary(session)
            
            print("✨ Debugging session completed successfully!")
            return session
            
        except Exception as e:
            session.add_log(f"Error during debugging session: {str(e)}")
            session.completed_at = datetime.now()
            self.storage.save_session(session)
            raise
    
    async def _generate_session_summary(self, session: DebugSession) -> None:
        """Generate a summary of the debugging session"""
        
        print(f"\n{'='*60}")
        print(f"DEBUGGING SESSION SUMMARY")
        print(f"{'='*60}")
        print(f"Session ID: {session.session_id}")
        print(f"Issue: {session.issue.title}")
        print(f"Duration: {(session.completed_at - session.created_at).total_seconds():.1f} seconds")
        print()
        
        if session.plan:
            print(f"📋 Plan: {len(session.plan.steps)} steps, confidence: {session.plan.confidence:.2f}")
        
        print(f"📁 Data Collection:")
        print(f"   - Source files: {len(session.source_files)}")
        print(f"   - External sources: {len(session.external_sources)}")
        if session.source_files:
            languages = list(set(f.language for f in session.source_files))
            print(f"   - Languages: {', '.join(languages)}")
        
        print(f"💡 Hypotheses: {len(session.hypotheses)} generated")
        if session.hypotheses:
            for i, h in enumerate(session.hypotheses[:3], 1):
                marker = "🏆" if h == session.winning_hypothesis else "  "
                print(f"   {marker} {i}. {h.title} (confidence: {h.confidence:.2f}, score: {h.tournament_score:.0f})")
        
        if session.generated_fixes:
            print(f"🔧 Code Fixes: {len(session.generated_fixes)} generated")
            for i, fix in enumerate(session.generated_fixes, 1):
                print(f"   {i}. {fix.file_path} (confidence: {fix.confidence:.2f})")
        
        print(f"\n📊 Session stored at: {self.storage.storage_dir}")
        
        # Show tournament leaderboard if we had a tournament
        if len(session.hypotheses) > 1:
            leaderboard = self.tournament_agent.get_leaderboard(session.hypotheses)
            print(f"\n🏆 FINAL LEADERBOARD")
            print(f"{'Rank':<4} {'Title':<30} {'Score':<8} {'Win Rate':<10}")
            print("-" * 56)
            for entry in leaderboard[:5]:
                print(f"{entry['rank']:<4} {entry['title'][:29]:<30} {entry['tournament_score']:<8.0f} {entry['win_rate']:<10.3f}")
    
    async def load_session(self, session_id: str) -> Optional[DebugSession]:
        """Load a previously saved debugging session"""
        return self.storage.load_session(session_id)
    
    def list_sessions(self, status: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        """List debugging sessions"""
        return self.storage.list_sessions(status, limit)
    
    async def continue_session(
        self, 
        session_id: str, 
        additional_context: Optional[str] = None
    ) -> DebugSession:
        """Continue working on an existing debugging session"""
        
        session = await self.load_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        
        print(f"🔄 Continuing debugging session: {session_id}")
        
        if additional_context:
            session.add_log(f"Additional context provided: {additional_context[:100]}...")
            
            # If we have hypotheses but no winner, try to refine them with new context
            if session.hypotheses and not session.winning_hypothesis:
                print("🔄 Refining hypotheses with additional context...")
                refined_hypotheses = []
                for hypothesis in session.hypotheses:
                    try:
                        refined = await self.hypothesis_agent.refine_hypothesis(
                            hypothesis, 
                            [additional_context]
                        )
                        refined_hypotheses.append(refined)
                    except Exception as e:
                        session.add_log(f"Warning: Could not refine hypothesis {hypothesis.id}: {e}")
                        refined_hypotheses.append(hypothesis)
                
                session.hypotheses = refined_hypotheses
                
                # Re-run tournament if we have multiple hypotheses
                if len(refined_hypotheses) > 1:
                    print("🏆 Re-running tournament with refined hypotheses...")
                    ranked_hypotheses = await self.tournament_agent.run_tournament(
                        refined_hypotheses, session.issue, session_id
                    )
                    session.winning_hypothesis = ranked_hypotheses[0] if ranked_hypotheses else None
        
        # Update completion time and save
        session.completed_at = datetime.now()
        session.add_log("Session continued and updated")
        self.storage.save_session(session)
        
        return session
    
    async def create_deployment_package(self, session_id: str) -> Dict[str, Any]:
        """Create a deployment package from a completed session"""
        
        session = await self.load_session(session_id)
        if not session:
            raise ValueError(f"Session {session_id} not found")
        
        if not session.generated_fixes:
            raise ValueError("No code fixes available for deployment")
        
        package = await self.code_generator.create_deployment_package(
            session.generated_fixes,
            session.issue,
            session.winning_hypothesis
        )
        
        # Add session metadata
        package["session_metadata"] = {
            "session_id": session_id,
            "created_at": session.created_at.isoformat(),
            "completed_at": session.completed_at.isoformat() if session.completed_at else None,
            "total_hypotheses": len(session.hypotheses),
            "winning_hypothesis_confidence": session.winning_hypothesis.confidence if session.winning_hypothesis else 0.0
        }
        
        return package