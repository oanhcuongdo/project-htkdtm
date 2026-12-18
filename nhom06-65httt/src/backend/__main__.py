"""Entry point khoi chay FastAPI Backend Server: py -m src.backend."""

from __future__ import annotations

import argparse

import uvicorn

from .config import BackendConfig


def main() -> None:
    cfg = BackendConfig.from_env()
    parser = argparse.ArgumentParser(
        description="Khoi chay KilnScope FastAPI Backend Server ket noi CSDL va Frontend."
    )
    parser.add_argument("--host", default=cfg.api_host, help="Dia chi host (mac dinh: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=cfg.api_port, help="Cong lang nghe (mac dinh: 8000)")
    parser.add_argument("--reload", action="store_true", help="Tu dong reload khi sua code")
    args = parser.parse_args()

    uvicorn.run(
        "src.backend.app:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()
