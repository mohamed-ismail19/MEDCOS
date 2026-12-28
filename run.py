"""Start MEDOCS:  python run.py   ->  http://127.0.0.1:8000

Auto-reload is off by default (it can restart in a loop when the project sits in a OneDrive folder).
For development use:  python run.py --reload
On a hosting service the PORT variable is set, and the app then listens on all interfaces.
"""
import os
import sys

import uvicorn

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    host = "0.0.0.0" if os.getenv("PORT") else "127.0.0.1"
    if "--reload" in sys.argv:
        uvicorn.run("backend.main:app", host=host, port=port, reload=True, reload_dirs=["backend", "frontend"])
    else:
        uvicorn.run("backend.main:app", host=host, port=port)
