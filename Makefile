.PHONY: install install-dev test lint api studio health

install:
	pip install -r requirements.txt

install-dev:
	pip install -r requirements-dev.txt

test:
	python -m pytest tests/ -q

# Advisory: prints ruff findings but does not fail (style debt; see CI).
lint:
	ruff check api cli.py domain services --ignore E501 --exit-zero

api:
	uvicorn api.main:app --host 0.0.0.0 --port 8000

studio:
	streamlit run app.py --server.address 0.0.0.0 --server.port 8502

health:
	python cli.py health
