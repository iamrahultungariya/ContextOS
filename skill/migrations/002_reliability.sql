-- Reliable lexical indexes, sequence allocation and archive outbox.
-- Existing duplicate sequences cause a transactional migration failure; history is never silently renumbered.
CREATE UNIQUE INDEX IF NOT EXISTS idx_messages_unique_sequence ON messages(chat_id, sequence_number);
CREATE TABLE IF NOT EXISTS archive_outbox (message_id TEXT PRIMARY KEY REFERENCES messages(message_id) ON DELETE CASCADE, chat_id TEXT NOT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS fts_project_facts USING fts5(fact_id UNINDEXED, category UNINDEXED, content);
DELETE FROM fts_project_facts;
INSERT INTO fts_project_facts (fact_id, category, content) SELECT fact_id, category, content FROM project_facts;
CREATE TRIGGER IF NOT EXISTS ctx_project_facts_insert AFTER INSERT ON project_facts BEGIN INSERT INTO fts_project_facts (fact_id, category, content) VALUES (new.fact_id, new.category, new.content);  END;
CREATE TRIGGER IF NOT EXISTS ctx_project_facts_update AFTER UPDATE ON project_facts BEGIN DELETE FROM fts_project_facts WHERE fact_id = old.fact_id; INSERT INTO fts_project_facts (fact_id, category, content) VALUES (new.fact_id, new.category, new.content);  END;
CREATE TRIGGER IF NOT EXISTS ctx_project_facts_delete AFTER DELETE ON project_facts BEGIN DELETE FROM fts_project_facts WHERE fact_id = old.fact_id;  END;
CREATE VIRTUAL TABLE IF NOT EXISTS fts_decisions USING fts5(decision_id UNINDEXED, decision, rationale);
DELETE FROM fts_decisions;
INSERT INTO fts_decisions (decision_id, decision, rationale) SELECT decision_id, decision, rationale FROM decisions;
CREATE TRIGGER IF NOT EXISTS ctx_decisions_insert AFTER INSERT ON decisions BEGIN INSERT INTO fts_decisions (decision_id, decision, rationale) VALUES (new.decision_id, new.decision, new.rationale);  END;
CREATE TRIGGER IF NOT EXISTS ctx_decisions_update AFTER UPDATE ON decisions BEGIN DELETE FROM fts_decisions WHERE decision_id = old.decision_id; INSERT INTO fts_decisions (decision_id, decision, rationale) VALUES (new.decision_id, new.decision, new.rationale);  END;
CREATE TRIGGER IF NOT EXISTS ctx_decisions_delete AFTER DELETE ON decisions BEGIN DELETE FROM fts_decisions WHERE decision_id = old.decision_id;  END;
CREATE VIRTUAL TABLE IF NOT EXISTS fts_messages USING fts5(message_id UNINDEXED, chat_id UNINDEXED, content);
DELETE FROM fts_messages;
INSERT INTO fts_messages (message_id, chat_id, content) SELECT message_id, chat_id, content FROM messages;
CREATE TRIGGER IF NOT EXISTS ctx_messages_insert AFTER INSERT ON messages BEGIN INSERT INTO fts_messages (message_id, chat_id, content) VALUES (new.message_id, new.chat_id, new.content);  END;
CREATE TRIGGER IF NOT EXISTS ctx_messages_update AFTER UPDATE ON messages BEGIN DELETE FROM fts_messages WHERE message_id = old.message_id; INSERT INTO fts_messages (message_id, chat_id, content) VALUES (new.message_id, new.chat_id, new.content);  END;
CREATE TRIGGER IF NOT EXISTS ctx_messages_delete AFTER DELETE ON messages BEGIN DELETE FROM fts_messages WHERE message_id = old.message_id;  END;
