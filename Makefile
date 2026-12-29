.PHONY: help install up down dev test infra deploy

help:
	@echo "make install  - Install API dependencies"
	@echo "make up       - Start local Postgres, Redis, Qdrant and Neo4j (Docker)"
	@echo "make down     - Stop them"
	@echo "make dev      - Run the FastAPI server locally with hot reload"
	@echo "make test     - Run the retrieval tests (stand-in clients, needs only pytest)"
	@echo "make infra    - Apply the AWS Terraform (creates billable resources)"
	@echo "make deploy   - Apply the Kubernetes manifests to the current cluster (K3s on the EC2 host)"

install:
	pip install -r rag-core/services/api/requirements.txt

up:
	docker compose up -d

down:
	docker compose down

dev:
	cd rag-core && uvicorn services.api.main:app --reload --host 0.0.0.0 --port 8000 --env-file ../.env

test:
	cd rag-core && python -m pytest -q services/api/tests

infra:
	cd rag-core/infra/terraform && terraform init && terraform apply

deploy:
	kubectl apply -f rag-core/deploy/k8s/
