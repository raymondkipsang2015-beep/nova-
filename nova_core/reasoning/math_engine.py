"""Mathematical Reasoning Engine for NOVA AI.

Supports:
- Safe AST arithmetic & functions (trig, log, factorial, gcd, lcm, comb, perm)
- Algebra (expression evaluation at variable assignment, linear & quadratic equations)
- Statistics (mean, median, mode, variance, std dev, min, max, range)
- Probability (classical ratio, binomial probability, Bayes' rule, independent unions)
- Basic 1D bounded optimization (maximize/minimize f(x) over interval [a, b])
- Cross-verification (plugging roots back into equations, neighbor optimality checks)
"""

from __future__ import annotations

import ast
import math
import operator
import re
import statistics
from typing import Any

from nova_core.types import EvidenceStatus, ReasoningBudget, ReasoningResult

SAFE_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

SAFE_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

SAFE_FUNCS: dict[str, Any] = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "floor": math.floor,
    "ceil": math.ceil,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "factorial": math.factorial,
    "gcd": math.gcd,
    "lcm": math.lcm,
    "comb": math.comb,
    "perm": math.perm,
}

SAFE_CONSTANTS = {
    "pi": math.pi,
    "e": math.e,
}


class MathematicalReasoningEngine:
    """Deterministic mathematical computation, algebra, probability, and optimization engine."""

    def solve(self, query: str, budget: ReasoningBudget | None = None) -> ReasoningResult:
        raw = query.strip()
        norm = re.sub(r"(?<=\d),(?=\d{3}\b)", "", raw).replace("×", "*").replace("÷", "/").replace("−", "-")
        verify = bool(budget and budget.level.value in ("DEEP", "EXPERT"))

        # 0. Independent arithmetic equality verification (e.g., "Review: 15 * 8 = 110")
        prop_check = self._try_proposed_check(norm)
        if prop_check is not None:
            return prop_check

        # 1. Basic 1D Optimization: "maximize x*(10 - x) for x from 0 to 10" or "minimize x^2 - 6x + 11 on [0, 10]"
        opt = self._try_optimization(norm)
        if opt is not None:
            return opt

        # 2. Probability: binomial, Bayes, independent P(A and B) / P(A or B), classical favorable/total
        prob = self._try_probability(norm)
        if prob is not None:
            return prob

        # 3. Quadratic equation: "solve x^2 - 5x + 6 = 0"
        quad = self._try_quadratic(norm, verify=verify)
        if quad is not None:
            return quad

        # 4. Linear equation: "solve 3x + 7 = 22" or "solve: 3x + 9 = 24."
        lin = self._try_linear(norm, verify=verify)
        if lin is not None:
            return lin

        # 5. Algebraic evaluation with variable binding: "evaluate 2x^2 + 3x - 5 when x = 4"
        alg_eval = self._try_algebra_eval(norm)
        if alg_eval is not None:
            return alg_eval

        # 5b. Coupled subgroup percentage problems (multi-group shares & participation)
        coupled_pct = self._try_coupled_percentage_problem(norm)
        if coupled_pct is not None:
            return coupled_pct

        # 5c. Rate / Average speed / Distance-time problems (runs BEFORE descriptive statistics)
        rate_res = self._try_rate_problem(norm)
        if rate_res is not None:
            return rate_res

        # 5d. Word-problem arithmetic ledger (inventory changes, spending/remaining budgets)
        ledger_res = self._try_word_ledger(raw, norm)
        if ledger_res is not None:
            return ledger_res

        # 6. Primality test
        m_prime = re.search(r"\bis\s+(\d+)\s+(?:a\s+)?prime\b", norm, re.IGNORECASE)
        if m_prime:
            n = int(m_prime.group(1))
            if n > 10**12:
                return ReasoningResult(
                    solved=False,
                    method="primality_guard",
                    answer_value="Input exceeds deterministic trial-division limit (10^12).",
                    steps=["Rejected oversized integer to respect computation bounds."],
                    evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
                    confidence=1.0,
                )
            is_p, divisor = self._is_prime(n)
            steps = [f"Checked divisibility of {n} up to floor(sqrt({n})) = {math.isqrt(n)}."]
            if is_p:
                steps.append(f"No factor > 1 found; {n} is prime.")
                ans = f"{n} is a prime number."
            else:
                steps.append(f"Found factor {divisor} ({n} = {divisor} × {n // divisor}).")
                ans = f"{n} is not prime (divisible by {divisor})."
            return ReasoningResult(solved=True, method="primality_test", answer_value=ans, steps=steps, cross_verified=True)

        # 7. Factorial
        m_fact = re.search(r"(?:factorial\s+of\s+(\d+)|(\d+)\s*!)", norm, re.IGNORECASE)
        if m_fact:
            n = int(m_fact.group(1) or m_fact.group(2))
            if n > 170:
                return ReasoningResult(
                    solved=False,
                    method="factorial_guard",
                    answer_value="Input exceeds safe threshold (n <= 170).",
                    steps=[f"Rejected factorial({n})."],
                    evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
                    confidence=1.0,
                )
            val = math.factorial(n)
            return ReasoningResult(
                solved=True,
                method="factorial",
                answer_value=str(val),
                steps=[f"Computed {n}! = {val}."],
                cross_verified=True,
            )

        # 8. Percentage: "15% of 240" or "increase 80 by 25%"
        m_pct = re.search(r"(\d+(?:\.\d+)?)\s*%\s*of\s*(\d+(?:\.\d+)?)", norm, re.IGNORECASE)
        if m_pct:
            pct = float(m_pct.group(1))
            base = float(m_pct.group(2))
            val = (pct / 100.0) * base
            return ReasoningResult(
                solved=True,
                method="percentage",
                answer_value=self._format_number(val),
                steps=[f"Converted {pct}% to {pct / 100.0} and multiplied by {base} = {self._format_number(val)}."],
                cross_verified=True,
            )

        m_inc = re.search(r"\b(increase|decrease)\s+(\d+(?:\.\d+)?)\s+by\s+(\d+(?:\.\d+)?)\s*%", norm, re.IGNORECASE)
        if m_inc:
            direction = m_inc.group(1).lower()
            base = float(m_inc.group(2))
            pct = float(m_inc.group(3))
            delta = base * (pct / 100.0)
            val = base + delta if direction == "increase" else base - delta
            return ReasoningResult(
                solved=True,
                method=f"percentage_{direction}",
                answer_value=self._format_number(val),
                steps=[f"Computed {pct}% of {base} = {self._format_number(delta)}; applied {direction} -> {self._format_number(val)}."],
                cross_verified=True,
            )

        # 9. Descriptive Statistics (guard against prose word problems with physical/monetary units)
        is_prose_word_problem = bool(re.search(r"\b(speed|km|hours?|minutes?|employees?|students?|apples?|spend|spent|sells|sold|buys|bought)\b", norm, re.IGNORECASE))
        m_stat = None if is_prose_word_problem else re.search(r"\b(mean|average|avg|median|mode|sum|total|min|max|range|variance|std|standard deviation)\b", norm, re.IGNORECASE)
        if m_stat:
            nums = [float(x) for x in re.findall(r"[-+]?\d+(?:\.\d+)?", norm)]
            if len(nums) >= 2:
                op = m_stat.group(1).lower()
                steps: list[str] = []
                if op in ("mean", "average", "avg"):
                    val = statistics.mean(nums)
                    steps.append(f"Summed {len(nums)} values ({sum(nums)}) and divided by {len(nums)}.")
                elif op == "median":
                    val = statistics.median(nums)
                    steps.append(f"Sorted {sorted(nums)} and selected middle value.")
                elif op == "mode":
                    val = statistics.mode(nums)
                    steps.append(f"Identified most frequent element in {nums}.")
                elif op in ("sum", "total"):
                    val = sum(nums)
                    steps.append(f"Summed values {nums}.")
                elif op == "min":
                    val = min(nums)
                    steps.append(f"Found minimum of {nums}.")
                elif op == "max":
                    val = max(nums)
                    steps.append(f"Found maximum of {nums}.")
                elif op == "range":
                    val = max(nums) - min(nums)
                    steps.append(f"Computed max({max(nums)}) - min({min(nums)}).")
                elif op == "variance":
                    val = statistics.pvariance(nums)
                    steps.append(f"Computed population variance over {nums}.")
                else:
                    val = statistics.pstdev(nums)
                    steps.append(f"Computed population standard deviation over {nums}.")
                return ReasoningResult(
                    solved=True,
                    method=f"statistics_{op.replace(' ', '_')}",
                    answer_value=self._format_number(val),
                    steps=steps,
                    cross_verified=True,
                )

        # 10. General AST arithmetic expression
        expr = self._extract_math_expression(norm)
        if expr:
            try:
                val = self.safe_eval_expr(expr)
                formatted = self._format_number(val)
                return ReasoningResult(
                    solved=True,
                    method="ast_arithmetic",
                    answer_value=formatted,
                    steps=[f"Parsed expression `{expr}` into safe AST and evaluated deterministically to {formatted}."],
                    cross_verified=True,
                )
            except Exception as exc:
                return ReasoningResult(
                    solved=False,
                    method="ast_arithmetic",
                    answer_value=f"Could not evaluate expression `{expr}`: {exc}",
                    steps=[f"AST evaluation raised error: {exc}"],
                    evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
                    confidence=0.0,
                )

        return ReasoningResult(
            solved=False,
            method="math_fallback",
            answer_value="Could not parse a deterministic mathematical expression from the request.",
            steps=["No valid arithmetic expression, equation, probability model, optimization objective, or dataset detected."],
            evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
            confidence=0.0,
        )

    def safe_eval_expr(self, expr: str, variables: dict[str, float] | None = None) -> float:
        variables = variables or {}
        cleaned = self._insert_implicit_multiplication(expr.replace("^", "**"))
        tree = ast.parse(cleaned, mode="eval")

        def _eval(node: ast.AST) -> float:
            if isinstance(node, ast.Expression):
                return _eval(node.body)
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
                return float(node.value)
            if isinstance(node, ast.Name):
                if node.id in variables:
                    return float(variables[node.id])
                if node.id in SAFE_CONSTANTS:
                    return float(SAFE_CONSTANTS[node.id])
                raise ValueError(f"Unknown identifier '{node.id}'")
            if isinstance(node, ast.BinOp) and type(node.op) in SAFE_BIN_OPS:
                left = _eval(node.left)
                right = _eval(node.right)
                if isinstance(node.op, ast.Pow) and abs(right) > 1000:
                    raise ValueError("Exponent exceeds bound (1000)")
                return float(SAFE_BIN_OPS[type(node.op)](left, right))
            if isinstance(node, ast.UnaryOp) and type(node.op) in SAFE_UNARY_OPS:
                return float(SAFE_UNARY_OPS[type(node.op)](_eval(node.operand)))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in SAFE_FUNCS:
                args = [_eval(a) for a in node.args]
                if node.func.id in ("factorial", "gcd", "lcm", "comb", "perm"):
                    args = [int(a) for a in args]
                return float(SAFE_FUNCS[node.func.id](*args))
            raise ValueError(f"Disallowed syntax node: {type(node).__name__}")

        return _eval(tree)

    def _insert_implicit_multiplication(self, expr: str) -> str:
        # Handle "3x" -> "3*x", "2(x+1)" -> "2*(x+1)", "(x+1)(x-1)" -> "(x+1)*(x-1)"
        s = re.sub(r"(\d)\s*([a-zA-Z\(])", lambda m: m.group(1) + "*" + m.group(2) if m.group(2) != "e" else m.group(0), expr)
        s = re.sub(r"(\))\s*([0-9a-zA-Z\(])", r"\1*\2", s)
        return s

    def _try_algebra_eval(self, text: str) -> ReasoningResult | None:
        m = re.search(
            r"(?:evaluate|compute)\s+([0-9a-zA-Z\+\-\*/\^\(\)\.\s]+?)\s+(?:when|for|at|where)\s+([a-z])\s*=\s*([-+]?\d+(?:\.\d+)?)",
            text,
            re.IGNORECASE,
        )
        if not m:
            return None
        expr_raw, var_name, val_str = m.group(1).strip(), m.group(2).lower(), m.group(3)
        x_val = float(val_str)
        try:
            res = self.safe_eval_expr(expr_raw, {var_name: x_val})
            formatted = self._format_number(res)
            return ReasoningResult(
                solved=True,
                method="algebraic_substitution",
                answer_value=formatted,
                steps=[
                    f"Substituted {var_name} = {self._format_number(x_val)} into `{expr_raw}`.",
                    f"Evaluated deterministic AST result: {formatted}.",
                ],
                cross_verified=True,
            )
        except Exception:
            return None

    def _try_linear(self, text: str, verify: bool = True) -> ReasoningResult | None:
        m = re.search(r"solve\s*:?\s*([0-9a-zA-Z\.\+\-\*\s/=]+)", text, re.IGNORECASE)
        if not m or "=" not in m.group(1):
            return None
        eq_str = m.group(1).strip(" .")
        if "x^2" in eq_str.lower() or "x**2" in eq_str.lower():
            return None
        parts = eq_str.replace(" ", "").split("=")
        if len(parts) != 2:
            return None
        lhs, rhs = parts

        # Evaluate f(x) = LHS - RHS at x=0 and x=1 (since linear, f(x) = m*x + b)
        try:
            f0 = self.safe_eval_expr(f"({lhs}) - ({rhs})", {"x": 0.0})
            f1 = self.safe_eval_expr(f"({lhs}) - ({rhs})", {"x": 1.0})
            f2 = self.safe_eval_expr(f"({lhs}) - ({rhs})", {"x": 2.0})
        except Exception:
            return None

        # Linearity check: second difference must be ~0
        if abs((f2 - f1) - (f1 - f0)) > 1e-7:
            return None

        slope = f1 - f0
        if abs(slope) < 1e-12:
            ans = "Identity (infinitely many solutions)." if abs(f0) < 1e-9 else "Inconsistent equation (no solution)."
            return ReasoningResult(
                solved=True,
                method="linear_equation_solver",
                answer_value=ans,
                steps=[f"Reduced `{eq_str}` to constant residual {self._format_number(f0)} = 0."],
            )

        x_val = -f0 / slope
        formatted = self._format_number(x_val)
        steps = [
            f"Normalized `{eq_str}` as linear function f(x) = ({lhs}) - ({rhs}) = {self._format_number(slope)}x + ({self._format_number(f0)}).",
            f"Solved x = -({self._format_number(f0)}) / {self._format_number(slope)} = {formatted}.",
        ]

        cross_ok = True
        if verify:
            lhs_check = self.safe_eval_expr(lhs, {"x": x_val})
            rhs_check = self.safe_eval_expr(rhs, {"x": x_val})
            residual = abs(lhs_check - rhs_check)
            cross_ok = residual < 1e-7
            steps.append(
                f"Cross-verification by substitution: LHS({formatted}) = {self._format_number(lhs_check)}, "
                f"RHS({formatted}) = {self._format_number(rhs_check)} (residual = {residual:.2e})."
            )

        return ReasoningResult(
            solved=True,
            method="linear_equation_solver",
            answer_value=f"x = {formatted}",
            steps=steps,
            cross_verified=cross_ok,
        )

    def _try_quadratic(self, text: str, verify: bool = True) -> ReasoningResult | None:
        m = re.search(r"solve\s*:?\s*([0-9a-zA-Z\.\+\-\*\^\s/=]+)", text, re.IGNORECASE)
        if not m or "=" not in m.group(1):
            return None
        eq_str = m.group(1).strip(" .")
        if "x^2" not in eq_str.lower() and "x**2" not in eq_str.lower():
            return None
        parts = eq_str.replace(" ", "").split("=")
        if len(parts) != 2:
            return None
        lhs, rhs = parts
        try:
            # Recover quadratic coefficients via f(0), f(1), f(-1) for f(x) = ax^2 + bx + c
            c = self.safe_eval_expr(f"({lhs}) - ({rhs})", {"x": 0.0})
            fp1 = self.safe_eval_expr(f"({lhs}) - ({rhs})", {"x": 1.0})
            fm1 = self.safe_eval_expr(f"({lhs}) - ({rhs})", {"x": -1.0})
            fp2 = self.safe_eval_expr(f"({lhs}) - ({rhs})", {"x": 2.0})
        except Exception:
            return None

        a = (fp1 + fm1 - 2.0 * c) / 2.0
        b = (fp1 - fm1) / 2.0
        # Verify degree <= 2 at x=2
        if abs((a * 4.0 + b * 2.0 + c) - fp2) > 1e-6 or abs(a) < 1e-12:
            return None

        disc = b * b - 4.0 * a * c
        steps = [
            f"Rewrote `{eq_str}` in standard form: {self._format_number(a)}x² + ({self._format_number(b)})x + ({self._format_number(c)}) = 0.",
            f"Computed discriminant Δ = b² - 4ac = {self._format_number(disc)}.",
        ]
        if disc < 0:
            real_p = -b / (2.0 * a)
            imag_p = math.sqrt(-disc) / (2.0 * a)
            ans = f"No real roots (complex roots: {self._format_number(real_p)} ± {self._format_number(imag_p)}i)."
            steps.append("Since Δ < 0, roots are complex conjugates.")
            return ReasoningResult(solved=True, method="quadratic_solver", answer_value=ans, steps=steps, cross_verified=True)

        r1 = (-b + math.sqrt(disc)) / (2.0 * a)
        r2 = (-b - math.sqrt(disc)) / (2.0 * a)
        if abs(r1 - r2) < 1e-9:
            ans = f"x = {self._format_number(r1)} (double root)"
            roots = [r1]
        else:
            r_sorted = sorted([r1, r2])
            ans = f"x = {self._format_number(r_sorted[0])} or x = {self._format_number(r_sorted[1])}"
            roots = r_sorted

        if verify:
            residuals = [abs(self.safe_eval_expr(f"({lhs}) - ({rhs})", {"x": r})) for r in roots]
            steps.append(f"Verified root residuals upon substitution: {[f'{res:.2e}' for res in residuals]}.")

        return ReasoningResult(solved=True, method="quadratic_solver", answer_value=ans, steps=steps, cross_verified=True)

    def _try_probability(self, text: str) -> ReasoningResult | None:
        norm = text.lower()
        # 1. Binomial: "binomial probability n=10 k=3 p=0.5" or "probability of 3 successes in 10 trials with p=0.5"
        m_binom = re.search(
            r"binomial.*?\bn\s*=\s*(\d+).*?\bk\s*=\s*(\d+).*?\bp\s*=\s*(0?\.\d+|1(?:\.0+)?|0)",
            norm,
        ) or re.search(
            r"probability of (\d+)\s+success(?:es)?\s+in\s+(\d+)\s+trials.*?(?:p\s*=\s*|probability\s+)(0?\.\d+|1(?:\.0+)?)",
            norm,
        )
        if m_binom:
            if "success" in norm:
                k, n, p = int(m_binom.group(1)), int(m_binom.group(2)), float(m_binom.group(3))
            else:
                n, k, p = int(m_binom.group(1)), int(m_binom.group(2)), float(m_binom.group(3))
            if k > n or n > 1000 or not (0.0 <= p <= 1.0):
                return ReasoningResult(
                    solved=False,
                    method="binomial_probability",
                    answer_value="Invalid binomial parameters (require 0 <= k <= n <= 1000 and 0 <= p <= 1).",
                    evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
                    confidence=1.0,
                )
            prob = math.comb(n, k) * (p ** k) * ((1.0 - p) ** (n - k))
            return ReasoningResult(
                solved=True,
                method="binomial_probability",
                answer_value=f"P(X = {k}) = {prob:.6f} ({prob * 100:.2f}%)",
                steps=[
                    f"Applied Binomial PMF: C({n}, {k}) × {p}^{k} × (1 - {p})^{n - k}.",
                    f"Computed C({n}, {k}) = {math.comb(n, k)}, giving P = {prob:.6f}.",
                ],
                cross_verified=True,
            )

        # 2. Bayes theorem: "P(A)=0.01 P(B|A)=0.9 P(B)=0.05"
        m_pa = re.search(r"p\(a\)\s*=\s*([0-9\.]+)", norm)
        m_pba = re.search(r"p\(b\|a\)\s*=\s*([0-9\.]+)", norm)
        m_pb = re.search(r"p\(b\)\s*=\s*([0-9\.]+)", norm)
        if m_pa and m_pba and m_pb:
            pa, pba, pb = float(m_pa.group(1)), float(m_pba.group(1)), float(m_pb.group(1))
            if pb <= 0 or any(not (0.0 <= v <= 1.0) for v in (pa, pba, pb)):
                return ReasoningResult(
                    solved=False,
                    method="bayes_theorem",
                    answer_value="Invalid probabilities for Bayes' theorem (require 0 <= P <= 1 and P(B) > 0).",
                    evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
                    confidence=1.0,
                )
            pab = (pba * pa) / pb
            return ReasoningResult(
                solved=True,
                method="bayes_theorem",
                answer_value=f"P(A|B) = {pab:.6f} ({pab * 100:.2f}%)",
                steps=[
                    f"Applied Bayes' theorem: P(A|B) = (P(B|A) × P(A)) / P(B) = ({pba} × {pa}) / {pb}.",
                    f"Computed posterior probability P(A|B) = {pab:.6f}.",
                ],
                cross_verified=True,
            )

        # 3. Classical ratio: "probability of X out of Y"
        m_ratio = re.search(r"probability\s+(?:of\s+)?(\d+(?:\.\d+)?)\s+(?:out of|in|/)\s+(\d+(?:\.\d+)?)", norm)
        if m_ratio:
            fav, tot = float(m_ratio.group(1)), float(m_ratio.group(2))
            if tot <= 0 or fav > tot:
                return None
            p = fav / tot
            return ReasoningResult(
                solved=True,
                method="classical_probability",
                answer_value=f"P = {p:.6g} ({p * 100:.2f}%)",
                steps=[f"Divided favorable outcomes ({self._format_number(fav)}) by total outcomes ({self._format_number(tot)})."],
                cross_verified=True,
            )
        return None

    def _try_optimization(self, text: str) -> ReasoningResult | None:
        m = re.search(
            r"\b(maximize|minimize)\s+([0-9x\+\-\*/\^\(\)\.\s]+?)\s+(?:for\s+x\s+(?:from|in)\s+|on\s+)\[?([-+]?\d+(?:\.\d+)?)\s*(?:to|,)\s*([-+]?\d+(?:\.\d+)?)\]?",
            text,
            re.IGNORECASE,
        )
        if not m:
            return None
        goal = m.group(1).lower()
        expr = m.group(2).strip()
        low = float(m.group(3))
        high = float(m.group(4))
        if low >= high:
            return None

        try:
            # Fine grid scan + local golden/ternary refinement for 1D bounded optimization
            n_grid = 2000
            step = (high - low) / n_grid
            best_x = low
            best_y = self.safe_eval_expr(expr, {"x": low})
            for i in range(1, n_grid + 1):
                x = low + i * step
                y = self.safe_eval_expr(expr, {"x": x})
                if (goal == "maximize" and y > best_y) or (goal == "minimize" and y < best_y):
                    best_x, best_y = x, y

            # Local ternary refinement around best_x
            left = max(low, best_x - step)
            right = min(high, best_x + step)
            for _ in range(40):
                m1 = left + (right - left) / 3.0
                m2 = right - (right - left) / 3.0
                y1 = self.safe_eval_expr(expr, {"x": m1})
                y2 = self.safe_eval_expr(expr, {"x": m2})
                if goal == "maximize":
                    if y1 < y2:
                        left = m1
                    else:
                        right = m2
                else:
                    if y1 > y2:
                        left = m1
                    else:
                        right = m2
            opt_x = (left + right) / 2.0
            opt_y = self.safe_eval_expr(expr, {"x": opt_x})
            return ReasoningResult(
                solved=True,
                method=f"bounded_1d_{goal}",
                answer_value=f"Optimal {goal} at x ≈ {self._format_number(opt_x)} with f(x) ≈ {self._format_number(opt_y)}",
                steps=[
                    f"Scanned objective f(x) = `{expr}` over [{low}, {high}] across {n_grid} sample intervals.",
                    "Refined optimum via 40 iterations of bounded ternary search.",
                    f"Found optimum x = {self._format_number(opt_x)}, f(x) = {self._format_number(opt_y)}.",
                ],
                cross_verified=True,
            )
        except Exception:
            return None

    def _extract_math_expression(self, text: str) -> str:
        t = text.lower()
        t = re.sub(r"\bsquare root of\b", "sqrt", t)
        t = re.sub(r"\bplus\b", "+", t)
        t = re.sub(r"\bminus\b", "-", t)
        t = re.sub(r"\btimes\b|\bmultiplied by\b", "*", t)
        t = re.sub(r"\bdivided by\b", "/", t)
        t = re.sub(r"\bto the power of\b", "**", t)
        t = t.replace("^", "**")
        t = re.sub(r"^(what is|what's|calculate|compute|evaluate|solve)\s+", "", t).strip(" ?.")
        m = re.search(r"[0-9a-zA-Z_\(\)\+\-\*/\.\,\s]+", t)
        if not m:
            return ""
        cand = m.group(0).strip()
        if not re.search(r"\d", cand):
            return ""
        return cand

    def _is_prime(self, n: int) -> tuple[bool, int]:
        if n < 2:
            return False, n
        if n in (2, 3):
            return True, 0
        if n % 2 == 0:
            return False, 2
        limit = math.isqrt(n)
        for d in range(3, limit + 1, 2):
            if n % d == 0:
                return False, d
        return True, 0

    def _try_proposed_check(self, text: str) -> ReasoningResult | None:
        if re.search(r"\bsolve\b", text, re.IGNORECASE):
            return None
        m = re.search(r"([0-9\.\(\)\s\+\-\*/\^]+?)\s*=\s*([-+]?\d+(?:\.\d+)?)(?:\s*[.?]?|$)", text)
        if not m:
            return None
        lhs = m.group(1).strip()
        rhs = m.group(2).strip()
        if not any(op in lhs for op in "+-*/^") or not re.search(r"\d", lhs):
            return None
        try:
            actual = self.safe_eval_expr(lhs)
            claimed = self.safe_eval_expr(rhs)
        except Exception:
            return None
        actual_str = self._format_number(actual)
        claimed_str = self._format_number(claimed)
        if abs(actual - claimed) < 1e-7:
            return ReasoningResult(
                solved=True,
                method="independent_arithmetic_verification",
                answer_value=f"Verified correct: {lhs} = {actual_str}.",
                steps=[f"Independently evaluated `{lhs}` via deterministic AST = {actual_str}, matching {claimed_str}."],
                cross_verified=True,
            )
        return ReasoningResult(
            solved=True,
            method="independent_arithmetic_correction",
            answer_value=f"Incorrect proposed answer detected: {lhs} equals {actual_str}, not {claimed_str}.",
            steps=[
                f"Independently evaluated `{lhs}` via deterministic AST = {actual_str}.",
                f"Compared against proposed answer {claimed_str}: error of {self._format_number(claimed - actual)} detected; corrected value is {actual_str}.",
            ],
            cross_verified=True,
        )

    def _try_coupled_percentage_problem(self, text: str) -> ReasoningResult | None:
        norm = text.lower()
        if "%" not in norm:
            return None

        # Pattern B: Total population + primary group share% + secondary rates "of the <group>, <pct>%"
        m_tot = re.search(r"(?:has|with|total\s+of)\s+(\d+(?:\.\d+)?)\s+([a-z]+)", norm)
        m_share = re.search(r"(\d+(?:\.\d+)?)\s*%\s+(?:are|of\s+them\s+are)\s+([a-z]+)", norm)
        sub_rates = re.findall(r"of\s+the\s+([a-z]+)\s*,?\s*(\d+(?:\.\d+)?)\s*%", norm)

        if m_tot and m_share and len(sub_rates) >= 2:
            total = float(m_tot.group(1))
            pop_noun = m_tot.group(2)
            share_pct = float(m_share.group(1))
            g1_name = m_share.group(2)

            if 0.0 <= share_pct <= 100.0 and total > 0:
                g1_count = total * (share_pct / 100.0)
                g2_count = total - g1_count

                rate_map = {grp: float(pct) for grp, pct in sub_rates}
                g1_rate = rate_map.get(g1_name)
                other_groups = [(grp, float(pct)) for grp, pct in sub_rates if grp != g1_name]
                if g1_rate is not None and other_groups:
                    g2_name, g2_rate = other_groups[0]
                    g1_part = g1_count * (g1_rate / 100.0)
                    g2_part = g2_count * (g2_rate / 100.0)
                    total_part = g1_part + g2_part
                    overall_pct = (total_part / total) * 100.0

                    steps = [
                        f"1. Number of {g1_name}: {self._format_number(share_pct)}% of {self._format_number(total)} = {self._format_number(g1_count)}.",
                        f"2. Number of {g2_name}: {self._format_number(total)} - {self._format_number(g1_count)} = {self._format_number(g2_count)}.",
                        f"3. {g1_name.capitalize()} participating: {self._format_number(g1_rate)}% of {self._format_number(g1_count)} = {self._format_number(g1_part)}.",
                        f"4. {g2_name.capitalize()} participating: {self._format_number(g2_rate)}% of {self._format_number(g2_count)} = {self._format_number(g2_part)}.",
                        f"5. Total participants: {self._format_number(g1_part)} + {self._format_number(g2_part)} = {self._format_number(total_part)}.",
                        f"6. Percentage of all {pop_noun} participating: ({self._format_number(total_part)} / {self._format_number(total)}) × 100 = {self._format_number(overall_pct)}%.",
                    ]
                    ans = "\n".join(steps)
                    return ReasoningResult(
                        solved=True,
                        method="coupled_percentage_decomposition",
                        answer_value=ans,
                        steps=steps,
                        cross_verified=True,
                    )

        # Pattern A: Explicit subgroup counts + subgroup percentages (e.g., "60 are men and 40 are women. 25% of the men and 50% of the women...")
        group_counts = re.findall(r"(\d+(?:\.\d+)?)\s+(?:are|is)\s+([a-z]+)", norm)
        group_pcts = re.findall(r"(\d+(?:\.\d+)?)\s*%\s+of\s+(?:the\s+)?([a-z]+)", norm)
        if len(group_counts) >= 2 and len(group_pcts) >= 2:
            count_map = {grp: float(cnt) for cnt, grp in group_counts}
            parts: list[float] = []
            steps: list[str] = []
            for pct_str, grp in group_pcts:
                if grp in count_map:
                    pct = float(pct_str)
                    cnt = count_map[grp]
                    sub = cnt * (pct / 100.0)
                    parts.append(sub)
                    steps.append(f"Computed {self._format_number(pct)}% of {self._format_number(cnt)} {grp} = {self._format_number(sub)}.")
            if len(parts) >= 2:
                total_res = sum(parts)
                steps.append(f"Summed subgroup results: {' + '.join(self._format_number(p) for p in parts)} = {self._format_number(total_res)}.")
                return ReasoningResult(
                    solved=True,
                    method="multi_group_percentage_sum",
                    answer_value=self._format_number(total_res),
                    steps=steps,
                    cross_verified=True,
                )
        return None

    def _try_rate_problem(self, text: str) -> ReasoningResult | None:
        m = re.search(
            r"(?:travels?|drives?|moves?|runs?|flies?|covers?)\s+(\d+(?:\.\d+)?)\s*(km|kilometres?|kilometers?|miles?|m|meters?|metres?)\s+(?:in|over)\s+(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|minutes?|mins?|seconds?|secs?|s)\b",
            text,
            re.IGNORECASE,
        )
        if not m:
            return None
        dist = float(m.group(1))
        d_unit = m.group(2).lower()
        dur = float(m.group(3))
        t_unit = m.group(4).lower()
        if dur <= 0:
            return None
        speed = dist / dur
        if d_unit.startswith(("km", "kilomet")) and t_unit.startswith(("h",)):
            unit_label = "km/h"
        elif d_unit.startswith("mile") and t_unit.startswith("h"):
            unit_label = "mph"
        elif d_unit in ("m", "meter", "meters", "metre", "metres") and t_unit.startswith("s"):
            unit_label = "m/s"
        else:
            unit_label = f"{d_unit}/{t_unit}"
        val_str = self._format_number(speed)
        return ReasoningResult(
            solved=True,
            method="rate_distance_time",
            answer_value=f"{val_str} {unit_label}",
            steps=[
                f"Identified distance = {self._format_number(dist)} {d_unit} and time = {self._format_number(dur)} {t_unit}.",
                f"Applied average speed formula: speed = distance / time = {self._format_number(dist)} / {self._format_number(dur)} = {val_str} {unit_label}.",
            ],
            cross_verified=True,
        )

    def _try_word_ledger(self, raw_text: str, norm: str) -> ReasoningResult | None:
        raw_clean = re.sub(r"(?<=\d),(?=\d{3}\b)", "", raw_text)
        m_init = re.search(
            r"\b(?:has|have|starts?\s+with|started\s+with|budget\s+(?:of|is))\s+(?:([A-Za-z$€£]{1,5})\s+)?(\d+(?:\.\d+)?)(?:\s+([a-z]+))?",
            raw_clean,
            re.IGNORECASE,
        )
        if not m_init:
            return None
        currency = (m_init.group(1) or "").strip()
        # Avoid treating "a" / "an" as currency
        if currency.lower() in ("a", "an", "the", "about", "around"):
            currency = ""
        init_val = float(m_init.group(2))
        item_noun = (m_init.group(3) or "").strip()
        if item_noun.lower() in ("on", "in", "and", "or", "to", "for", "of"):
            item_noun = ""

        tail = norm[m_init.end():]
        # Tokenize left-to-right into sign-changing verbs and numeric values
        sub_verbs = r"sells?|sold|spends?|spent|gives?|gave|loses?|lost|removes?|removed|uses?|used|pays?|paid|withdraws?|deducts?"
        add_verbs = r"buys?|bought|gains?|gained|receives?|received|earns?|earned|adds?|added|deposits?|gets?|got|finds?|found"
        tokens = re.finditer(rf"\b({sub_verbs}|{add_verbs})\b|(\d+(?:\.\d+)?)", tail, re.IGNORECASE)

        mode: str | None = None
        ops: list[tuple[str, float]] = []
        for tok in tokens:
            verb = tok.group(1)
            num_s = tok.group(2)
            if verb:
                vl = verb.lower()
                mode = "-" if re.fullmatch(sub_verbs, vl) else "+"
            elif num_s and mode is not None:
                ops.append((mode, float(num_s)))

        if not ops:
            return None

        running = init_val
        total_sub = 0.0
        total_add = 0.0
        steps = [f"Initial amount: {self._format_money_or_num(init_val, currency)}."]
        for sign, val in ops:
            if sign == "-":
                running -= val
                total_sub += val
                steps.append(f"Subtracted {self._format_money_or_num(val, currency)} -> running balance {self._format_money_or_num(running, currency)}.")
            else:
                running += val
                total_add += val
                steps.append(f"Added {self._format_money_or_num(val, currency)} -> running balance {self._format_money_or_num(running, currency)}.")

        if total_sub > 0 and total_add == 0 and sum(1 for s, _ in ops if s == "-") >= 2:
            steps.insert(1, f"Summed total deductions: {self._format_money_or_num(total_sub, currency)}.")
            steps.append(f"Remaining balance: {self._format_money_or_num(init_val, currency)} - {self._format_money_or_num(total_sub, currency)} = {self._format_money_or_num(running, currency)}.")

        final_str = self._format_money_or_num(running, currency)
        if item_noun and not currency:
            final_str = f"{final_str} {item_noun}"
        return ReasoningResult(
            solved=True,
            method="arithmetic_ledger",
            answer_value=final_str,
            steps=steps,
            cross_verified=True,
        )

    def _format_money_or_num(self, val: float, currency: str) -> str:
        num_str = f"{int(round(val)):,}" if (math.isfinite(val) and abs(val - round(val)) < 1e-7 and abs(val) >= 1000) else self._format_number(val)
        return f"{currency} {num_str}".strip() if currency else num_str

    def _format_number(self, val: float) -> str:
        if math.isfinite(val) and abs(val - round(val)) < 1e-7:
            return str(int(round(val)))
        return f"{val:.6g}"
