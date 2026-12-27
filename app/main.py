import os
from datetime import datetime, timedelta, timezone
from secrets import compare_digest

import jwt
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from database import History, get_session
from model import THRESHOLD, predict
from schemas import Health, Info, Label, Prediction, Token, TypingSample

app = FastAPI(
    title="Детекция автоматизированного ввода",
    description="Для доступа к истории нажмите Authorize и введите admin и пароль из .env.",
)
oauth2 = OAuth2PasswordBearer(tokenUrl="login")
SECRET = os.environ["JWT_SECRET"]
PASSWORD = os.environ["ADMIN_PASSWORD"]
if len(SECRET) < 32:
    raise ValueError("JWT_SECRET должен содержать минимум 32 символа")


@app.get("/info", summary="О сервисе")
def info() -> Info:
    return Info(
        description="Оцениваем вероятность автоматизации по времени нажатий клавиш",
        model="Логистическая регрессия на 10 признаках LSIA",
        threshold=THRESHOLD,
    )


@app.get("/health", summary="Проверить доступность базы")
def health(db: Session = Depends(get_session)) -> Health:
    try:
        db.execute(select(History.id).limit(1))
    except SQLAlchemyError:
        raise HTTPException(503, "База данных недоступна")
    return Health(status="ok")


@app.post("/forward", status_code=201, response_model=Prediction, summary="Получить прогноз")
def forward(sample: TypingSample, db: Session = Depends(get_session)):
    """Для N нажатий передайте N длительностей HT и N - 1 интервалов FT в миллисекундах."""
    probability = predict(sample)
    label = "bot" if probability >= THRESHOLD else "human"
    result = History(probability=probability, label=label)
    db.add(result)
    db.commit()
    db.refresh(result)
    return result


@app.post("/login", summary="Получить JWT на 30 минут")
def login(form: OAuth2PasswordRequestForm = Depends()) -> Token:
    if form.username != "admin" or not compare_digest(form.password.encode(), PASSWORD.encode()):
        raise HTTPException(401, "Неверный логин или пароль")

    expires = datetime.now(timezone.utc) + timedelta(minutes=30)
    token = jwt.encode({"sub": form.username, "exp": expires}, SECRET, algorithm="HS256")
    return Token(access_token=token)


def check_token(token: str = Depends(oauth2)):
    try:
        jwt.decode(
            token, SECRET, algorithms=["HS256"], subject="admin",
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Недействительный токен", headers={"WWW-Authenticate": "Bearer"})


@app.get("/history", response_model=list[Prediction], dependencies=[Depends(check_token)])
def history(
    label: Label | None = None,
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_session),
):
    """Последние прогнозы с фильтром по классу."""
    query = select(History).order_by(History.id.desc())
    if label is not None:
        query = query.where(History.label == label)
    return db.scalars(query.limit(limit).offset(offset)).all()


@app.delete("/history/{record_id}", status_code=204, dependencies=[Depends(check_token)])
def delete_prediction(record_id: int, db: Session = Depends(get_session)):
    """Удалить прогноз по номеру."""
    record = db.get(History, record_id)
    if record is None:
        raise HTTPException(404, "Запись не найдена")
    db.delete(record)
    db.commit()
