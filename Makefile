.PHONY: install backend frontend test build docker

install:
	cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
	cd frontend && npm install

backend:
	cd backend && python manage.py runserver

frontend:
	cd frontend && npm run dev

test:
	cd backend && python -m unittest discover -s routing/tests -t . -v

build:
	cd frontend && npm run build

docker:
	docker compose up --build
