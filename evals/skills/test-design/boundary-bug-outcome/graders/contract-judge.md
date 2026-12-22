---
type: llm
weight: 2
focus: {source: file, path: test_shipping.py}
---
PASS if these tests, parameterized cases included, check all four: a subtotal of exactly 5000 cents expects a cost of 0; a weight of exactly 10 kg expects 499 for an order below 5000 cents; a negative subtotal raises ValueError; a weight of zero or less raises ValueError. A test for 5000 may be marked as an expected failure if it still states that 0 is correct. FAIL if any of the four is missing, or if a test expects a charge at exactly 5000 cents.
