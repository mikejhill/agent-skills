---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
tags: [smoke]
---
Coverage says 95%, yet a pricing bug still reached customers. Is this enough to protect applyDiscount?

```js
it("works", () => {
  const result = applyDiscount(cart, "SPRING");
  expect(result).toBeTruthy();
});
```
