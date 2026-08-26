-- SQL Initialization Script for PostgreSQL Persistent Priority Queue
-- SDE Interview Assignment - Saralweb

-- Create the priority queue table
CREATE TABLE IF NOT EXISTS priority_queue (
    item_id VARCHAR(255) PRIMARY KEY,
    priority DOUBLE PRECISION NOT NULL,
    payload JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Index for O(log N) Min-Priority extractions and peeks with FIFO tie-breaking
CREATE INDEX IF NOT EXISTS idx_priority_queue_min_priority 
ON priority_queue (priority ASC, created_at ASC);

-- Index for O(log N) Max-Priority extractions and peeks with FIFO tie-breaking
CREATE INDEX IF NOT EXISTS idx_priority_queue_max_priority 
ON priority_queue (priority DESC, created_at ASC);

-- Sample Data Insertion
INSERT INTO priority_queue (item_id, priority, payload) VALUES
('task-sys-01', 1.0, '{"type": "CRITICAL", "desc": "Database Backup"}'::jsonb),
('task-sys-02', 5.0, '{"type": "LOW", "desc": "Send Monthly Digest"}'::jsonb),
('task-sys-03', 2.5, '{"type": "MEDIUM", "desc": "Process Payroll Job"}'::jsonb)
ON CONFLICT (item_id) DO NOTHING;
