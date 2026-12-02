#!/bin/zsh
cd -- "${0:A:h}/../.." || exit 1
exec /usr/local/bin/python3 -B runs/corpus-v9/corpus.py watch
