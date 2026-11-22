PRAGMA foreign_keys=ON;
CREATE TABLE courses (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                assessment TEXT NOT NULL DEFAULT '',
                exam_scope TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT ''
            );

CREATE TABLE sources (
                id INTEGER PRIMARY KEY,
                fingerprint TEXT NOT NULL UNIQUE,
                source_type TEXT NOT NULL,
                label TEXT NOT NULL,
                text TEXT NOT NULL,
                reference_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

CREATE TABLE tasks (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                course_id INTEGER REFERENCES courses(id) ON DELETE SET NULL,
                source_id INTEGER REFERENCES sources(id) ON DELETE SET NULL,
                kind TEXT NOT NULL CHECK(kind IN ('作业','考试','复习','课程要求','其他')),
                status TEXT NOT NULL DEFAULT '待办' CHECK(status IN ('待办','进行中','已完成')),
                due_at TEXT,
                notes TEXT NOT NULL DEFAULT '',
                source_quote TEXT NOT NULL DEFAULT '',
                needs_review INTEGER NOT NULL DEFAULT 0,
                reminder_minutes INTEGER NOT NULL DEFAULT 60,
                reminder_revision INTEGER NOT NULL DEFAULT 1,
                import_key TEXT UNIQUE,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

CREATE INDEX tasks_due ON tasks(status, due_at);

CREATE TABLE notifications (
                id INTEGER PRIMARY KEY,
                task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
                task_revision INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                read_at TEXT,
                email_status TEXT NOT NULL DEFAULT 'pending',
                attempts INTEGER NOT NULL DEFAULT 0,
                retry_at TEXT,
                claimed_at TEXT,
                UNIQUE(task_id, task_revision)
            );

CREATE TABLE llm_profiles (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, provider TEXT NOT NULL,
                model TEXT NOT NULL, base_url TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 0,
                options_json TEXT NOT NULL, test_status TEXT NOT NULL DEFAULT 'untested',
                tested_at TEXT, test_latency_ms INTEGER, created_at TEXT NOT NULL, updated_at TEXT NOT NULL);

CREATE UNIQUE INDEX one_active_profile_per_provider
                ON llm_profiles(provider) WHERE active=1;

CREATE TABLE pending_imports (
            id INTEGER PRIMARY KEY, payload TEXT NOT NULL, created_at TEXT NOT NULL);

CREATE TABLE wechat_chats(name TEXT PRIMARY KEY NOT NULL);

CREATE TABLE wechat_inbox(
            id INTEGER PRIMARY KEY, chat TEXT NOT NULL REFERENCES wechat_chats(name) ON DELETE CASCADE,
            event_key TEXT NOT NULL UNIQUE, body TEXT NOT NULL, posted_at TEXT NOT NULL);
