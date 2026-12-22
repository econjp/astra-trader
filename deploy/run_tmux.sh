#!/usr/bin/env bash
# AstraTrader Background Runner using tmux on Halava
tmux has-session -t astra 2>/dev/null
if [ $? -eq 0 ]; then
    echo "AstraTrader is ALREADY running in tmux session 'astra'!"
    echo "Attach to live terminal with: tmux attach -t astra"
else
    tmux new-session -d -s astra "cd ~/AstraTrader && export PYTHONPATH=~/ && ./venv/bin/python3 -m AstraTrader.core.daemon"
    echo "AstraTrader successfully started in background tmux session 'astra'!"
    echo "Attach to live terminal with: tmux attach -t astra"
    echo "Detach from terminal anytime: Press Ctrl+B, then D"
fi
