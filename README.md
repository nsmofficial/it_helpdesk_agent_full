# IT Helpdesk Triage Agent

## Setup
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```
Add `.env` with:
```
OPENAI_API_KEY=sk-...
```

## Usage
1. Seed database:
```bash
python seed.py
```
2. Build KB index:
```bash
python retriever.py
```
3. Run agent CLI:
```bash
python agent.py --session alice
```
