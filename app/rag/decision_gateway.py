from typing import Any, Sequence

from openai import OpenAI

from app.config.settings import Settings
from app.schemas.decision import (
    ChunkGrade,
    GradeResult,
    RetrievalDecision,
    SentenceDecision,
    SupportDecision,
    SupportLabel,
    UtilityDecision,
    Verdict,
)

_MAX_QUESTIONS = 400 # Batch size of the OpenAI Decision API calls.
_RETRIEVAL_THRESHOLD = 0.5 # SRAG retreieval gate: probability needed to retreive. 
_REFUSED_CHUNK_PROBABILITY = 0.5 # CRAG grade-chunks: refused chunks will be marked ambiguous. 
_SUPPORT_LABELS = tuple(SupportLabel) = ("supported", "partial", "hallucinated") # SRAG support-check: possible labels. 
_SUPPORT_CHOICES = [ # SRAG
    {
        "value": "supported",
        "description": "Every claim in the answer is grounded in the provided context."
    },
    {
        "value": "partial",
        "description": "Some claims in the answer are grounded in the provided context, but others are not."
    },
    {
        "value": "hallucinated",
        "description": "The answer contains claims that are not grounded in the provided context."
    }
]

class DecisionClient:

    def create(
        self, 
        *,
        input: str, 
        model: str, 
        questions: Sequence[dict[str, Any]]
    ) -> Any: ...

class OpenAIClient:
    decisions: DecisionClient

