from pydantic import BaseModel, ConfigDict, Field

from app.schemas.decision import SupportLabel, Verdict


class GraphState(BaseModel):

    model_config = ConfigDict(frozen=True, extra="ignore")

    query: str 
    needs_retrieval: bool | None = None 
    verdict: Verdict | None = None 
    support: SupportLabel | None = None 
    utility_sufficient: bool | None = None 
    rewritten_query: str | None = None 
    seen_queries: list[str] = Field(default_factory=list)
    loop_count: int = 0 
    max_loops: int = 3 # can be taken from env vars 