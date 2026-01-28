import asyncio
from server.database import get_session, init_db, engine
from models.user import User
from sqlalchemy import select

async def fix_admin_user():
    print("Fixing admin user keywords...")
    from sqlalchemy.orm import sessionmaker
    from sqlmodel.ext.asyncio.session import AsyncSession
    
    async_session = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session() as session:
        statement = select(User).where(User.email == "admin@example.com")
        result = await session.exec(statement)
        user = result.first() # SQLModel exec returns ScalarResult usually, but let's be explicit if needed
        # Actually, let's look at the error. It was a Row.
        # So replace with:
        result = await session.exec(statement)
        user = result.first()
        if user and not isinstance(user, User):
             # Try getting from row
             user = user[0]
        
        if user:
            print(f"Found user. Current keywords: {user.keywords}")
            # Fix keywords to be a proper list of strings
            user.keywords = ["server", "storage", "network"]
            session.add(user)
            await session.commit()
            await session.refresh(user)
            print(f"Updated user. New keywords: {user.keywords}")
        else:
            print("User not found (unexpected).")

if __name__ == "__main__":
    asyncio.run(fix_admin_user())
