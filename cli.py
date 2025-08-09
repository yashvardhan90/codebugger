#!/usr/bin/env python3
"""
Command Line Interface for the Multi-Agent Debugging System
"""
import asyncio
import argparse
import json
import sys
from pathlib import Path
from typing import Optional

from src.orchestrator import DebugOrchestrator


def create_parser():
    """Create command line argument parser"""
    parser = argparse.ArgumentParser(
        description="Multi-Agent Debugging System - Fix software issues using AI agents",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Debug from issue file
  python cli.py debug --issue issue.txt --codebase ./src

  # Debug with developer context
  python cli.py debug --issue "API returns 500 error" --codebase ./src --context "Happens only in production"
  
  # Debug from GitHub issue URL
  python cli.py debug --issue https://github.com/user/repo/issues/123 --codebase ./src
  
  # List recent sessions
  python cli.py list-sessions
  
  # Continue previous session
  python cli.py continue --session-id abc123 --context "Found more info"
  
  # Create deployment package
  python cli.py deploy --session-id abc123
        """
    )
    
    parser.add_argument(
        '--config', 
        type=str, 
        default='config.yaml',
        help='Path to configuration file (default: config.yaml)'
    )
    
    parser.add_argument(
        '--storage', 
        type=str, 
        default='./results',
        help='Directory for storing results (default: ./results)'
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Debug command
    debug_parser = subparsers.add_parser('debug', help='Start debugging an issue')
    debug_parser.add_argument(
        '--issue', 
        type=str, 
        required=True,
        help='Issue description, file path, or URL'
    )
    debug_parser.add_argument(
        '--codebase', 
        type=str, 
        required=True,
        help='Path to the codebase to debug'
    )
    debug_parser.add_argument(
        '--context', 
        type=str,
        help='Additional developer context about the issue'
    )
    debug_parser.add_argument(
        '--session-id', 
        type=str,
        help='Use specific session ID (optional)'
    )
    debug_parser.add_argument(
        '--output-format',
        choices=['text', 'json'],
        default='text',
        help='Output format (default: text)'
    )
    
    # List sessions command
    list_parser = subparsers.add_parser('list-sessions', help='List debugging sessions')
    list_parser.add_argument(
        '--status',
        choices=['active', 'completed'],
        help='Filter by session status'
    )
    list_parser.add_argument(
        '--limit',
        type=int,
        default=10,
        help='Maximum number of sessions to show (default: 10)'
    )
    
    # Continue session command
    continue_parser = subparsers.add_parser('continue', help='Continue a debugging session')
    continue_parser.add_argument(
        '--session-id',
        type=str,
        required=True,
        help='ID of the session to continue'
    )
    continue_parser.add_argument(
        '--context',
        type=str,
        help='Additional context for continuing the session'
    )
    
    # Load session command
    load_parser = subparsers.add_parser('load', help='Load and display a session')
    load_parser.add_argument(
        '--session-id',
        type=str,
        required=True,
        help='ID of the session to load'
    )
    load_parser.add_argument(
        '--format',
        choices=['summary', 'detailed', 'json'],
        default='summary',
        help='Display format (default: summary)'
    )
    
    # Deploy command
    deploy_parser = subparsers.add_parser('deploy', help='Create deployment package from session')
    deploy_parser.add_argument(
        '--session-id',
        type=str,
        required=True,
        help='ID of the session to deploy'
    )
    deploy_parser.add_argument(
        '--output',
        type=str,
        help='Output file for deployment package (default: deployment_<session_id>.json)'
    )
    
    # Export command
    export_parser = subparsers.add_parser('export', help='Export session data')
    export_parser.add_argument(
        '--session-id',
        type=str,
        required=True,
        help='ID of the session to export'
    )
    export_parser.add_argument(
        '--format',
        choices=['json'],
        default='json',
        help='Export format (default: json)'
    )
    export_parser.add_argument(
        '--output',
        type=str,
        help='Output file (default: session_<session_id>.json)'
    )
    
    return parser


async def handle_debug_command(args, orchestrator):
    """Handle the debug command"""
    try:
        # Validate codebase path
        if not Path(args.codebase).exists():
            print(f"❌ Error: Codebase path does not exist: {args.codebase}")
            return 1
        
        # Start debugging
        session = await orchestrator.debug_issue(
            issue_input=args.issue,
            codebase_path=args.codebase,
            developer_context=args.context,
            session_id=args.session_id
        )
        
        if args.output_format == 'json':
            print(json.dumps(session.to_dict(), indent=2, default=str))
        else:
            print(f"\n✅ Debugging completed successfully!")
            print(f"Session ID: {session.session_id}")
            if session.winning_hypothesis:
                print(f"Winning hypothesis: {session.winning_hypothesis.title}")
            if session.generated_fixes:
                print(f"Generated {len(session.generated_fixes)} code fix(es)")
        
        return 0
        
    except Exception as e:
        print(f"❌ Error during debugging: {e}")
        return 1


async def handle_continue_command(args, orchestrator):
    """Handle the continue command"""
    try:
        session = await orchestrator.continue_session(
            args.session_id, 
            args.context
        )
        
        print(f"✅ Session {args.session_id} continued successfully!")
        return 0
        
    except Exception as e:
        print(f"❌ Error continuing session: {e}")
        return 1


async def handle_load_command(args, orchestrator):
    """Handle the load command"""
    try:
        session = await orchestrator.load_session(args.session_id)
        if not session:
            print(f"❌ Session {args.session_id} not found")
            return 1
        
        if args.format == 'json':
            print(json.dumps(session.to_dict(), indent=2, default=str))
        elif args.format == 'detailed':
            print_detailed_session(session)
        else:
            print_session_summary(session)
        
        return 0
        
    except Exception as e:
        print(f"❌ Error loading session: {e}")
        return 1


def handle_list_sessions_command(args, orchestrator):
    """Handle the list-sessions command"""
    try:
        sessions = orchestrator.list_sessions(args.status, args.limit)
        
        if not sessions:
            print("No sessions found")
            return 0
        
        print(f"{'Session ID':<36} {'Created':<19} {'Status':<9} {'Issue':<40} {'Hypotheses'}")
        print("-" * 110)
        
        for session in sessions:
            created_date = session['created_at'][:19].replace('T', ' ')
            issue_title = session['issue_title'][:39] if len(session['issue_title']) > 39 else session['issue_title']
            print(f"{session['session_id']:<36} {created_date:<19} {session['status']:<9} {issue_title:<40} {session['hypothesis_count']}")
        
        return 0
        
    except Exception as e:
        print(f"❌ Error listing sessions: {e}")
        return 1


async def handle_deploy_command(args, orchestrator):
    """Handle the deploy command"""
    try:
        package = await orchestrator.create_deployment_package(args.session_id)
        
        output_file = args.output or f"deployment_{args.session_id[:8]}.json"
        
        with open(output_file, 'w') as f:
            json.dump(package, f, indent=2, default=str)
        
        print(f"✅ Deployment package created: {output_file}")
        print(f"Package contains {len(package['fixes'])} fix(es)")
        
        return 0
        
    except Exception as e:
        print(f"❌ Error creating deployment package: {e}")
        return 1


def handle_export_command(args, orchestrator):
    """Handle the export command"""
    try:
        export_data = orchestrator.storage.export_session(args.session_id, args.format)
        
        output_file = args.output or f"session_{args.session_id[:8]}.{args.format}"
        
        with open(output_file, 'w') as f:
            f.write(export_data)
        
        print(f"✅ Session exported: {output_file}")
        return 0
        
    except Exception as e:
        print(f"❌ Error exporting session: {e}")
        return 1


def print_session_summary(session):
    """Print a summary of the session"""
    print(f"Session ID: {session.session_id}")
    print(f"Issue: {session.issue.title}")
    print(f"Created: {session.created_at}")
    print(f"Status: {'Completed' if session.completed_at else 'Active'}")
    print(f"Source Files: {len(session.source_files)}")
    print(f"External Sources: {len(session.external_sources)}")
    print(f"Hypotheses: {len(session.hypotheses)}")
    
    if session.winning_hypothesis:
        print(f"Winner: {session.winning_hypothesis.title} (confidence: {session.winning_hypothesis.confidence:.2f})")
    
    if session.generated_fixes:
        print(f"Code Fixes: {len(session.generated_fixes)}")
        for i, fix in enumerate(session.generated_fixes, 1):
            print(f"  {i}. {fix.file_path} (confidence: {fix.confidence:.2f})")


def print_detailed_session(session):
    """Print detailed information about the session"""
    print_session_summary(session)
    
    if session.plan:
        print(f"\nDebugging Plan:")
        for i, step in enumerate(session.plan.steps, 1):
            print(f"  {i}. {step}")
    
    print(f"\nHypotheses:")
    for i, h in enumerate(session.hypotheses, 1):
        marker = "🏆" if h == session.winning_hypothesis else "  "
        print(f"  {marker} {i}. {h.title}")
        print(f"     Root Cause: {h.root_cause[:100]}...")
        print(f"     Confidence: {h.confidence:.2f}, Tournament Score: {h.tournament_score:.0f}")
    
    if session.generated_fixes:
        print(f"\nGenerated Fixes:")
        for i, fix in enumerate(session.generated_fixes, 1):
            print(f"  {i}. {fix.file_path}")
            print(f"     Changes: {len(fix.changes)}")
            print(f"     Confidence: {fix.confidence:.2f}")
            print(f"     Explanation: {fix.explanation[:100]}...")


async def main():
    """Main CLI entry point"""
    parser = create_parser()
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return 1
    
    # Validate config file
    if not Path(args.config).exists():
        print(f"❌ Configuration file not found: {args.config}")
        print("Please create a configuration file or use --config to specify the path")
        return 1
    
    try:
        # Initialize orchestrator
        orchestrator = DebugOrchestrator(args.config, args.storage)
        
        # Handle commands
        if args.command == 'debug':
            return await handle_debug_command(args, orchestrator)
        elif args.command == 'continue':
            return await handle_continue_command(args, orchestrator)
        elif args.command == 'load':
            return await handle_load_command(args, orchestrator)
        elif args.command == 'list-sessions':
            return handle_list_sessions_command(args, orchestrator)
        elif args.command == 'deploy':
            return await handle_deploy_command(args, orchestrator)
        elif args.command == 'export':
            return handle_export_command(args, orchestrator)
        else:
            print(f"❌ Unknown command: {args.command}")
            return 1
            
    except KeyboardInterrupt:
        print("\n🛑 Operation cancelled by user")
        return 1
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))