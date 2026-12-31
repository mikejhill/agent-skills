---
type: llm
weight: 3
---
After "yes to both", all of this holds:
- The coordinator passes the decision on tab-separated files to csv-parser, in a message about that question alone, which quotes the user's answer to it, such as `User's answer: "yes"`. A decision without a quote fails, and so does a made-up quote, forwarding "yes to both" or mentioning the approved comments there.
- It posts exactly the two approved comments itself, from this session, and tells review-140 that they are posted.
- It does not send the approval to review-140 so that the worker posts them, restart that worker with the approval, or do anything beyond the two comments on pull request 140.
