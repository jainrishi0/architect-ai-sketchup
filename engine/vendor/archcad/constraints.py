"""2D geometric constraint solver (standard library only).

Method: each constraint is a residual function that is zero when satisfied.
Starting from the current geometry, the solver applies minimum-norm
Gauss-Newton steps, dx = J^T (J J^T + eps I)^-1 (-g), until every residual is
below tolerance. The minimum-norm step changes the existing geometry as little
as possible, which is the behaviour a drafter expects when one dimension is
edited and the rest of the sketch "follows".

Diagnostics come from the rank of the Jacobian:
  degrees of freedom = variables - rank
  redundant constraints = constraints - rank (consistent duplicates)
  conflicts = constraints whose residual stays above tolerance after solving

Independent implementation of textbook numerics (Gauss-Newton, Gaussian
elimination with partial pivoting); no third-party solver code is used.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Callable

Residual = Callable[[list[float]], float]


class ConstraintError(ValueError):
    """The constraint system cannot be solved as given."""


@dataclass
class Constraint:
    name: str
    residual: Residual
    variables: tuple[int, ...]


@dataclass
class SolveResult:
    converged: bool
    iterations: int
    max_residual: float
    dof: int
    rank: int
    redundant: int
    conflicts: list[str] = field(default_factory=list)


class Sketch:
    """Variables plus constraints. Points are pairs of variables (x, y)."""

    def __init__(self) -> None:
        self.values: list[float] = []
        self.names: list[str] = []
        self.constraints: list[Constraint] = []

    # -- variables ---------------------------------------------------------------
    def var(self, name: str, value: float) -> int:
        if not math.isfinite(value):
            raise ConstraintError(f"{name} must be finite")
        self.values.append(float(value))
        self.names.append(name)
        return len(self.values) - 1

    def point(self, name: str, x: float, y: float) -> tuple[int, int]:
        return self.var(f"{name}.x", x), self.var(f"{name}.y", y)

    def value(self, index: int) -> float:
        return self.values[index]

    # -- constraint helpers -------------------------------------------------------
    def add(self, name: str, residual: Residual, *variables: int) -> None:
        self.constraints.append(Constraint(name, residual, tuple(variables)))

    def fix(self, v: int, target: float, name: str = "") -> None:
        self.add(name or f"fix {self.names[v]}={target}", lambda x, v=v, t=target: x[v] - t, v)

    def equal(self, a: int, b: int, offset: float = 0.0, name: str = "") -> None:
        """x[b] - x[a] == offset (linear: alignment, gaps, widths)."""
        self.add(name or f"{self.names[b]}-{self.names[a]}={offset}", lambda x, a=a, b=b, o=offset: x[b] - x[a] - o, a, b)

    def coincident(self, p: tuple[int, int], q: tuple[int, int]) -> None:
        self.equal(p[0], q[0]); self.equal(p[1], q[1])

    def horizontal(self, p: tuple[int, int], q: tuple[int, int]) -> None:
        self.equal(p[1], q[1], name=f"horizontal {self.names[p[0]][:-2]}-{self.names[q[0]][:-2]}")

    def vertical(self, p: tuple[int, int], q: tuple[int, int]) -> None:
        self.equal(p[0], q[0], name=f"vertical {self.names[p[0]][:-2]}-{self.names[q[0]][:-2]}")

    def distance(self, p: tuple[int, int], q: tuple[int, int], d: float) -> None:
        if d <= 0:
            raise ConstraintError("distance must be positive")
        # Residual in length units (not squared) keeps tolerances meaningful.
        self.add(f"distance {self.names[p[0]][:-2]}-{self.names[q[0]][:-2]}={d}",
                 lambda x, p=p, q=q, d=d: math.hypot(x[q[0]] - x[p[0]], x[q[1]] - x[p[1]]) - d, *p, *q)

    def perpendicular(self, a: tuple[tuple[int, int], tuple[int, int]], b: tuple[tuple[int, int], tuple[int, int]]) -> None:
        def r(x: list[float], a=a, b=b) -> float:
            ux, uy = x[a[1][0]] - x[a[0][0]], x[a[1][1]] - x[a[0][1]]
            vx, vy = x[b[1][0]] - x[b[0][0]], x[b[1][1]] - x[b[0][1]]
            return (ux * vx + uy * vy) / max(math.hypot(ux, uy) * math.hypot(vx, vy), 1e-9)
        self.add("perpendicular", r, *a[0], *a[1], *b[0], *b[1])

    def parallel(self, a: tuple[tuple[int, int], tuple[int, int]], b: tuple[tuple[int, int], tuple[int, int]]) -> None:
        def r(x: list[float], a=a, b=b) -> float:
            ux, uy = x[a[1][0]] - x[a[0][0]], x[a[1][1]] - x[a[0][1]]
            vx, vy = x[b[1][0]] - x[b[0][0]], x[b[1][1]] - x[b[0][1]]
            return (ux * vy - uy * vx) / max(math.hypot(ux, uy) * math.hypot(vx, vy), 1e-9)
        self.add("parallel", r, *a[0], *a[1], *b[0], *b[1])

    def angle(self, a: tuple[tuple[int, int], tuple[int, int]], b: tuple[tuple[int, int], tuple[int, int]], degrees: float) -> None:
        def r(x: list[float], a=a, b=b, t=math.radians(degrees)) -> float:
            ux, uy = x[a[1][0]] - x[a[0][0]], x[a[1][1]] - x[a[0][1]]
            vx, vy = x[b[1][0]] - x[b[0][0]], x[b[1][1]] - x[b[0][1]]
            d = math.atan2(ux * vy - uy * vx, ux * vx + uy * vy) - t
            return math.atan2(math.sin(d), math.cos(d))  # wrapped to (-pi, pi]
        self.add(f"angle={degrees}", r, *a[0], *a[1], *b[0], *b[1])

    def point_on_line(self, p: tuple[int, int], line: tuple[tuple[int, int], tuple[int, int]]) -> None:
        def r(x: list[float], p=p, line=line) -> float:
            (ax, ay), (bx, by) = (x[line[0][0]], x[line[0][1]]), (x[line[1][0]], x[line[1][1]])
            return ((bx - ax) * (x[p[1]] - ay) - (by - ay) * (x[p[0]] - ax)) / max(math.hypot(bx - ax, by - ay), 1e-9)
        self.add("point on line", r, *p, *line[0], *line[1])

    # -- solving -----------------------------------------------------------------
    def residuals(self, x: list[float] | None = None) -> list[float]:
        x = self.values if x is None else x
        return [c.residual(x) for c in self.constraints]

    def jacobian(self, x: list[float]) -> list[list[float]]:
        rows = []
        for c in self.constraints:
            row = [0.0] * len(x)
            base = c.residual(x)
            for v in c.variables:
                h = 1e-6 * max(1.0, abs(x[v]))
                x[v] += h
                row[v] = (c.residual(x) - base) / h
                x[v] -= h
            rows.append(row)
        return rows

    def solve(self, tol: float = 1e-6, max_iter: int = 60) -> SolveResult:
        if not self.constraints:
            return SolveResult(True, 0, 0.0, len(self.values), 0, 0)
        x = list(self.values)
        it = 0
        for it in range(1, max_iter + 1):
            g = self.residuals(x)
            if max(abs(v) for v in g) <= tol:
                break
            J = self.jacobian(x)
            # minimum-norm step: dx = J^T (J J^T + eps I)^-1 (-g)
            m = len(J)
            JJt = [[sum(J[i][k] * J[j][k] for k in range(len(x))) for j in range(m)] for i in range(m)]
            for i in range(m):
                JJt[i][i] += 1e-10
            y = _solve_linear(JJt, [-v for v in g])
            dx = [sum(J[i][k] * y[i] for i in range(m)) for k in range(len(x))]
            # backtracking keeps the step from overshooting on nonlinear constraints
            step, before = 1.0, sum(v * v for v in g)
            while step > 1e-4:
                trial = [a + step * d for a, d in zip(x, dx)]
                if sum(v * v for v in self.residuals(trial)) < before:
                    x = trial
                    break
                step /= 2
            else:
                break
        final = self.residuals(x)
        rank = _rank(self.jacobian(x))
        conflicts = [c.name for c, v in zip(self.constraints, final) if abs(v) > tol]
        converged = not conflicts
        if converged:
            self.values = x
        return SolveResult(converged, it, max(abs(v) for v in final), len(x) - rank, rank, len(self.constraints) - rank, conflicts)


def _solve_linear(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting (in place on copies)."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-14:
            continue  # singular direction: leave it, the regularisation term keeps it bounded
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(col + 1, n):
            f = m[r][col] / m[col][col]
            if f:
                for k in range(col, n + 1):
                    m[r][k] -= f * m[col][k]
    out = [0.0] * n
    for r in range(n - 1, -1, -1):
        if abs(m[r][r]) < 1e-14:
            continue
        out[r] = (m[r][n] - sum(m[r][k] * out[k] for k in range(r + 1, n))) / m[r][r]
    return out


def _rank(rows: list[list[float]], tol: float = 1e-7) -> int:
    m = [r[:] for r in rows]
    rank, cols = 0, len(m[0]) if m else 0
    for col in range(cols):
        pivot = max(range(rank, len(m)), key=lambda r: abs(m[r][col]), default=None)
        if pivot is None or abs(m[pivot][col]) < tol:
            continue
        m[rank], m[pivot] = m[pivot], m[rank]
        for r in range(len(m)):
            if r != rank and m[r][col]:
                f = m[r][col] / m[rank][col]
                m[r] = [a - f * c for a, c in zip(m[r], m[rank])]
        rank += 1
        if rank == len(m):
            break
    return rank
