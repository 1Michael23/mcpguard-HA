"""Two-word pairing codes (spike: 64 words; the real list has 256)."""

from __future__ import annotations

import secrets

WORDS = (
    "amber acorn alpine anchor apple arrow aspen autumn badger basil beacon birch "
    "bison bramble breeze cedar cinder clover comet copper coral cricket crystal "
    "daisy delta dune ember falcon fennel fern fig flint forest frost garnet ginger "
    "glacier harbor hazel heron indigo iris jasper juniper kestrel lagoon lantern "
    "lemon lily lotus maple marble meadow mint moss nectar oak olive orchid otter "
    "pebble pepper"
).split()


def code_words() -> str:
    return f"{secrets.choice(WORDS)} {secrets.choice(WORDS)}"
