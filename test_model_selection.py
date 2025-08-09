#!/usr/bin/env python3
"""
Test script for V2.0 Model Selection Logic (no API dependencies)
"""
import sys
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from v2.model_tiering import (
    ModelTieringSystem, TieredModelFactory, 
    TaskType, ModelTier, ComplexityLevel, ModelConfig
)


class MockModelTieringSystem(ModelTieringSystem):
    """Mock version that doesn't require API providers"""
    
    def __init__(self):
        self.model_configs = self._load_model_configs()
        self.providers = {}  # Empty - no real providers needed for selection testing
        self.usage_stats = {}
        self.performance_history = {}
        self.task_tier_mapping = self._define_task_mappings()


def test_model_selection():
    """Test the model selection logic without API calls"""
    
    print("🎯 Testing V2.0 Model Selection Logic")
    print("=" * 60)
    
    # Initialize mock tiering system
    tiering = MockModelTieringSystem()
    print("✅ Model Selection System initialized (mock mode)")
    print()
    
    # Display model configuration
    print("📋 Available Model Tiers:")
    for tier, models in tiering.model_configs.items():
        print(f"  {tier.value.upper()}: {len(models)} models")
        for model in models:
            print(f"    - {model.provider}:{model.model_name} (${model.cost_per_1k_tokens:.2f}/1k tokens)")
    print()
    
    # Test scenarios
    test_scenarios = [
        {
            "name": "Simple File Ranking",
            "task": TieredModelFactory.create_preprocessing_request(
                "Rank files by relevance to database error",
                ComplexityLevel.SIMPLE,
                priority=1
            ),
            "expected_tier": ModelTier.LOCAL,
            "expected_cost_range": (0.0, 0.5)
        },
        {
            "name": "Moderate Code Analysis",
            "task": TieredModelFactory.create_analysis_request(
                "Analyze Python function for bugs",
                "You are a code analyst",
                ComplexityLevel.MODERATE
            ),
            "expected_tier": ModelTier.FAST,
            "expected_cost_range": (0.2, 1.5)
        },
        {
            "name": "Complex Reasoning",
            "task": TieredModelFactory.create_reasoning_request(
                "Generate systematic debugging hypotheses for distributed system issue",
                "You are a senior systems engineer",
                ComplexityLevel.COMPLEX,
                priority=3
            ),
            "expected_tier": ModelTier.STANDARD,
            "expected_cost_range": (2.0, 10.0)
        },
        {
            "name": "High-Priority Code Generation",
            "task": TieredModelFactory.create_generation_request(
                "Generate production fix for memory leak",
                "Generate production-ready code",
                ComplexityLevel.COMPLEX,
                priority=5  # High priority - should upgrade tier
            ),
            "expected_tier": ModelTier.STANDARD,
            "expected_cost_range": (2.0, 25.0)
        },
        {
            "name": "Low-Priority Validation",
            "task": TieredModelFactory.create_preprocessing_request(
                "Validate code fix quality",
                ComplexityLevel.MODERATE,
                priority=1  # Low priority - should downgrade tier
            ),
            "expected_tier": ModelTier.FAST,
            "expected_cost_range": (0.2, 1.5)
        }
    ]
    
    print("🧪 Model Selection Tests")
    print("-" * 40)
    
    total_selections = 0
    correct_selections = 0
    total_v1_cost = 0.0
    total_v2_cost = 0.0
    
    for i, scenario in enumerate(test_scenarios, 1):
        print(f"\nTest {i}: {scenario['name']}")
        task = scenario["task"]
        
        # Test model selection
        selected_model = tiering._select_model(task)
        
        if selected_model:
            # Determine selected tier
            selected_tier = None
            for tier, models in tiering.model_configs.items():
                if selected_model in models:
                    selected_tier = tier
                    break
            
            print(f"   📋 Task: {task.task_type.value} | Complexity: {task.complexity.value} | Priority: {task.priority}")
            print(f"   🎯 Selected: {selected_model.provider}:{selected_model.model_name}")
            print(f"   💰 Cost: ${selected_model.cost_per_1k_tokens:.2f}/1k tokens")
            print(f"   🏆 Tier: {selected_tier.value if selected_tier else 'unknown'}")
            
            # Check if selection is reasonable
            expected_tier = scenario["expected_tier"]
            cost_range = scenario["expected_cost_range"]
            
            tier_correct = selected_tier == expected_tier
            cost_reasonable = cost_range[0] <= selected_model.cost_per_1k_tokens <= cost_range[1]
            
            status = "✅" if tier_correct else "⚠️"
            print(f"   {status} Tier Match: Expected {expected_tier.value}, Got {selected_tier.value if selected_tier else 'none'}")
            
            cost_status = "✅" if cost_reasonable else "⚠️"
            print(f"   {cost_status} Cost Range: ${cost_range[0]:.2f}-${cost_range[1]:.2f}")
            
            # Cost comparison
            v1_cost = 15.0  # Assume V1.0 always uses expensive model
            v2_cost = selected_model.cost_per_1k_tokens
            savings = ((v1_cost - v2_cost) / v1_cost) * 100
            
            total_v1_cost += v1_cost
            total_v2_cost += v2_cost
            
            print(f"   💡 Savings: {savings:.1f}% (V1.0: ${v1_cost:.2f} → V2.0: ${v2_cost:.2f})")
            
            total_selections += 1
            if tier_correct:
                correct_selections += 1
                
        else:
            print("   ❌ No suitable model found")
    
    # Summary
    print(f"\n📊 Selection Accuracy: {correct_selections}/{total_selections} ({correct_selections/total_selections*100:.1f}%)")
    
    overall_savings = ((total_v1_cost - total_v2_cost) / total_v1_cost) * 100
    print(f"💰 Overall Cost Savings: {overall_savings:.1f}% (${total_v1_cost:.2f} → ${total_v2_cost:.2f})")
    
    # Test task mapping matrix
    print(f"\n📋 Complete Task → Tier Mapping Matrix")
    print("-" * 50)
    
    print(f"{'Task Type':<15} | {'Simple':<8} | {'Moderate':<8} | {'Complex':<8}")
    print("-" * 50)
    
    for task_type in TaskType:
        line = f"{task_type.value:<15} |"
        for complexity in ComplexityLevel:
            tier = tiering.task_tier_mapping.get(task_type, {}).get(complexity, ModelTier.STANDARD)
            line += f" {tier.value:<8} |"
        print(line)
    
    # Test priority adjustments
    print(f"\n🚀 Priority Adjustment Tests")
    print("-" * 40)
    
    base_task = TieredModelFactory.create_analysis_request(
        "Analyze code for issues", complexity=ComplexityLevel.MODERATE
    )
    
    priorities = [1, 3, 5]
    for priority in priorities:
        base_task.priority = priority
        selected = tiering._select_model(base_task)
        
        if selected:
            tier = None
            for t, models in tiering.model_configs.items():
                if selected in models:
                    tier = t
                    break
            
            priority_label = {1: "Low", 3: "Normal", 5: "High"}[priority]
            print(f"  Priority {priority} ({priority_label:6}): {tier.value if tier else 'unknown':8} tier → ${selected.cost_per_1k_tokens:.2f}/1k")
    
    # Cost efficiency analysis
    print(f"\n📈 Model Tier Cost Efficiency")
    print("-" * 40)
    
    for tier, models in tiering.model_configs.items():
        if models:
            costs = [m.cost_per_1k_tokens for m in models]
            avg_cost = sum(costs) / len(costs)
            min_cost = min(costs)
            max_cost = max(costs)
            
            print(f"{tier.value.capitalize():<8}: ${min_cost:5.2f} - ${max_cost:5.2f} (avg: ${avg_cost:5.2f}) | {len(models)} models")
    
    print(f"\n✅ Model Selection System Test Complete")


