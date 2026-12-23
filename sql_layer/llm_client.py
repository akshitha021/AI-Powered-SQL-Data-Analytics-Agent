"""
One function for every AI provider + a SQL cache so repeated questions cost 0 calls.
Priority:  LLM_API_KEY (any OpenAI-compatible API, e.g. Groq)  ->  GEMINI_API_KEY.
"""
import hashlib
import os

from dotenv import load_dotenv

from .db import connect, init_schema

load_dotenv()


class LLMUnavailable(Exception):
    pass


def _cache_get(key, db_path):
    try:
        conn = connect(db_path)
        init_schema(conn)
        row = conn.execute("SELECT response FROM llm_cache WHERE prompt_hash=?", (key,)).fetchone()
        conn.close()
        return row[0] if row else None
    except Exception:
        return None


def _cache_put(key, text, db_path):
    try:
        conn = connect(db_path)
        with conn:
            conn.execute("INSERT OR REPLACE INTO llm_cache(prompt_hash, response) VALUES (?,?)",
                         (key, text))
        conn.close()
    except Exception:
        pass


def _call_openai_compatible(prompt):
    from openai import OpenAI
    client = OpenAI(base_url=os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1"),
                    api_key=os.environ["LLM_API_KEY"])
    r = client.chat.completions.create(
        model=os.getenv("LLM_MODEL", "llama-3.3-70b-versatile"),
        messages=[{"role": "user", "content": prompt}], temperature=0)
    return r.choices[0].message.content


def _call_gemini(prompt):
    from google import genai
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    out = client.interactions.create(model=os.getenv("GEMINI_MODEL", "gemini-3.6-flash"),
                                     input=prompt)
    return out.output_text


def ask_llm(prompt, use_cache=True, db_path=None):
    key = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    if use_cache:
        hit = _cache_get(key, db_path)
        if hit:
            return hit

    if os.getenv("LLM_API_KEY"):
        call = _call_openai_compatible
    elif os.getenv("GEMINI_API_KEY"):
        call = _call_gemini
    else:
        raise LLMUnavailable("No AI key configured (set LLM_API_KEY or GEMINI_API_KEY in .env).")

    try:
        text = call(prompt)
    except Exception as e:
        if "429" in str(e):
            raise LLMUnavailable("AI quota exceeded. SQL dashboards still work.") from e
        raise LLMUnavailable(f"AI call failed: {e}") from e

    if use_cache and text:
        _cache_put(key, text, db_path)
    return text
