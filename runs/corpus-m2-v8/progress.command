#!/bin/zsh
cd -- "${0:A:h}/../.." || exit 1
exec /usr/local/bin/python3 -B runs/corpus-m2-v8/run_batch.py watch
