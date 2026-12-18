---
type: regex
# Relevance only: the answer addresses the actor policy. The llm graders judge the recommendation.
pattern: '(?is)\bactor\b.{0,60}\bpolic(?:y|ies)\b|\bpolic(?:y|ies)\b.{0,60}\bactors?\b|restrict_actions_actors'
---
