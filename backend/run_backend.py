from __future__ import annotations

from pathlib import Path
import traceback

import uvicorn


LOG = Path(__file__).with_name("backend_start.err.log")


if __name__ == "__main__":
    try:
        uvicorn.run("app.main:app", host="127.0.0.1", port=8000, log_config=None)
    except Exception:
        LOG.write_text(traceback.format_exc(), encoding="utf-8")
        raise
