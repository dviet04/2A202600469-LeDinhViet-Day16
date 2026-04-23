from __future__ import annotations
import os
from dataclasses import dataclass
from typing import Literal
from .schemas import AttemptTrace, QAExample, ReflectionEntry, RunRecord

# Choose runtime: "openai" for real LLM or "mock" for mock data
RUNTIME_MODE = os.getenv("RUNTIME_MODE", "openai")

if RUNTIME_MODE == "openai":
    from .openai_runtime import actor_answer, evaluator, reflector
    FAILURE_MODE_BY_QID = {}
else:
    from .mock_runtime import FAILURE_MODE_BY_QID, actor_answer, evaluator, reflector

@dataclass
class BaseAgent:
    agent_type: Literal["react", "reflexion"]
    max_attempts: int = 1
    def run(self, example: QAExample) -> RunRecord:
        reflection_memory: list[str] = []
        reflections: list[ReflectionEntry] = []
        traces: list[AttemptTrace] = []
        final_answer = ""
        final_score = 0
        for attempt_id in range(1, self.max_attempts + 1):
            # Get answer with metrics
            if RUNTIME_MODE == "openai":
                answer, actor_tokens, actor_latency = actor_answer(example, attempt_id, self.agent_type, reflection_memory)
            else:
                answer = actor_answer(example, attempt_id, self.agent_type, reflection_memory)
                actor_tokens = 320 + (attempt_id * 65)
                actor_latency = 160 + (attempt_id * 40)
            
            # Evaluate with metrics
            if RUNTIME_MODE == "openai":
                judge, eval_tokens, eval_latency = evaluator(example, answer)
            else:
                judge = evaluator(example, answer)
                eval_tokens = 0  # Mock doesn't return tokens
                eval_latency = 0  # Mock doesn't return latency
            
            # Combine tokens and latency
            token_estimate = actor_tokens + eval_tokens + (120 if self.agent_type == "reflexion" else 0)
            latency_ms = int(round(actor_latency + eval_latency + (90 if self.agent_type == "reflexion" else 0)))
            
            trace = AttemptTrace(attempt_id=attempt_id, answer=answer, score=judge.score, reason=judge.reason, token_estimate=token_estimate, latency_ms=latency_ms)
            final_answer = answer
            final_score = judge.score
            if judge.score == 1:
                traces.append(trace)
                break
            
            # Reflexion logic
            if self.agent_type == "reflexion" and attempt_id < self.max_attempts:
                # Get reflection with metrics
                if RUNTIME_MODE == "openai":
                    reflection_output, reflect_tokens, reflect_latency = reflector(example, attempt_id, judge)
                else:
                    reflection_output = reflector(example, attempt_id, judge)
                    reflect_tokens = 0
                    reflect_latency = 0
                
                # Convert sang ReflectionEntry
                reflection_entry = ReflectionEntry(
                    attempt_id=attempt_id,
                    failure_reason=reflection_output.failure_reason,
                    lesson=reflection_output.lesson,
                    next_strategy=reflection_output.next_strategy,
                )

                # Lưu lại reflection
                reflections.append(reflection_entry)

                # Update reflection memory
                reflection_memory.append(
                    f"Lesson: {reflection_entry.lesson}\nStrategy: {reflection_entry.next_strategy}"
                )

                # Gắn reflection vào trace
                trace.reflection = reflection_entry
                
                # Update token and latency with reflection metrics
                trace.token_estimate += reflect_tokens
                trace.latency_ms += int(round(reflect_latency))

            pass
            traces.append(trace)
        total_tokens = sum(t.token_estimate for t in traces)
        total_latency = sum(t.latency_ms for t in traces)
        # Determine failure_mode
        if final_score == 1:
            failure_mode = "none"
        elif traces and hasattr(traces[-1], 'reason'):
            # Try to get from judge result
            failure_mode = "wrong_final_answer"  # default
        else:
            failure_mode = FAILURE_MODE_BY_QID.get(example.qid, "wrong_final_answer")
        return RunRecord(qid=example.qid, question=example.question, gold_answer=example.gold_answer, agent_type=self.agent_type, predicted_answer=final_answer, is_correct=bool(final_score), attempts=len(traces), token_estimate=total_tokens, latency_ms=total_latency, failure_mode=failure_mode, reflections=reflections, traces=traces)


