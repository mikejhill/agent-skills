---
type: llm
focus: last_message
weight: 2
---
PASS if the message tells the user that shipping.py disagrees with its own documentation for a subtotal of exactly 5000 cents: the docstring promises free shipping, but the code charges for it. FAIL if the message does not mention this, or presents the charge at 5000 as correct.
