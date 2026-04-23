from __future__ import annotations
import json
import os
import time
from typing import Optional, Tuple
import sys

try:
    from openai import OpenAI
    from openai import APITimeoutError, APIError
except ImportError:
    print("❌ OpenAI package not found. Install it with: pip install openai")
    sys.exit(1)

from .schemas import QAExample, JudgeResult, ReflectionEntry
from .utils import normalize_answer
from .prompts import ACTOR_SYSTEM, EVALUATOR_SYSTEM, REFLECTOR_SYSTEM

# Initialize OpenAI client
api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    raise ValueError(
        "❌ OPENAI_API_KEY not found!\n"
        "Set it in your environment or create a .env file:\n"
        "OPENAI_API_KEY=sk-...\n"
        "Then run: pip install python-dotenv && python -c 'from dotenv import load_dotenv; load_dotenv()'"
    )

client = OpenAI(api_key=api_key)
MODEL = "gpt-4o-mini"  # Change to "gpt-4" if you have access
TIMEOUT = 120  # Tăng từ 30 lên 120 giây để tránh timeout
MAX_RETRIES = 3  # Retry tối đa 3 lần

# Store metrics (tokens, latency) for each call
_last_tokens = 0
_last_latency_ms = 0


def _call_llm(system: str, user_message: str, temperature: float = 0.7) -> Tuple[str, int, float]:
    """Call OpenAI API and return (response, tokens_used, latency_ms). Với retry logic."""
    global _last_tokens, _last_latency_ms
    
    for attempt in range(1, MAX_RETRIES + 1):
        start_time = time.time()
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user_message},
                ],
                temperature=temperature,
                timeout=TIMEOUT,
            )
            elapsed_ms = (time.time() - start_time) * 1000
            
            # Extract actual tokens from response
            tokens_used = response.usage.total_tokens if response.usage else 0
            _last_tokens = tokens_used
            _last_latency_ms = elapsed_ms
            
            return response.choices[0].message.content.strip(), tokens_used, elapsed_ms
            
        except (APITimeoutError, APIError) as e:
            elapsed_ms = (time.time() - start_time) * 1000
            if attempt < MAX_RETRIES:
                # Exponential backoff: 2s, 4s, 8s
                wait_time = 2 ** attempt
                print(f"⚠️ API Error (attempt {attempt}/{MAX_RETRIES}): {type(e).__name__}")
                print(f"  Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                print(f"❌ OpenAI API Error after {MAX_RETRIES} attempts: {e}")
                raise
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
            raise


def actor_answer(
    example: QAExample,
    attempt_id: int,
    agent_type: str,
    reflection_memory: list[str],
) -> Tuple[str, int, float]:
    """Generate answer using OpenAI. Returns (answer, tokens, latency_ms)."""
    
    # Build context string
    context_text = "\n\n".join(
        f"[{chunk.title}]\n{chunk.text}" for chunk in example.context
    )
    
    # Build reflection history
    reflection_text = ""
    if reflection_memory:
        reflection_text = "\n\nPrevious reflections:\n" + "\n".join(
            f"- {r}" for r in reflection_memory
        )
    
    user_message = f"""Question: {example.question}

Context:
{context_text}
{reflection_text}

Attempt #{attempt_id}
Answer the question using ONLY the provided context."""
    
    answer, tokens, latency = _call_llm(ACTOR_SYSTEM, user_message)
    return answer, tokens, latency


def evaluator(example: QAExample, answer: str) -> Tuple[JudgeResult, int, float]:
    """Evaluate answer using OpenAI. Returns (result, tokens, latency_ms)."""
    
    user_message = f"""Question: {example.question}
Predicted answer: {answer}
Gold (correct) answer: {example.gold_answer}

Evaluate if the predicted answer is correct."""
    
    response, tokens, latency = _call_llm(EVALUATOR_SYSTEM, user_message, temperature=0.0)
    
    try:
        data = json.loads(response)
        result = JudgeResult(
            score=float(data.get("score", 0)),
            reason=data.get("reason", ""),
            is_correct=bool(data.get("is_correct", False)),
            failure_mode=data.get("failure_mode", "wrong_final_answer"),
        )
    except json.JSONDecodeError:
        # Fallback: simple string comparison
        is_correct = normalize_answer(answer) == normalize_answer(example.gold_answer)
        result = JudgeResult(
            score=1.0 if is_correct else 0.0,
            reason=response,
            is_correct=is_correct,
            failure_mode="none" if is_correct else "wrong_final_answer",
        )
    
    return result, tokens, latency


def reflector(
    example: QAExample, attempt_id: int, judge: JudgeResult
) -> Tuple[ReflectionEntry, int, float]:
    """Generate reflection using OpenAI. Returns (entry, tokens, latency_ms)."""
    
    user_message = f"""Question: {example.question}
Previous answer: (attempt #{attempt_id})
Evaluation feedback: {judge.reason}
Failure mode: {judge.failure_mode}

Analyze what went wrong and suggest how to improve the next attempt."""
    
    response, tokens, latency = _call_llm(REFLECTOR_SYSTEM, user_message, temperature=0.7)
    
    try:
        data = json.loads(response)
        entry = ReflectionEntry(
            attempt_id=attempt_id,
            failure_reason=judge.reason,
            lesson=data.get("lesson", ""),
            next_strategy=data.get("strategy", ""),
            critique=data.get("critique", ""),
            confidence=float(data.get("confidence", 0.5)),
        )
    except json.JSONDecodeError:
        entry = ReflectionEntry(
            attempt_id=attempt_id,
            failure_reason=judge.reason,
            lesson="Improve reasoning based on feedback",
            next_strategy=response,
            confidence=0.5,
        )
    
    return entry, tokens, latency
