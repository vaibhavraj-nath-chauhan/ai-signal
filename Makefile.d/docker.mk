# ── Docker & Ollama ────────────────────────────────────────────────────────────
#
# Two modes:
#   LM Studio on host  →  make docker-run          (set LM_STUDIO_URL=http://host.docker.internal:1234/v1 in .env)
#   Fully containerised →  make docker-ollama-up    (set LM_STUDIO_URL=http://ollama:11434/v1 in .env)

.PHONY: docker-build
docker-build: ## Build the app Docker image
	docker compose build

.PHONY: docker-run
docker-run: ## Run the pipeline in Docker (LM Studio on host)
	docker compose run --rm app

.PHONY: docker-run-dry
docker-run-dry: ## Dry-run the pipeline in Docker (no email sent)
	docker compose run --rm app --dry-run

.PHONY: docker-ollama-up
docker-ollama-up: ## Start the Ollama container (fully containerised LLM backend)
	docker compose --profile ollama up -d ollama
	@echo "  Ollama started. Pull a model: make ollama-pull MODEL=gemma3:4b"

.PHONY: docker-ollama-down
docker-ollama-down: ## Stop the Ollama container
	docker compose --profile ollama down

.PHONY: ollama-pull
ollama-pull: ## Pull an Ollama model (usage: make ollama-pull MODEL=gemma3:4b)
	docker exec -it ollama ollama pull $(MODEL)

.PHONY: ollama-run
ollama-run: ## Run the full pipeline using the Ollama container as LLM backend
	LM_STUDIO_URL=http://ollama:11434/v1 docker compose --profile ollama run --rm app
