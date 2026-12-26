# Predicate probability helper function
_Exported on 25/12/2026 at 17:04:01 GMT from Cursor (3.30.14)_

---

**User**

write a helper function in @app/rag/decision_gateway.py called as _predicate_probability it takes an answer and returns a float or None. 

1. if the answer is None or the type of answer is not "predicate" we will return None

2. otherwise check if there is a probability property , if not then return None

3. otherwise return probability as a float

---

**Cursor**

I'll start by reading the decision gateway and the answer schema so the helper matches the existing types.

I'll look through the repo and recent notes for how predicate answers and probabilities are shaped.

The helper will read Decisions API predicate answers and return `None` unless the answer is a predicate with a probability.

`_predicate_probability` is now in `app/rag/decision_gateway.py`. It returns a float probability for a predicate answer, or `None` when that value is missing.

```24:32:app/rag/decision_gateway.py
def _predicate_probability(answer: object) -> float | None:
    if answer is None or getattr(answer, "type", None) != "predicate":
        return None

    probability = getattr(answer, "probability", None)
    if probability is None:
        return None

    return float(probability)
```

The helper:

1. Returns `None` if `answer` is `None` or `answer.type` is not `"predicate"` (for example a refusal, choice, or score).
2. Returns `None` if there is no `probability` property.
3. Otherwise returns `probability` converted with `float()`.

A `0` probability is kept as `0.0`. I checked those cases in isolation.

One existing issue: `decision_gateway.py` currently fails to import because of this line:

```7:7:app/rag/decision_gateway.py
_SUPPORT_LABELS = tuple(SupportLabel) = ("supported", "partial", "hallucinated") # SRAG support-check: possible labels. 
```

Python does not allow assigning to a function call. That needs to be split into two statements before this module can be imported.

---

**User**

so now lets write one more function _chunk_grade , this function will be more or less a constructor for us, it takes an index of type int and an answer, and returns a   @app/schemas/decision.py:19 object

1. we can first call the @app/rag/decision_gateway.py:24 using the answer and find if there is a valid probability coming or not. 

2. If there is no valid probability we will create the ChunkGrade object with refused to True and probability to None,

3. Otherwise we create the ChunkGrade object with refused to False and the fetched probability. 

---

**Cursor**

I'll read the current gateway and `ChunkGrade` schema so the constructor matches both.

`_chunk_grade` is now in `app/rag/decision_gateway.py`. It builds a `ChunkGrade` from an index and a Decisions API answer.

```35:40:app/rag/decision_gateway.py
def _chunk_grade(index: int, answer: object) -> ChunkGrade:
    probability = _predicate_probability(answer)
    if probability is None:
        return ChunkGrade(index=index, probability=None, refused=True)

    return ChunkGrade(index=index, probability=probability, refused=False)
```

The helper:

1. Calls `_predicate_probability(answer)` to read a valid predicate probability.
2. If that returns `None`, it creates `ChunkGrade` with `refused=True` and `probability=None`.
3. Otherwise it creates `ChunkGrade` with `refused=False` and the fetched probability.

`index` is always copied onto the result.

Two existing issues still block importing this code:

- `app/rag/decision_gateway.py` line 7 assigns to `tuple(SupportLabel)`, which is a syntax error.
- `app/schemas/decision.py` line 28 uses `baseModel` instead of `BaseModel`.

---

**User**

lets write one more helper _choice_label which takes an answer and returns @app/schemas/decision.py:7 or None

1. if the answer is None or the type of answer returned from the decision api is not "choice" then we retrun None

2. Then using the choice attribute we check if the returned choice is present in the @app/rag/decision_gateway.py:7 , if yes then we return the choice otherwise we return None

---

**Cursor**

I'll check the current gateway and schema so `_choice_label` can return a valid `SupportLabel` or `None`.

`_choice_label` is now in `app/rag/decision_gateway.py`. It returns a `SupportLabel` from a Decisions API choice answer, or `None`.

```43:50:app/rag/decision_gateway.py
def _choice_label(answer: object) -> SupportLabel | None:
    if answer is None or getattr(answer, "type", None) != "choice":
        return None

    choice = getattr(answer, "choice", None)
    if choice in _SUPPORT_LABELS:
        return choice
    return None
```

The helper:

1. Returns `None` if `answer` is `None` or `answer.type` is not `"choice"`.
2. Reads `answer.choice` and returns it only when it is one of `"supported"`, `"partial"`, or `"hallucinated"` from `_SUPPORT_LABELS`.
3. Otherwise returns `None`.

Line 7 still has a syntax error, so this module cannot be imported yet:

