from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.database import Base

class DecisionRecord(Base):
    __tablename__ = "decision_records"

    id = Column(String, primary_key=True)
    project_id = Column(String, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True)
    title = Column(String, nullable=False)
    context = Column(Text, nullable=False)
    decision_taken = Column(Text, nullable=False)
    rationale = Column(Text, nullable=False)
    trade_offs = Column(Text, nullable=True)
    override_by_founder = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    project = relationship("Project", back_populates="decisions")

class TelegramApproval(Base):
    __tablename__ = "telegram_approvals"

    id = Column(String, primary_key=True)
    project_id = Column(String, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True)
    action_type = Column(String, nullable=False)  # DEPLOY, PUBLISH_POST, RUN_PIPELINE, KILL_PROJECT
    action_payload = Column(JSON, nullable=False)
    status = Column(String, nullable=False, default="PENDING")  # PENDING, APPROVED, REJECTED, EXPIRED
    telegram_message_id = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    resolved_at = Column(DateTime, nullable=True)
