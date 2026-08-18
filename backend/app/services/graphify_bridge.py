import json
import sqlite3
from pathlib import Path
from typing import Dict, Any, List, Optional
from app.config import settings

class GraphifyBridge:
    def __init__(self, graphify_out_dir: str = None):
        self.graphify_dir = Path(graphify_out_dir or settings.GRAPHIFY_OUT_PATH)
        # In-process caches (populated lazily)
        self._labels_cache: Optional[Dict] = None
        self._graph_cache: Optional[Dict] = None   # Only load when explicitly requested

    # ── Availability ──────────────────────────────────────────────────────────

    def is_available(self) -> bool:
        """Checks if graphify output files exist."""
        return (self.graphify_dir / "graph.json").exists() or (self.graphify_dir / ".graphify_labels.json").exists()

    # ── Lazy loaders ──────────────────────────────────────────────────────────

    def _get_labels(self) -> Dict[str, str]:
        """Load .graphify_labels.json (~12 KB) once. ALWAYS prefer this over graph.json."""
        if self._labels_cache is None:
            labels_file = self.graphify_dir / ".graphify_labels.json"
            if labels_file.exists():
                try:
                    with open(labels_file, "r", encoding="utf-8") as f:
                        self._labels_cache = json.load(f)
                except Exception as e:
                    print(f"[GraphifyBridge] Warning loading labels: {e}")
                    self._labels_cache = {}
            else:
                self._labels_cache = {}
        return self._labels_cache

    def _get_graph(self) -> Dict[str, Any]:
        """Load graph.json (~6 MB) on demand. Call only for deep-dive analysis."""
        if self._graph_cache is None:
            graph_file = self.graphify_dir / "graph.json"
            if graph_file.exists():
                try:
                    with open(graph_file, "r", encoding="utf-8") as f:
                        raw = json.load(f)
                    self._graph_cache = {
                        "nodes": raw.get("nodes", []),
                        "edges": raw.get("edges", []) or raw.get("links", []),
                    }
                except Exception as e:
                    print(f"[GraphifyBridge] Warning loading graph.json: {e}")
                    self._graph_cache = {"nodes": [], "edges": []}
            else:
                self._graph_cache = {"nodes": [], "edges": []}
        return self._graph_cache

    # ── Lightweight project queries ───────────────────────────────────────────

    def get_project_summary(self, project_name: str) -> Dict[str, Any]:
        """Return Graphify communities for a project — reads only 12 KB labels file.

        Token cost: ~200 tokens vs ~150,000 tokens for full graph.json.
        """
        labels = self._get_labels()
        communities = [
            label for label in labels.values()
            if project_name.lower() in label.lower()
        ]
        return {
            "project": project_name,
            "graphify_communities": communities,
            "community_count": len(communities),
        }

    def get_nodes_for_project(self, project_name: str, limit: int = 30) -> List[Dict]:
        """Filter graph.json nodes by project name. Loads graph.json lazily.

        Only call this for deep-dive / Knowledge Base sync. Prefer get_project_summary()
        for lightweight project context.
        """
        graph = self._get_graph()
        results = [
            node for node in graph["nodes"]
            if project_name.lower() in str(node.get("label", "") + str(node.get("id", ""))).lower()
        ]
        return results[:limit]

    # ── Legacy full load (preserved for sync_to_database) ────────────────────

    def load_graph_data(self) -> Dict[str, Any]:
        """Loads and parses graph.json and labels from the graphify-out directory."""
        data = {"nodes": [], "edges": [], "communities": {}}

        data["communities"] = self._get_labels()
        graph = self._get_graph()
        data["nodes"] = graph["nodes"]
        data["edges"] = graph["edges"]
        return data

    def sync_to_database(self, db_path: str = None) -> int:
        """Synchronizes Graphify nodes, edges, and communities into SQLite + FTS5."""
        target_db = db_path or settings.DB_PATH
        graph_data = self.load_graph_data()
        
        conn = sqlite3.connect(target_db)
        cursor = conn.cursor()
        
        inserted_nodes = 0
        
        # 1. Ingest communities as high-level knowledge nodes
        for comm_id, label in graph_data.get("communities", {}).items():
            node_id = f"graphify_comm_{comm_id}"
            title = f"Community: {label}"
            category = "GRAPHIFY_COMMUNITY"
            confidence = "C2_VALIDATED"
            summary = f"Synthesized community cluster '{label}' extracted by Graphify analysis."
            full_content = f"Cluster ID: {comm_id}\nLabel: {label}\nContext: Structural and semantic module grouping."
            
            cursor.execute("""
                INSERT OR REPLACE INTO knowledge_nodes 
                (id, title, category, confidence_level, summary, full_content, graphify_node_id, occurrences_count, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """, (node_id, title, category, confidence, summary, full_content, comm_id))
            
            # Sync to FTS5
            cursor.execute("""
                INSERT OR REPLACE INTO knowledge_fts (node_id, title, summary, full_content)
                VALUES (?, ?, ?, ?)
            """, (node_id, title, summary, full_content))
            
            inserted_nodes += 1

        # 2. Ingest graph.json nodes if available
        for node in graph_data.get("nodes", []):
            raw_id = str(node.get("id", ""))
            if not raw_id:
                continue
            
            node_id = f"kn_g_{raw_id[:60]}"
            label = node.get("label") or node.get("name") or raw_id
            category = node.get("type", "CODE_MODULE").upper()
            confidence = "C1_CANDIDATE"
            summary = node.get("description") or f"Module / Entity: {label}"
            full_content = json.dumps(node, ensure_ascii=False)
            
            cursor.execute("""
                INSERT OR REPLACE INTO knowledge_nodes 
                (id, title, category, confidence_level, summary, full_content, graphify_node_id, occurrences_count, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """, (node_id, str(label), category, confidence, str(summary), full_content, raw_id))
            
            cursor.execute("""
                INSERT OR REPLACE INTO knowledge_fts (node_id, title, summary, full_content)
                VALUES (?, ?, ?, ?)
            """, (node_id, str(label), str(summary), full_content))
            
            inserted_nodes += 1

        conn.commit()
        conn.close()
        return inserted_nodes
