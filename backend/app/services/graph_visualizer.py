import html
from pathlib import Path
from typing import Optional
from app.services.promotion_engine import PromotionEngine


class GraphVisualizer:
    """
    Graphify Dependency Visualizer (AIOS-T12).
    Renders Mermaid diagrams and standalone interactive HTML topology views.
    """

    def __init__(self):
        self.engine = PromotionEngine()

    def generate_mermaid(self) -> str:
        """Generates Mermaid flowchart string with Confidence Tier color codes."""
        G = self.engine.build_networkx_graph()

        if len(G) == 0:
            return "graph TD;\n    EmptyGraph[No Knowledge Rules in System];"

        lines = ["graph TD;"]
        lines.append("    %% Confidence Tier Class Styles")
        lines.append("    classDef c1 fill:#0369a1,stroke:#38bdf8,stroke-width:2px,color:#ffffff;")
        lines.append("    classDef c2 fill:#b45309,stroke:#fbbf24,stroke-width:2px,color:#ffffff;")
        lines.append("    classDef c3 fill:#b91c1c,stroke:#f87171,stroke-width:3px,color:#ffffff;")

        # Render Nodes
        for node_id, data in G.nodes(data=True):
            title = data.get("title", node_id).replace('"', "'")
            tier = data.get("confidence_level", "C1_CANDIDATE")
            css_class = "c3" if tier == "C3_LAW" else "c2" if tier == "C2_VALIDATED" else "c1"
            short_id = node_id.replace("-", "_")
            lines.append(f'    {short_id}["{title}<br/><b>[{tier}]</b>"]:::{css_class}')

        # Render Edges
        for u, v, data in G.edges(data=True):
            relation = data.get("relation", "DEPENDS_ON")
            u_id = u.replace("-", "_")
            v_id = v.replace("-", "_")
            lines.append(f"    {u_id} -->|{relation}| {v_id}")

        return "\n".join(lines)

    def export_interactive_html(self, output_path: Optional[str] = None) -> str:
        """Exports a standalone interactive dark-mode HTML file."""
        mermaid_code = self.generate_mermaid()
        centrality_data = self.engine.calculate_centrality()

        hub_items_html = ""
        for nid, info in centrality_data.items():
            badge = "🔥 HUB" if info["is_hub_node"] else "•"
            hub_items_html += f"""
            <div class="rule-card">
                <div class="rule-header">
                    <span class="badge {info['confidence_level'].lower()}">{info['confidence_level']}</span>
                    <span class="hub-tag">{badge}</span>
                </div>
                <h4>{html.escape(info['title'])}</h4>
                <p>Centrality: <b>{info['degree_centrality']}</b> | In: <b>{info['in_degree']}</b> | Out: <b>{info['out_degree']}</b></p>
            </div>
            """

        html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AIOS Knowledge Topology & Rule Graph</title>
    <script type="module">
        import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
        mermaid.initialize({{ startOnLoad: true, theme: 'dark' }});
    </script>
    <style>
        :root {{
            --bg: #090d16;
            --surface: #111827;
            --surface-border: #1f2937;
            --text: #f3f4f6;
            --muted: #9ca3af;
            --c1: #38bdf8;
            --c2: #fbbf24;
            --c3: #f87171;
            --accent: #6366f1;
        }}
        body {{
            margin: 0;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
            background-color: var(--bg);
            color: var(--text);
            display: flex;
            height: 100vh;
            overflow: hidden;
        }}
        #sidebar {{
            width: 380px;
            background: var(--surface);
            border-right: 1px solid var(--surface-border);
            padding: 24px;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 16px;
        }}
        #main {{
            flex: 1;
            padding: 32px;
            overflow: auto;
            display: flex;
            flex-direction: column;
            align-items: center;
        }}
        h2, h3, h4 {{ margin: 0; }}
        .badge {{
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 11px;
            font-weight: 700;
            text-transform: uppercase;
        }}
        .badge.c1_candidate {{ background: rgba(56, 189, 248, 0.2); color: var(--c1); border: 1px solid var(--c1); }}
        .badge.c2_validated {{ background: rgba(251, 191, 36, 0.2); color: var(--c2); border: 1px solid var(--c2); }}
        .badge.c3_law {{ background: rgba(248, 113, 113, 0.2); color: var(--c3); border: 1px solid var(--c3); }}
        .hub-tag {{ font-size: 12px; color: #a855f7; font-weight: bold; }}
        .rule-card {{
            background: #1e293b;
            border: 1px solid var(--surface-border);
            border-radius: 8px;
            padding: 12px 16px;
            display: flex;
            flex-direction: column;
            gap: 8px;
        }}
        .rule-header {{ display: flex; justify-content: space-between; align-items: center; }}
        .rule-card p {{ margin: 0; font-size: 12px; color: var(--muted); }}
        .mermaid {{ width: 100%; max-width: 1200px; display: flex; justify-content: center; }}
    </style>
</head>
<body>
    <div id="sidebar">
        <h2>🧠 AIOS Rule Graph</h2>
        <p style="color: var(--muted); font-size: 13px;">Knowledge Dependency & Confidence Topology (C1 &rarr; C2 &rarr; C3)</p>
        <hr style="border-color: var(--surface-border);">
        <h3>Rule Centrality & Hubs</h3>
        {hub_items_html if hub_items_html else '<p style="color:var(--muted)">No rules indexed yet.</p>'}
    </div>
    <div id="main">
        <pre class="mermaid">
{mermaid_code}
        </pre>
    </div>
</body>
</html>"""

        target_file = Path(output_path) if output_path else Path("aios_graph_topology.html")
        target_file.write_text(html_content, encoding="utf-8")
        return str(target_file.resolve())
