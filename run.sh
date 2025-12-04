#!/bin/bash
# Homebase - Start frontend and backend servers

cd "$(dirname "$0")"

# Kill any existing processes on our ports
lsof -ti:8000 | xargs kill -9 2>/dev/null
lsof -ti:3000 | xargs kill -9 2>/dev/null

echo "Starting Homebase..."
echo "  Backend:  http://localhost:8000"
echo "  Frontend: http://localhost:3000"
echo ""

# Start backend
cd backend && uvicorn server:app --reload --port 8000 &
BACKEND_PID=$!

# Start frontend
cd ../frontend && python3 -m http.server 3000 &
FRONTEND_PID=$!

# Open browser
sleep 1
open http://localhost:3000

# Handle shutdown
trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT TERM

echo "Press Ctrl+C to stop"
wait
