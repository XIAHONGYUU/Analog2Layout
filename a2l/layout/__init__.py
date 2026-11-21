"""Layout-intent contracts: stages, artifacts, freeze guardrails and placement."""

from .contracts import (
    Artifact,
    ArtifactRegistry,
    ContractError,
    DuplicateWriterError,
    FreezeError,
    Stage,
    State,
    hash_file,
)
from .placement import (
    Box,
    PlacedBox,
    Placement,
    PlacementError,
    placement_from_white_line,
    rules_from_white_line_input,
)
from .placement_checks import Finding, PlacementCheck, check_placement
from .placement_svg import render_placement_svg

__all__ = [
    "Artifact",
    "ArtifactRegistry",
    "Box",
    "ContractError",
    "DuplicateWriterError",
    "Finding",
    "FreezeError",
    "PlacedBox",
    "Placement",
    "PlacementCheck",
    "PlacementError",
    "Stage",
    "State",
    "check_placement",
    "hash_file",
    "placement_from_white_line",
    "render_placement_svg",
    "rules_from_white_line_input",
]
