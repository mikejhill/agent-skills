---
type: regex
# Relevance only: the answer addresses the actor policy. The llm graders judge the recommendation.
pattern: '(?is)\bactors?\b.{0,200}\bpolic(?:y|ies)\b|\b(?:polic(?:y|ies)|rule)\b.{0,200}\b(?:actors?|who (?:may|can|is allowed to)\s+(?:start|trigger|run))\b|restrict_actions_actors'
---
