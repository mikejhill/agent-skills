BEGIN TRANSACTION;
CREATE TABLE messages (
                id INTEGER PRIMARY KEY, worker TEXT, run TEXT, kind TEXT, body TEXT, status TEXT);
INSERT INTO "messages" VALUES(1,'dates','r1','steer','Use UTC','Accepted');
CREATE TABLE owner (id INTEGER PRIMARY KEY CHECK(id=1), session TEXT, harness TEXT);
INSERT INTO "owner" VALUES(1,'primary','codex');
CREATE TABLE workers (
                name TEXT PRIMARY KEY, role TEXT NOT NULL, backend TEXT, workspace TEXT, address TEXT,
                status TEXT, checkpoint TEXT, revision INTEGER, run TEXT, updated TEXT DEFAULT CURRENT_TIMESTAMP);
INSERT INTO "workers" VALUES('dates','Fix the date bug','codex','/work/repo','id-1','Idle','Fixed the date bug',3,NULL,'2026-12-22 17:32:25');
INSERT INTO "workers" VALUES('parser','Speed up the parser','managed','/work/repo',NULL,'Reserved','Not started',1,NULL,'2026-12-22 17:32:25');
CREATE UNIQUE INDEX address_idx ON workers(backend,address) WHERE address IS NOT NULL;
COMMIT;
