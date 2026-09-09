"""Diff two OpenAPI 3.x specs and classify every change as BREAKING, WARNING, or INFO."""

from api_contract_diff.differ import Change, diff_specs
from api_contract_diff.loader import LoaderError, load_spec
from api_contract_diff.rules import RULES, Severity

__all__ = ["Change", "LoaderError", "RULES", "Severity", "diff_specs", "load_spec"]
__version__ = "0.1.0"
