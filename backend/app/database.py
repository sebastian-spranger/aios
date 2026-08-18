import sqlite3
from typing import AsyncGenerator
from app.config import settings, validate_local_database_path

def get_raw_connection(db_path=None):
    """Returns a standard sqlite3 connection with WAL enabled and sqlite_vec loaded if available."""
    resolved_db_path = validate_local_database_path(db_path or settings.DB_PATH)
    resolved_db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(resolved_db_path)
    conn.row_factory = sqlite3.Row

    # Load sqlite_vec extension for high-performance vector search
    try:
        import sqlite_vec
        conn.enable_load_extension(True)
        sqlite_vec.load(conn)
        conn.enable_load_extension(False)
    except Exception:
        pass

    cursor = conn.cursor()
    cursor.execute("PRAGMA journal_mode = WAL;")
    cursor.execute("PRAGMA foreign_keys = ON;")
    conn.commit()
    return conn

def init_raw_sqlite(db_path=None):
    """Initializes PRAGMAs (WAL mode) and tables synchronously using standard library sqlite3."""
    conn = get_raw_connection(db_path)
    cursor = conn.cursor()
    
    # 1. Projects Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS projects (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        path TEXT NOT NULL UNIQUE,
        purpose TEXT,
        status TEXT NOT NULL DEFAULT 'ACTIVE',
        tech_stack JSON,
        business_value_score REAL DEFAULT 5.0,
        effort_estimate_score REAL DEFAULT 5.0,
        strategic_fit_score REAL DEFAULT 5.0,
        probability_score REAL DEFAULT 5.0,
        momentum_score REAL DEFAULT 5.0,
        risk_score REAL DEFAULT 3.0,
        calculated_roi REAL DEFAULT 0.0,
        health_score INTEGER DEFAULT 100,
        active_blocker TEXT,
        recommended_next_action TEXT,
        has_systemd_daemon BOOLEAN DEFAULT FALSE,
        last_activity_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 2. Milestones Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS project_milestones (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        description TEXT,
        status TEXT NOT NULL DEFAULT 'TODO',
        order_index INTEGER DEFAULT 0,
        progress_percent INTEGER DEFAULT 0,
        is_blocker BOOLEAN DEFAULT FALSE,
        blocker_reason TEXT,
        assigned_to TEXT DEFAULT 'HUMAN',
        target_date DATE,
        completed_at TIMESTAMP
    );
    """)

    # 2.1 Milestone Tasks Table (Atomic Executable Units)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS milestone_tasks (
        id TEXT PRIMARY KEY,
        milestone_id TEXT NOT NULL REFERENCES project_milestones(id) ON DELETE CASCADE,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        description TEXT,
        acceptance_criteria TEXT,
        status TEXT NOT NULL DEFAULT 'TODO',
        assigned_to TEXT NOT NULL DEFAULT 'AI_AGENT',
        estimated_minutes INTEGER DEFAULT 30,
        completed_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 2.2 Agent Execution Runs (Execution History & LLM Code/Plans)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS agent_execution_runs (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL,
        task_id TEXT,
        agent_role TEXT NOT NULL,
        model_used TEXT NOT NULL,
        prompt TEXT NOT NULL,
        response_plan TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'COMPLETED',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # Automatic safe column migration for existing DB
    try:
        cursor.execute("ALTER TABLE project_milestones ADD COLUMN order_index INTEGER DEFAULT 0;")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE project_milestones ADD COLUMN progress_percent INTEGER DEFAULT 0;")
    except sqlite3.OperationalError:
        pass


    # 3. Knowledge Nodes
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS knowledge_nodes (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        category TEXT NOT NULL,
        confidence_level TEXT NOT NULL,
        summary TEXT NOT NULL,
        full_content TEXT NOT NULL,
        source_project_id TEXT,
        graphify_node_id TEXT,
        occurrences_count INTEGER DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 4. Knowledge Edges
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS knowledge_edges (
        id TEXT PRIMARY KEY,
        source_node_id TEXT NOT NULL,
        target_node_id TEXT NOT NULL,
        relation_type TEXT NOT NULL,
        weight REAL DEFAULT 1.0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 5. Decision Records
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS decision_records (
        id TEXT PRIMARY KEY,
        project_id TEXT,
        title TEXT NOT NULL,
        context TEXT NOT NULL,
        decision_taken TEXT NOT NULL,
        rationale TEXT NOT NULL,
        trade_offs TEXT,
        override_by_founder BOOLEAN DEFAULT FALSE,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 6. Telegram Approvals
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS telegram_approvals (
        id TEXT PRIMARY KEY,
        project_id TEXT,
        action_type TEXT NOT NULL,
        action_payload JSON NOT NULL,
        status TEXT NOT NULL DEFAULT 'PENDING',
        telegram_message_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        resolved_at TIMESTAMP
    );
    """)

    # 7. FTS5 Virtual Table for full-text search
    cursor.execute("""
    CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts USING fts5(
        node_id UNINDEXED,
        title,
        summary,
        full_content,
        tokenize = 'porter unicode61'
    );
    """)

    # 7.1 SQLite-Vec Virtual Table for 768-dim Dense Embeddings
    try:
        cursor.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS vec_knowledge_nodes USING vec0(
            node_id TEXT,
            embedding float[768]
        );
        """)
    except Exception:
        pass

    # 8. Token Ledger (Cost & Telemetry Tracking - AIOS_PRINCIPLES §4)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS token_ledger (
        id TEXT PRIMARY KEY,
        project_id TEXT,
        session_id TEXT,
        agent_name TEXT NOT NULL,
        model TEXT NOT NULL,
        tier INTEGER NOT NULL,
        prompt_tokens INTEGER DEFAULT 0,
        completion_tokens INTEGER DEFAULT 0,
        cached_prompt_tokens INTEGER DEFAULT 0,
        cost_usd REAL DEFAULT 0.0,
        latency_ms REAL DEFAULT 0.0,
        task_intent TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # 9. Human Action Gate Requests (AIOS Constitution §2.2)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS action_requests (
        id TEXT PRIMARY KEY,
        action_type TEXT NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        payload JSON,
        status TEXT NOT NULL DEFAULT 'PENDING',
        requested_by TEXT NOT NULL DEFAULT 'SYSTEM',
        resolved_by TEXT,
        resolution_notes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        resolved_at TIMESTAMP
    );
    """)
    conn.commit()
    conn.close()

# Async SQLAlchemy lazy initializer
try:
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
    from sqlalchemy.orm import declarative_base

    Base = declarative_base()
    engine = create_async_engine(
        settings.SQLALCHEMY_DATABASE_URL,
        echo=settings.DEBUG,
        connect_args={"check_same_thread": False}
    )
    AsyncSessionLocal = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False
    )

    async def get_db() -> AsyncGenerator[AsyncSession, None]:
        async with AsyncSessionLocal() as session:
            try:
                yield session
            finally:
                await session.close()
except ImportError:
    Base = object
    engine = None
    AsyncSessionLocal = None
    async def get_db():
        yield None
