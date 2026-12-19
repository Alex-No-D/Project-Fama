from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

"""Настраивание подключения к SQLite и управление сессиями"""
engine = create_engine( "sqlite:///./fama.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()
def get_db():               # Cессия на запрос
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()