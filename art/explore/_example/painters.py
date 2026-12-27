from kit.paint import bevel, emit, frame, rect

GREY = bevel("grey", 1)
DARK = bevel("dark", 1)


def panel(m):
    """A grey sheet with one coloured field."""
    return GREY + rect(None, None, 10, 5, m, 1)


def roof(m):
    return bevel(m, 1) + frame("grey", 2, 2)


LAMP = emit(rect(None, None, 2, 2, "lamp", 1))