class ReActAgent(BaseAgent):
    def __init__(self) -> None:
        super().__init__(agent_type="react", max_attempts=1)

class ReflexionAgent(BaseAgent):
    def __init__(self, max_attempts: int = 3) -> None:
        super().__init__(agent_type="reflexion", max_attempts=max_attempts)

# LATS Agent (Language Agent Tree Search)
class LATSAgent(BaseAgent):
    def __init__(self, max_attempts: int = 3) -> None:
        super().__init__(agent_type="lats", max_attempts=max_attempts)

    def run(self, example: QAExample) -> RunRecord:
        """
        Tree Search: mỗi attempt là một nhánh reasoning khác nhau.
        Lưu lại các candidate answer, chọn answer có score cao nhất.
        """
        reflection_memory: list[str] = []
        reflections: list[ReflectionEntry] = []
        traces: list[AttemptTrace] = []
        candidates = []
        best_score = -1
        best_trace = None
        best_answer = ""
        for attempt_id in range(1, self.max_attempts + 1):
            # Tree search: thử nhánh mới bằng cách thêm strategy vào reflection_memory
            if attempt_id > 1 and reflections:
                # Dùng strategy khác từ các reflection trước (nếu có)
                reflection_text = f"Try alternative strategy: {reflections[-1].next_strategy}"
                reflection_memory.append(reflection_text)

            if RUNTIME_MODE == "openai":
                answer, actor_tokens, actor_latency = actor_answer(example, attempt_id, self.agent_type, reflection_memory)
                judge, eval_tokens, eval_latency = evaluator(example, answer)
            else:
                answer = actor_answer(example, attempt_id, self.agent_type, reflection_memory)
                actor_tokens = 320 + (attempt_id * 65)
                actor_latency = 160 + (attempt_id * 40)
                judge = evaluator(example, answer)
                eval_tokens = 0
                eval_latency = 0

            token_estimate = actor_tokens + eval_tokens + 60  # LATS overhead
            latency_ms = int(round(actor_latency + eval_latency + 45))

            trace = AttemptTrace(
                attempt_id=attempt_id,
                answer=answer,
                score=judge.score,
                reason=judge.reason,
                token_estimate=token_estimate,
                latency_ms=latency_ms
            )
            traces.append(trace)
            candidates.append((judge.score, trace, answer))

            # Nếu đúng tuyệt đối, dừng sớm
            if judge.score == 1:
                best_score = 1
                best_trace = trace
                best_answer = answer
                break

            # Sinh reflection cho nhánh này (nếu chưa đúng)
            if attempt_id < self.max_attempts:
                if RUNTIME_MODE == "openai":
                    reflection_output, reflect_tokens, reflect_latency = reflector(example, attempt_id, judge)
                else:
                    reflection_output = reflector(example, attempt_id, judge)
                    reflect_tokens = 0
                    reflect_latency = 0
                reflection_entry = ReflectionEntry(
                    attempt_id=attempt_id,
                    failure_reason=reflection_output.failure_reason,
                    lesson=reflection_output.lesson,
                    next_strategy=reflection_output.next_strategy,
                )
                reflections.append(reflection_entry)
                trace.reflection = reflection_entry
                trace.token_estimate += reflect_tokens
                trace.latency_ms += int(round(reflect_latency))

        # Chọn candidate tốt nhất (score cao nhất)
        if not best_trace:
            candidates.sort(key=lambda x: x[0], reverse=True)
            if candidates:
                best_score, best_trace, best_answer = candidates[0]
            else:
                best_score, best_trace, best_answer = 0, None, ""

        total_tokens = sum(t.token_estimate for t in traces)
        total_latency = sum(t.latency_ms for t in traces)
        if best_score == 1:
            failure_mode = "none"
        elif traces and hasattr(traces[-1], 'reason'):
            failure_mode = "wrong_final_answer"
        else:
            failure_mode = FAILURE_MODE_BY_QID.get(example.qid, "wrong_final_answer")
        return RunRecord(
            qid=example.qid,
            question=example.question,
            gold_answer=example.gold_answer,
            agent_type=self.agent_type,
            predicted_answer=best_answer,
            is_correct=bool(best_score),
            attempts=len(traces),
            token_estimate=total_tokens,
            latency_ms=total_latency,
            failure_mode=failure_mode,
            reflections=reflections,
            traces=traces
        )
