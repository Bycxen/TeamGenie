#!/usr/bin/env bash
# Exit on error
set -o errexit

echo "🔥 Installing uv..."
curl -LsSf https://astral.sh/uv/install.sh | sh

echo "📦 Syncing dependencies with uv..."
# Make sure the installed uv binary is accessible
$HOME/.local/bin/uv sync

echo "✅ Build completed successfully."