```7:7:app/rag/decision_gateway.py
_SUPPORT_LABELS = tuple(SupportLabel) = ("supported", "partial", "hallucinated") # SRAG support-check: possible labels. 
```

---

**User**

Lets write a utility function inside the @app/rag/decision_gateway.py:36 class, called as _ask 

this function will take evidence as a string and questions as a Sequence of dict of str, any and return dict[str, any]

This function will make a batch call based on the _MAX_QUESTIONS to the openai decision api, where the input will be the evidence and the questions will be fetched from the batch. 

from the returned response we will try to fetch the answers property

for each question we will also send a "name" property so the answers retreved from the openai decision api will contain that same name

so we need to create a final answers_response dict, where the key will be the name as str and the answer will be retrieved answer from the decision api. 

---

**Cursor**

I'll inspect the gateway, settings, and OpenAI client setup so `_ask` can batch Decision API calls and map answers by name.

`_ask` will batch questions in groups of 400, call the Decision API, and map each returned answer by its `name`.

`_ask` is now a method on `DecisionGateway`. It batches Decision API calls and returns answers keyed by question name.

```58:80:app/rag/decision_gateway.py
    def _ask(
        self,
        evidence: str,
        questions: Sequence[dict[str, Any]],
    ) -> dict[str, Any]:
        answers_response: dict[str, Any] = {}
        question_list = list(questions)

        for start in range(0, len(question_list), _MAX_QUESTIONS):
            batch = question_list[start : start + _MAX_QUESTIONS]
            response = self._client.decisions.create(
                input=evidence,
                model=self._model,
                questions=batch,
            )
            answers = getattr(response, "answers", None) or []
            for answer in answers:
                name = getattr(answer, "name", None)
                if name is None:
                    continue
                answers_response[str(name)] = answer

        return answers_response
```

The method:

