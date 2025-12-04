#!/bin/bash
# Render build script

set -e

# Install dependencies
pip install -r requirements.txt

# Create data directory if it doesn't exist
mkdir -p data

# Initialize database
python -c "from backend.db import get_db; db = get_db('data/data.db'); print('Database initialized')"

echo "Build complete"
