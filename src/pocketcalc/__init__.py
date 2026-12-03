from pocketcalc.operations import add, divide, multiply, power, subtract


try:
    from pocketcalc._version import __version__
except ImportError:
    __version__ = "0.0.0.dev0"

__all__ = ["__version__", "add", "divide", "multiply", "power", "subtract"]
