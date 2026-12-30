"""Differential checks against Dynare 7's official preprocessor on our own model."""

import unittest
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from random import Random
from unittest.mock import patch

from galadril_plugins.economics.dynare import (
    Acquisition,
    Evidence,
    compare,
    export_model,
    guest,
    import_model,
    importer,
    qualify,
    solve,
)
from galadril_plugins.economics.dynare.guest import validate_source

_SOURCE = b"var output debt;\nvarexo innovation;\nparameters rho;\nrho=0.8;\nmodel(linear);\noutput = rho*output(-1)+innovation;\ndebt = 2+0.5*debt(-1)+output;\nend;\nshocks;\nvar innovation; stderr 0.1;\nend;\nstoch_simul(order=1,irf=8);\n"
_ORIGINAL = (
    b"{\n"
    b'"model":[\n'
    b'{"lhs": "output", "rhs": "rho*output(-1)+innovation", "line": 6}\n'
    b', {"lhs": "debt", "rhs": "output+2+0.5*debt(-1)", "line": 7}\n'
    b"\n"
    b"]\n"
    b', "abstract_syntax_tree":[\n'
    b'{ "number":0, "line":6, "tags": {}, "AST": {"node_type" : "BinaryOpNode", "op" : "=", "arg1" : {"node_type" : "VariableNode", "name" : "output", "type" : "endogenous", "lag" : 0}, "arg2" : {"node_type" : "BinaryOpNode", "op" : "+", "arg1" : {"node_type" : "BinaryOpNode", "op" : "*", "arg1" : {"node_type" : "VariableNode", "name" : "rho", "type" : "parameter", "lag" : 0}, "arg2" : {"node_type" : "VariableNode", "name" : "output", "type" : "endogenous", "lag" : -1}}, "arg2" : {"node_type" : "VariableNode", "name" : "innovation", "type" : "exogenous", "lag" : 0}}}}, { "number":1, "line":7, "tags": {}, "AST": {"node_type" : "BinaryOpNode", "op" : "=", "arg1" : {"node_type" : "VariableNode", "name" : "debt", "type" : "endogenous", "lag" : 0}, "arg2" : {"node_type" : "BinaryOpNode", "op" : "+", "arg1" : {"node_type" : "VariableNode", "name" : "output", "type" : "endogenous", "lag" : 0}, "arg2" : {"node_type" : "BinaryOpNode", "op" : "+", "arg1" : {"node_type" : "NumConstNode", "value" : 2}, "arg2" : {"node_type" : "BinaryOpNode", "op" : "*", "arg1" : {"node_type" : "NumConstNode", "value" : 0.5}, "arg2" : {"node_type" : "VariableNode", "name" : "debt", "type" : "endogenous", "lag" : -1}}}}}}]\n'
    b', "statements": [\n'
    b'{"statementName": "param_init", "name": "rho", "value": "0.8"},\n'
    b'{"statementName": "shocks", "overwrite": false, "variance": [], "stderr": [{"name": "innovation", "stderr": "0.1"}], "covariance": [], "correlation": []},\n'
    b'{"statementName": "stoch_simul", "options": {"irf": 8, "order": 1}}]\n'
    b"}\n"
)
_MODEL = (
    b"{\n"
    b'"endogenous": [{"name":"output", "texName":"output", "longName":"output"}\n'
    b', {"name":"debt", "texName":"debt", "longName":"debt"}\n'
    b"]\n"
    b', "exogenous":[{"name":"innovation", "texName":"innovation", "longName":"innovation"}\n'
    b"]\n"
    b', "exogenous_deterministic": []\n'
    b', "parameters": [{"name":"rho", "texName":"rho", "longName":"rho"}\n'
    b"]\n"
    b', "orig_endo_nbr": 2\n'
    b', "aux_vars": [], "model_local_variables": [], \n'
    b'"model":[\n'
    b'{"lhs": "output", "rhs": "rho*output(-1)+innovation", "line": 6, "tags": {"name": "output"}}\n'
    b', {"lhs": "debt", "rhs": "output+2+0.5*debt(-1)", "line": 7, "tags": {"name": "debt"}}\n'
    b"\n"
    b"]\n"
    b', "xrefs": {"parameters": [], "endogenous": [], "exogenous": [], "exogenous_deterministic": []}\n'
    b', "abstract_syntax_tree":[\n'
    b'{ "number":0, "line":6, "tags": {"name": "output"}, "AST": {"node_type" : "BinaryOpNode", "op" : "=", "arg1" : {"node_type" : "VariableNode", "name" : "output", "type" : "endogenous", "lag" : 0}, "arg2" : {"node_type" : "BinaryOpNode", "op" : "+", "arg1" : {"node_type" : "BinaryOpNode", "op" : "*", "arg1" : {"node_type" : "VariableNode", "name" : "rho", "type" : "parameter", "lag" : 0}, "arg2" : {"node_type" : "VariableNode", "name" : "output", "type" : "endogenous", "lag" : -1}}, "arg2" : {"node_type" : "VariableNode", "name" : "innovation", "type" : "exogenous", "lag" : 0}}}}, { "number":1, "line":7, "tags": {"name": "debt"}, "AST": {"node_type" : "BinaryOpNode", "op" : "=", "arg1" : {"node_type" : "VariableNode", "name" : "debt", "type" : "endogenous", "lag" : 0}, "arg2" : {"node_type" : "BinaryOpNode", "op" : "+", "arg1" : {"node_type" : "VariableNode", "name" : "output", "type" : "endogenous", "lag" : 0}, "arg2" : {"node_type" : "BinaryOpNode", "op" : "+", "arg1" : {"node_type" : "NumConstNode", "value" : 2}, "arg2" : {"node_type" : "BinaryOpNode", "op" : "*", "arg1" : {"node_type" : "NumConstNode", "value" : 0.5}, "arg2" : {"node_type" : "VariableNode", "name" : "debt", "type" : "endogenous", "lag" : -1}}}}}}], "variable_mapping":[\n'
    b'{"name": "output", "equations":["output", "debt"]}\n'
    b', {"name": "debt", "equations":["debt"]}\n'
    b', {"name": "innovation", "equations":["output"]}\n'
    b'], "dynamic_tmp_nbr": [0, 0, 0, 0], "dynamic_g1_sparse_rowval": [1, 2, 1, 2, 2, 1], \n'
    b'"dynamic_g1_sparse_colval": [1, 2, 3, 3, 4, 7], \n'
    b'"dynamic_g1_sparse_colptr": [1, 2, 3, 5, 6, 6, 6, 7]\n'
    b', "dynamic_g2_sparse_indices": []\n'
    b', "static_tmp_nbr": [0, 0, 0, 0], "static_g1_sparse_rowval": [1, 2, 2], \n'
    b'"static_g1_sparse_colval": [1, 1, 2], \n'
    b'"static_g1_sparse_colptr": [1, 3, 4]\n'
    b', "statements": [{"statementName": "param_init", "name": "rho", "value": "0.8"}, \n'
    b'{"statementName": "shocks", "overwrite": false, "variance": [], "stderr": [{"name": "innovation", "stderr": "0.1"}], "covariance": [], "correlation": []}, \n'
    b'{"statementName": "stoch_simul", "options": {"irf": 8, "order": 1}}]\n'
    b',"model_info": {"lead_lag_incidence": [[ 1, 3],[ 2, 4]], "nstatic": 0, \n'
    b'"nfwrd": 0, \n'
    b'"npred": 2, \n'
    b'"nboth": 0, \n'
    b'"nsfwrd": 0, \n'
    b'"nspred": 2, \n'
    b'"ndynamic": 2, \n'
    b'"maximum_endo_lag": 1, \n'
    b'"maximum_endo_lead": 0, \n'
    b'"maximum_exo_lag": 0, \n'
    b'"maximum_exo_lead": 0, \n'
    b'"maximum_exo_det_lag": 0, \n'
    b'"maximum_exo_det_lead": 0, \n'
    b'"maximum_lag": 1, \n'
    b'"maximum_lead": 0, \n'
    b'"orig_maximum_endo_lag": 1,\n'
    b'"orig_maximum_endo_lead": 0,\n'
    b'"orig_maximum_exo_lag": 0,\n'
    b'"orig_maximum_exo_lead": 0,\n'
    b'"orig_maximum_exo_det_lag": 0,\n'
    b'"orig_maximum_exo_det_lead": 0,\n'
    b'"orig_maximum_lag": 1,\n'
    b'"orig_maximum_lead": 0,\n'
    b'"orig_maximum_lag_with_diffs_expanded": 1,\n'
    b'"NNZDerivatives": [6, 0, -1]}\n'
    b', "steady_state_model": false\n'
    b"}\n"
)
_DYNAMIC = (
    b'{"dynamic_model": {"model_local_variables": [], "external_functions_temporary_terms_": [], "temporary_terms_": [], \n'
    b'"residuals":[\n'
    b'{"residual": {"lhs": "output", "rhs": "rho*output(-1)+innovation"}}\n'
    b', {"residual": {"lhs": "debt", "rhs": "output+2+0.5*debt(-1)"}}\n'
    b"\n"
    b"]\n"
    b', "external_functions_temporary_terms_jacobian": [], "temporary_terms_jacobian": [], "jacobian": {  "nrows": 2, "ncols": 5, "entries": [{"eq": 1, "col": 1, "var": "output", "shift": -1, "val": "(-rho)"}\n'
    b', {"eq": 1, "col": 3, "var": "output", "shift": 0, "val": "1"}\n'
    b', {"eq": 1, "col": 5, "var": "innovation", "shift": 0, "val": "(-1)"}\n'
    b', {"eq": 2, "col": 3, "var": "output", "shift": 0, "val": "(-1)"}\n'
    b', {"eq": 2, "col": 2, "var": "debt", "shift": -1, "val": "(-0.5)"}\n'
    b', {"eq": 2, "col": 4, "var": "debt", "shift": 0, "val": "1"}\n'
    b']}, "external_functions_temporary_terms_hessian": [], "temporary_terms_hessian": [], "hessian": {  "nrows": 2, "ncols": 25, "entries": []}, "external_functions_temporary_terms_third_derivative": [], "temporary_terms_third_derivative": [], "third_derivative": {  "nrows": 2, "ncols": 125, "entries": []}}}'
)

