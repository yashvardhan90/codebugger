"""
Tournament Agent - Implements tournament and multi-turn debate system for hypotheses
"""
import json
import asyncio
import random
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import math

from ..models.base_model import BaseLLMProvider
from ..core.data_structures import Hypothesis, Issue, HypothesisStatus
from ..storage.session_storage import SessionStorage


class TournamentAgent:
    """Agent responsible for running tournaments and debates between hypotheses"""
    
    def __init__(self, llm_provider: BaseLLMProvider, storage: Optional[SessionStorage] = None):
        self.llm = llm_provider
        self.storage = storage
        self.elo_k_factor = 32  # Standard K-factor for Elo rating system
        self.base_elo_rating = 1200  # Starting Elo rating
    
    async def run_tournament(
        self,
        hypotheses: List[Hypothesis],
        issue: Issue,
        session_id: str,
        rounds: int = 3,
        debate_turns: int = 5
    ) -> List[Hypothesis]:
        """Run a complete tournament with multiple rounds"""
        
        if len(hypotheses) < 2:
            return hypotheses
        
        print(f"Starting tournament with {len(hypotheses)} hypotheses for {rounds} rounds")
        
        # Initialize Elo ratings
        for h in hypotheses:
            if h.tournament_score == 0.0:
                h.tournament_score = self.base_elo_rating
        
        # Run tournament rounds
        for round_num in range(rounds):
            print(f"Running tournament round {round_num + 1}/{rounds}")
            
            # Generate pairings for this round
            pairings = self._generate_pairings(hypotheses)
            
            # Run debates for each pairing
            for h1, h2 in pairings:
                winner = await self._run_debate(h1, h2, issue, debate_turns, session_id)
                
                # Update Elo ratings
                self._update_elo_ratings(h1, h2, winner)
                
                # Save tournament result
                if self.storage:
                    self.storage.save_tournament_result(
                        session_id, h1.id, h2.id, winner.id,
                        {"round": round_num + 1, "debate_turns": debate_turns}
                    )
        
        # Sort by final tournament score
        hypotheses.sort(key=lambda h: h.tournament_score, reverse=True)
        
        # Update hypothesis statuses
        if hypotheses:
            hypotheses[0].status = HypothesisStatus.WINNER
            for h in hypotheses[1:]:
                if h.status == HypothesisStatus.PENDING:
                    h.status = HypothesisStatus.ACTIVE
        
        print(f"Tournament complete. Winner: {hypotheses[0].title}")
        return hypotheses
    
    def _generate_pairings(self, hypotheses: List[Hypothesis]) -> List[Tuple[Hypothesis, Hypothesis]]:
        """Generate pairings for tournament round"""
        # Swiss-system style pairing: pair hypotheses with similar scores
        sorted_hypotheses = sorted(hypotheses, key=lambda h: h.tournament_score, reverse=True)
        pairings = []
        
        # Create pairs from similar-scored hypotheses
        for i in range(0, len(sorted_hypotheses) - 1, 2):
            pairings.append((sorted_hypotheses[i], sorted_hypotheses[i + 1]))
        
        # If odd number, the highest-ranked unpaired gets a bye
        if len(sorted_hypotheses) % 2 == 1:
            # Give the last hypothesis a small boost for the bye
            sorted_hypotheses[-1].tournament_score += 5
        
        return pairings
    
    async def _run_debate(
        self,
        hypothesis1: Hypothesis,
        hypothesis2: Hypothesis,
        issue: Issue,
        turns: int,
        session_id: str
    ) -> Hypothesis:
        """Run a multi-turn debate between two hypotheses"""
        
        print(f"Debate: '{hypothesis1.title}' vs '{hypothesis2.title}'")
        
        system_prompt = """You are moderating a scientific debate between two debugging hypotheses.
Your role is to facilitate a fair, evidence-based discussion and determine the stronger hypothesis."""
        
        debate_history = []
        
        # Initial setup
        initial_prompt = f"""
DEBUGGING ISSUE:
Title: {issue.title}
Description: {issue.description}
Error: {issue.error_message or 'None'}

HYPOTHESIS 1: {hypothesis1.title}
Description: {hypothesis1.description}
Root Cause: {hypothesis1.root_cause}
Solution: {hypothesis1.proposed_solution}
Confidence: {hypothesis1.confidence}
Evidence: {', '.join(hypothesis1.evidence) if hypothesis1.evidence else 'None'}

HYPOTHESIS 2: {hypothesis2.title}
Description: {hypothesis2.description}
Root Cause: {hypothesis2.root_cause}
Solution: {hypothesis2.proposed_solution}
Confidence: {hypothesis2.confidence}
Evidence: {', '.join(hypothesis2.evidence) if hypothesis2.evidence else 'None'}

Facilitate a {turns}-turn scientific debate to determine which hypothesis is stronger.

Turn 1: Present the key strengths and weaknesses of each hypothesis.
"""
        
        # Run the debate turns
        current_prompt = initial_prompt
        
        for turn in range(turns):
            if turn == 0:
                turn_prompt = current_prompt + f"\nTurn {turn + 1}: Analyze both hypotheses and present their key arguments."
            elif turn == turns - 1:
                turn_prompt = current_prompt + f"\nFinal Turn {turn + 1}: Provide final arguments and determine the winner."
            else:
                turn_prompt = current_prompt + f"\nTurn {turn + 1}: Continue the debate, addressing previous points and introducing new arguments."
            
            schema = {
                "type": "object",
                "properties": {
                    "turn_analysis": {"type": "string", "description": "Analysis for this turn"},
                    "hypothesis1_argument": {"type": "string", "description": "Argument for hypothesis 1"},
                    "hypothesis2_argument": {"type": "string", "description": "Argument for hypothesis 2"},
                    "turn_summary": {"type": "string", "description": "Summary of this turn"},
                    "current_leader": {"type": "string", "enum": ["hypothesis1", "hypothesis2", "tied"], "description": "Current stronger hypothesis"},
                    "reasoning": {"type": "string", "description": "Reasoning for current assessment"}
                },
                "required": ["turn_analysis", "hypothesis1_argument", "hypothesis2_argument", "current_leader"]
            }
            
            if turn == turns - 1:
                schema["properties"]["final_winner"] = {
                    "type": "string", 
                    "enum": ["hypothesis1", "hypothesis2"],
                    "description": "Final winner of the debate"
                }
                schema["properties"]["confidence_in_decision"] = {
                    "type": "number",
                    "minimum": 0.0,
                    "maximum": 1.0,
                    "description": "Confidence in the final decision"
                }
                schema["required"].extend(["final_winner", "confidence_in_decision"])
            
            try:
                response = await self.llm.generate_structured(turn_prompt, schema, system_prompt)
                turn_data = json.loads(response.content)
                
                debate_history.append({
                    "turn": turn + 1,
                    "analysis": turn_data.get("turn_analysis", ""),
                    "hypothesis1_argument": turn_data.get("hypothesis1_argument", ""),
                    "hypothesis2_argument": turn_data.get("hypothesis2_argument", ""),
                    "current_leader": turn_data.get("current_leader", "tied"),
                    "reasoning": turn_data.get("reasoning", ""),
                    "summary": turn_data.get("turn_summary", "")
                })
                
                # Update current prompt with debate history
                current_prompt += f"\n\nTurn {turn + 1} Results:\n"
                current_prompt += f"Analysis: {turn_data.get('turn_analysis', '')}\n"
                current_prompt += f"Hypothesis 1 Argument: {turn_data.get('hypothesis1_argument', '')}\n"
                current_prompt += f"Hypothesis 2 Argument: {turn_data.get('hypothesis2_argument', '')}\n"
                current_prompt += f"Current Leader: {turn_data.get('current_leader', 'tied')}\n"
                
                # Final decision
                if turn == turns - 1:
                    final_winner = turn_data.get("final_winner", "hypothesis1")
                    confidence = turn_data.get("confidence_in_decision", 0.5)
                    
                    debate_history.append({
                        "final_decision": final_winner,
                        "confidence": confidence,
                        "final_reasoning": turn_data.get("reasoning", "")
                    })
                    
                    winner = hypothesis1 if final_winner == "hypothesis1" else hypothesis2
                    break
                    
            except Exception as e:
                print(f"Error in debate turn {turn + 1}: {e}")
                # Fallback: choose based on confidence scores
                winner = hypothesis1 if hypothesis1.confidence > hypothesis2.confidence else hypothesis2
                break
        
        # Store debate history
        hypothesis1.debate_history.append({
            "opponent": hypothesis2.id,
            "session_id": session_id,
            "timestamp": datetime.now().isoformat(),
            "debate_turns": debate_history,
            "result": "won" if winner == hypothesis1 else "lost"
        })
        
        hypothesis2.debate_history.append({
            "opponent": hypothesis1.id,
            "session_id": session_id,
            "timestamp": datetime.now().isoformat(),
            "debate_turns": debate_history,
            "result": "won" if winner == hypothesis2 else "lost"
        })
        
        return winner
    
    def _update_elo_ratings(self, h1: Hypothesis, h2: Hypothesis, winner: Hypothesis) -> None:
        """Update Elo ratings based on match result"""
        
        # Expected scores based on current ratings
        expected_h1 = 1 / (1 + 10**((h2.tournament_score - h1.tournament_score) / 400))
        expected_h2 = 1 / (1 + 10**((h1.tournament_score - h2.tournament_score) / 400))
        
        # Actual scores (1 for win, 0 for loss)
        if winner == h1:
            actual_h1, actual_h2 = 1, 0
        else:
            actual_h1, actual_h2 = 0, 1
        
        # Update ratings
        h1.tournament_score += self.elo_k_factor * (actual_h1 - expected_h1)
        h2.tournament_score += self.elo_k_factor * (actual_h2 - expected_h2)
        
        # Ensure ratings don't go below minimum
        h1.tournament_score = max(h1.tournament_score, 800)
        h2.tournament_score = max(h2.tournament_score, 800)
    
    async def run_single_elimination(
        self,
        hypotheses: List[Hypothesis],
        issue: Issue,
        session_id: str,
        debate_turns: int = 5
    ) -> Hypothesis:
        """Run a single elimination tournament"""
        
        if len(hypotheses) == 1:
            return hypotheses[0]
        
        print(f"Starting single elimination tournament with {len(hypotheses)} hypotheses")
        
        current_round = hypotheses[:]
        round_num = 1
        
        while len(current_round) > 1:
            print(f"Elimination Round {round_num} - {len(current_round)} hypotheses remaining")
            
            next_round = []
            
            # Pair up hypotheses
            for i in range(0, len(current_round) - 1, 2):
                h1, h2 = current_round[i], current_round[i + 1]
                winner = await self._run_debate(h1, h2, issue, debate_turns, session_id)
                next_round.append(winner)
                
                # Update storage
                if self.storage:
                    self.storage.save_tournament_result(
                        session_id, h1.id, h2.id, winner.id,
                        {"tournament_type": "single_elimination", "round": round_num}
                    )
            
            # Handle odd number (bye to next round)
            if len(current_round) % 2 == 1:
                next_round.append(current_round[-1])
                print(f"Bye: {current_round[-1].title}")
            
            current_round = next_round
            round_num += 1
        
        winner = current_round[0]
        winner.status = HypothesisStatus.WINNER
        print(f"Tournament Champion: {winner.title}")
        
        return winner
    
    async def evaluate_hypothesis_pair(
        self,
        h1: Hypothesis,
        h2: Hypothesis,
        issue: Issue,
        evaluation_criteria: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Evaluate a pair of hypotheses without full debate"""
        
        system_prompt = """You are evaluating two debugging hypotheses for quality and applicability.
Provide a detailed comparison and recommendation."""
        
        criteria = evaluation_criteria or [
            "Accuracy of root cause analysis",
            "Quality of proposed solution",
            "Supporting evidence strength",
            "Implementation feasibility",
            "Risk assessment",
            "Testing approach"
        ]
        
        prompt = f"""
Compare these two debugging hypotheses for the given issue:

ISSUE: {issue.title}
Description: {issue.description}

HYPOTHESIS A: {h1.title}
{h1.description}
Root Cause: {h1.root_cause}
Solution: {h1.proposed_solution}
Confidence: {h1.confidence}

HYPOTHESIS B: {h2.title}
{h2.description}
Root Cause: {h2.root_cause}
Solution: {h2.proposed_solution}
Confidence: {h2.confidence}

Evaluation Criteria:
{chr(10).join(f'- {criterion}' for criterion in criteria)}

Provide detailed comparison and recommendation.
"""
        
        schema = {
            "type": "object",
            "properties": {
                "detailed_comparison": {
                    "type": "object",
                    "properties": {
                        criterion.lower().replace(" ", "_"): {
                            "type": "object",
                            "properties": {
                                "hypothesis_a_score": {"type": "number", "minimum": 0, "maximum": 10},
                                "hypothesis_b_score": {"type": "number", "minimum": 0, "maximum": 10},
                                "analysis": {"type": "string"}
                            }
                        } for criterion in criteria
                    }
                },
                "overall_scores": {
                    "type": "object",
                    "properties": {
                        "hypothesis_a_total": {"type": "number"},
                        "hypothesis_b_total": {"type": "number"}
                    }
                },
                "recommendation": {
                    "type": "string",
                    "enum": ["hypothesis_a", "hypothesis_b", "both_valuable", "neither_sufficient"]
                },
                "reasoning": {"type": "string"},
                "confidence_in_evaluation": {"type": "number", "minimum": 0.0, "maximum": 1.0}
            },
            "required": ["detailed_comparison", "overall_scores", "recommendation", "reasoning"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        return json.loads(response.content)
    
    async def generate_meta_analysis(
        self,
        hypotheses: List[Hypothesis],
        tournament_results: List[Dict[str, Any]],
        issue: Issue
    ) -> Dict[str, Any]:
        """Generate meta-analysis of tournament results and hypothesis quality"""
        
        system_prompt = """You are conducting a meta-analysis of debugging hypotheses and tournament results.
Identify patterns, strengths, weaknesses, and recommendations for future debugging approaches."""
        
        # Prepare tournament summary
        tournament_summary = {
            "total_matches": len(tournament_results),
            "hypothesis_records": {},
            "common_winner_traits": [],
            "common_loser_traits": []
        }
        
        # Calculate win/loss records
        for result in tournament_results:
            h1_id, h2_id, winner_id = result['hypothesis1_id'], result['hypothesis2_id'], result['winner_id']
            
            for h_id in [h1_id, h2_id]:
                if h_id not in tournament_summary["hypothesis_records"]:
                    tournament_summary["hypothesis_records"][h_id] = {"wins": 0, "losses": 0}
                
                if h_id == winner_id:
                    tournament_summary["hypothesis_records"][h_id]["wins"] += 1
                else:
                    tournament_summary["hypothesis_records"][h_id]["losses"] += 1
        
        # Prepare hypothesis summaries
        hypothesis_summaries = []
        for h in hypotheses:
            record = tournament_summary["hypothesis_records"].get(h.id, {"wins": 0, "losses": 0})
            hypothesis_summaries.append({
                "id": h.id,
                "title": h.title,
                "created_by": h.created_by,
                "confidence": h.confidence,
                "tournament_score": h.tournament_score,
                "wins": record["wins"],
                "losses": record["losses"],
                "win_rate": record["wins"] / max(record["wins"] + record["losses"], 1)
            })
        
        prompt = f"""
Conduct meta-analysis of debugging session:

ISSUE CONTEXT:
{issue.title} - {issue.issue_type.value}

HYPOTHESES SUMMARY:
{json.dumps(hypothesis_summaries, indent=2)}

TOURNAMENT RESULTS:
Total matches: {tournament_summary['total_matches']}

Analyze:
1. What hypothesis generation methods were most successful?
2. What characteristics distinguish winning hypotheses?
3. What patterns emerge from the tournament results?
4. What recommendations can improve future debugging sessions?
5. Are there gaps in the current approach that should be addressed?

Provide actionable insights for improving the multi-agent debugging system.
"""
        
        schema = {
            "type": "object",
            "properties": {
                "successful_methods": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Most successful hypothesis generation methods"
                },
                "winning_characteristics": {
                    "type": "array", 
                    "items": {"type": "string"},
                    "description": "Common traits of winning hypotheses"
                },
                "tournament_patterns": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Patterns observed in tournament results"
                },
                "system_improvements": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Recommendations for system improvement"
                },
                "identified_gaps": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Gaps in current debugging approach"
                },
                "confidence_analysis": {
                    "type": "object",
                    "properties": {
                        "correlation_with_success": {"type": "string"},
                        "calibration_assessment": {"type": "string"}
                    }
                },
                "overall_assessment": {"type": "string", "description": "Overall assessment of debugging session quality"}
            },
            "required": ["successful_methods", "winning_characteristics", "tournament_patterns"]
        }
        
        response = await self.llm.generate_structured(prompt, schema, system_prompt)
        return json.loads(response.content)
    
    def get_leaderboard(self, hypotheses: List[Hypothesis]) -> List[Dict[str, Any]]:
        """Generate a leaderboard of hypotheses based on tournament performance"""
        
        sorted_hypotheses = sorted(hypotheses, key=lambda h: h.tournament_score, reverse=True)
        
        leaderboard = []
        for rank, h in enumerate(sorted_hypotheses, 1):
            # Calculate win rate from debate history
            total_debates = len(h.debate_history)
            wins = sum(1 for debate in h.debate_history if debate.get("result") == "won")
            win_rate = wins / total_debates if total_debates > 0 else 0.0
            
            leaderboard.append({
                "rank": rank,
                "hypothesis_id": h.id,
                "title": h.title,
                "created_by": h.created_by,
                "tournament_score": round(h.tournament_score, 1),
                "confidence": h.confidence,
                "status": h.status.value,
                "total_debates": total_debates,
                "wins": wins,
                "losses": total_debates - wins,
                "win_rate": round(win_rate, 3)
            })
        
        return leaderboard