.PHONY: data test run-api run-app up report
data:     ; python -m tidemark.pipeline
test:     ; pytest -q
run-api:  ; TIDEMARK_ENV=dev uvicorn api.main:app --reload
run-app:  ; streamlit run app/streamlit_app.py
report:   ; python -m tidemark.report
up:       ; docker compose up --build