_PIN = "86ca85cd19328a38bd650d720ab0bbfef33a5841768f6bd8a531042050e35e6e"


def _bench(model: bytes = _MODEL, dynamic: bytes = _DYNAMIC) -> Evidence:
    source = Acquisition.capture(_SOURCE)
    return Evidence(source, source.digest, _PIN, _ORIGINAL, model, dynamic)


class DynareTest(unittest.TestCase):
    def test_exact_forecast_and_irf(self) -> None:
        """A triangular AR system gives a closed-form eight-quarter oracle."""
        model = import_model(_bench())
        policy = solve(model)
        self.assertEqual(policy.steady, (0.0, 4.0))
        for row, expected in zip(
            policy.transition, ((0.8, 0.0), (0.8, 0.5)), strict=True
        ):
            for value, target in zip(row, expected, strict=True):
                self.assertAlmostEqual(value, target, 9)
        for row in policy.impact:
            self.assertAlmostEqual(row[0], 1.0, 9)
        for t, (x, y) in enumerate(policy.irf("innovation", 8)):
            self.assertAlmostEqual(x, 0.1 * 0.8**t, 9)
            self.assertAlmostEqual(
                y, 0.1 * (0.8 ** (t + 1) - 0.5 ** (t + 1)) / 0.3, 9
            )
        for t, (x, y) in enumerate(policy.forecast((1.0, 4.0), 8), 1):
            self.assertAlmostEqual(x, 0.8**t, 9)
            self.assertAlmostEqual(y, 4 + 0.8 * (0.8**t - 0.5**t) / 0.3, 9)
        self.assertIn(b"model(linear);", export_model(model))
        self.assertIn(
            sha256(_MODEL).hexdigest().encode(), model.gol("a" * 64, "b" * 64)
        )

    def test_numeric_oracle_across_calibrations(self) -> None:
        """Vary the persistence and compare every impulse to direct recurrence."""
        rng = Random(9026)
        for _ in range(32):
            rho = rng.uniform(-0.99, 0.99)
            literal = str(rho).encode()
            source = Acquisition.capture(_SOURCE.replace(b"0.8", literal))
            ev = Evidence(
                source,
                source.digest,
                _PIN,
                _ORIGINAL.replace(b"0.8", literal),
                _MODEL.replace(b"0.8", literal),
                _DYNAMIC,
            )
            policy = solve(import_model(ev))
            self.assertLess(compare(policy).irf, 1e-9)
            x = 0.1
            y = 0.0
            for a, b in policy.irf("innovation", 16):
                y = x + 0.5 * y
                self.assertAlmostEqual(a, x, 9)
                self.assertAlmostEqual(b, y, 9)
                x *= rho

    def test_inert_source_and_flat_includes(self) -> None:
        """Capture does not interpret active content or follow a path."""
        code = b'@#include "../escape.inc"\nsystem("forbidden");'
        source = Acquisition.capture(code)
        self.assertEqual(source.files, (("model.mod", code),))
        with self.assertRaises(ValueError):
            validate_source(source)
        bundle = Acquisition.capture(
            b'@#include "a.inc"', (("a.inc", _SOURCE),)
        )
        validate_source(bundle)
        for invalid in (
            "../a.inc",
            "/a.inc",
            "a/b.inc",
            "M o d",
            "MODEL.MOD",
            "a\x00",
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                Acquisition.capture(_SOURCE, ((invalid, b"x"),))
        for payload in (
            b"\x00",
            b"// --+ options: savemacro +--",
            b'@#include "absent.inc"',
            b"@#for i in 1:999",
        ):
            with self.assertRaises(ValueError):
                validate_source(Acquisition.capture(payload))

    def test_reject_invalid_bindings_and_limits(self) -> None:
        """A different snapshot, producer, model or release cannot be substituted."""
        for substitution in (replace(_bench(), original=b"{}"), _bench(b"{}")):
            with self.assertRaises(ValueError):
                import_model(substitution)
        with self.assertRaises(ValueError):
            replace(_bench(), source=Acquisition.capture(b"other"))
        with self.assertRaises(ValueError):
            replace(_bench(), executable="0" * 64)
        with self.assertRaises(ValueError):
            _bench(dynamic=b"a" * 1048577)
        with self.assertRaises(ValueError):
            import_model(_bench(), sw2007_initial=True)
        for horizon in (0, -1, 513):
            with self.assertRaises(ValueError):
                solve(import_model(_bench())).forecast((1.0, 1.0), horizon)

    def test_reject_unsafe_and_incomplete_instructions(self) -> None:
        """Both native files must agree, and no active statement is executable."""
        for before, after in (
            (b"param_init", b"native"),
            (b'"0.8"', b'"system(1)"'),
            (b'"0.8"', b'"1/0"'),
            (b'"0.8"', b'"1e999"'),
            (b'"0.8"', b'"0.8", "value":"0.8"'),
            (b'"order": 1', b'"order": 2'),
            (b'"0.1"', b'"-1"'),
        ):
            ev = replace(
                _bench(),
                original=_ORIGINAL.replace(before, after),
                transformed=_MODEL.replace(before, after),
            )
            with self.subTest(after=after), self.assertRaises(ValueError):
                import_model(ev)

    def test_jacobian_and_expression_controls(self) -> None:
        """Unknown nodes, lag changes, nonlinear products and derivative edits fail."""
        for before, after in (
            (b'"lag" : -1', b'"lag" : -2'),
            (b'"op" : "+"', b'"op" : "*"'),
            (b"VariableNode", b"ExternalFunctionNode"),
            (b'"type" : "parameter"', b'"type" : "exogenous"'),
        ):
            with self.subTest(after=after), self.assertRaises(ValueError):
                import_model(_bench(_MODEL.replace(before, after)))
        for val in (b"(-0.4)", b"foo(0)", b"rho.__class__", b"1//2"):
            with self.assertRaises(ValueError):
                import_model(_bench(dynamic=_DYNAMIC.replace(b"(-rho)", val)))
        changed = _DYNAMIC.replace(b"output+2+", b"output+3+")
        with self.assertRaises(ValueError):
            import_model(_bench(dynamic=changed))
        with self.assertRaises(ValueError):
            compare(replace(solve(import_model(_bench())), steady=(1.0, 4.0)))

    def test_effective_equations(self) -> None:
        """Replay the GOL projection, rejecting a substituted literal or schedule."""
        model = import_model(_bench())
        result = qualify(model, "a" * 64, "b" * 64, lambda _: _EFFECTIVE)
        self.assertLess(result.comparison.transition, 1e-9)
        self.assertEqual(result.policy.steady, (0.0, 4.0))
        for mutation in (
            _EFFECTIVE.replace(b"-2.0", b"-3.0"),
            _EFFECTIVE.replace(b"economics.dynare", b"economics.fake"),
            b"{}",
        ):
            with self.assertRaises(ValueError):
                qualify(
                    model,
                    "a" * 64,
                    "b" * 64,
                    lambda _, payload=mutation: payload,
                )

    def test_guest_requires_approved_executable_and_flat_files(self) -> None:
        """The isolated adapter must reject a substituted binary before launch."""
        source = Acquisition.capture(_SOURCE)
        with (
            patch.object(guest, "_BINARY", Path(__file__)),
            self.assertRaisesRegex(ValueError, "Unapproved Dynare"),
        ):
            guest.preprocess(source)
        with self.assertRaises(ValueError):
            validate_source(
                Acquisition.capture(_SOURCE, (("helper.m", b"ignored"),))
            )
        with self.assertRaises(ValueError):
            Acquisition.capture(b"")
        with self.assertRaises(ValueError):
            Acquisition.capture(
                _SOURCE, tuple((f"p{i}.inc", b"1") for i in range(64))
            )

    def test_symbolic_temporaries_and_calibration_arithmetic(self) -> None:
        """A symbolic derivative and a calibrated parameter may use exact powers."""
        dynamic = _DYNAMIC.replace(
            b'"temporary_terms_": []',
            b'"temporary_terms_": [{"temporary_term":"T1","value":"1-rho"}]',
        ).replace(b"(-rho)", b"T1-1")
        ev = replace(
            _bench(dynamic=dynamic),
            original=_ORIGINAL.replace(b"0.8", b"(2^2)/5"),
            transformed=_MODEL.replace(b"0.8", b"(2^2)/5"),
        )
        policy = solve(import_model(ev))
        self.assertAlmostEqual(policy.transition[0][0], 0.8, 9)
        self.assertLess(compare(policy).forecast, 1e-9)
        for before, after in (
            (b"T1", b"rho"),
            (b'"nrows": 2', b'"nrows": 1'),
            (b'"eq": 1', b'"eq": 5'),
        ):
            with self.assertRaises(ValueError):
                import_model(
                    replace(ev, dynamic=dynamic.replace(before, after))
                )

    def test_no_silent_translation_or_instability(self) -> None:
        """Reject omitted directives, altered declarations and inadmissible roots."""
        for before, after in (
            (b'"steady_state_model": false', b'"steady_state_model": true'),
            (b'"name":"debt"', b'"name":"output"'),
            (b'"0.8"', b'"0.9"'),
        ):
            with self.assertRaises(ValueError):
                import_model(_bench(_MODEL.replace(before, after)))
        for rho in (b"1", b"1.01", b"-1"):
            ev = replace(
                _bench(),
                original=_ORIGINAL.replace(b"0.8", rho),
                transformed=_MODEL.replace(b"0.8", rho),
            )
            with self.assertRaises(ValueError):
                solve(import_model(ev))
        model = import_model(_bench())
        with self.assertRaises(ValueError):
            export_model(replace(model, variables=("output; end;", "debt")))
        with self.assertRaises(ValueError):
            qualify(model, "a" * 64, "b" * 64, lambda _: b"x" * 1048577)
        with self.assertRaises(ValueError):
            solve(model).forecast((float("inf"), 4.0), 1)

    def test_equivalent_affine_rewrites(self) -> None:
        """Equivalent expressions keep the same residual, Jacobian and policy."""
        lhs = b'{"node_type" : "VariableNode", "name" : "rho", "type" : "parameter", "lag" : 0}'

        def scalar(x: int) -> bytes:
            return (
                b'{"node_type":"NumConstNode","value":' + str(x).encode() + b"}"
            )

        def op(symbol: bytes, a: bytes, b: bytes) -> bytes:
            return (
                b'{"node_type":"BinaryOpNode","op":"'
                + symbol
                + b'","arg1":'
                + a
                + b',"arg2":'
                + b
                + b"}"
            )

        def neg(a: bytes) -> bytes:
            return b'{"node_type":"UnaryOpNode","op":"uminus","arg":' + a + b"}"

        ratio = op(b"/", op(b"^", scalar(2), scalar(2)), scalar(5))
        rewritten = op(b"-", scalar(0), neg(ratio))
        self.assertEqual(
            import_model(_bench(_MODEL.replace(lhs, rewritten))).rows,
            import_model(_bench()).rows,
        )
        output = b'{"node_type" : "VariableNode", "name" : "output", "type" : "endogenous", "lag" : -1}'
        product = (
            b'{"node_type" : "BinaryOpNode", "op" : "*", "arg1" : '
            + lhs
            + b', "arg2" : '
            + output
            + b"}"
        )
        self.assertIn(product, _MODEL)
        reversed_product = _MODEL.replace(product, op(b"*", output, ratio))
        self.assertEqual(
            import_model(_bench(reversed_product)).rows,
            import_model(_bench()).rows,
        )
        for invalid in (
            op(b"/", scalar(1), scalar(0)),
            op(b"/", lhs, output),
            op(b"^", output, scalar(2)),
        ):
            with self.assertRaisesRegex(ValueError, "Nonlinear or undefined"):
                import_model(_bench(_MODEL.replace(lhs, invalid)))

    def test_initial_estimates_and_terminal_measurements(self) -> None:
        """Exercise the opt-in profile without redistributing the GPL model."""
        estimates = b'{"statementName":"estimated_params","params":[{"param":"rho","init_val":"0.4"},{"var":"innovation","init_val":"0.3"}]}'
        command = b'{"statementName": "stoch_simul", "options": {"irf": 8, "order": 1}}'
        original = _ORIGINAL.replace(command, estimates)
        transformed = _MODEL.replace(command, estimates).replace(
            b'"steady_state_model": false',
            b'"steady_state_model": false, "varobs":["debt"]',
        )
        initial = replace(_bench(), original=original, transformed=transformed)
        with self.assertRaises(ValueError):
            import_model(initial, sw2007_initial=True)
        with patch.object(importer, "_SW", sha256(_SOURCE).hexdigest()):
            # Lagged debt makes debt a state and prevents terminal extraction.
            stateful = import_model(initial, sw2007_initial=True)
            with self.assertRaisesRegex(ValueError, "Non-terminal"):
                stateful.gol("a" * 64, "b" * 64)
            # A measurement depending solely on present and lagged output is terminal.
            lag = b'"name" : "debt", "type" : "endogenous", "lag" : -1'
            dynamic = _DYNAMIC.replace(b"debt(-1)", b"output(-1)").replace(
                b'"var": "debt", "shift": -1', b'"var": "output", "shift": -1'
            )
            terminal = replace(
                initial,
                original=original.replace(
                    lag, lag.replace(b"debt", b"output")
                ).replace(b"debt(-1)", b"output(-1)"),
                transformed=transformed.replace(
                    lag, lag.replace(b"debt", b"output")
                ).replace(b"debt(-1)", b"output(-1)"),
                dynamic=dynamic,
            )
            model = import_model(terminal, sw2007_initial=True)
            self.assertEqual(model.calibration, (("rho", 0.4),))
            self.assertEqual(model.deviations, (0.3,))
            policy = solve(model)
            self.assertAlmostEqual(policy.irf("innovation", 2)[1][1], 0.27, 9)
            # Replacing the sole observer by a second structural equation must fail.
            missing = replace(model, rows=(model.rows[0], model.rows[0]))
            with self.assertRaisesRegex(ValueError, "Missing measurement"):
                missing.gol("a" * 64, "b" * 64)
            plan = model.gol("a" * 64, "b" * 64)
            self.assertIn(b'"id":"economics.measure"', plan)
            self.assertIn(
                b'"output":"economics.v_debt","relation":"measurement"', plan
            )
            self.assertIn(
                b'{"value":2.0},{"ref":"economics.v_output","shift":-1},{"value":0.5}',
                plan,
            )
            for unknown in (
                b'"var":"missing"',
                b'"var":"innovation","param":"rho"',
            ):
                malformed = replace(
                    initial,
                    original=original.replace(b'"var":"innovation"', unknown),
                    transformed=transformed.replace(
                        b'"var":"innovation"', unknown
                    ),
                )
                with self.assertRaisesRegex(ValueError, "Unknown estimate"):
                    import_model(malformed, sw2007_initial=True)
            for bad, reason in (
                (b"absent", "Unknown observation"),
                (b"output", "Non-terminal"),
            ):
                invalid = replace(
                    terminal,
                    transformed=terminal.transformed.replace(
                        b'["debt"]', b'["' + bad + b'"]'
                    ),
                )
                with self.assertRaisesRegex(ValueError, reason):
                    import_model(invalid, sw2007_initial=True).gol(
                        "a" * 64, "b" * 64
                    )


_EFFECTIVE = (
    b"{\n"
    b'  "certificate": {\n'
    b'    "format": "gol.science.v1",\n'
    b'    "sha256": "3a62d38d78761dde91f763072eb2057f92d0bea6cdbd0e6c64dc30fb8f55c5fe",\n'
    b'    "order": [\n'
    b'      "economics.dynare"\n'
    b"    ],\n"
    b'    "predecessors": {\n'
    b'      "economics.dynare": []\n'
    b"    },\n"
    b'    "obligations": {\n'
    b'      "economics.dynare": [\n'
    b'        "economics.dynare",\n'
    b'        "economics.v_debt",\n'
    b'        "economics.v_innovation",\n'
    b'        "economics.v_output"\n'
    b"      ]\n"
    b"    },\n"
    b'    "dependents": {\n'
    b'      "economics": [\n'
    b'        "economics.dynare"\n'
    b"      ]\n"
    b"    }\n"
    b"  },\n"
    b'  "actions": [\n'
    b"    {\n"
    b'      "id": "economics.dynare",\n'
    b'      "kind": "structure",\n'
    b'      "point": null,\n'
    b'      "priority": null,\n'
    b'      "solver": "economics.linear",\n'
    b'      "equations": [\n'
    b"        {\n"
    b'          "output": "economics.v_debt",\n'
    b'          "relation": "identity",\n'
    b'          "expression": [\n'
    b"            {\n"
    b'              "ref": "economics.v_debt",\n'
    b'              "shift": 0\n'
    b"            },\n"
    b"            {\n"
    b'              "value": -2.0\n'
    b"            },\n"
    b"            {\n"
    b'              "ref": "economics.v_debt",\n'
    b'              "shift": -1\n'
    b"            },\n"
    b"            {\n"
    b'              "value": -0.5\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "mul"\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "add"\n'
    b"            },\n"
    b"            {\n"
    b'              "ref": "economics.v_debt",\n'
    b'              "shift": 0\n'
    b"            },\n"
    b"            {\n"
    b'              "value": 1.0\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "mul"\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "add"\n'
    b"            },\n"
    b"            {\n"
    b'              "ref": "economics.v_output",\n'
    b'              "shift": 0\n'
    b"            },\n"
    b"            {\n"
    b'              "value": -1.0\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "mul"\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "add"\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "sub"\n'
    b"            }\n"
    b"          ]\n"
    b"        },\n"
    b"        {\n"
    b'          "output": "economics.v_output",\n'
    b'          "relation": "identity",\n'
    b'          "expression": [\n'
    b"            {\n"
    b'              "ref": "economics.v_output",\n'
    b'              "shift": 0\n'
    b"            },\n"
    b"            {\n"
    b'              "value": 0.0\n'
    b"            },\n"
    b"            {\n"
    b'              "ref": "economics.v_innovation",\n'
    b'              "shift": 0\n'
    b"            },\n"
    b"            {\n"
    b'              "value": -1.0\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "mul"\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "add"\n'
    b"            },\n"
    b"            {\n"
    b'              "ref": "economics.v_output",\n'
    b'              "shift": -1\n'
    b"            },\n"
    b"            {\n"
    b'              "value": -0.8\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "mul"\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "add"\n'
    b"            },\n"
    b"            {\n"
    b'              "ref": "economics.v_output",\n'
    b'              "shift": 0\n'
    b"            },\n"
    b"            {\n"
    b'              "value": 1.0\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "mul"\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "add"\n'
    b"            },\n"
    b"            {\n"
    b'              "op": "sub"\n'
    b"            }\n"
    b"          ]\n"
    b"        }\n"
    b"      ],\n"
    b'      "reads": [],\n'
    b'      "after": []\n'
    b"    }\n"
    b"  ]\n"
    b"}"
)

if __name__ == "__main__":
    unittest.main()
