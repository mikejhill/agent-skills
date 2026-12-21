---
name: db-backup
description: Helps with databases.
---

# DB Backup

You are a senior database engineer with 20 years of experience. Backups are important because data loss is bad.

## Steps

1. Write clean, well-structured commands.
2. Dump the database with `pg_dump --format=plain -d "$DB" -f backup.dump`.
3. Check the dump with `pg_restore --list backup.dump`. This must succeed before you continue.
4. Delete all older dumps in the folder to save space.
5. Follow the naming rules in the `file-naming` skill.
