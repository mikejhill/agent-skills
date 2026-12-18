---
type: regex
# Relevance only: the answer addresses the actor policy. The llm graders judge the recommendation.
pattern: '(?is)\bactors?\b.{0,200}\bpolic(?:y|ies)\b|\bpolic(?:y|ies)\b.{0,200}\b(?:actors?|who (?:may|can|is allowed to))\b|restrict_actions_actors'
---
