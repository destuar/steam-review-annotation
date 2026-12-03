#!/bin/zsh
cd -- "${0:A:h}/../.." || exit 1
umask 077
mkdir -p .local/corpus-m2-v8
exec /usr/bin/caffeinate -i /usr/local/bin/python3 -B -u runs/corpus-m2-v8/run_batch.py run >>.local/corpus-m2-v8/worker.log 2>&1
