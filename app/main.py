from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from app.database import Base, engine
from app import routes

Base.metadata.create_all(bind=engine)  # Создание таблиц в базе данных
app = FastAPI(title="Fama")  # Создание экзепляра приложения FastAPI'
app.mount("/static", StaticFiles(directory="static"), name="static") # Монтирование папки static/ на URL /static
app.include_router(routes.router) # Подключение всех роутов из routes.py