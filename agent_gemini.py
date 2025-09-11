import os, json, re, time
import google.generativeai as genai
from dotenv import load_dotenv
from retriever import search_kb, build_index
from memory import get_session
from tools import reset_password, unlock_account, create_ticket_fn, get_ticket_status_fn, device_diagnostics
from db import init_db

# Load env
load_dotenv()
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
model = genai.GenerativeModel("gemini-1.5-flash")

# Init DB + KB
init_db()
if not os.path.exists("./models/tfidf_model.pkl"):
    print("Building KB index...")
    build_index()

SYSTEM_PROMPT = """
You are an IT Helpdesk Triage Agent.
- Use KB context when provided and cite sources.
- For actions (reset password, unlock, ticket, diagnostics), the CLI executes tools.
"""

# -----------------------
# Helpers
# -----------------------
def extract_ticket(text):
    m = re.search(r"(T-\d{14}-\d{4})", text)
    return m.group(1) if m else None

def call_llm(messages, retries=3, delay=2):
    history = ""
    for m in messages:
        if m["role"] == "system": history += f"[System]: {m['content']}\n"
        elif m["role"] == "user": history += f"User: {m['content']}\n"
        elif m["role"] == "assistant": history += f"Agent: {m['content']}\n"

    for attempt in range(retries):
        try:
            resp = model.generate_content(history)
            return resp.text
        except Exception as e:
            print(f"[Gemini Error] {e}")
            if attempt < retries - 1:
                print(f"Retrying in {delay}s...")
                time.sleep(delay)
            else:
                return None   # return None instead of fallback text

# -----------------------
# CLI
# -----------------------
def run_cli(session_id):
    print(f"Starting CLI session (Gemini): {session_id}")
    session = get_session(session_id)
    if session.get("username") is None:
        session["username"] = session_id

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    while True:
        try:
            user_input = input(f"{session_id}> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye.")
            break

        txt = user_input.lower()

        # --- TOOL TRIGGERS ---
        if "reset" in txt and "password" in txt:
            res = reset_password(session_id, session_id)
            print("Agent:", json.dumps(res, indent=2))
            continue

        if "unlock" in txt and "account" in txt:
            res = unlock_account(session_id, session_id)
            print("Agent:", json.dumps(res, indent=2))
            continue

        if "create" in txt and "ticket" in txt:
            priority = "High" if "high" in txt else "Low" if "low" in txt else "Medium"
            res = create_ticket_fn(session_id, "User request", user_input, priority, session_id)
            print("Agent:", json.dumps(res, indent=2))
            continue

        if "status" in txt and "ticket" in txt:
            tid = extract_ticket(user_input)
            if not tid:
                print("Agent: Please provide a valid ticket ID.")
                continue
            res = get_ticket_status_fn(tid, session_id)
            print("Agent:", json.dumps(res, indent=2))
            continue

        if "diagnostic" in txt or "asset" in txt:
            aid = user_input.split()[-1]
            res = device_diagnostics(aid, session_id)
            print("Agent:", json.dumps(res, indent=2))
            continue

        # --- KB + Gemini ---
        kb_hits = search_kb(user_input, top_k=3)
        kb_context = "\n\n".join([f"(Source: {h['doc']})\n{h['chunk']}" for h in kb_hits]) if kb_hits else ""
        messages_with_kb = messages + [{"role": "user", "content": user_input}]
        if kb_context:
            messages_with_kb.append({"role": "system", "content": f"KB CONTEXT:\n{kb_context}"})

        resp_text = call_llm(messages_with_kb)

        if resp_text:
            print("Agent:", resp_text)
        else:
            # Fallback → show KB context if LLM unavailable
            if kb_context:
                print("Agent (KB Fallback):\n" + kb_context)
            else:
                print("Agent: [LLM unavailable and no KB context found]")

        messages.append({"role": "user", "content": user_input})
        messages.append({"role": "assistant", "content": resp_text or "[KB fallback]"})

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", default="alice")
    args = parser.parse_args()
    run_cli(args.session)
