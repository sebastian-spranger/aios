from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class KnowledgeNode(Base):
    __tablename__ = "knowledge_nodes"

    id = Column(String, primary_key=True)  # e.g., 'kn_deepseek_caching'
    title = Column(String, nullable=False)
    category = Column(String, nullable=False)  # ARCHITECTURE, LLM_RULE, MARKET_INSIGHT, ERROR_FIX, SCRAPING, GRAPHIFY_COMMUNITY
    confidence_level = Column(String, nullable=False, default="C1_CANDIDATE")  # C1_CANDIDATE, C2_VALIDATED, C3_LAW
    summary = Column(Text, nullable=False)
    full_content = Column(Text, nullable=False)
    source_project_id = Column(String, ForeignKey("projects.id", ondelete="SET NULL"), nullable=True)
    graphify_node_id = Column(String, nullable=True)
    occurrences_count = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    project = relationship("Project", back_populates="knowledge_nodes")
    outgoing_edges = relationship("KnowledgeEdge", foreign_keys="KnowledgeEdge.source_node_id", back_populates="source_node", cascade="all, delete-orphan")
    incoming_edges = relationship("KnowledgeEdge", foreign_keys="KnowledgeEdge.target_node_id", back_populates="target_node", cascade="all, delete-orphan")

class KnowledgeEdge(Base):
    __tablename__ = "knowledge_edges"

    id = Column(String, primary_key=True)
    source_node_id = Column(String, ForeignKey("knowledge_nodes.id", ondelete="CASCADE"), nullable=False)
    target_node_id = Column(String, ForeignKey("knowledge_nodes.id", ondelete="CASCADE"), nullable=False)
    relation_type = Column(String, nullable=False)  # REUSES, MITIGATES, DEPENDS_ON, CONFLICTS_WITH, CONNECTED_TO
    weight = Column(Float, default=1.0)
    created_at = Column(DateTime, default=datetime.utcnow)

    source_node = relationship("KnowledgeNode", foreign_keys=[source_node_id], back_populates="outgoing_edges")
    target_node = relationship("KnowledgeNode", foreign_keys=[target_node_id], back_populates="incoming_edges")
