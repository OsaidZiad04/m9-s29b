# Learner Notes — Stretch Thu (GraphRAG hybrid retrieval)

Use this file to capture your design decisions and what you observed.
It is read by the TA during grading.

## Design decisions

### Vector candidates

I queried Neo4j's native vector index through `db.index.vector.queryNodes` using the course-provided index name `recipe_descriptions`. I embedded the natural-language query with the course-provided `embed_text(embedder, query)` helper so the query vector uses the same MiniLM-L6-v2 embedding space as the fixture recipe embeddings.

I did not tune the vector index configuration itself. I kept the fixture-provided configuration: 384 dimensions and cosine similarity. This is important because `all-MiniLM-L6-v2` produces 384-dimensional vectors, and changing the query embedder or index configuration would create a dimension or embedding-space mismatch.

For this implementation, I used the same `k` for candidate retrieval and returned results. That keeps the pipeline simple and matches the assignment contract. A production version could retrieve a larger candidate pool, such as `candidate_k = 3 * k`, then apply graph-aware fusion and return only the final top `k`.

### Traversal

I fetched graph context lazily, one recipe candidate at a time. For each vector candidate, I called `expand_context(driver, recipe_id)` to retrieve the directly connected cuisine, author, and ingredient list.

This is acceptable for the assignment because the fixture is small and `k` is limited. The code is also easier to inspect and debug because each vector candidate maps directly to one context expansion call. In a production setting, I would likely batch the context expansion by passing all candidate recipe ids into one Cypher query using `WHERE r.id IN $ids`, especially if `k` grows or the retriever is called frequently.

### Fusion

I implemented the documented fusion rule:

```text
final_score = vector_score
            + 0.1 if cuisine exists
            + 0.1 if author exists
            + 0.1 if ingredients exist
```

This rule is useful because it demotes context-bare recipes and rewards recipes that are both semantically similar and structurally grounded in the knowledge graph.

The rule under-performs when every candidate has similar structural completeness. If most candidates all have cuisine, author, and ingredients, then the structural boost becomes almost constant and ranking is mostly controlled by vector similarity. It also does not inspect whether the graph context actually matches the query intent. For example, a recipe gets the same cuisine boost whether the query asks for Sichuan food or Mexican food.

One alternative fusion rule would add a query-aware graph boost. For example:

```text
final_score = vector_score
            + cuisine_match_boost
            + ingredient_overlap_boost
            + context_completeness_boost
```

The `cuisine_match_boost` could use `[:SUBCLASS_OF*0..]` to reward recipes whose cuisine is the named cuisine or a descendant of it. The `ingredient_overlap_boost` could reward candidates whose linked ingredients appear in the query. This would likely help queries like "fragrant Sichuan noodle dishes" because the retriever could combine semantic similarity with explicit cuisine hierarchy evidence.

## Eval observations

The pipeline performed best on queries where the semantic description and graph context pointed in the same direction. Cuisine-specific queries such as Sichuan, Italian, Japanese, Mexican, and North American-style recipe queries benefit from hybrid retrieval because the vector index captures paraphrastic language while the graph context keeps structurally complete recipes higher in the ranking.

The more difficult cases are queries with sensory descriptors or broad category language. Words such as "fragrant", "comforting", "crispy", or "hearty" are semantic rather than structural. MiniLM can often retrieve nearby descriptions, but it may also surface recipes that are lexically or stylistically similar while belonging to the wrong cuisine or recipe family. In those cases, the current fusion rule improves ranking only by structural completeness, not by explicit cuisine or ingredient relevance.

This suggests that MiniLM-L6-v2 is strong enough for lightweight semantic retrieval, but it is not domain-specialized enough to fully understand recipe intent. It can find semantically similar descriptions, but it does not inherently understand cuisine hierarchies, ingredient constraints, or recipe taxonomy. That is exactly where the graph side helps.

## Production framing

GraphRAG hybrid retrieval combines semantic similarity with explicit graph evidence. In this implementation, Neo4j's native vector index retrieves recipe candidates, while Cypher traversal attaches cuisine, author, and ingredients before final ranking.

One result that a vector-only Weaviate-style pipeline could not have produced is the graph-aware demotion of context-bare recipes. A vector-only system can rank a recipe highly because its description is semantically similar to the query, but it cannot know whether that recipe has a linked cuisine, author, or ingredient set unless that structure is separately retrieved. The Neo4j-side fusion can reward recipes that are both semantically relevant and structurally grounded.

The same production primitive appears across modules: retrieve candidates semantically, attach structured evidence, and rank using both signals. The engine changes from Weaviate HNSW in Module 8 to Neo4j native vector search in Module 9, but the underlying GraphRAG pattern stays the same.