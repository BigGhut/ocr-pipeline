.PHONY: up down logs test lint clean shell-api shell-gpu nginx-up nginx-down ssl-gen

up:
	docker compose up --build -d

down:
	docker compose down -v

logs:
	docker compose logs -f

test:
	pytest tests/ -v

lint:
	ruff check shared/ services/ tests/

clean:
	docker compose down -v
	docker system prune -f

shell-api:
	docker compose exec api-gateway sh

shell-gpu:
	docker compose exec gpu-worker sh

nginx-up:
	docker compose up -d nginx

nginx-down:
	docker compose stop nginx

ssl-gen:
	@echo "Generate self-signed certificate for development:"
	openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
		-keyout ssl/key.pem -out ssl/cert.pem \
		-subj "/C=RU/ST=Moscow/L=Moscow/O=OCR-Pipeline/CN=localhost"
