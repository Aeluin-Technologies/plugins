"""One reviewed structural projection, independent of the alternative engine."""

import re
from hashlib import sha256

_SOURCE = "cd2790c33f253d6b8e6205423935642bf9b103a9217bfa261eb75b55be5de9c8"


def specification(raw: bytes) -> bytes:
    """Select original equations and decimal initial estimates only for this exact revision."""
    if sha256(raw).hexdigest() != _SOURCE:
        raise ValueError("Unreviewed replication file")
    lines = raw.decode("ascii").splitlines()
    params: dict[str, str] = {}
    shocks: dict[str, str] = {}
    for line in lines[51:91]:
        match = re.fullmatch(r"([a-z]+)\s*=\s*([.0-9]+)\s*;", line.strip())
        if match and match[1] != "cbeta":
            params[match[1]] = match[2]
    for line in lines[210:246]:
        item = re.match(r"(stderr )?([a-z]+),\s*([0-9.]+)\s*,", line)
        if item is None:
            raise ValueError("Unexpected calibration row")
        (shocks if item[1] else params)[item[2]] = item[3]
    text = "\n".join(
        [
            *lines[37:42],
            "parameters " + " ".join(params) + ";",
            *(f"{name}={value};" for name, value in params.items()),
            *lines[91:177],
            "shocks;",
            *(f"var {name}; stderr {value};" for name, value in shocks.items()),
            "end;",
            "steady;",
            "check;",
            "stoch_simul(order=1,irf=8,nograph,noprint,nomoments);",
            "",
        ]
    ).encode("ascii")
    if (
        sha256(text).hexdigest()
        != "fc1b84b88a11cd57d4d7937406ec848e64588f92daa4d21d23602d0a6954a466"
    ):
        raise ValueError("Unexpected structural projection")
    return text
