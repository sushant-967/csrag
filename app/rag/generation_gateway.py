from typing import Any

from langchain_openai import ChatOpenAI

from app.config.settings import Settings
from app.schemas.generation import GeneratedAnswer, QueryRewrite

_GROUNDED_PROMPT = """Answer the query using only the provided context.
If the context is missing the facts needed to answer, set abstained to true and keep the answer short.
Do not use outside knowledge.

Query:
{query}

Context:
{context}
"""

_DIRECT_PROMPT = """Answer the query directly.
If you cannot answer it, set abstained to true and keep the answer short.

Query:
{query}
"""


_REWRITE_PROMPT = """The previous answer was not fully supported.
List the unsupported claims, rewrite the query so retrieval can find the missing facts, and add focused subqueries when useful.
If nothing needs rewriting, return the original query.

Query:
{query}

Answer:
{answer}

Context:
{context}
"""

class StructuredLLM:

    def invoke(self, input: str) -> Any: ...

class GenerationGateway:
    """CSRAG generation related function. : grounded answers, direct answers and claim focused rewrites"""

    def __init__(
        self, 
        *,
        answer_llm: StructuredLLM,
        rewrite_llm: StructuredLLM,
    ) -> None:
        self._answer_llm = answer_llm
        self._rewrite_llm = rewrite_llm

    @classmethod
    def from_settings(cls, settings: Settings) -> "GenerationGateway":
        return cls(
            answer_llm=ChatOpenAI(
                model=settings.generation_model,
                api_key=settings.openai_api_key,
            ).with_structured_output(GeneratedAnswer),
            rewrite_llm=ChatOpenAI(
                model=settings.rewrite_model,
                api_key=settings.openai_api_key,
            ).with_structured_output(QueryRewrite),
        )

    def generate_grounded(self, query: str, context: str) -> GeneratedAnswer:
        return self._answer(
            self._answer_llm,
            _GROUNDED_PROMPT.format(query=query, context=context),
        )

    def generate_direct(self, query: str) -> GeneratedAnswer:
        return self._answer(
            self._answer_llm,
            _DIRECT_PROMPT.format(query=query),
        )


    def rewrite(self, query: str, answer: str, context: str) -> QueryRewrite:
        try:
            result = self._rewrite_llm.invoke(
                _REWRITE_PROMPT.format(query=query, answer=answer, context=context),
            )
            parsed = _as_rewrite(result)
        except Exception:
            parsed = None 
        
        if parsed is None or not parsed.rewritten_query.strip():
            return QueryRewrite(unsupported_claims=[], rewritten_query=query, subqueries=[])
        return parsed 


    def _answer(self, llm: StructuredLLM, prompt: str) -> GeneratedAnswer:
        """CSRAG generate helper: parse a structured answer or abstain on failure"""
        try:
            response = llm.invoke(prompt)
            parsed = _as_answer(response)
        except Exception:
            parsed = None 
        
        if parsed is None:
            return GeneratedAnswer(answer="", abstained=True)
        if not parsed.answer.strip():
            return GeneratedAnswer(answer=parsed.answer, abstained=True)
        return parsed 


def _as_answer(result: Any) -> GeneratedAnswer | None:
    if isinstance(result, GeneratedAnswer):
        return result 
    if isinstance(result, dict):
        return GeneratedAnswer.model_validate(result) 
    return None 




def _as_rewrite(result: Any) -> QueryRewrite | None:
    if isinstance(result, QueryRewrite):
        return result 
    if isinstance(result, dict):
        return QueryRewrite.model_validate(result) 
    return None 