from typing import Literal

from app.rag.state import GraphState


RetrievalRoute = Literal["fetch_candidates", "direct_generate"]
GradeRoute = Literal["distill_context", "expand_with_web"]
SupportRoute = Literal["check_utility", "rewrite_and_retry"]
RewriteRoute = Literal["fetch_candidates", "check_utility"]
UtilityRoute = Literal["end", "expand_with_web"]


def _hit_loop_cap(state: GraphState) -> bool:
    return state.loop_count >= state.max_loops


def route_after_retrieval(state: GraphState) -> RetrievalRoute:
    if state.needs_retrieval is False:
        return "direct_generate"
    return "fetch_candidates"


def route_after_grade(state: GraphState) -> GradeRoute:
    if state.verdict == "correct":
        return "distill_context" #knowledge refinement 
    return "expand_with_web"


def route_after_support(state: GraphState) -> SupportRoute:
    if state.support == "supported" or _hit_loop_cap(state):
        return "check_utility"
    return "rewrite_and_retry"


def route_after_rewrite(state: GraphState) -> RewriteRoute:
    if _hit_loop_cap(state) or rewrite_is_duplicate(state):
        return "check_utility"
    return "fetch_candidates" # crag movement


def route_after_utility(state: GraphState) -> UtilityRoute:
    if state.utility_sufficient or _hit_loop_cap(state):
        return "end"
    return "expand_with_web"


def rewrite_is_duplicate(state: GraphState) -> bool:
    rewritten = _normalize(state.rewritten_query)

    if not rewritten:
        return True 
    
    seen = {_normalize(q) for q in state.seen_queries}
    seen.add(_normalize(state.query))

    return rewritten in seen

def _normalize(query: str) -> str:
    if query is None:
        return ""

    return " ".join(query.strip().split()).casefold()