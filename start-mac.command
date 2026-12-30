#!/bin/bash
# Double-click to start the paper trading kit. Close the window to stop it.
cd "$(dirname "$0")" || exit 1
for py in python3 python3.14 python3.13 python3.12 python3.11 python3.10 /usr/local/bin/python3 /opt/homebrew/bin/python3; do
  if "$py" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
    exec "$py" -m tradedesk kit "$@"
  fi
done
echo "The kit needs Python 3.10 or newer. Get it from https://www.python.org/downloads/ and open this file again."
read -r -p "Press Return to close."
