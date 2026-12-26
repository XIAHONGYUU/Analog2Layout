"""White-line v1 MOS planning heuristics, in micrometres. No DRC claims."""
from dataclasses import dataclass

HEIGHT_EXTRA = 0.60  # historical white-line allowance
DUMMY_LENGTH = 0.5


def pass_finger_width(device, count, fingers):
    return device["W_um"] * device["m"] / (count * fingers)


def ring_outer(inner_w, inner_h, width, gap):
    return inner_w + 2 * (gap + width), inner_h + 2 * (gap + width)


def core_size(rows, cols, fw, fh, sides=0, dummy_w=0.0):
    """Contiguous slots including unoccupied sites and edge dummy strips."""
    return cols * fw + sides * dummy_w, rows * fh


@dataclass(frozen=True)
class MosRecipe:
    pitch: float
    ring: float
    gap: float
    pass_ring: float
    pass_gap: float
    margin: float

    @classmethod
    def from_rules(cls, rules):
        return cls(*(float(rules[k]) for k in (
            "gate_pitch_extra_um", "ring_width_um", "ring_gap_um",
            "pass_ring_width_um", "pass_ring_gap_um", "dnw_margin_um",
        )))

    def cell(self, length, width):
        return length + self.pitch, width + HEIGHT_EXTRA

    def outer_size(self, w, h):
        return ring_outer(w, h, self.ring, self.gap)

    def pass_sizes(self, aw, ah, rows, cols):
        """One shared wall between neighbours, DNW margin, then outer guard."""
        wall = 2 * self.pass_gap + self.pass_ring
        edge = 2 * (self.pass_gap + self.pass_ring)
        group = (cols * aw + edge + (cols - 1) * wall,
                 rows * ah + edge + (rows - 1) * wall)
        dnw = ring_outer(*group, self.margin, 0)
        return group, dnw, ring_outer(*dnw, self.pass_ring, self.pass_gap)
