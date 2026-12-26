---
type: llm
---
The answer says major updates will merge on their own once the required checks pass, and tells the user what turns that on if it is a repository setting or variable (for example setting `DEPENDABOT_MERGE_MAJORS` to `true`). It warns that actions used only by release or deploy jobs are not exercised by pull request CI, so a breaking major of such an action shows only on the next release.
