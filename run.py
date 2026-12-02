"""Start the Expense Logger on your computer:  python3 run.py
Then open http://127.0.0.1:8000 in your browser. Press Ctrl+C to stop.
Data is saved in expenses.db next to this file, so it's still there after a restart."""
import os
from wsgiref.simple_server import make_server

from app.web import App

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    app = App(os.path.join(here, "expenses.db"))
    port = int(os.environ.get("PORT", "8000"))
    with make_server("127.0.0.1", port, app) as server:
        print(f"Expense Logger running at http://127.0.0.1:{port}  (Ctrl+C to stop)")
        server.serve_forever()
