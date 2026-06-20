"""Score fusion: combine vector similarity with a structural signal.

The vector candidate gives you a similarity score. The traversal context
gives you graph evidence — does the recipe actually have a cuisine, an
author, and ingredients in the KG? Fuse the two into a single ranked
score so retrieval that's both semantically similar AND graph-rich rises
to the top.
"""

from __future__ import annotations


# Course-provided constant — the per-context-field boost. Combining a
# vector score in [0, 1] with three boosts of 0.1 keeps the final score
# in a comparable range.
STRUCTURAL_BOOST_PER_FIELD = 0.1


def _has_value(value) -> bool:
    """Return True when a context field is non-empty."""
    if value is None:
        return False

    if isinstance(value, list):
        return len(value) > 0

    return True


def fuse(
    vector_results: list[dict],
    contexts: dict[str, dict],
) -> list[dict]:
    """Combine vector similarity with structural completeness into a single ranking.

    Arguments:
      vector_results: output of vector_candidates() — list of
        {"recipe_id", "name", "score"} dicts ordered by vector score DESC.
      contexts: a mapping recipe_id -> context dict (the output of
        expand_context() for that recipe).

    Returns: a list of dicts, each with keys:
      - "recipe_id" (str)
      - "name" (str)
      - "score" (float): the FUSED score (NOT the raw vector score)
      - "context" (dict): the context dict from `contexts`
    Ordered by fused score DESC.
    """
    fused_results = []

    for result in vector_results:
        recipe_id = result["recipe_id"]

        context = contexts.get(
            recipe_id,
            {
                "cuisine": None,
                "author": None,
                "ingredients": [],
            },
        )

        final_score = float(result["score"])

        if _has_value(context.get("cuisine")):
            final_score += STRUCTURAL_BOOST_PER_FIELD

        if _has_value(context.get("author")):
            final_score += STRUCTURAL_BOOST_PER_FIELD

        if _has_value(context.get("ingredients")):
            final_score += STRUCTURAL_BOOST_PER_FIELD

        fused_results.append(
            {
                "recipe_id": recipe_id,
                "name": result["name"],
                "score": final_score,
                "context": context,
            }
        )

    return sorted(
        fused_results,
        key=lambda item: item["score"],
        reverse=True,
    )