1. Splits `questions` into batches of `_MAX_QUESTIONS` (400), which is the Decision API limit per request. [Create a decision](https://developers.openai.com/api/reference/resources/decisions/methods/create/)
2. Calls `self._client.decisions.create` with `input=evidence`, `model=self._model`, and the current batch.
3. Reads the `answers` property from each response.
4. Stores each answer under `str(answer.name)` in `answers_response`.

An empty question list returns `{}` and skips the API. Answers with no `name` are left out of the dict.

I checked this with a fake client: named answers mapped correctly, 401 questions produced two batches of 400 and 1, and a response without `answers` returned `{}`.

The module still cannot be imported until these existing issues are fixed:

- `app/rag/decision_gateway.py` line 7 assigns to `tuple(SupportLabel)`
- `app/schemas/decision.py` line 28 uses `baseModel` instead of `BaseModel`

Sources:
- [Create a decision](https://developers.openai.com/api/reference/resources/decisions/methods/create/)
- [Decisions](https://developers.openai.com/api/docs/guides/decisions)

---

**User**

please wrap the api call to decision api in try catch 

---

**Cursor**

I'll wrap the Decision API call so a failed batch is skipped and `_ask` still returns the answers it already collected.

The Decision API call in `_ask` is now wrapped in `try`/`except`.

```68:75:app/rag/decision_gateway.py
            try:
                response = self._client.decisions.create(
                    input=evidence,
                    model=self._model,
                    questions=batch,
                )
            except Exception:
                continue
```

If a batch call fails, that batch is skipped and `_ask` continues with the remaining batches. Questions from the failed batch stay out of the returned dict, so later lookups get `None` and helpers such as `_chunk_grade` can treat them as refused.

I checked this with a fake client: a failed first batch of 400 still returned the answer from the second batch, and a total failure returned `{}`.

---

**User**

So in the decision gateway, let's add one more function, decideRetrival, which is going to just take a query and gives us back a retrieval decision. This is going to call the ask function from the class, and the query will be the incoming query, and the question will be just one single question in an array of type predicate. The name of the question should be needsRetrival, and the instruction should be, does this query need external documents to answer? Once we have the response, from that response, we can try to fetch the predicate probability, and based on that, create a retrieval decision object.

---

**Cursor**

I'll add `decideRetrival` next to the other gateway methods, following the same `_ask` and predicate-probability pattern as `check_utility`.

`decideRetrival` is now on `DecisionGateway`. It asks the Decision API whether a query needs external documents and returns a `RetrievalDecision`.

```65:89:app/rag/decision_gateway.py
    def decideRetrival(self, query: str) -> RetrievalDecision:
        """CSRAG retrieval gate: decide whether the query needs external documents."""
        answers = self._ask(
            query,
            [
                {
                    "type": "predicate",
                    "name": "needsRetrival",
                    "instructions": "does this query need external documents to answer?",
                }
            ],
        )

        probability = _predicate_probability(answers.get("needsRetrival"))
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
```

The method:

1. Calls `_ask` with the query as evidence and one predicate question named `needsRetrival`.
2. Reads the probability with `_predicate_probability`.
3. If there is no valid probability, returns `refused=True`, `probability=None`, and `needs_retrieval=True` so the query still retrieves.
4. Otherwise sets `needs_retrieval` from `_RETRIEVAL_THRESHOLD` (`0.5`) and stores the probability.

I checked this with a fake client: `0.8` retrieves, `0.2` does not, `0.5` retrieves, and a refusal or API error returns a refused decision.

---

**User**

So introduce a new from settings function inside the decision gateway class that will be annotated as a class method and the use of this function will be to make sure that we are able to create the object of this decision gateway using the settings property and the settings class which is technically loading everything from our environment variables. Whatever environment variables are not present add them to the dot env dot example.

---

**Cursor**

I'll add `from_settings` on `DecisionGateway`, put the missing Decision API settings on `Settings`, and list those new variables in `.env.example`.

`DecisionGateway.from_settings` now builds the gateway from `Settings`, and the missing Decision API variables are on `Settings` and in `.env.example`.

```71:80:app/rag/decision_gateway.py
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
```

Call it as `DecisionGateway.from_settings(settings)`. It creates an OpenAI client from `OPENAI_API_KEY` and copies the decision model and thresholds from settings.

These env vars were added to `.env.example`:

```
CSRAG_DECISION_MODEL=gpt-6-luna
CSRAG_GRADE_CORRECT_THRESHOLD=0.7
CSRAG_GRADE_INCORRECT_THRESHOLD=0.3
CSRAG_SENTENCE_KEEP_THRESHOLD=0.5
CSRAG_UTILITY_THRESHOLD=0.5
```

`OPENAI_API_KEY` was already listed. Thresholds must be between 0 and 1.

`from_settings` constructed a gateway with model `gpt-6-luna` and an OpenAI client that exposes `decisions`. The module still cannot be imported until these existing issues are fixed:

- `app/rag/decision_gateway.py` line 20 assigns to `tuple(SupportLabel)`
- `app/schemas/decision.py` line 28 uses `baseModel` instead of `BaseModel`

---

**User**

So just like the previous set of classes, let's add a from settings constructor in generation gateway as well, and add the relevant environment variables in the settings class and the ENV.example.

---

**Cursor**

I'll add `from_settings` on `GenerationGateway`, wire structured ChatOpenAI clients from settings, and put the new model variables in `Settings` and `.env.example`.

`GenerationGateway.from_settings` now builds the gateway from `Settings`, and the generation model variables are on `Settings` and in `.env.example`.

```57:68:app/rag/generation_gateway.py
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
```

Call it as `GenerationGateway.from_settings(settings)`. It creates two structured ChatOpenAI clients: one for `GeneratedAnswer` and one for `QueryRewrite`. Both use `OPENAI_API_KEY`.

These env vars were added to `.env.example`:

```
CSRAG_GENERATION_MODEL=gpt-6.3-astra
CSRAG_REWRITE_MODEL=gpt-6.3-astra
```

`gpt-6.3-astra` is the current recommended starting model and supports structured outputs. [Models](https://developers.openai.com/api/docs/models) [Structured model outputs](https://developers.openai.com/api/docs/guides/structured-outputs)

I constructed a gateway from environment settings and confirmed both LLMs expose `invoke`.

Sources:
- [Models | OpenAI API](https://developers.openai.com/api/docs/models)
- [Structured model outputs | OpenAI API](https://developers.openai.com/api/docs/guides/structured-outputs)

---

**User**

create a readme and add the following CRAG diragram:

flowchart TD
  startNode["START<br/>Begin a CRAG query"] --> fetchCandidates["Fetch candidates<br/>VectorRepository.search<br/>Retrieve local chunks from Qdrant"]
  fetchCandidates --> gradeChunks["Grade chunks<br/>DecisionGateway.grade_chunks<br/>Score each passage and set the retrieval verdict"]
  gradeChunks --> routeGrade{"route_after_grade<br/>Send a correct hit to distill, otherwise expand"}
  routeGrade -->|verdict correct| distillContext["Distill context<br/>split sentences then DecisionGateway.keep_sentences<br/>Keep only sentences that help answer the query"]
  routeGrade -->|incorrect or ambiguous| expandWeb["Web expand<br/>Tavily when configured<br/>Add web evidence when local retrieval is weak"]
  expandWeb --> distillContext
  distillContext --> generateAnswer["Generate from distilled context<br/>GenerationGateway.generate_grounded<br/>Write an answer using only the kept evidence"]
  generateAnswer --> endNode["END<br/>Return the CRAG answer"]

---

**Cursor**

I'll add a project README and put the CRAG flow in it as the Mermaid diagram you provided.

`README.md` is now in the project root with the CRAG flowchart.

The diagram follows this path: fetch local chunks, grade them, distill on a correct verdict or expand with web evidence first, then generate a grounded answer from the kept context.

---

**User**

add the SRAG siagram: 

flowchart TD
  startNode["START<br/>Begin a Self-RAG query"] --> decideRetrieval["Retrieval gate<br/>DecisionGateway.decide_retrieval<br/>Decide whether the query needs documents"]
  decideRetrieval --> routeRetrieval{"route_after_retrieval<br/>Fetch documents or generate directly"}
  routeRetrieval -->|needs_retrieval false| directGenerate["Direct generate<br/>GenerationGateway.generate_direct<br/>Answer without retrieval"]
  routeRetrieval -->|needs_retrieval true or refused| fetchCandidates["Fetch candidates<br/>VectorRepository.search<br/>Retrieve local chunks from Qdrant"]
  fetchCandidates --> synthesizeAnswer["Synthesize answer<br/>GenerationGateway.generate_grounded<br/>Write a grounded answer from retrieved context"]
  synthesizeAnswer --> checkSupport["Support check<br/>DecisionGateway.check_support<br/>Label the answer supported, partial, or hallucinated"]
  checkSupport --> routeSupport{"route_after_support<br/>Continue to utility, or rewrite and retry"}
  routeSupport -->|supported or hit_loop_cap| checkUtility["Utility check<br/>DecisionGateway.check_utility<br/>Decide whether the answer fully addresses the query"]
  routeSupport -->|partial or hallucinated| rewriteRetry["Rewrite and retry<br/>GenerationGateway.rewrite<br/>List unsupported claims and rewrite the query"]
  rewriteRetry --> routeRewrite{"route_after_rewrite<br/>Fetch again unless the rewrite is duplicate or capped"}
  routeRewrite -->|new query| fetchCandidates
  routeRewrite -->|duplicate rewrite or hit_loop_cap| checkUtility
  directGenerate --> checkUtility
  checkUtility --> routeUtility{"utility sufficient or hit_loop_cap?<br/>End if the answer is useful or retries are exhausted"}
  routeUtility -->|yes| endNode["END<br/>Return the Self-RAG answer"]
  routeUtility -->|no| rewriteRetry

---

**Cursor**

The SRAG flowchart is now in `README.md` under **SRAG flow**.

It covers the retrieval gate, direct or grounded generation, support checking, rewrite-and-retry, and the utility check that ends the Self-RAG query.

---

**User**

lets add one more CSRAG diagram:

flowchart TD
  startNode["START<br/>Begin a hybrid CRAG + SRAG query"] --> decideRetrieval["SRAG retrieval gate<br/>DecisionGateway.decide_retrieval<br/>Decide whether the query needs documents"]
  decideRetrieval --> routeRetrieval{"route_after_retrieval<br/>Fetch documents or generate directly"}
  routeRetrieval -->|needs_retrieval false| directGenerate["SRAG direct generate<br/>GenerationGateway.generate_direct<br/>Answer without retrieval"]
  routeRetrieval -->|needs_retrieval true or refused| fetchCandidates["CRAG fetch<br/>VectorRepository.search<br/>Retrieve local chunks from Qdrant"]
  fetchCandidates --> gradeChunks["CRAG grade chunks<br/>DecisionGateway.grade_chunks<br/>Score each passage and set the retrieval verdict"]
  gradeChunks --> routeGrade{"route_after_grade<br/>Send a correct hit to distill, otherwise expand"}
  routeGrade -->|verdict correct| distillContext["CRAG distill<br/>split sentences then DecisionGateway.keep_sentences<br/>Keep only sentences that help answer the query"]
  routeGrade -->|incorrect or ambiguous| expandWeb["CRAG web expand<br/>Tavily when configured<br/>Add web evidence when local retrieval is weak"]
  expandWeb --> distillContext
  distillContext --> synthesizeAnswer["SRAG synthesize<br/>GenerationGateway.generate_grounded<br/>Write a grounded answer from distilled context"]
  synthesizeAnswer --> checkSupport["SRAG support check<br/>DecisionGateway.check_support<br/>Label the answer supported, partial, or hallucinated"]
  checkSupport --> routeSupport{"route_after_support<br/>Continue to utility, or rewrite and retry"}
  routeSupport -->|supported or hit_loop_cap| checkUtility["SRAG utility check<br/>DecisionGateway.check_utility<br/>Decide whether the answer fully addresses the query"]
  routeSupport -->|partial or hallucinated| rewriteRetry["SRAG rewrite<br/>GenerationGateway.rewrite<br/>List unsupported claims and rewrite the query"]
  rewriteRetry --> routeRewrite{"route_after_rewrite<br/>Fetch again unless the rewrite is duplicate or capped"}
  routeRewrite -->|new query| fetchCandidates
  routeRewrite -->|duplicate rewrite or hit_loop_cap| checkUtility
  directGenerate --> checkUtility
  checkUtility --> routeUtility{"route_after_utility<br/>End, or send a weak answer back to web expand"}
  routeUtility -->|sufficient or hit_loop_cap| endNode["END<br/>Return the hybrid answer"]
  routeUtility -->|below utility threshold| expandWeb

---

**Cursor**

The hybrid CSRAG flowchart is now in `README.md` under **CSRAG flow**.

It combines the SRAG retrieval, support, rewrite, and utility steps with the CRAG fetch, grade, distill, and web-expand path. A weak utility result loops back to web expand.

---

**User**

can u list here in the chat what all routing nodes are present in the CSRAG diagram ? 

---

**Cursor**

The CSRAG diagram has **5 routing nodes**:

1. **`route_after_retrieval`** — Fetch documents or generate directly  
   - `needs_retrieval false` → SRAG direct generate  
   - `needs_retrieval true or refused` → CRAG fetch

2. **`route_after_grade`** — Send a correct hit to distill, otherwise expand  
   - `verdict correct` → CRAG distill  
   - `incorrect or ambiguous` → CRAG web expand

3. **`route_after_support`** — Continue to utility, or rewrite and retry  
   - `supported or hit_loop_cap` → SRAG utility check  
   - `partial or hallucinated` → SRAG rewrite

4. **`route_after_rewrite`** — Fetch again unless the rewrite is duplicate or capped  
   - `new query` → CRAG fetch  
   - `duplicate rewrite or hit_loop_cap` → SRAG utility check

5. **`route_after_utility`** — End, or send a weak answer back to web expand  
   - `sufficient or hit_loop_cap` → END  
   - `below utility threshold` → CRAG web expand

---

**User**

can u use these routing nodes and add routing function inside @app/rag/routing.py 

---

**Cursor**

The route literals are already in `routing.py`. I'll add the five CSRAG routing functions so each one reads `GraphState` and returns the matching branch.

The five CSRAG routing functions are now in `app/rag/routing.py`. Each one reads `GraphState` and returns the branch from the diagram.

```17:48:app/rag/routing.py
def route_after_retrieval(state: GraphState) -> RetrievalRoute:
    if state.needs_retrieval is False:
        return "direct_generate"
    return "fetch_candidates"


def route_after_grade(state: GraphState) -> GradeRoute:
    if state.verdict == "correct":
        return "distill_context"
    return "expand_with_web"


def route_after_support(state: GraphState) -> SupportRoute:
    if state.support == "supported" or _hit_loop_cap(state):
        return "check_utility"
    return "rewrite_and_retry"


def route_after_rewrite(state: GraphState) -> RewriteRoute:
    rewritten_query = (state.rewritten_query or "").strip()
    if (
        _hit_loop_cap(state)
        or not rewritten_query
        or rewritten_query in state.seen_queries
    ):
        return "check_utility"
    return "fetch_candidates"


def route_after_utility(state: GraphState) -> UtilityRoute:
    if state.utility_sufficient or _hit_loop_cap(state):
        return "end"
    return "expand_with_web"
```

The branches:

- `route_after_retrieval`: `needs_retrieval is False` → `direct_generate`; otherwise → `fetch_candidates`
- `route_after_grade`: `verdict == "correct"` → `distill_context`; otherwise → `expand_with_web`
- `route_after_support`: supported or loop cap → `check_utility`; otherwise → `rewrite_and_retry`
- `route_after_rewrite`: new unseen rewrite → `fetch_candidates`; duplicate, empty, or loop cap → `check_utility`
- `route_after_utility`: sufficient or loop cap → `end`; otherwise → `expand_with_web`

Loop cap is `loop_count >= max_loops`. I checked each branch with sample `GraphState` values.

Importing this module still fails until `app/schemas/decision.py` uses `BaseModel` instead of `baseModel` on `GradeResult`.

