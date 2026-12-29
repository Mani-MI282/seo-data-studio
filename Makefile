.PHONY: install install-dev test lint api studio health

install:
	pip install -r requirements.txt

install-dev:
	pip install -r requirements-dev.txt

test:
	python -m pytest tests/ -q

lint:
	ruff check api cli.py domain services || true

api:
	uvicorn api.main:app --host 0.0.0.0 --port 8000

studio:
	streamlit run app.py --server.address 0.0.0.0 --server.port 8502

health:
	python cli.py health
