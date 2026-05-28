import os
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

load_dotenv()   # ищет .env в текущей рабочей директории

# Берём строку подключения из переменной окружения или используем локальный SQLite для отладки
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./chat.db")

# Для PostgreSQL необходимо указать sslmode, если он не прописан в URL (Neon добавляет автоматически)
engine = create_engine(DATABASE_URL)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()