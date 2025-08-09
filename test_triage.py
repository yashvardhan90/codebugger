#!/usr/bin/env python3
"""
Test script for the V2.0 Triage System
"""
import sys
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent / "src"))

from core.data_structures import Issue, IssueType, Priority
from v2.triage import IssueTriage, ComplexityLevel


def create_test_issues():
    """Create a variety of test issues for triage classification"""
    
    issues = [
        # Simple issues
        Issue(
            title="NameError: variable 'x' is not defined",
            description="Getting a NameError when running the script. Variable x is not defined on line 42.",
            issue_type=IssueType.STACK_TRACE,
            priority=Priority.LOW,
            error_message="NameError: name 'x' is not defined",
            stack_trace="File 'main.py', line 42, in main\n    print(x)\nNameError: name 'x' is not defined"
        ),
        
        Issue(
            title="Syntax Error - Missing Comma",
            description="Python syntax error due to missing comma in function call",
            issue_type=IssueType.BUG_REPORT,
            priority=Priority.LOW,
            error_message="SyntaxError: invalid syntax",
            steps_to_reproduce=["Open file", "Run script", "See error"]
        ),
        
        # Moderate issues
        Issue(
            title="Database Connection Timeout",
            description="API endpoints are failing with database connection timeouts after recent deployment. Affects user authentication and data retrieval.",
            issue_type=IssueType.BUG_REPORT,
            priority=Priority.MEDIUM,
            error_message="ConnectionError: Database connection timeout after 30 seconds",
            steps_to_reproduce=[
                "Make API call to /api/users",
                "Wait for response", 
                "Timeout occurs after 30 seconds",
                "Error returned to client"
            ],
            environment={"database": "PostgreSQL 14", "server": "production", "load": "high"}
        ),
        
        Issue(
            title="Authentication Failed - JWT Token Invalid",
            description="Users unable to login, JWT token validation failing intermittently",
            issue_type=IssueType.BUG_REPORT,
            priority=Priority.HIGH,
            error_message="AuthenticationError: JWT token validation failed",
            steps_to_reproduce=[
                "User attempts login",
                "Valid credentials provided",
                "JWT token generated", 
                "Token validation fails on subsequent requests"
            ]
        ),
        
        # Complex issues
        Issue(
            title="Memory Leak in Production - Intermittent Crashes",
            description="Production server experiencing intermittent crashes with memory usage steadily increasing over time. Only occurs under high load conditions. Local environment works fine. Suspected race condition in cache management system.",
            issue_type=IssueType.BUG_REPORT,
            priority=Priority.CRITICAL,
            error_message="OutOfMemoryError: Java heap space",
            stack_trace="""
Exception in thread "main" java.lang.OutOfMemoryError: Java heap space
    at java.util.concurrent.ConcurrentHashMap.putVal(ConcurrentHashMap.java:1011)
    at java.util.concurrent.ConcurrentHashMap.put(ConcurrentHashMap.java:1006)
    at com.example.cache.CacheManager.store(CacheManager.java:45)
    at com.example.service.UserService.getUserData(UserService.java:123)
    at com.example.controller.UserController.getUser(UserController.java:67)
    at sun.reflect.NativeMethodAccessorImpl.invoke0(Native Method)
    at sun.reflect.NativeMethodAccessorImpl.invoke(NativeMethodAccessorImpl.java:62)
    at sun.reflect.DelegatingMethodAccessorImpl.invoke(DelegatingMethodAccessorImpl.java:43)
    at java.lang.reflect.Method.invoke(Method.java:498)
    at org.springframework.web.method.support.InvocableHandlerMethod.doInvoke(InvocableHandlerMethod.java:205)
            """,
            steps_to_reproduce=[
                "Deploy to production environment",
                "Generate high concurrent load (1000+ requests/sec)",
                "Monitor memory usage over 2-4 hours",
                "Observe steady memory increase",
                "Eventually crashes with OutOfMemoryError",
                "Issue does not reproduce in local/staging environments"
            ],
            environment={
                "server": "production",
                "load_balancer": "nginx",
                "instances": "4 x c5.xlarge",
                "database": "PostgreSQL cluster",
                "cache": "Redis cluster",
                "monitoring": "CloudWatch"
            }
        ),
        
        Issue(
            title="Distributed System Deadlock in Microservices",
            description="Deadlock condition occurring randomly between User Service and Payment Service. Causes complete system freeze requiring manual intervention. Issue appears to be related to distributed transaction handling and resource locking.",
            issue_type=IssueType.BUG_REPORT,
            priority=Priority.CRITICAL,
            error_message="DeadlockException: Circular wait condition detected",
            steps_to_reproduce=[
                "Initiate payment processing workflow",
                "Concurrent user profile updates",
                "Multiple services attempt to lock shared resources",
                "Deadlock occurs in distributed transaction",
                "System becomes unresponsive"
            ],
            environment={
                "architecture": "microservices",
                "service_mesh": "istio",
                "database": "distributed PostgreSQL",
                "message_queue": "RabbitMQ cluster",
                "orchestration": "kubernetes"
            }
        )
    ]
    
    return issues


