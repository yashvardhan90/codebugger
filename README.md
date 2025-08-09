# Multi-Agent Debugging System

An AI-powered debugging system inspired by the co-scientist approach that uses multiple specialized agents to automatically analyze software issues, generate hypotheses, and produce code fixes.

## 🚀 Features

- **Multi-Agent Architecture**: Specialized agents for different aspects of debugging
- **Model-Agnostic**: Supports Claude, OpenAI, and Google models through configuration
- **Intelligent Data Collection**: Automatically gathers relevant source code and external information
- **Hypothesis Generation**: Creates multiple debugging hypotheses using various strategies
- **Tournament System**: Uses Elo ratings and multi-turn debates to determine the best hypothesis
- **Code Generation**: Produces actual code fixes based on winning hypotheses
- **Robust Storage**: SQLite-based storage for session data and tournament results

## 🏗️ Architecture

The system consists of several specialized agents:

1. **Issue Reader**: Parses issues from various formats (text, JSON, GitHub URLs)
2. **Planning Agent**: Creates systematic debugging plans
3. **Data Collector**: Gathers source code and external information (StackOverflow, GitHub)
4. **Hypothesis Agent**: Generates debugging hypotheses using multiple strategies
5. **Tournament Agent**: Runs tournaments with multi-turn debates between hypotheses
6. **Code Generator**: Creates code fixes based on winning hypotheses
7. **Orchestrator**: Coordinates all agents in the debugging workflow

## 📋 Prerequisites

- Python 3.8+
- API keys for your chosen LLM provider(s):
  - Claude: `ANTHROPIC_API_KEY`
  - OpenAI: `OPENAI_API_KEY`
  - Google: `GOOGLE_API_KEY`
- Optional: `GITHUB_TOKEN` for enhanced GitHub issue searching

## ⚙️ Installation

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

2. **Set up environment variables**:
   ```bash
   export ANTHROPIC_API_KEY="your-claude-api-key"
   export OPENAI_API_KEY="your-openai-api-key"  # optional
   export GOOGLE_API_KEY="your-google-api-key"  # optional
   export GITHUB_TOKEN="your-github-token"      # optional
   ```

3. **Configure the system**:
   Modify `config.yaml` to suit your needs:
   ```yaml
   model_provider: "claude"  # or "openai" or "google"
   model_name: "claude-3-5-sonnet-20241022"
   
   hypothesis_generation:
     max_hypotheses: 5
   
   tournament:
     rounds: 3
     debate_turns: 5
     type: "swiss"
   
   data_collection:
     max_files: 20
     include_external: true
   
   code_generation:
     generate_multiple_fixes: false
     validate_fixes: true
   ```

## 🖥️ Usage

### Command Line Interface

Debug from a text description:
```bash
python cli.py debug --issue "API returns 500 error on user login" --codebase ./src
```

Debug from a file:
```bash
python cli.py debug --issue issue_description.txt --codebase ./src
```

Debug from GitHub issue URL:
```bash
python cli.py debug --issue https://github.com/user/repo/issues/123 --codebase ./src
```

With additional context:
```bash
python cli.py debug --issue "Database timeout errors" --codebase ./src --context "Only happens during peak hours"
```

### List and Manage Sessions

```bash
# List all sessions
python cli.py list-sessions

# Continue a previous session
python cli.py continue --session-id abc123 --context "Found additional info"

# Create deployment package
python cli.py deploy --session-id abc123
```

### Programmatic Usage

```python
from src.orchestrator import DebugOrchestrator

orchestrator = DebugOrchestrator(config_path="config.yaml")

session = await orchestrator.debug_issue(
    issue_input="Database connection timeout",
    codebase_path="./src",
    developer_context="Happens only in production"
)

print(f"Session ID: {session.session_id}")
print(f"Winning hypothesis: {session.winning_hypothesis.title}")
print(f"Generated {len(session.generated_fixes)} fixes")
```

## 📊 Example Output

```
🚀 Starting multi-agent debugging session...
📖 Reading and parsing issue...
📋 Creating debugging plan...
🔍 Collecting source code and external data...
💡 Generating debugging hypotheses...
🏆 Running hypothesis tournament...
🔧 Generating code fixes...
✅ Validating generated fixes...
✨ Debugging session completed successfully!

============================================================
DEBUGGING SESSION SUMMARY
============================================================
Session ID: 550e8400-e29b-41d4-a716-446655440000
Issue: API returns 500 error on user login
Duration: 45.2 seconds

📋 Plan: 5 steps, confidence: 0.85
📁 Data Collection:
   - Source files: 12
   - External sources: 3
   - Languages: python, javascript
💡 Hypotheses: 4 generated
🏆 1. Database connection timeout handling (confidence: 0.88, score: 1245)
   2. Authentication middleware error (confidence: 0.75, score: 1203)
   3. Input validation failure (confidence: 0.70, score: 1180)
🔧 Code Fixes: 1 generated
   1. src/auth/handlers.py (confidence: 0.85)
```

## 🤖 Supported Models

### Claude (Anthropic)
- `claude-3-5-sonnet-20241022`
- `claude-3-haiku-20240307`

### OpenAI
- `gpt-4`
- `gpt-4-turbo`
- `gpt-3.5-turbo`

### Google
- `gemini-pro`

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Submit a pull request

---

**Note**: This system is designed for defensive security analysis only. It should not be used to create, modify, or improve potentially malicious code.