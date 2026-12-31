# database/models.py
"""
ORM models = your database schema, written as Python classes.
This is the single agreed "contract" for table/column names --
nobody should rename a column here without telling the team.
"""

from sqlalchemy import (
    Column, Integer, String, Text, Float, DateTime, ForeignKey
)
from sqlalchemy.orm import relationship
from datetime import datetime

from database.db import Base

# IMPORTANT: Use Text for now - the database already has LONGTEXT
# This avoids the import error


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    password_hash = Column(String(128), nullable=False)
    name = Column(String(128))
    email = Column(String(128))
    created_at = Column(DateTime, default=datetime.utcnow)

    textbooks = relationship("Textbook", back_populates="owner")
    quiz_results = relationship("QuizResult", back_populates="user")
    rl_table = relationship("RLQTable", back_populates="user", uselist=False)


class Textbook(Base):
    __tablename__ = "textbooks"

    id = Column(Integer, primary_key=True)
    filename = Column(String(256))
    full_text = Column(Text)  # Using Text - database already has LONGTEXT
    uploaded_by = Column(Integer, ForeignKey("users.id"))
    uploaded_at = Column(DateTime, default=datetime.utcnow)

    owner = relationship("User", back_populates="textbooks")
    topics = relationship("Topic", back_populates="textbook", cascade="all, delete-orphan")


class Topic(Base):
    __tablename__ = "topics"

    id = Column(Integer, primary_key=True)
    textbook_id = Column(Integer, ForeignKey("textbooks.id"))
    title = Column(String(256))
    content_preview = Column(Text)  # Using Text - database already has LONGTEXT

    textbook = relationship("Textbook", back_populates="topics")


class QuizResult(Base):
    __tablename__ = "quiz_results"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    topic = Column(String(256))
    difficulty = Column(String(32))
    score = Column(Float)          # percentage 0-100
    timestamp = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="quiz_results")


class RLQTable(Base):
    __tablename__ = "rl_qtables"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True)
    qtable_json = Column(Text)  # Using Text - database already has LONGTEXT
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="rl_table")
    

class SavedExplanation(Base):
    __tablename__ = "saved_explanations"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    topic = Column(String(256), nullable=False)
    difficulty = Column(String(32), nullable=False)
    explanation = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
