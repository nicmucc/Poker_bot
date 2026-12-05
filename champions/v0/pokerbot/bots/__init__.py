"""Bot registry. Register every new bot class here so the harness can find it by name."""
from .apex import Apex
from .zoo import ZOO

BOTS = {"apex": Apex, **ZOO}

__all__ = ["BOTS", "Apex", "ZOO"]
