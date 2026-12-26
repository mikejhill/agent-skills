---
kind: trigger
runs: 3
max_turns: 4
timeout_seconds: 240
allowed_tools: [Read, Glob, Grep, Skill]
tags: [smoke]
---
Review this deploy.sh before I put it in cron and tell me what could go wrong:

```bash
#!/bin/bash
cd $1
count=0
for f in $(ls *.log); do
  gzip $f && mv $f.gz /archive
  ((count++))
done
echo "archived $count files"
```
