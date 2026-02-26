"""
Knowledge Graph Application - Backend
Flask + Neo4j + SQLite + LLM (OpenAI-compatible)
"""

import os
import json
import uuid
import sqlite3
import traceback
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from neo4j import GraphDatabase
from openai import OpenAI

# ── Config ──────────────────────────────────────────────
NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASS = os.getenv("NEO4J_PASS", "knowledge2024")
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "uploads")
DB_PATH = os.path.join(os.path.dirname(__file__), "knowledge.db")

os.makedirs(UPLOAD_DIR, exist_ok=True)

app = Flask(__name__)
CORS(app)

# ── Neo4j Driver ────────────────────────────────────────
driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASS))


def run_cypher(query, params=None):
    """Execute a Cypher query and return records."""
    with driver.session() as session:
        result = session.run(query, params or {})
        return [record.data() for record in result]


# ── SQLite Setup ────────────────────────────────────────
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT,
            schema_def TEXT,
            created_at TEXT,
            updated_at TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS upload_history (
            id TEXT PRIMARY KEY,
            project_id TEXT,
            filename TEXT,
            file_type TEXT,
            node_count INTEGER DEFAULT 0,
            edge_count INTEGER DEFAULT 0,
            status TEXT DEFAULT 'pending',
            created_at TEXT,
            FOREIGN KEY (project_id) REFERENCES projects(id)
        )
    """)
    conn.commit()
    conn.close()


init_db()


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# ── File Parsers ────────────────────────────────────────
def parse_txt(filepath):
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def parse_csv(filepath):
    import csv
    rows = []
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        reader = csv.reader(f)
        for row in reader:
            rows.append(row)
    if not rows:
        return ""
    header = rows[0]
    lines = [",".join(header)]
    for row in rows[1:]:
        lines.append(",".join(row))
    return "\n".join(lines)


def parse_json_file(filepath):
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        data = json.load(f)
    return json.dumps(data, ensure_ascii=False, indent=2)


def parse_docx(filepath):
    from docx import Document
    doc = Document(filepath)
    return "\n".join([p.text for p in doc.paragraphs if p.text.strip()])


def parse_pdf(filepath):
    from PyPDF2 import PdfReader
    reader = PdfReader(filepath)
    texts = []
    for page in reader.pages:
        t = page.extract_text()
        if t:
            texts.append(t)
    return "\n".join(texts)


def parse_xlsx(filepath):
    from openpyxl import load_workbook
    wb = load_workbook(filepath, read_only=True)
    lines = []
    for sheet in wb.sheetnames:
        ws = wb[sheet]
        for row in ws.iter_rows(values_only=True):
            line = ",".join([str(c) if c is not None else "" for c in row])
            lines.append(line)
    return "\n".join(lines)


def parse_md(filepath):
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


PARSERS = {
    ".txt": parse_txt,
    ".csv": parse_csv,
    ".json": parse_json_file,
    ".docx": parse_docx,
    ".pdf": parse_pdf,
    ".xlsx": parse_xlsx,
    ".xls": parse_xlsx,
    ".md": parse_md,
    ".markdown": parse_md,
}


def parse_file(filepath):
    ext = os.path.splitext(filepath)[1].lower()
    parser = PARSERS.get(ext)
    if parser:
        return parser(filepath)
    # fallback: try as text
    try:
        with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception:
        return ""


# ── LLM Entity Extraction ──────────────────────────────
client = OpenAI()  # uses OPENAI_API_KEY env var; base_url pre-configured


def extract_entities_with_llm(text, schema_def=None):
    """Use LLM to extract entities and relationships from text."""
    # Truncate very long texts
    max_chars = 12000
    if len(text) > max_chars:
        text = text[:max_chars] + "\n...(truncated)"

    schema_instruction = ""
    if schema_def and schema_def.strip():
        schema_instruction = f"""
用户提供了以下图谱定义说明，请严格按照该定义提取实体和关系：
---
{schema_def}
---
"""

    prompt = f"""你是一个知识图谱构建专家。请从以下文本中提取实体（节点）和关系（边），并以JSON格式返回。

{schema_instruction}

要求：
1. 每个节点需要有 id（唯一标识）、label（类型/类别）、name（显示名称）、properties（其他属性，可选）
2. 每个关系需要有 source（源节点id）、target（目标节点id）、type（关系类型）、properties（其他属性，可选）
3. 尽可能多地提取有意义的实体和关系
4. 节点的 label 应该是类别名称，如 "人物"、"组织"、"地点"、"事件"、"概念" 等
5. 关系的 type 应该是动词或短语，如 "属于"、"位于"、"创建了" 等

