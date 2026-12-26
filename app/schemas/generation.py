from pydantic import BaseModel, ConfigDict, Field


class GeneratedAnswer(BaseModel):

    model_config = ConfigDict(extra="ignore")

    answer: str
    abstained: bool

class QueryRewrite(BaseModel):

    model_config = ConfigDict(extra="ignore")

    unsupported_claims: list[str] = Field(default_factory=list)
    rewritten_query: str 
    subqueries: list[str] = Field(default_factory=list)