class DecisionGateway:
    """CRAG and SRAG gates backed by OpenAI Decision API."""

    def __init__(
        self, 
        *,
        client: OpenAIClient,
        model: str, 
        grade_correct_threshold: float, 
        grade_incorrect_threshold: float,
        sentence_keep_threshold: float,
        utility_threshold: float
    ) -> None:
        if grade_incorrect_threshold >= grade_correct_threshold:
            raise ValueError("grade_incorrect_threshold must be less than grade_correct_threshold")
        self._client = client
        self._model = model
        self._grade_correct_threshold = grade_correct_threshold
        self._grade_incorrect_threshold = grade_incorrect_threshold
        self._sentence_keep_threshold = sentence_keep_threshold
        self._utility_threshold = utility_threshold

    @classmethod
    def from_settings(cls, settings: Settings) -> "DecisionGateway":
        return cls(
            client=OpenAI(api_key=settings.openai_api_key),
            model=settings.decision_model,
            grade_correct_threshold=settings.grade_correct_threshold,
            grade_incorrect_threshold=settings.grade_incorrect_threshold,
            sentence_keep_threshold=settings.sentence_keep_threshold,
            utility_threshold=settings.utility_threshold,
        )

    def decide_retrieval(self, query: str) -> RetrievalDecision:
        """CSRAG retrieval gate: decide whether the query needs external documents."""
        answers = self._ask(
            query,
            [{
                "type": "predicate",
                "name": "needs_retrieval",
                "instructions": "Does this query need external documents to answer?",
            }]
        )

        probability = _predicate_probability(answers.get("needs_retrieval"))
        if probability is None:
            return RetrievalDecision(
                needs_retrieval=True,
                probability=None,
                refused=True,
            )
        return RetrievalDecision(
            needs_retrieval=probability >= _RETRIEVAL_THRESHOLD,
            probability=probability,
            refused=False,
        )

    def keep_sentences(
        self, 
        query: str, 
        answer: str,
        sentences: Sequence[str],
    ) -> list[SentenceDecision]:
        if not sentences:
            return []

        questions = [
            {
                "type": "predicate",
                "name": f"sentence_{index}",
                "instructions": (
                    "Does this sentence contain facts that helps answer the query?\n\n"
                    f"Sentence: {sentence}"
                )
            }
            for index, sentence in enumerate(sentences)
        ]

        answers = self._ask(_query_answer_input(query, answer), questions)

        decisions: list[SentenceDecision] = [] 

        for index in range(len(sentences)):
            probability = _predicate_probability(answers.get(f"sentence_{index}"))
            if probability is None:
                decisions.append(SentenceDecision(index=index, keep=False, probability=None, refused=True))
            else:
                decisions.append(SentenceDecision(index=index, keep=probability >= self._sentence_keep_threshold, probability=probability, refused=False))

        return decisions
        


    def grade_chunks(
        self, 
        query: str, 
        passages: Sequence[str],
    ) -> GradeResult:
        if not passages:
            return GradeResult(
                grades=[],
                max_probability=None,
                verdict="incorrect",
            )
        
        questions = [
            {
                "type": "predicate",
                "name": f"chunk_{index}",
                "instructions": (
                    "Does this passage contain facts that answer the query?\n\n"
                    f"Passage:\n{passage}"
                )
            }
            for index, passage in enumerate(passages)
        ]

        answers = self._ask(query, questions)

        grades = [
            _chunk_grade(index, answers.get(f"chunk_{index}"))
            for index in range(len(passages))
        ]

        scores = [
            grade.probability if grade.probability is not None else _REFUSED_CHUNK_PROBABILITY for grade in grades
        ]

        max_probability = max(scores)

        return GradeResult(
            grades=grades,
            max_probability=max_probability,
            verdict=_verdict(max_probability, correct_threshold=self._grade_correct_threshold, incorrect_threshold=self._grade_incorrect_threshold),
        )
        
    def check_support(
        self, 
        query: str, answer: str, context: str
    ) -> SupportDecision:
        """SRAG support check: decide whether the answer is supported by the context or not."""
        answers = self._ask(
            _support_input(query, answer, context),
            [
                {
                    "type": "choice",
                    "name": "support",
                    "instructions": "How well is the answer supported by the context?",
                    "choices": _SUPPORT_CHOICES,
                }
            ]
        )

        label = _choice_label(answers.get("support"))
        if label is None:
            return SupportDecision(label="partial", confidence=None, refused=True)
        confidence = getattr(answers.get("support"), "confidence", None)
        return SupportDecision(
            label=label, 
            confidence=float(confidence) if confidence is not None else None, 
            refused=False)

    # SRAG
    def check_utility(
        self, 
        query: str, answer: str
    ) -> UtilityDecision:
        """SRAG utility check: decide whether the answer fully addressed the query or not."""
        answers = self._ask(
            _query_answer_input(query, answer),
            [
                {
                    "type": "predicate",
                    "name": "utility",
                    "instructions": "Does this answer fully address the query?"
                }
            ]
        )

        probability = _predicate_probability(answers.get("utility"))
        if probability is None:
            return UtilityDecision(sufficient=False, probability=None, refused=True)
        return UtilityDecision(
            sufficient=probability >= self._utility_threshold,
            probability=probability,
            refused=False
        )
    
    
    def _ask(
        self,
        evidence: str, # input for the Decision API
        questions: Sequence[dict[str, Any]],
    ) -> dict[str, Any]:
        answers_response: dict[str, Any] = {}
        question_list = list(questions)

        for start in range(0, len(question_list), _MAX_QUESTIONS):
            batch = question_list[start : start + _MAX_QUESTIONS]
            try:
                response = self._client.decisions.create(
                    input=evidence,
                    model=self._model,
                    questions=batch,
                )
            except Exception:
                continue
            answers = getattr(response, "answers", None) or []
            for answer in answers:
                name = getattr(answer, "name", None)
                if name is None:
                    continue
                answers_response[str(name)] = answer

        return answers_response

def _predicate_probability(answer: object) -> float | None:
    if answer is None or getattr(answer, "type", None) != "predicate":
        return None

    probability = getattr(answer, "probability", None)
    if probability is None:
        return None

    return float(probability)


def _chunk_grade(index: int, answer: object) -> ChunkGrade: #CRAG
    probability = _predicate_probability(answer)
    if probability is None:
        return ChunkGrade(index=index, probability=None, refused=True)

    return ChunkGrade(index=index, probability=probability, refused=False)


def _choice_label(answer: object) -> SupportLabel | None:
    if answer is None or getattr(answer, "type", None) != "choice":
        return None

    choice = getattr(answer, "choice", None)
    if choice in _SUPPORT_LABELS:
        return choice
    return None

def _verdict(max_probability: float, *,  correct_threshold: float, incorrect_threshold: float) -> Verdict:
    if max_probability is None:
        return "ambiguous"

    if max_probability >= correct_threshold:
        return "correct"
    elif max_probability < incorrect_threshold:
        return "incorrect"
    else:
        return "ambiguous"


def _query_answer_input(query: str, answer: str) -> str:
    return f"Query:\n{query}\n\nAnswer:\n{answer}"

def _support_input(query: str, answer: str, context: str) -> str:
    return f"Query:\n{query}\n\nAnswer:\n{answer}\n\nContext:\n{context}"