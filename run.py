"""Start the RAG API server and dashboard.

Usage (Windows):
    venv\\Scripts\\python.exe run.py

Usage (macOS / Linux):
    venv/bin/python run.py

Then open http://127.0.0.1:8000 in your browser.
"""
import uvicorn


def main():
    print("Starting RAG server at http://127.0.0.1:8000")
    print("Open that URL in your browser. Press Ctrl+C to stop.")
    uvicorn.run("api.main:app", host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
