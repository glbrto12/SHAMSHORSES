#!/usr/bin/env sh
cd "$(dirname "$0")" || exit 1
printf '%s\n' 'Website: http://127.0.0.1:8000' 'Admin: http://127.0.0.1:8000/admin'
exec python3 server.py