请严格返回如下JSON格式（不要包含其他内容）：
```json
{{
  "nodes": [
    {{"id": "n1", "label": "人物", "name": "张三", "properties": {{"age": 30}}}},
    {{"id": "n2", "label": "组织", "name": "某公司", "properties": {{}}}}
  ],
  "edges": [
    {{"source": "n1", "target": "n2", "type": "就职于", "properties": {{"since": "2020"}}}}
  ]
}}
```

以下是需要分析的文本：
---
{text}
---

请提取实体和关系，返回JSON："""

    try:
        response = client.chat.completions.create(
            model="gpt-4.1-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=4000,
        )
        content = response.choices[0].message.content.strip()
        # Extract JSON from markdown code block if present
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.split("```")[1].split("```")[0].strip()

        data = json.loads(content)
        return data
    except Exception as e:
        print(f"LLM extraction error: {e}")
        traceback.print_exc()
        return {"nodes": [], "edges": []}


# ── Neo4j Graph Operations ─────────────────────────────
def clear_project_graph(project_id):
    """Remove all nodes/edges for a project."""
    run_cypher(
        "MATCH (n {project_id: $pid}) DETACH DELETE n",
        {"pid": project_id}
    )


def insert_graph_data(project_id, graph_data):
    """Insert nodes and edges into Neo4j."""
    nodes = graph_data.get("nodes", [])
    edges = graph_data.get("edges", [])

    for node in nodes:
        props = node.get("properties", {})
        props["project_id"] = project_id
        props["node_id"] = node["id"]
        props["name"] = node.get("name", node["id"])
        label = node.get("label", "Entity").replace(" ", "_")
        # Sanitize label
        label = "".join(c for c in label if c.isalnum() or c == "_") or "Entity"
        query = f"MERGE (n:`{label}` {{node_id: $node_id, project_id: $project_id}}) SET n += $props"
        run_cypher(query, {"node_id": node["id"], "project_id": project_id, "props": props})

    for edge in edges:
        rel_type = edge.get("type", "RELATED_TO").replace(" ", "_")
        rel_type = "".join(c for c in rel_type if c.isalnum() or c == "_") or "RELATED_TO"
        props = edge.get("properties", {})
        props["project_id"] = project_id
        query = f"""
            MATCH (a {{node_id: $source, project_id: $pid}})
            MATCH (b {{node_id: $target, project_id: $pid}})
            MERGE (a)-[r:`{rel_type}` {{project_id: $pid}}]->(b)
            SET r += $props
        """
        run_cypher(query, {
            "source": edge["source"],
            "target": edge["target"],
            "pid": project_id,
            "props": props,
        })

    return len(nodes), len(edges)


def get_graph_data(project_id):
    """Retrieve all nodes and edges for a project from Neo4j."""
    # Get nodes
    node_records = run_cypher(
        "MATCH (n {project_id: $pid}) RETURN n, labels(n) as labels",
        {"pid": project_id}
    )
    nodes = []
    node_ids = set()
    for rec in node_records:
        n = dict(rec["n"])
        labels = rec["labels"]
        node_id = n.get("node_id", str(uuid.uuid4()))
        if node_id in node_ids:
            continue
        node_ids.add(node_id)
        label = labels[0] if labels else "Entity"
        nodes.append({
            "id": node_id,
            "name": n.get("name", node_id),
            "label": label,
            "properties": {k: v for k, v in n.items() if k not in ("node_id", "project_id", "name")}
        })

    # Get edges
    edge_records = run_cypher(
        """MATCH (a {project_id: $pid})-[r]->(b {project_id: $pid})
           RETURN a.node_id as source, b.node_id as target, type(r) as rel_type, properties(r) as props""",
        {"pid": project_id}
    )
    edges = []
    for rec in edge_records:
        props = rec.get("props", {})
        if props:
            props = {k: v for k, v in props.items() if k != "project_id"}
        edges.append({
            "source": rec["source"],
            "target": rec["target"],
            "type": rec["rel_type"],
            "properties": props,
        })

    return {"nodes": nodes, "edges": edges}


# ── API Routes ──────────────────────────────────────────

@app.route("/api/health", methods=["GET"])
def health():
    try:
        run_cypher("RETURN 1")
        neo4j_ok = True
    except Exception:
        neo4j_ok = False
    return jsonify({"status": "ok", "neo4j": neo4j_ok})


# ─ Projects ─
@app.route("/api/projects", methods=["GET"])
def list_projects():
    db = get_db()
    rows = db.execute("SELECT * FROM projects ORDER BY created_at DESC").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/projects", methods=["POST"])
def create_project():
    data = request.json
    pid = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    db = get_db()
    db.execute(
        "INSERT INTO projects (id, name, description, schema_def, created_at, updated_at) VALUES (?,?,?,?,?,?)",
        (pid, data.get("name", "未命名项目"), data.get("description", ""), data.get("schema_def", ""), now, now)
    )
    db.commit()
    db.close()
    return jsonify({"id": pid, "name": data.get("name"), "created_at": now})


@app.route("/api/projects/<pid>", methods=["GET"])
def get_project(pid):
    db = get_db()
    row = db.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    db.close()
    if not row:
        return jsonify({"error": "Project not found"}), 404
    return jsonify(dict(row))


@app.route("/api/projects/<pid>", methods=["PUT"])
def update_project(pid):
    data = request.json
    now = datetime.utcnow().isoformat()
    db = get_db()
    db.execute(
        "UPDATE projects SET name=?, description=?, schema_def=?, updated_at=? WHERE id=?",
        (data.get("name"), data.get("description", ""), data.get("schema_def", ""), now, pid)
    )
    db.commit()
    db.close()
    return jsonify({"status": "updated"})


@app.route("/api/projects/<pid>", methods=["DELETE"])
def delete_project(pid):
    clear_project_graph(pid)
    db = get_db()
    db.execute("DELETE FROM upload_history WHERE project_id=?", (pid,))
    db.execute("DELETE FROM projects WHERE id=?", (pid,))
    db.commit()
    db.close()
    return jsonify({"status": "deleted"})


# ─ Upload & Extract ─
@app.route("/api/projects/<pid>/upload", methods=["POST"])
def upload_file(pid):
    """Upload a file, parse it, extract entities via LLM, store in Neo4j."""
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    f = request.files["file"]
    schema_def = request.form.get("schema_def", "")

    # If no schema_def in form, try to get from project
    if not schema_def:
        db = get_db()
        row = db.execute("SELECT schema_def FROM projects WHERE id=?", (pid,)).fetchone()
        db.close()
        if row and row["schema_def"]:
            schema_def = row["schema_def"]

    filename = f.filename
    ext = os.path.splitext(filename)[1].lower()
    save_name = f"{uuid.uuid4()}{ext}"
    save_path = os.path.join(UPLOAD_DIR, save_name)
    f.save(save_path)

    # Record upload
    uid = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()
    db = get_db()
    db.execute(
        "INSERT INTO upload_history (id, project_id, filename, file_type, status, created_at) VALUES (?,?,?,?,?,?)",
        (uid, pid, filename, ext, "processing", now)
    )
    db.commit()
    db.close()

    try:
        # Parse file
        text = parse_file(save_path)
        if not text.strip():
            raise ValueError("File content is empty")

        # Extract with LLM
        graph_data = extract_entities_with_llm(text, schema_def)

        # Insert into Neo4j
        node_count, edge_count = insert_graph_data(pid, graph_data)

        # Update status
        db = get_db()
        db.execute(
            "UPDATE upload_history SET status='done', node_count=?, edge_count=? WHERE id=?",
            (node_count, edge_count, uid)
        )
        db.commit()
        db.close()

        return jsonify({
            "upload_id": uid,
            "filename": filename,
            "node_count": node_count,
            "edge_count": edge_count,
            "status": "done",
            "graph_data": graph_data,
        })
    except Exception as e:
        traceback.print_exc()
        db = get_db()
        db.execute("UPDATE upload_history SET status='error' WHERE id=?", (uid,))
        db.commit()
        db.close()
        return jsonify({"error": str(e)}), 500


@app.route("/api/projects/<pid>/uploads", methods=["GET"])
def list_uploads(pid):
    db = get_db()
    rows = db.execute(
        "SELECT * FROM upload_history WHERE project_id=? ORDER BY created_at DESC", (pid,)
    ).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


# ─ Graph Data ─
@app.route("/api/projects/<pid>/graph", methods=["GET"])
def get_project_graph(pid):
    """Get graph data for rendering."""
    data = get_graph_data(pid)
    return jsonify(data)


@app.route("/api/projects/<pid>/graph/clear", methods=["POST"])
def clear_graph(pid):
    clear_project_graph(pid)
    return jsonify({"status": "cleared"})


# ─ Stats ─
@app.route("/api/projects/<pid>/stats", methods=["GET"])
def get_project_stats(pid):
    data = get_graph_data(pid)
    label_counts = {}
    for n in data["nodes"]:
        lbl = n.get("label", "Unknown")
        label_counts[lbl] = label_counts.get(lbl, 0) + 1
    rel_counts = {}
    for e in data["edges"]:
        rt = e.get("type", "UNKNOWN")
        rel_counts[rt] = rel_counts.get(rt, 0) + 1
    return jsonify({
        "node_count": len(data["nodes"]),
        "edge_count": len(data["edges"]),
        "label_distribution": label_counts,
        "relation_distribution": rel_counts,
    })


# ── Main ────────────────────────────────────────────────
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
