#!/bin/sh
# Run the Linq webhook service locally (default port 8081 so it does
# not clash with the web demo on 8080).
#   LINQ_API_KEY=... PORT=8081 ./run.sh
# Without LINQ_API_KEY the server still starts (health + info work),
# but replies fail until the key is set.
set -e
cd "$(dirname "$0")"
PORT="${PORT:-8081}"
exec python3 server.py
