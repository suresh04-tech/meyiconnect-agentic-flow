# AIOps — Agentic AWS Incident Investigation Platform

An autonomous multi-agent system for AWS incident investigation and root cause analysis using LangGraph + LangChain + OpenAI.

## Architecture Overview

```
CloudWatch Alarm
      ↓
Supervisor Agent
      ↓        ↓
Infra Agent   Log Agent
      ↓        ↓
    Correlation Agent
          ↓
       RCA Agent
          ↓
   Remediation Agent
```

## Tech Stack

| Component       | Technology                  |
|-----------------|----------------------------|
| Orchestration   | LangGraph                  |
| Agent Framework | LangChain                  |
| LLM             | OpenAI GPT-4               |
| AWS SDK         | boto3                      |
| Database        | PostgreSQL + pgvector       |
| API             | FastAPI + Uvicorn          |
| Containerization| Docker + Docker Compose    |

## Project Structure

```
aiops/
├── agents/               # Individual agent definitions
│   ├── supervisor.py
│   ├── infra_agent.py
│   ├── log_agent.py
│   ├── correlation_agent.py
│   ├── rca_agent.py
│   └── remediation_agent.py
├── tools/                # AWS SDK tool functions
│   ├── cloudwatch_tools.py
│   ├── ecs_tools.py
│   ├── alb_tools.py
│   ├── cloudtrail_tools.py
│   └── rds_tools.py
├── workflows/            # LangGraph workflow definitions
│   └── investigation_graph.py
├── db/                   # Database layer
│   ├── connection.py
│   ├── models.py
│   └── schema.sql
├── api/                  # FastAPI REST API
│   ├── main.py
│   └── routes.py
├── prompts/              # Agent system prompts
│   └── templates.py
├── tests/                # Unit + integration tests
│   ├── test_tools.py
│   └── test_agents.py
├── scripts/              # Utility scripts
│   ├── init_db.py
│   └── simulate_incident.py
├── config.py
├── main.py
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## Quick Start

### 1. Prerequisites

- Python 3.11+
- Docker + Docker Compose
- AWS credentials configured (`~/.aws/credentials`)
- OpenAI API key

### 2. Setup

```bash
# Clone & enter repo
git clone <your-repo>
cd aiops

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy and configure environment
cp .env.example .env
# Edit .env with your keys
```

### 3. Start PostgreSQL

```bash
docker compose up -d postgres
```

### 4. Initialize Database

```bash
python scripts/init_db.py
```

### 5. Run the API

```bash
uvicorn api.main:app --reload
```

### 6. Simulate an Incident

```bash
python scripts/simulate_incident.py
```

## Development Phases

- **Phase 1** ✅ — AWS tool functions (build + test independently)
- **Phase 2** — Single investigator agent
- **Phase 3** — Multi-agent LangGraph workflow
- **Phase 4** — Memory + pgvector similarity search
- **Phase 5** — Auto-remediation execution

## Environment Variables

See `.env.example` for all required configuration.

## API Endpoints

| Method | Endpoint                       | Description                  |
|--------|-------------------------------|------------------------------|
| POST   | `/api/v1/incidents`           | Trigger investigation        |
| GET    | `/api/v1/incidents/{id}`      | Get incident details         |
| GET    | `/api/v1/incidents/{id}/rca`  | Get RCA report               |
| GET    | `/api/v1/incidents`           | List all incidents           |
| GET    | `/health`                     | Health check                 |
