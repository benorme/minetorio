"""Process plant: vessels, columns, crucibles, rotors. Each machine is the
thing it does, standing on a common skid with common ports and feed slots."""
from tp_art import paint as P
from tp_art.kit import DARK, HULL, band, stack
from tp_art.model import Model


def burner_generator():
    m = Model("burner-generator", (3, 5), "none")
    b = m.part("body")
    b.box((3, 0, 3), (45, 6, 77), P.ashlar(), up=P.ashlar())
    b.box((8, 6, 44), (40, 28, 74), P.brick("brick", ("coal", 1)), up=P.ashlar(), south=P.brick("brick", ("coal", 1)) + P.arch(None, -1, 14, 14))
    band(b, 8, 44, 40, 74, 22, 1)
    stack(b, 28, 48, 7, 28, 54, "gun", "conc")
    b.cyl((24, 20, 8), 13, 28, P.coil(vertical=True), axis="z", cap=HULL + P.ring(None, None, 16, "rust", ("gun", 1)))
    b.box((12, 6, 10), (36, 11, 34), DARK)
    m.rotor("fan", 24, 20, 38, 11, 3, axis="z", speed=360)
    return m


def models():
    return [burner_generator()]
