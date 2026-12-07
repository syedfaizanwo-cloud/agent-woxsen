"""Launch localhost with fresh, process-only demo credentials."""
import os
import secrets
import uvicorn

if __name__ == "__main__":
    print("Local demo tokens for Swagger's Authorize button. Keep this terminal private.")
    for name in ("email", "finance", "database", "operator"):
        token = secrets.token_urlsafe(32)
        os.environ["AGENTLOCK_" + name.upper() + "_TOKEN"] = token
        print(f"{name}: {token}")
    uvicorn.run("app:app", host="127.0.0.1", port=8000)
