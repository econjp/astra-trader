#!/usr/bin/env bash
# AstraTrader Stop Script
tmux has-session -t astra 2>/dev/null
if [ $? -eq 0 ]; then
    tmux kill-session -t astra
    echo "AstraTrader background tmux session 'astra' stopped."
else
    echo "AstraTrader is not currently running."
fi
