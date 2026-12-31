"""Real, double-precision ordered QZ specialization used by economics."""

from typing import Literal

import numpy as np
from numpy.typing import NDArray

type _Real = NDArray[np.float64]

def ordqz(
    A: _Real,
    B: _Real,
    *,
    sort: Literal["iuc"],
    output: Literal["real"],
) -> tuple[_Real, _Real, NDArray[np.complex128], _Real, _Real, _Real]: ...
