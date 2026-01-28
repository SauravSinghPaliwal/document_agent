import asyncio
from server.database import get_session, init_db, engine
from models.user import User
from passlib.context import CryptContext
from sqlalchemy import select

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

async def seed_user():
    await init_db()
    async with engine.begin() as conn:
        from sqlmodel import Session
        session = Session(conn)
        
        # Check if user exists
        stmt = select(User).where(User.email == "admin@example.com")
        result = await conn.execute(stmt)
        user = result.scalars().first()
        
        if not user:
            print("Creating admin user...")
            new_user = User(
                email="admin@example.com",
                name="Admin User",
                role="admin",
                keywords="server,storage,network", # Default keywords
                designation="Administrator",
                password=pwd_context.hash("admin123")
            )
            session.add(new_user)
            # We need to commit using the session or connection properly in async
            # But SQLModel async usage is slightly specific.
            # Let's use the pattern from fastapi_app.py
            
    # Re-doing with correct async session pattern
    from sqlalchemy.orm import sessionmaker
    from sqlmodel.ext.asyncio.session import AsyncSession
    
    async_session = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session() as session:
        statement = select(User).where(User.email == "admin@example.com")
        result = await session.exec(statement)
        user = result.first()
        
        if not user:
            print("Creating admin user...")
            new_user = User(
                email="admin@example.com",
                name="Admin User",
                role="admin",
                keywords="server,storage,network",
                designation="Administrator",
                active=True,
                password=pwd_context.hash("admin123")
            )
            session.add(new_user)
            await session.commit()
            print("Admin user created successfully.")
        else:
            print("Admin user already exists.")

if __name__ == "__main__":
    asyncio.run(seed_user())
