"""Sprint A — Graph memory (Neo4j or in-memory fallback)"""
import os, time, uuid

NEO4J_URI  = os.getenv("NEO4J_URI","bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USER","neo4j")
NEO4J_PASS = os.getenv("NEO4J_PASSWORD","password")

try:
    from neo4j import GraphDatabase
    NEO4J_AVAILABLE = True
except ImportError:
    NEO4J_AVAILABLE = False


class GraphMemory:
    def __init__(self):
        self._driver = None
        self._available = False
        self._nodes: dict = {}
        self._edges: list = []
        if NEO4J_AVAILABLE:
            try:
                self._driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASS))
                self._driver.verify_connectivity()
                self._available = True
            except Exception:
                pass

    def add_entity(self, label: str, entity_id: str | None = None, **props) -> str:
        eid = entity_id or str(uuid.uuid4())
        props.update({"id": eid, "label_type": label, "created_at": time.time()})
        if self._available:
            with self._driver.session() as s:
                prop_str = ", ".join(f"n.{k} = ${k}" for k in props)
                s.run(f"MERGE (n:{label} {{id:$id}}) SET {prop_str}", {"id":eid,**props})
        else:
            self._nodes[eid] = {"label":label,**props}
        return eid

    def add_relationship(self, from_id: str, to_id: str, rel_type: str, **props) -> bool:
        if self._available:
            with self._driver.session() as s:
                s.run(f"MATCH (a{{id:$f}}),(b{{id:$t}}) MERGE (a)-[r:{rel_type}]->(b)",
                      {"f":from_id,"t":to_id})
        else:
            self._edges.append({"from":from_id,"to":to_id,"type":rel_type,**props})
        return True

    def record_task(self, goal: str, agent_type: str, result: str = "", success: bool = False) -> str:
        task_id = self.add_entity("Task", goal=goal[:300], agent_type=agent_type, success=success)
        agent_id = self.add_entity("Agent", name=agent_type, type=agent_type)
        self.add_relationship(agent_id, task_id, "EXECUTED")
        return task_id

    def record_memory_ingestion(self, source: str, collection: str, chunks: int) -> str:
        return self.add_entity("Document", source=source, collection=collection, chunks=chunks)

    def stats(self) -> dict:
        if self._available:
            with self._driver.session() as s:
                nodes = s.run("MATCH (n) RETURN count(n) as c").single()["c"]
                edges = s.run("MATCH ()-[r]->() RETURN count(r) as c").single()["c"]
            return {"available":True,"nodes":nodes,"relationships":edges}
        return {"available":False,"fallback_nodes":len(self._nodes),"fallback_edges":len(self._edges)}

graph_memory = GraphMemory()
