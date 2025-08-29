# FastAPI Backend Setup (`fastapi_server`)

## 1. Create a Folder
- In VS Code, make a new folder called `fastapi_server`.
- Inside `fastapi_server`, create a folder named `src`.

## 2. Add Your Main App File
- Inside `source`, create a file named `main.py`. 

## 3. Create a Python Virtual Environment
- In VS Code terminal, inside `fastapi_server`:
    - python -m venv .venv
- Activate your environment:
    - .venv\Scripts\activate

## 5. Add and Install Dependencies
- Create a `requirements.txt` in `fastapi_server`
    - fastapi
    - uvicorn
- In the terminal:
    - pip install -r requirements.txt

## 6. Start the FastAPI Server
- In the terminal, inside `fastapi_server` (with venv active):
    - uvicorn src.main:app --reload
    - API runs at `http://localhost:8000`

## 7. Test the Endpoint
- Clicking the React frontend button will trigger `POST /hello` and print "hello world" in the backend terminal.

