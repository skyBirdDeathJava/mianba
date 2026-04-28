print("Step 1: Importing fastapi...")
from fastapi import FastAPI
print("OK")

print("\nStep 2: Importing database...")
from database import init_db
print("OK")

print("\nStep 3: Initializing database...")
init_db()
print("OK")

print("\nStep 4: Importing routers...")
from routers import auth
print("  auth OK")
from routers import user
print("  user OK")
from routers import interview
print("  interview OK")
from routers import favorite
print("  favorite OK")
from routers import history
print("  history OK")
from routers import payment
print("  payment OK")
from routers import sign
print("  sign OK")
from routers import exchange
print("  exchange OK")
from routers import mock
print("  mock OK")
from routers import feedback
print("  feedback OK")
from routers import quiz
print("  quiz OK")
from routers import tts
print("  tts OK")
print("All routers OK")

print("\nAll imports successful!")
