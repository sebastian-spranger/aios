from datetime import datetime
from typing import List, Optional
from sqlalchemy import Column, String, Float, Integer, DateTime, Boolean, JSON, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.database import Base

class Project(Base):
    __tablename__ = "projects"

    id = Column(String, primary_key=True)  # e.g., 'proj_example'
    name = Column(String, nullable=False)
    path = Column(String, unique=True, nullable=False)
    purpose = Column(Text, nullable=True)
    status = Column(String, nullable=False, default="ACTIVE")  # ACTIVE, STALLED, PAUSED, ARCHIVED, IDEA
    tech_stack = Column(JSON, default=list)  # ['Python', 'FastAPI', 'DeepSeek']
    
    # 12-D Metrics and Scoring
    business_value_score = Column(Float, default=5.0)   # 0.0 - 10.0
    effort_estimate_score = Column(Float, default=5.0)  # 0.0 - 10.0
    strategic_fit_score = Column(Float, default=5.0)    # 0.0 - 10.0
    probability_score = Column(Float, default=5.0)      # 0.0 - 10.0
    momentum_score = Column(Float, default=5.0)         # 0.0 - 10.0
    risk_score = Column(Float, default=3.0)             # 0.0 - 10.0
    calculated_roi = Column(Float, default=0.0)         # Weighted algorithm result
    health_score = Column(Integer, default=100)         # 0 - 100
    
    # Metadata & Live Status
    active_blocker = Column(Text, nullable=True)
    recommended_next_action = Column(Text, nullable=True)
    has_systemd_daemon = Column(Boolean, default=False)
    last_activity_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    milestones = relationship("ProjectMilestone", back_populates="project", cascade="all, delete-orphan")
    decisions = relationship("DecisionRecord", back_populates="project", cascade="all, delete-orphan")
    knowledge_nodes = relationship("KnowledgeNode", back_populates="project")

class ProjectMilestone(Base):
    __tablename__ = "project_milestones"

    id = Column(String, primary_key=True)
    project_id = Column(String, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String, nullable=False, default="TODO")  # TODO, IN_PROGRESS, COMPLETED, BLOCKED
    is_blocker = Column(Boolean, default=False)
    blocker_reason = Column(Text, nullable=True)
    assigned_to = Column(String, default="HUMAN")            # HUMAN, AI_GEMINI, AI_DEEPSEEK
    target_date = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    project = relationship("Project", back_populates="milestones")
