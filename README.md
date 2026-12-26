# CSRAG

Corrective and self-reflective RAG API.

## CRAG flow

```mermaid
flowchart TD
  startNode["START<br/>Begin a CRAG query"] --> fetchCandidates["Fetch candidates<br/>VectorRepository.search<br/>Retrieve local chunks from Qdrant"]
  fetchCandidates --> gradeChunks["Grade chunks<br/>DecisionGateway.grade_chunks<br/>Score each passage and set the retrieval verdict"]
  gradeChunks --> routeGrade{"route_after_grade<br/>Send a correct hit to distill, otherwise expand"}
  routeGrade -->|verdict correct| distillContext["Distill context<br/>split sentences then DecisionGateway.keep_sentences<br/>Keep only sentences that help answer the query"]
  routeGrade -->|incorrect or ambiguous| expandWeb["Web expand<br/>Tavily when configured<br/>Add web evidence when local retrieval is weak"]
  expandWeb --> distillContext
  distillContext --> generateAnswer["Generate from distilled context<br/>GenerationGateway.generate_grounded<br/>Write an answer using only the kept evidence"]
  generateAnswer --> endNode["END<br/>Return the CRAG answer"]
```

## SRAG flow

```mermaid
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
```

## CSRAG flow

```mermaid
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
```


