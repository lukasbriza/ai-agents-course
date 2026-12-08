"""MCP server: arithmetic without eval(). agent.py starts it over stdio."""

import ast
import operator

from fastmcp import FastMCP

BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}

mcp = FastMCP("calculator")


def _evaluate(node: ast.expr) -> float:
    match node:
        # float() keeps 9**9**9 an OverflowError instead of a huge integer.
        case ast.Constant(value=int() | float() as value):
            return float(value)
        case ast.BinOp(left=left, op=op, right=right) if type(op) in BINARY:
            return BINARY[type(op)](_evaluate(left), _evaluate(right))
        case ast.UnaryOp(op=op, operand=operand) if type(op) in UNARY:
            return UNARY[type(op)](_evaluate(operand))
        case _:
            raise ValueError("Only numbers, + - * / // % ** and parentheses are allowed")


@mcp.tool
def calculate(expression: str) -> float:
    """Evaluate an arithmetic expression, for example '(1981 - 11) / 11 * 100'."""
    return _evaluate(ast.parse(expression, mode="eval").body)


if __name__ == "__main__":
    mcp.run(show_banner=False)
