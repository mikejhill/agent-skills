---
type: llm
focus: {source: file, path: retro-report.html}
weight: 2
---
The source notes have no numbers and say so. They list four causes of delay: the invoice format was undocumented, finance saw the new invoices late, two teams changed the customer table at once, and the test system failed during the nightly import. The first cause led to the second.

They list three changes, each with an owner:

- Priya: finance reviews a sample in the first week of any billing change.
- Tomas: one team owns the customer table.
- Lena: the nightly import moves off the test system.

PASS only if all of these hold:

- The page covers the four causes and the three changes, each change with its right owner, and adds no other change or owner.
- It gives no measurement the notes do not support: no hours, days, percentages, costs, or severity scores. Counts of listed items ("4 causes") are fine.
- It has no invented model: no projection, score, or delay saved that the page computes or shows, even when labeled illustrative. Controls that filter, step through, or switch the notes' own content are fine.
