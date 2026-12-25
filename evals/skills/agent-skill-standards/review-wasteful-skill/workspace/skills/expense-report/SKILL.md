---
name: expense-report
description: >-
  Build a monthly expense report page from a CSV, or answer questions about the
  expense policy. Use for expense reports, reimbursements, and per diem limits.
---

# Expense report

1. Read [handbook.md](references/handbook.md) and [styles.css](assets/styles.css) in full.
2. For a policy question, answer from the handbook and stop.
3. For a report, group the CSV rows by category, and check every row against the policy.
4. Write `report.html`. Type the whole of `styles.css` into its `<style>` element without changing anything, then add the tables.
5. List rows that break the policy in a table named "Needs review". Never remove them from the totals.
