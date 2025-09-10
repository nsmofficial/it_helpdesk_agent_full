# agent.py
import os
import json
from openai import OpenAI
from dotenv import load_dotenv
from retriever import search_kb, build_index
from memory import get_session, append_message
from tools import reset_password, unlock_account, create_ticket_fn, get_ticket_status_fn, device_diagnostics
from db import init_db

# Load env variables
load_dotenv()

# Initialize OpenAI client (may fail if quota is gone)
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# initialize DB and KB index
init_db()
if not os.path.exists("./models/tfidf_model.pkl"):
    print("Building KB index...")
    build_index()

# Tool schemas
functions = [
    {
        "type": "function",
        "function": {
            "name": "reset_password",
            "description": "Reset a user's password and return a temp password. Requires username.",
            "parameters": {"type": "object","properties": {"username": {"type": "string"}},"required": ["username"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "unlock_account",
            "description": "Unlock a user's account. Requires username.",
            "parameters": {"type": "object","properties": {"username": {"type": "string"}},"required": ["username"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": "Create an IT ticket with title, description, and priority.",
            "parameters": {
                "type": "object",
                "properties": {
                    "username": {"type": "string"},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "priority": {"type": "string", "enum": ["Low", "Medium", "High"]},
                },
                "required": ["username", "title", "description", "priority"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_ticket_status",
            "description": "Get the status of a ticket by id.",
            "parameters": {"type": "object","properties": {"ticket_id": {"type": "string"}},"required": ["ticket_id"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "device_diagnostics",
            "description": "Run diagnostics for a device asset id.",
            "parameters": {"type": "object","properties": {"asset_id": {"type": "string"}},"required": ["asset_id"]},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_kb",
            "description": "Search the knowledge base and return top results.",
            "parameters": {"type": "object","properties": {"query": {"type": "string"}, "top_k": {"type": "integer"}},"required": ["query"]},
        },
    },
]

# Map names to Python functions
FUNCTION_MAP = {
    "reset_password": reset_password,
    "unlock_account": unlock_account,
    "create_ticket": create_ticket_fn,
    "get_ticket_status": get_ticket_status_fn,
    "device_diagnostics": device_diagnostics,
    "search_kb": search_kb,
}

SYSTEM_PROMPT = """
You are an IT Helpdesk Triage Agent.
Rules:
- Answer from the knowledge base first. Cite docs like: (Source: MFA_Setup.md).
- If user requests an action, call the right tool.
- Collect missing fields step-by-step.
- Confirm before destructive actions.
- Be short and friendly.
"""

def safe_call_llm(messages, functions=None, function_call="auto"):
    """Wrapper: try OpenAI API, else fallback to KB only."""
    try:
        return client.chat.completions.create(
            model="gpt-3.5-turbo",   # downgrade to free-tier supported model
            messages=messages,
            tools=functions,
            tool_choice=function_call if function_call != "auto" else "auto",
            temperature=0.0,
            max_tokens=700
        )
    except Exception as e:
        # Offline fallback: just return KB info if present
        kb_texts = [m["content"] for m in messages if m["role"] == "system" and "KB CONTEXT" in m.get("content", "")]
        kb_text = "\n".join(kb_texts) or f"[LLM unavailable: {str(e)}]"
        fake_msg = type("Msg", (), {"content": kb_text, "tool_calls": None})
        fake_choice = type("Choice", (), {"message": fake_msg})
        return type("FakeResp", (), {"choices": [fake_choice]})()

def handle_function_call(call_obj, session_id):
    name = call_obj.function.name
    args = json.loads(call_obj.function.arguments or "{}")

    session = get_session(session_id)
    session_username = session.get("username")
    target_username = args.get("username")

    if name in {"reset_password", "unlock_account"}:
        if target_username and session_username and (session_username != target_username):
            create_ticket_fn(
                session_username,
                f"Escalation: {name} for {target_username}",
                f"User {session_username} requested {name} for {target_username} - requires manager approval",
                "High",
                session_id
            )
            return {"status": "requires_approval", "message": "Privileged action requires manager approval. Escalation ticket created."}

    func = FUNCTION_MAP.get(name)
    if not func:
        return {"error": "unknown_function"}

    if name == "create_ticket":
        return func(args.get("username"), args.get("title"), args.get("description"), args.get("priority"), session_id)
    elif name == "reset_password":
        return func(args.get("username"), session_id)
    elif name == "unlock_account":
        return func(args.get("username"), session_id)
    elif name == "get_ticket_status":
        return func(args.get("ticket_id"), session_id)
    elif name == "device_diagnostics":
        return func(args.get("asset_id"), session_id)
    elif name == "search_kb":
        return func(args.get("query"), args.get("top_k", 3))
    else:
        return {"error": "not_implemented"}

def run_cli(session_id: str):
    print(f"Starting CLI session: {session_id}")
    session = get_session(session_id)
    if session.get("username") is None:
        session["username"] = session_id

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    while True:
        try:
            user_input = input(f"{session_id}> ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye.")
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye.")
            break

        messages.append({"role": "user", "content": user_input})
        append_message(session_id, "user", user_input)

        # KB retrieval
        try:
            kb_hits = search_kb(user_input, top_k=3)
        except Exception:
            kb_hits = []
        if kb_hits and kb_hits[0]["score"] > 0.05:
            kb_context = "\n\n".join([f"(Source: {h['doc']})\n{h['chunk']}" for h in kb_hits])
            messages_with_kb = messages + [{"role": "system", "content": f"KB CONTEXT:\n{kb_context}"}]
        else:
            messages_with_kb = messages

        resp = safe_call_llm(messages_with_kb, functions=functions)
        message = resp.choices[0].message

        if getattr(message, "tool_calls", None):
            for tool_call in message.tool_calls:
                print(f"[Agent wants to call function: {tool_call.function.name}]")
                result = handle_function_call(tool_call, session_id)
                messages.append({"role": "assistant", "content": None, "tool_calls": [tool_call]})
                messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": json.dumps(result)})
                resp2 = safe_call_llm(messages, function_call="none")
                final_msg = resp2.choices[0].message.content or ""
                print("Agent:", final_msg)
                append_message(session_id, "assistant", final_msg)
                messages.append({"role": "assistant", "content": final_msg})
        else:
            assistant_text = message.content or ""
            print("Agent:", assistant_text)
            append_message(session_id, "assistant", assistant_text)
            messages.append({"role": "assistant", "content": assistant_text})

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", default="alice", help="session id / username")
    args = parser.parse_args()
    run_cli(args.session)
