"""Bull Tinder: match cows and heifers to AI bulls from ICBF HerdPlus exports."""

from .model import Herd, find_exports, load_herd

__all__ = ["Herd", "find_exports", "load_herd"]
__version__ = "0.1.0"
