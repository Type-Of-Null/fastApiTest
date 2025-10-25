from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

import models
import schemas
from database import Base, engine, get_db

# Lifespan менеджер
def create_lifespan():
    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI):
        print(f"🚀 Starting {fastapi_app.title}")
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        yield
        print("🛑 Shutting down...")
        await engine.dispose()
    return lifespan

app = FastAPI(title="My App", lifespan=create_lifespan())


# Тестовые эндпоинты с ORM
@app.get("/")
async def root():
    return {"message": "PostgreSQL Test API with ORM is running!"}


# 1. Проверка подключения к БД через ORM
@app.get("/test-db-connection")
async def test_db_connection(db: AsyncSession = Depends(get_db)):
    try:
        # Используем ORM вместо сырого SQL
        result = await db.execute(select(1))
        test_value = result.scalar()

        return {
            "status": "success",
            "message": "✅ Database connection successful via ORM",
            "test_value": test_value,
        }
    except Exception as e:
        return {
            "status": "error",
            "message": f"❌ Database connection failed: {str(e)}",
        }


# 2. Создание пользователя через ORM
@app.post("/users/", response_model=schemas.UserResponse)
async def create_user(user: schemas.UserCreate, db: AsyncSession = Depends(get_db)):
    try:
        # Проверяем существование пользователя через ORM
        existing_user = await db.execute(
            select(models.User).where(models.User.email == user.email)
        )
        if existing_user.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="Email already registered")

        # Создаем нового пользователя через ORM
        db_user = models.User(**user.model_dump())
        db.add(db_user)
        await db.commit()
        await db.refresh(db_user)

        return db_user
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Error creating user: {str(e)}")


# 3. Получение всех пользователей через ORM
@app.get("/users/", response_model=list[schemas.UserResponse])
async def get_users(db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(models.User))
        users = result.scalars().all()
        return users
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching users: {str(e)}")


# 4. Получение пользователя по ID через ORM
@app.get("/users/{user_id}", response_model=schemas.UserResponse)
async def get_user(user_id: int, db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(models.User).where(models.User.id == user_id))
        user = result.scalar_one_or_none()

        if user is None:
            raise HTTPException(status_code=404, detail="User not found")

        return user
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error fetching user: {str(e)}")


# 5. Информация о БД через ORM
@app.get("/db-info/")
async def get_db_info(db: AsyncSession = Depends(get_db)):
    try:
        # Получаем количество пользователей через ORM
        result = await db.execute(select(models.User))
        user_count = len(result.scalars().all())

        # Получаем метаинформацию через ORM
        tables = list(Base.metadata.tables.keys())

        return {
            "status": "success",
            "database_info": {
                "tables": tables,
                "user_count": user_count,
                "orm_used": True,
            },
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error getting DB info: {str(e)}")


# 6. Обновление пользователя через ORM
@app.put("/users/{user_id}", response_model=schemas.UserResponse)
async def update_user(
    user_id: int, user_update: schemas.UserCreate, db: AsyncSession = Depends(get_db)
):
    try:
        # Находим пользователя
        result = await db.execute(select(models.User).where(models.User.id == user_id))
        db_user = result.scalar_one_or_none()

        if db_user is None:
            raise HTTPException(status_code=404, detail="User not found")

        # Обновляем данные
        for field, value in user_update.model_dump().items():
            setattr(db_user, field, value)

        await db.commit()
        await db.refresh(db_user)

        return db_user
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Error updating user: {str(e)}")


# 7. Удаление пользователя через ORM
@app.delete("/users/{user_id}")
async def delete_user(user_id: int, db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(select(models.User).where(models.User.id == user_id))
        db_user = result.scalar_one_or_none()

        if db_user is None:
            raise HTTPException(status_code=404, detail="User not found")

        await db.delete(db_user)
        await db.commit()

        return {"message": "User deleted successfully"}
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Error deleting user: {str(e)}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
