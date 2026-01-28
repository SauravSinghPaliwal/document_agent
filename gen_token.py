from jose import jwt
import datetime

SECRET_KEY = "TARGUS_SUPER_SECRET"
ALGORITHM = "HS256"

# Create a token valid for 1 day
expire = datetime.datetime.utcnow() + datetime.timedelta(days=1)
payload = {
    "sub": "admin_user",
    "role": "admin",
    "email": "admin@example.com",
    "exp": expire
}

token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
print(f"Generated Token:\n{token}")
