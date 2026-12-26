from typing import Literal 

from pydantic import BaseModel, ConfigDict


Verdict = Literal["correct", "incorrect", "ambiguous"]
SupportLabel = Literal["supported", "partial", "hallucinated"]

class RetrievalDecision(BaseModel): 
    """CSRAG retreival gate result: whether the query needs documents or not."""

    model_config = ConfigDict(frozen=True) 

    needs_retrieval: bool 
    probability: float | None 
    refused: bool 


class ChunkGrade(BaseModel):
    """CRAG grade-chunk result for one retrieved pasage."""

    model_config = ConfigDict(frozen=True) 

    probability: float | None 
    refused: bool 
    index: int 

class GradeResult(baseModel):
    """CRAG: grade chunk result: per-chunk score plus the final verdict."""

    model_config = ConfigDict(frozen=True) 

    grades: list[ChunkGrade]  
    max_probability: float | None 
    verdict: Verdict 

class SentenceDecision(BaseModel):
    """CRAG: distill-context ressult: whether one sentence is kept."""

    model_config = ConfigDict(frozen=True) 

    index: int 
    keep: bool 
    probability: float | None 
    refused: bool 


class SupportDecision(BaseModel):
    """SRAG support-check result for the generated answer"""

    model_config = ConfigDict(frozen=True) 

    label: SupportLabel
    confidence: float | None 
    refused: bool 

class UtilityDecision(BaseModel):
    """SRAG utility-check: whether the answer fully addressed the query or not."""

    model_config = ConfigDict(frozen=True) 

    sufficient: bool 
    probability: float | None 
    refused: bool 