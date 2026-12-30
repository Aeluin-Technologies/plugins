"""Dynare 7 JSON subset for bounded affine structural qualification."""

import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

type Name = Annotated[str, Field(pattern=r"^[a-zA-Z][a-zA-Z0-9_]{0,59}$")]


class Record(BaseModel):
    """Reject coercions and non-finite constants in projected fields."""

    model_config = ConfigDict(
        strict=True, frozen=True, allow_inf_nan=False, hide_input_in_errors=True
    )


class _Node(Record, extra="forbid"):
    pass


class Scalar(_Node):
    """Finite number."""

    node_type: Literal["NumConstNode"]
    value: float


class Symbol(_Node):
    """A variable or parameter with explicit temporal offset."""

    node_type: Literal["VariableNode"]
    name: Name
    type: Literal["parameter", "endogenous", "exogenous"]
    lag: int = Field(ge=-1, le=1)


class Unary(_Node):
    """Only numeric negation is supported."""

    node_type: Literal["UnaryOpNode"]
    op: Literal["uminus"]
    arg: "Expression"


class Binary(_Node):
    """Arithmetic over affine terms."""

    node_type: Literal["BinaryOpNode"]
    op: Literal["+", "-", "*", "/", "^"]
    arg1: "Expression"
    arg2: "Expression"


type Expression = Annotated[
    Scalar | Symbol | Unary | Binary, Field(discriminator="node_type")
]


class Equality(_Node):
    """The assignment is interpreted as a zero residual."""

    node_type: Literal["BinaryOpNode"]
    op: Literal["="]
    arg1: Expression
    arg2: Expression


class Equation(Record):
    """One numbered transformed equation."""

    number: int
    AST: Equality


class Named(Record):
    """A member of a declaration list."""

    name: Name


class Assignment(Named, extra="forbid"):
    """Parameter calibration."""

    statementName: Literal["param_init"]
    value: str


class Std(Named, extra="forbid"):
    """Independent shock standard deviation."""

    stderr: str


class Shocks(Record, extra="forbid"):
    """Correlated and deterministic shocks are outside the profile."""

    statementName: Literal["shocks"]
    overwrite: Literal[False]
    variance: tuple[()]
    stderr: tuple[Std, ...]
    covariance: tuple[()]
    correlation: tuple[()]


class Initial(Record):
    """Initial estimate, separate from the model's declared calibration."""

    param: Name | None = None
    var: Name | None = None
    init_val: str


class Estimates(Record):
    """Priors remain in the native evidence."""

    params: tuple[Initial, ...]


class Simulation(Record, extra="forbid"):
    """Supported simulation directive."""

    statementName: Literal["stoch_simul"]
    options: dict[str, int]


class ModFile(Record, extra="forbid"):
    """Project declarations and AST. Retain the full native evidence separately."""

    endogenous: tuple[Named, ...] = Field(min_length=1, max_length=64)
    exogenous: tuple[Named, ...] = Field(min_length=1, max_length=64)
    parameters: tuple[Named, ...] = Field(max_length=256)
    exogenous_deterministic: tuple[()]
    aux_vars: tuple[()]
    model_local_variables: tuple[()]
    steady_state_model: bool
    abstract_syntax_tree: tuple[Equation, ...] = Field(max_length=64)
    statements: tuple[dict[str, JsonValue], ...] = Field(max_length=512)
    varobs: tuple[Name, ...] = ()
    varobs_ids: tuple[int, ...] = ()
    model: tuple[dict[str, JsonValue], ...]
    orig_endo_nbr: int
    model_info: dict[str, JsonValue]
    xrefs: dict[str, JsonValue]
    variable_mapping: JsonValue
    dynamic_g1_sparse_colptr: JsonValue
    dynamic_g1_sparse_colval: JsonValue
    dynamic_g1_sparse_rowval: JsonValue
    dynamic_g2_sparse_indices: JsonValue = None
    dynamic_tmp_nbr: JsonValue
    static_g1_sparse_colptr: JsonValue
    static_g1_sparse_colval: JsonValue
    static_g1_sparse_rowval: JsonValue
    static_tmp_nbr: JsonValue


class Temporary(Record):
    """Scalar temporary used by Dynare's symbolic differentiation."""

    temporary_term: Name
    value: str


class Entry(Record):
    """One-based Jacobian coordinate with a named variable."""

    eq: int
    var: Name
    shift: int
    val: str


class Jacobian(Record):
    """Sparse symbolic first derivatives."""

    nrows: int
    entries: tuple[Entry, ...] = Field(max_length=16384)


class Sides(Record):
    """Unrounded textual residual expressions in the compute output."""

    lhs: str
    rhs: str


class Residual(Record):
    """One equation with the native sign convention."""

    residual: Sides


class Derivatives(Record):
    """Required output from the compute pass."""

    temporary_terms_: tuple[Temporary, ...]
    temporary_terms_jacobian: tuple[Temporary, ...]
    external_functions_temporary_terms_: tuple[()]
    external_functions_temporary_terms_jacobian: tuple[()]
    jacobian: Jacobian
    residuals: tuple[Residual, ...] = Field(max_length=64)


class Dynamic(Record):
    """Top-level dynamic.json projection."""

    dynamic_model: Derivatives


class Original(Record, extra="forbid"):
    """Untransformed evidence retained even when local substitutions are legal."""

    model: tuple[Sides, ...] = Field(max_length=64)
    abstract_syntax_tree: tuple[dict[str, JsonValue], ...] = Field(
        max_length=64
    )
    statements: tuple[dict[str, JsonValue], ...] = Field(max_length=512)


def _unique(items: list[tuple[str, object]]) -> dict[str, object]:
    values = dict(items)
    if len(values) != len(items):
        raise ValueError("Duplicate Dynare JSON key")
    return values


def reject_ambiguous(raw: bytes) -> None:
    """Reject duplicate keys before projecting typed JSON documents."""
    try:
        json.loads(raw, object_pairs_hook=_unique)
    except RecursionError as exc:
        raise ValueError("Excessive JSON depth") from exc
