from datetime import datetime
from sqlalchemy.orm import relationship
import sqlalchemy as sa
from app.database import Base

"""Определение структуры БД, описание трёх таблиц и их отношений"""
class Lecture(Base):
    __tablename__ = "lectures"
    id = sa.Column(sa.Integer, primary_key=True, index=True)
    title = sa.Column(sa.String(200), nullable=False)
    subject = sa.Column(sa.String(100), nullable=False)
    audio_path = sa.Column(sa.String(500), nullable=True)
    status = sa.Column(sa.String(20), default="created")
    created_at = sa.Column(sa.DateTime, default=datetime.utcnow)

    transcript = relationship("Transcript", back_populates="lecture", uselist=False, cascade="all, delete-orphan")
    summary = relationship("Summary", back_populates="lecture", uselist=False, cascade="all, delete-orphan")

class Transcript(Base):
    __tablename__ = "transcripts"
    id = sa.Column(sa.Integer, primary_key=True, index=True)
    lecture_id = sa.Column(sa.Integer, sa.ForeignKey("lectures.id"), unique=True, nullable=False)
    language = sa.Column(sa.String(10), default="ru")
    duration_sec = sa.Column(sa.Integer, nullable=True)
    segments_json = sa.Column(sa.Text, nullable=False)
    model_used = sa.Column(sa.String(100), nullable=True)
    api_base_url = sa.Column(sa.String(500), nullable=True)
    created_at = sa.Column(sa.DateTime, default=datetime.utcnow)
    lecture = relationship("Lecture", back_populates="transcript")

class Summary(Base):
    __tablename__ = "summaries"
    id = sa.Column(sa.Integer, primary_key=True, index=True)
    lecture_id = sa.Column(sa.Integer, sa.ForeignKey("lectures.id"), unique=True, nullable=False)
    text = sa.Column(sa.Text, nullable=False)
    model_used = sa.Column(sa.String(100), nullable=True)
    api_base_url = sa.Column(sa.String(500), nullable=True)
    created_at = sa.Column(sa.DateTime, default=datetime.utcnow)
    lecture = relationship("Lecture", back_populates="summary")