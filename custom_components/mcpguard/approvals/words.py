"""Two-word connection codes from a fixed 256-word list (plan §7.6): 65,536 combinations."""

from __future__ import annotations

import secrets

WORDS: tuple[str, ...] = tuple(
    """
    acorn adder agate alder alpine amber anchor anise apple apricot arbor arch arctic arrow
    aspen aster atlas aurora autumn avocado axle badger bagel bamboo banjo barley basil beacon
    beaver beech berry birch bison blossom bluebell bonsai boulder bramble breeze brook buckle
    bunny butter cabin cactus camel canal candle canoe canyon caramel cardinal carrot cashew
    castle cedar cello chalk cherry chestnut cider cinder citrus clay cliff clover cobalt cocoa
    comet compass copper coral cotton cougar crane crater cricket crystal cumin cypress daisy
    dandelion delta denim desert dingo dolphin dove drum dune eagle echo eclipse elder elm ember
    emerald falcon feather fennel fern ferry fig finch fjord flame flint flute forest fossil fox
    frost galaxy garnet gazelle gecko geyser ginger glacier glade granite grape gravel grove
    gull harbor harp hazel heath hedge heron hickory honey horizon husky iceberg indigo iris
    island ivory jade jasmine jasper jungle juniper kale kayak kelp kestrel kettle kiwi koala
    lagoon lake lantern larch lark lava lemon lilac lily lime linen lotus lynx magnet mango
    maple marble marsh meadow melon mesa meteor mint mist moose moss nectar nickel nutmeg oak
    oasis ocean olive onyx opal orbit orchid osprey otter owl oyster paddle panda papaya parsley
    peach pebble pelican pepper pine pistachio planet plum polar pony poppy prairie puffin
    pumpkin quartz quill quince rabbit radish raven reef ribbon river robin rocket rose ruby
    saffron sage salmon sapphire satin sequoia shell sierra silver slate sparrow spruce squid
    starling stream summit sunrise swan thistle thunder tiger timber topaz tulip tundra turtle
    valley velvet violet walnut walrus willow
    """.split()
)

if len(WORDS) != 256 or len(set(WORDS)) != 256:
    raise RuntimeError(f"the word list must contain 256 unique words, got {len(WORDS)}/{len(set(WORDS))}")
if not all(word.isascii() and word.isalpha() and word.islower() for word in WORDS):
    raise RuntimeError("every word list entry must be lowercase ASCII letters")


def code_words() -> str:
    return f"{secrets.choice(WORDS)} {secrets.choice(WORDS)}"
