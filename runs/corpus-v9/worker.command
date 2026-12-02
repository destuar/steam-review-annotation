#!/bin/zsh
cd -- "${0:A:h}/../.." || exit 1
umask 077
mkdir -p .local/corpus-v9
# Keep short local sleeps from interrupting downloads. Remote batches continue when the Mac is offline.
exec /usr/bin/caffeinate -i /usr/local/bin/python3 -u -B runs/corpus-v9/corpus.py run >>.local/corpus-v9/worker.log 2>&1