def test_tier_optimization():
    """Test tier mapping optimization logic"""
    
    print(f"\n🔧 Testing Tier Optimization")
    print("-" * 40)
    
    tiering = MockModelTieringSystem()
    
    # Simulate performance data suggesting changes
    performance_data = {
        "preprocessing:simple": {"success_rate": 0.95, "avg_cost": 0.10, "quality_score": 0.85},
        "analysis:moderate": {"success_rate": 0.60, "avg_cost": 1.50, "quality_score": 0.75},  # Low success - upgrade
        "reasoning:complex": {"success_rate": 0.90, "avg_cost": 4.00, "quality_score": 0.90}   # High cost but good - consider downgrade
    }
    
    print("Original mappings:")
    original_analysis_moderate = tiering.task_tier_mapping[TaskType.ANALYSIS][ComplexityLevel.MODERATE]
    print(f"  Analysis/Moderate: {original_analysis_moderate.value}")
    
    # Apply optimization
    tiering.optimize_tier_mappings(performance_data)
    
    print("\nOptimized mappings:")
    new_analysis_moderate = tiering.task_tier_mapping[TaskType.ANALYSIS][ComplexityLevel.MODERATE]
    print(f"  Analysis/Moderate: {new_analysis_moderate.value}")
    
    if new_analysis_moderate != original_analysis_moderate:
        print("  ✅ Tier mapping optimized based on performance data")
    else:
        print("  ℹ️  No optimization needed")


if __name__ == "__main__":
    test_model_selection()
    test_tier_optimization()