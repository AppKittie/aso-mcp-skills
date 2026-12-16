#!/bin/zsh -f
cd -- "${0:A:h}/.." || exit 1
exec /usr/bin/env python3 -m scripts.prepare_chatgpt_release
