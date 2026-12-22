#!/usr/bin/env bash
# ==============================================================================
# AstraTrader Server Installer (Ubuntu / Debian / Linux)
# Installs Python virtual environment, dependencies, and systemd service
# ==============================================================================

set -e

echo "=== [1/4] Installing system dependencies ==="
sudo apt-get update
sudo apt-get install -y python3 python3-pip python3-venv git curl

echo "=== [2/4] Setting up Python virtual environment ==="
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." && pwd )"
cd "$SCRIPT_DIR"

if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "Virtualenv created at $SCRIPT_DIR/venv"
fi

source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

if [ ! -f "config/.env" ]; then
    echo "Copying config/.env.example to config/.env..."
    cp config/.env.example config/.env
    echo "PLEASE EDIT config/.env WITH YOUR API KEYS!"
fi

echo "=== [3/4] Configuring systemd service ==="
CURRENT_USER=$(whoami)
SERVICE_FILE="/etc/systemd/system/astra-trader.service"

sudo cp deploy/astra-trader.service "$SERVICE_FILE"
# Replace 'ubuntu' with actual username and directory
sudo sed -i "s|/home/ubuntu/AstraTrader|$SCRIPT_DIR|g" "$SERVICE_FILE"
sudo sed -i "s|User=ubuntu|User=$CURRENT_USER|g" "$SERVICE_FILE"

sudo systemctl daemon-reload
sudo systemctl enable astra-trader.service

echo "=== [4/4] AstraTrader Installation Complete! ==="
echo ""
echo "To start the daemon now, run:"
echo "  sudo systemctl start astra-trader"
echo ""
echo "To view live logs in real time, run:"
echo "  journalctl -u astra-trader -f"
echo ""