def test_triage_system():
    """Test the triage system with various issue types"""
    
    print("🔍 Testing V2.0 Intelligent Triage System")
    print("=" * 60)
    
    # Initialize triage system
    triage = IssueTriage()
    
    # Create test issues
    issues = create_test_issues()
    
    print(f"\n📋 Analyzing {len(issues)} test issues...")
    print()
    
    total_v1_cost = 0.0
    total_v2_cost = 0.0
    
    for i, issue in enumerate(issues, 1):
        print(f"🔸 Issue {i}: {issue.title}")
        print(f"   Type: {issue.issue_type.value}, Priority: {issue.priority.name}")
        
        # Run triage
        result = triage.classify_issue(issue, "./src")  # Use current codebase for analysis
        
        print(f"   📊 Triage Result:")
        print(f"      Complexity: {result.complexity.value.upper()}")
        print(f"      Confidence: {result.confidence:.2f}")
        print(f"      Pipeline: {result.recommended_pipeline}")
        print(f"      Cost: ${result.estimated_cost:.2f}")
        
        if result.detected_patterns:
            print(f"      Patterns: {', '.join(result.detected_patterns)}")
        
        if result.risk_factors:
            print(f"      Risk Factors: {', '.join(result.risk_factors)}")
            
        print(f"      Reasoning: {result.reasoning}")
        
        # Cost comparison
        v1_cost = 6.50  # Estimated V1.0 cost per issue
        v2_cost = result.estimated_cost
        
        total_v1_cost += v1_cost
        total_v2_cost += v2_cost
        
        savings = ((v1_cost - v2_cost) / v1_cost) * 100
        print(f"      💰 Savings: {savings:.1f}% (V1.0: ${v1_cost:.2f} → V2.0: ${v2_cost:.2f})")
        print()
    
    # Summary
    print("📊 TRIAGE SUMMARY")
    print("=" * 60)
    
    # Complexity distribution
    distribution = triage.get_complexity_distribution(issues)
    print("Complexity Distribution:")
    for complexity, count in distribution.items():
        percentage = (count / len(issues)) * 100
        print(f"  {complexity.value.capitalize()}: {count} issues ({percentage:.1f}%)")
    
    print()
    print("Cost Analysis:")
    print(f"  V1.0 Total Cost: ${total_v1_cost:.2f}")
    print(f"  V2.0 Total Cost: ${total_v2_cost:.2f}")
    
    total_savings = ((total_v1_cost - total_v2_cost) / total_v1_cost) * 100
    print(f"  Total Savings: {total_savings:.1f}%")
    
    avg_v1_cost = total_v1_cost / len(issues)
    avg_v2_cost = total_v2_cost / len(issues)
    print(f"  Average Cost: V1.0: ${avg_v1_cost:.2f} → V2.0: ${avg_v2_cost:.2f}")


if __name__ == "__main__":
    test_triage_system()