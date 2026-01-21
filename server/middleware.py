# backend/dependencies.py
from fastapi import Depends, HTTPException, Request, status
from typing import Optional
from jose import JWTError, jwt, ExpiredSignatureError
import os
import time

SECRET_KEY = os.getenv("SECRET_KEY", "TARGUS_SUPER_SECRET")

# Dependency for token verification
async def verify_token(request: Request) -> dict:
    """Dependency to verify JWT token from cookies or Authorization header"""
    token = None
    
    # Check cookies first
    token = request.cookies.get("access_token")
    
    # Check Authorization header if no cookie
    if not token and request.headers.get("Authorization"):
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:]
    
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required"
        )
    
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        print(f"✅ Token verified for user: {payload.get('sub', 'unknown')}")
        return payload
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired"
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Authentication failed: {str(e)}"
        )

# Dependency for getting current user (requires authentication)
async def get_current_user(
    user: dict = Depends(verify_token)
) -> dict:
    """Dependency to get current authenticated user"""
    return user

# Dependency for role-based authorization
def require_role(role: str):
    """Factory function to create role-based dependencies"""
    async def role_dependency(
        current_user: dict = Depends(get_current_user)
    ) -> dict:
        """Dependency to check if user has required role"""
        user_role = current_user.get("role", "user")
        if user_role != role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires {role} role. Current role: {user_role}"
            )
        return current_user
    return role_dependency

# Specific role dependencies
async def require_admin(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """Dependency to require admin role"""
    print(f"🔐 Checking admin access for user: {current_user}")
    if current_user.get("role") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required"
        )
    return current_user

async def require_user(
    current_user: dict = Depends(get_current_user)
) -> dict:
    """Dependency to require at least user role"""
    if current_user.get("role") not in ["user", "admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User access required"
        )
    return current_user

# Dependency for logging
async def log_request(request: Request) -> None:
    """Dependency to log request details"""
    start_time = time.time()
    print(f"🔹 [{request.method}] {request.url.path} - IP: {request.client.host}")
    
    # You can yield to run code after request is processed
    yield
    
    elapsed = time.time() - start_time
    print(f"   ✅ Completed in {elapsed:.2f}s")