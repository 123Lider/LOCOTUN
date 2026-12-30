
import uvicorn

from backend.config import APP_HOST, APP_PORT

if __name__ == "__main__":
    print("=" * 45)
    print("          LOCOTUN CONTROL SERVER")
    print("=" * 45)
    print(f"Local URL: http://localhost:{APP_PORT} (or http://127.0.0.1:{APP_PORT})")
    print("Press CTRL+C to stop the server.")
    print("=" * 45)

    uvicorn.run(
        "backend.app:app",
        host=APP_HOST,
        port=APP_PORT,
        reload=False
    )
