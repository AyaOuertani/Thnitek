"""Thnitek brand identity for every figure: one place for all colours."""
import matplotlib as mpl
from cycler import cycler

# Official brand colours
DEEP_NAVY = "#0B1B3B"
CREAM_IVORY = "#F7F3E9"
TERRACOTTA_RED = "#D6452F"

# Supporting tones derived from the brand
SLATE_TEXT = "#5B6475"          # secondary text and axes: 5.4:1 contrast on ivory
GRID_LINE = "#E3DCCB"           # recessive grid lines
BACKGROUND_STREETS = "#C8C0AE"  # street network behind a route: deliberately faint

# Categorical chart colours, in fixed order: brand blue, terracotta, teal, ochre.
# Checked with the dataviz palette validator on the ivory surface: all pairs stay
# distinguishable for colour-blind readers. Navy itself is kept for text: it is too
# dark to sit beside the other series. Ochre is below 3:1 on ivory, so charts using
# it always carry direct labels or a printed table.
BRAND_SERIES = ["#3B5B98", TERRACOTTA_RED, "#009A85", "#D19A1F"]


#Make every matplotlib figure use the brand surface, inks and series colours
def apply_brand_style():
    mpl.rcParams.update({
        "figure.facecolor": CREAM_IVORY,
        "axes.facecolor": CREAM_IVORY,
        "savefig.facecolor": CREAM_IVORY,
        "text.color": DEEP_NAVY,
        "axes.titlecolor": DEEP_NAVY,
        "axes.labelcolor": SLATE_TEXT,
        "axes.edgecolor": SLATE_TEXT,
        "xtick.color": SLATE_TEXT,
        "ytick.color": SLATE_TEXT,
        "grid.color": GRID_LINE,
        "axes.prop_cycle": cycler(color=BRAND_SERIES),
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": False,
    })
