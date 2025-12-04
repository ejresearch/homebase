# =============================================================================
# AI-Kit Makefile
# Common commands for development, testing, and deployment
# =============================================================================

.PHONY: help install dev run build up down logs clean test deploy

# Default target
help:
	@echo "AI-Kit - Available commands:"
	@echo ""
	@echo "  make install    Install Python dependencies"
	@echo "  make dev        Start development server (with hot reload)"
	@echo "  make run        Start production server"
	@echo ""
	@echo "  make build      Build Docker image"
	@echo "  make up         Start with Docker Compose"
	@echo "  make down       Stop Docker Compose"
	@echo "  make logs       View Docker logs"
	@echo ""
	@echo "  make test       Run tests"
	@echo "  make clean      Remove generated files"
	@echo ""
	@echo "  make deploy-fly      Deploy to Fly.io"
	@echo "  make deploy-railway  Deploy to Railway"
	@echo ""

# =============================================================================
# Local Development
# =============================================================================

# Install dependencies
install:
	pip install -r requirements.txt

# Development server with hot reload
dev:
	uvicorn backend.server:app --reload --host 0.0.0.0 --port 8000

# Production server
run:
	uvicorn backend.server:app --host 0.0.0.0 --port 8000

# Initialize database
init-db:
	sqlite3 data.db < schema.sql

# =============================================================================
# Docker
# =============================================================================

# Build Docker image
build:
	docker build -t ai-kit .

# Start with Docker Compose
up:
	docker-compose up -d

# Start with frontend
up-full:
	docker-compose --profile frontend up -d

# Stop Docker Compose
down:
	docker-compose down

# View logs
logs:
	docker-compose logs -f

# Rebuild and restart
rebuild:
	docker-compose down
	docker-compose build
	docker-compose up -d

# =============================================================================
# Testing
# =============================================================================

# Run tests
test:
	pytest tests/ -v

# Run tests with coverage
test-cov:
	pytest tests/ -v --cov=backend --cov-report=html

# Type checking
typecheck:
	mypy backend/

# Linting
lint:
	ruff check backend/
	ruff format --check backend/

# Format code
format:
	ruff format backend/

# =============================================================================
# Cleanup
# =============================================================================

# Remove generated files
clean:
	rm -rf __pycache__ .pytest_cache .coverage htmlcov
	rm -rf backend/__pycache__ backend/**/__pycache__
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete

# Remove database (careful!)
clean-db:
	rm -f data.db

# Full clean (including Docker)
clean-all: clean
	docker-compose down -v --rmi local

# =============================================================================
# Deployment
# =============================================================================

# Deploy to Fly.io
deploy-fly:
	fly deploy

# Deploy to Railway
deploy-railway:
	railway up

# =============================================================================
# Utilities
# =============================================================================

# Open interactive Python shell with app context
shell:
	python -c "from backend.db import get_db; db = get_db(); print('Database loaded as: db')" -i

# Export all data as JSON
export:
	@python -c "from backend.db import get_db; import json; db = get_db(); \
		data = {'memories': db.memories.list(limit=1000), \
		        'documents': db.documents.list(limit=1000), \
		        'conversations': db.conversations.list(limit=1000)}; \
		print(json.dumps(data, indent=2, default=str))"

# Show database stats
stats:
	@python -c "from backend.db import get_db; db = get_db(); \
		print(f'Memories: {db.memories.count()}'); \
		print(f'Documents: {db.documents.count()}'); \
		print(f'Conversations: {db.conversations.count()}')"
