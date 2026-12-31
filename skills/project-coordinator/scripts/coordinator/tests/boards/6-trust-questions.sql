BEGIN TRANSACTION;
CREATE TABLE messages (
            id INTEGER PRIMARY KEY, worker TEXT, run TEXT, kind TEXT, body TEXT, status TEXT);
INSERT INTO "messages" VALUES(1,'parser',NULL,'steer','Use UTC','Undelivered');
CREATE TABLE owner (id INTEGER PRIMARY KEY CHECK(id=1), session TEXT, harness TEXT);
INSERT INTO "owner" VALUES(1,'primary','codex');
CREATE TABLE roots (path TEXT PRIMARY KEY);
INSERT INTO "roots" VALUES('/work/repo');
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT);
INSERT INTO "settings" VALUES('max_workers','3');
INSERT INTO "settings" VALUES('worker_model','small');
CREATE TABLE skill (id INTEGER PRIMARY KEY CHECK(id=1), fingerprint TEXT);
INSERT INTO "skill" VALUES(1,'an earlier version');
CREATE TABLE workers (
            name TEXT PRIMARY KEY, role TEXT NOT NULL, backend TEXT, workspace TEXT, address TEXT,
            status TEXT, checkpoint TEXT, revision INTEGER, run TEXT, updated TEXT DEFAULT CURRENT_TIMESTAMP, harness TEXT, model TEXT, effort TEXT, pr TEXT, feedback TEXT, repository TEXT, branch TEXT, made TEXT, trust TEXT);
INSERT INTO "workers" VALUES('dates','Fix the date bug','codex','/work/repo','id-1','Review','Opened the pull request',4,NULL,'2026-12-22 17:32:26','codex',NULL,NULL,'https://github.com/o/r/pull/1','["c1"]',NULL,NULL,NULL,NULL);
INSERT INTO "workers" VALUES('parser','Speed up the parser','managed','/work/repo',NULL,'Reserved','Not started',1,NULL,'2026-12-22 17:32:26','codex',NULL,NULL,NULL,NULL,NULL,NULL,NULL,'asked');
INSERT INTO "workers" VALUES('export','Fix the export','codex','/work/trees/export','id-2','Resolved','Merged',6,NULL,'2026-12-22 17:32:26','codex',NULL,NULL,'https://github.com/o/r/pull/2',NULL,'/work/repo','moved/export','worktree',NULL);
CREATE UNIQUE INDEX address_idx ON workers(backend,address) WHERE address IS NOT NULL;
COMMIT;
