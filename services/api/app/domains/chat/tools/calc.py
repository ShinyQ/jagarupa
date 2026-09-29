"""Math tools: a safe arithmetic calculator and KaTeX business-formula explainer."""

from __future__ import annotations

import ast
import operator
from typing import Annotated, Any

from agent_framework import tool
from pydantic import Field

_ALLOWED_BINOPS: dict[type, Any] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.FloorDiv: operator.floordiv,
}
_ALLOWED_UNARYOPS: dict[type, Any] = {
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval_calc(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_calc(node.body)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)):
            return node.value
        raise ValueError(f"Unsupported constant: {node.value!r}")
    if isinstance(node, ast.BinOp):
        op = _ALLOWED_BINOPS.get(type(node.op))
        if op is None:
            raise ValueError(f"Unsupported operator: {type(node.op).__name__}")
        return op(_eval_calc(node.left), _eval_calc(node.right))
    if isinstance(node, ast.UnaryOp):
        op = _ALLOWED_UNARYOPS.get(type(node.op))
        if op is None:
            raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
        return op(_eval_calc(node.operand))
    raise ValueError(f"Unsupported expression node: {type(node).__name__}")


@tool
def calculator(
    expression: Annotated[
        str,
        Field(description="Arithmetic expression, e.g. '(3 + 4) * 2 ** 3'"),
    ],
) -> str:
    """Safely evaluate an arithmetic expression. Supports + - * / % ** // and unary +/-."""
    try:
        tree = ast.parse(expression, mode="eval")
        result = _eval_calc(tree)
    except (ValueError, SyntaxError, ZeroDivisionError) as exc:
        return f"Error: {exc}"
    return f"{expression} = {result}"


def _fmt_money(v: float) -> str:
    return f"{v:,.2f}"


def _fmt_pct(v: float) -> str:
    return f"{v * 100:.2f}%"


@tool
def explain_with_math(
    calculation: Annotated[
        str,
        Field(
            description=(
                "One of: 'roi', 'cac', 'ltv', 'npv', 'cagr', 'zscore', 'margin'."
            )
        ),
    ],
    inputs: Annotated[
        dict,
        Field(description="Numeric inputs required by the chosen calculation."),
    ],
) -> str:
    """Emit a KaTeX-rendered formula and its computed result for a known calculation."""
    calc = calculation.lower().strip()
    try:
        if calc == "roi":
            gain = float(inputs["gain"])
            cost = float(inputs["cost"])
            if cost == 0:
                return "Error: cost must be non-zero for ROI."
            result = (gain - cost) / cost
            latex = (
                r"\text{ROI} = \frac{\text{Gain} - \text{Cost}}{\text{Cost}} = "
                rf"\frac{{{_fmt_money(gain)} - {_fmt_money(cost)}}}{{{_fmt_money(cost)}}} = "
                rf"{result:.4f}"
            )
            return (
                f"$$ {latex} $$\n\n"
                f"**Result:** {_fmt_pct(result)} return on investment."
            )
        if calc == "cac":
            spend = float(inputs["marketing_spend"])
            customers = float(inputs["new_customers"])
            if customers == 0:
                return "Error: new_customers must be non-zero for CAC."
            result = spend / customers
            latex = (
                r"\text{CAC} = \frac{\text{Marketing Spend}}{\text{New Customers}} = "
                rf"\frac{{{_fmt_money(spend)}}}{{{customers:g}}} = {result:.2f}"
            )
            return f"$$ {latex} $$\n\n**Result:** {_fmt_money(result)} per new customer."
        if calc == "ltv":
            rev = float(inputs["avg_revenue"])
            gm = float(inputs["gross_margin"])
            churn = float(inputs["churn_rate"])
            if churn == 0:
                return "Error: churn_rate must be non-zero for LTV."
            result = rev * gm / churn
            latex = (
                r"\text{LTV} = \frac{\text{ARPU} \cdot \text{Gross Margin}}{\text{Churn}} = "
                rf"\frac{{{_fmt_money(rev)} \cdot {gm:.4f}}}{{{churn:.4f}}} = {result:.2f}"
            )
            return (
                f"$$ {latex} $$\n\n"
                f"**Result:** {_fmt_money(result)} lifetime value per customer."
            )
        if calc == "npv":
            cashflows = [float(x) for x in inputs["cashflows"]]
            rate = float(inputs["discount_rate"])
            result = sum(cf / ((1 + rate) ** t) for t, cf in enumerate(cashflows))
            terms = " + ".join(
                rf"\frac{{{cf:.2f}}}{{(1+{rate:.4f})^{{{t}}}}}"
                for t, cf in enumerate(cashflows)
            )
            latex = (
                r"\text{NPV} = \sum_{t=0}^{n} \frac{CF_t}{(1+r)^t} = "
                rf"{terms} = {result:.2f}"
            )
            return f"$$ {latex} $$\n\n**Result:** {_fmt_money(result)} net present value."
        if calc == "cagr":
            beg = float(inputs["beginning"])
            end = float(inputs["ending"])
            years = float(inputs["years"])
            if beg <= 0 or years <= 0:
                return "Error: beginning and years must be positive for CAGR."
            result = (end / beg) ** (1 / years) - 1
            latex = (
                r"\text{CAGR} = \left(\frac{\text{End}}{\text{Begin}}\right)^{1/n} - 1 = "
                rf"\left(\frac{{{_fmt_money(end)}}}{{{_fmt_money(beg)}}}\right)"
                rf"^{{1/{years:g}}} - 1 = "
                rf"{result:.4f}"
            )
            return (
                f"$$ {latex} $$\n\n"
                f"**Result:** {_fmt_pct(result)} compound annual growth rate."
            )
        if calc == "zscore":
            value = float(inputs["value"])
            mean = float(inputs["mean"])
            stddev = float(inputs["stddev"])
            if stddev == 0:
                return "Error: stddev must be non-zero for z-score."
            result = (value - mean) / stddev
            latex = (
                r"z = \frac{x - \mu}{\sigma} = "
                rf"\frac{{{value:.4f} - {mean:.4f}}}{{{stddev:.4f}}} = {result:.4f}"
            )
            return f"$$ {latex} $$\n\n**Result:** z-score is {result:.4f}."
        if calc == "margin":
            rev = float(inputs["revenue"])
            cost = float(inputs["cost"])
            if rev == 0:
                return "Error: revenue must be non-zero for margin."
            result = (rev - cost) / rev
            latex = (
                r"\text{Margin} = \frac{\text{Revenue} - \text{Cost}}{\text{Revenue}} = "
                rf"\frac{{{_fmt_money(rev)} - {_fmt_money(cost)}}}{{{_fmt_money(rev)}}} = "
                rf"{result:.4f}"
            )
            return f"$$ {latex} $$\n\n**Result:** {_fmt_pct(result)} margin."
    except (KeyError, TypeError, ValueError) as exc:
        return f"Error: invalid inputs for {calc}: {exc}"
    return f"Error: unknown calculation '{calculation}'."
