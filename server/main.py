from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect, status, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from .database import SessionLocal, engine, Base
from .models import User, Message
from .schemas import UserCreate, UserLogin
from .auth import get_password_hash, verify_password, create_access_token, decode_access_token
from .ws_manager import manager
import os

# Создаём таблицы
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Online Chat")

# Путь к папке client относительно server/
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CLIENT_DIR = os.path.join(BASE_DIR, "..", "client")

def read_html(filename: str) -> str:
    file_path = os.path.join(CLIENT_DIR, filename)
    with open(file_path, encoding="utf-8") as f:
        return f.read()

# Зависимость для получения сессии БД
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ---------- REST: Регистрация и вход ----------
@app.post("/register", response_model=dict)
def register(user: UserCreate, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.username == user.username).first()
    if db_user:
        raise HTTPException(status_code=400, detail="Пользователь уже существует")
    hashed = get_password_hash(user.password)
    new_user = User(username=user.username, hashed_password=hashed)
    db.add(new_user)
    db.commit()
    return {"message": "Регистрация успешна"}

@app.post("/token", response_model=dict)
def login(user: UserLogin, db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.username == user.username).first()
    if not db_user or not verify_password(user.password, db_user.hashed_password):
        raise HTTPException(status_code=400, detail="Неверный логин или пароль")
    access_token = create_access_token(data={"sub": db_user.username})
    return {"access_token": access_token, "token_type": "bearer"}

# ---------- HTML страницы ----------
@app.get("/", response_class=RedirectResponse)
async def root():
    return RedirectResponse(url="/login")

@app.get("/login")
async def login_page():
    return HTMLResponse(content=read_html("login.html"))

@app.get("/chat")
async def chat_page():
    return HTMLResponse(content=read_html("chat.html"))

# ---------- WebSocket чата ----------
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str = ""):
    try:
        token_data = decode_access_token(token)
        username = token_data["username"]
    except HTTPException:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await manager.connect(websocket, username)

    # Отправляем историю только что подключившемуся клиенту
    db = SessionLocal()
    try:
        # messages = db.query(Message).order_by(Message.timestamp.asc()).limit(50).all()
        messages = db.query(Message).order_by(Message.timestamp.asc()).all()
        await manager.send_history(websocket, messages)
    finally:
        db.close()

    # После истории рассылаем всем системное сообщение о входе
    await manager.broadcast_system(f"{username} присоединился")

    try:
        while True:
            data = await websocket.receive_json()
            message_text = data.get("text", "").strip()
            if message_text:
                db = SessionLocal()
                try:
                    new_message = Message(username=username, text=message_text)
                    db.add(new_message)
                    db.commit()
                except Exception:
                    db.rollback()
                finally:
                    db.close()
                await manager.broadcast_message(username, message_text)
    except WebSocketDisconnect:
        manager.disconnect(username)
        await manager.broadcast_system(f"{username} покинул")
    except Exception:
        manager.disconnect(username)
        await manager.broadcast_system(f"{username} покинул")