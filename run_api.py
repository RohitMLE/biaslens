"""
Start the HR Bias Detection API.

Usage:
    .venv/bin/python run_api.py              # default: localhost:8000
    .venv/bin/python run_api.py --port 9000  # custom port
    .venv/bin/python run_api.py --reload     # dev mode with hot reload
"""

import argparse
import uvicorn

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host",   default="0.0.0.0")
    parser.add_argument("--port",   default=8000, type=int)
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()

    print(f"\n{'='*50}")
    print(f"  HR Bias Detection API")
    print(f"  http://{args.host}:{args.port}")
    print(f"  Swagger UI → http://localhost:{args.port}/docs")
    print(f"{'='*50}\n")

    uvicorn.run(
        "src.api.main:app",
        host    = args.host,
        port    = args.port,
        reload  = args.reload,
        log_level = "info",
    )
