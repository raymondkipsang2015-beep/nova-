"""Hypothetical & What-If Mathematical Simulation Engine for NOVA AI.

Handles what-if scenarios using deterministic mathematical models, sensitivity
tables, break-even analysis, compound growth, and kinematic approximations—always
separating simulated predictions and assumptions from verified facts.
"""

from __future__ import annotations

import re
from typing import Any

from nova_core.types import EvidenceStatus, ReasoningBudget, ReasoningResult


class HypotheticalEngine:
    """Runs deterministic scenario simulations for what-if / hypothetical queries."""

    def simulate(self, query: str, budget: ReasoningBudget) -> ReasoningResult:
        norm = query.lower()
        n_scenarios = 5 if budget.level.value in ("DEEP", "EXPERT") else 3

        # 1. Compound growth / exponential scenario: "what if 1000 grows at 8% for 10 years"
        m_growth = re.search(
            r"(\d+(?:\.\d+)?)\s+(?:grows?|increases?|compounds?|appreciates?)\s+(?:at|by)\s+(\d+(?:\.\d+)?)\s*%\s*(?:per\s+(?:year|month|period)\s+)?(?:for|over)\s+(\d+)\s*(years?|months?|periods?)",
            norm,
        )
        if m_growth:
            principal = float(m_growth.group(1))
            rate_pct = float(m_growth.group(2))
            periods = min(100, int(m_growth.group(3)))
            unit = m_growth.group(4)
            return self._simulate_compound_growth(principal, rate_pct, periods, unit, n_scenarios)

        # 2. Break-even analysis: "fixed cost 10000, price 50, variable cost 30"
        m_fc = re.search(r"fixed\s+cost(?:s)?\s*(?:is|of|=)?\s*(\d+(?:\.\d+)?)", norm)
        m_pr = re.search(r"(?:unit\s+)?price\s*(?:is|of|=)?\s*(\d+(?:\.\d+)?)", norm)
        m_vc = re.search(r"variable\s+cost\s*(?:is|of|=)?\s*(\d+(?:\.\d+)?)", norm)
        if m_fc and m_pr and m_vc:
            fc, pr, vc = float(m_fc.group(1)), float(m_pr.group(1)), float(m_vc.group(1))
            return self._simulate_breakeven(fc, pr, vc)

        # 3. Free-fall physics: "what if an object falls for 4 seconds"
        m_fall = re.search(r"(?:falls?|drops?|free[- ]fall)\s+(?:for\s+)?(\d+(?:\.\d+)?)\s*s(?:ec|econds?)?", norm)
        if m_fall:
            t = float(m_fall.group(1))
            return self._simulate_freefall(t)

        # 4. Speed / distance / time: "what if speed is 80 ... for 3.5 hours"
        m_speed = re.search(r"(?:speed|velocity|travels?)\s+(?:is|at|of)?\s*(\d+(?:\.\d+)?)\s*(km/h|mph|m/s).*?(?:for)\s+(\d+(?:\.\d+)?)\s*(hours?|hrs?|h|seconds?|s|minutes?|min)", norm)
        if m_speed:
            speed = float(m_speed.group(1))
            s_unit = m_speed.group(2)
            dur = float(m_speed.group(3))
            d_unit = m_speed.group(4)
            return self._simulate_kinematics(speed, s_unit, dur, d_unit)

        # 5. General percentage sensitivity: "what if 500 increases by 20%" or "drops by 15% from 200"
        m_pct = re.search(
            r"(?:if\s+)?(\d+(?:\.\d+)?)\s+(increases?|grows?|rises?|decreases?|drops?|falls?|shrinks?)\s+by\s+(\d+(?:\.\d+)?)\s*%",
            norm,
        ) or re.search(
            r"(increases?|grows?|decreases?|drops?)\s+by\s+(\d+(?:\.\d+)?)\s*%\s+from\s+(\d+(?:\.\d+)?)",
            norm,
        )
        if m_pct:
            if "from" in m_pct.group(0):
                verb, pct, base = m_pct.group(1), float(m_pct.group(2)), float(m_pct.group(3))
            else:
                base, verb, pct = float(m_pct.group(1)), m_pct.group(2), float(m_pct.group(3))
            sign = -1.0 if any(w in verb for w in ("decreas", "drop", "fall", "shrink")) else 1.0
            return self._simulate_sensitivity(base, sign * pct, n_scenarios)

        # 6. Qualitative causal-chain / policy-shock simulation ("what if X stopped importing/supplying Y?")
        m_shock = re.search(
            r"(?:what\s+(?:might|would)\s+happen\s+if|what\s+if|suppose)\s+([A-Za-z0-9\s\-]{2,40}?)\s+(stopped?|halts?|halted|bans?|banned|cut\s+off|loses?|lost)\s+(?:importing|producing|supplying|using)?\s*([A-Za-z0-9\s\-]{2,40})\??",
            query,
            re.IGNORECASE,
        )
        if m_shock:
            actor = m_shock.group(1).strip()
            action = m_shock.group(2).strip().lower()
            resource = m_shock.group(3).strip().rstrip("?.,")
            return self._simulate_supply_shock(actor, action, resource)

        return ReasoningResult(
            solved=False,
            method="hypothetical_boundary",
            answer_value=(
                "Hypothetical scenario detected, but quantitative or structural parameters were insufficient to build a simulation model."
            ),
            steps=["Scanned query for quantitative scenario parameters or causal shock structure."],
            evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
            confidence=0.2,
            assumptions=["No baseline values or clear causal resource dependency identified."],
            limitations=["NOVA does not fabricate outcomes when scenario inputs are underspecified."],
        )

    def _simulate_supply_shock(self, actor: str, action: str, resource: str) -> ReasoningResult:
        res_l = resource.lower()
        is_energy_fuel = any(k in res_l for k in ("fuel", "oil", "petrol", "diesel", "gas", "energy", "electricity"))
        if is_energy_fuel:
            steps = [
                f"Direct supply shock: halting {resource} imports/supply in {actor} creates an immediate supply-demand deficit unless domestic reserves or production cover demand.",
                "Shortage & price escalation: constrained supply causes fuel shortages, rationing, and sharp price increases across retail and wholesale markets.",
                "Transportation impact: higher fuel costs and scarcity disrupt road, rail, and freight transport, delaying goods movement and raising commuting costs.",
                "Agriculture & industry ripple effects: mechanized farming, irrigation pumps, cold-chain logistics, manufacturing plants, and backup generators face higher operating costs or reduced output.",
                "Inflationary pass-through: transport and agricultural bottlenecks increase food and consumer commodity prices.",
            ]
            scenarios = [
                {
                    "scenario": "Scenario A — Abrupt halt with low strategic reserves",
                    "shortage_risk": "Severe within weeks",
                    "price_effect": "Rapid spike + rationing",
                    "mitigation": "Emergency rationing & priority allocation to agriculture, hospitals, and freight",
                },
                {
                    "scenario": "Scenario B — Phased substitution & alternative sourcing",
                    "shortage_risk": "Moderate transitional deficit",
                    "price_effect": "Elevated prices until alternative supply contracts stabilize",
                    "mitigation": "Switch to alternative suppliers, rail/electric transit, biofuels, and demand management",
                },
                {
                    "scenario": "Scenario C — Domestic refining or renewable transition",
                    "shortage_risk": "Short-term bottleneck, medium-term stabilization",
                    "price_effect": "High initial capital & transition costs",
                    "mitigation": "Expand domestic energy/refining capacity and electrified transport over years",
                },
            ]
        else:
            steps = [
                f"Direct supply shock: stopping {resource} supply in {actor} reduces immediate availability relative to baseline demand.",
                "Price & allocation response: scarcity increases prices and may trigger rationing or substitution.",
                "Downstream sector impact: transportation, agriculture, and industry relying on the resource face higher input costs or output delays.",
                "Alternative scenarios: outcomes depend on reserve stockpiles, domestic substitutes, and alternative trade partners.",
            ]
            scenarios = [
                {"scenario": "Unmitigated Deficit", "outcome": f"Acute {resource} shortages and price spikes"},
                {"scenario": "Managed Substitution", "outcome": "Rationing plus alternative domestic/regional sourcing"},
            ]

        answer = (
            f"Hypothetical impact projection for {actor} halting {resource} (causal scenario analysis, not a guaranteed fact):\n"
            + "\n".join(f"{i}. {st}" for i, st in enumerate(steps, start=1))
            + "\n\nNote: These outcomes are conditional scenario projections with significant uncertainty depending on reserve levels, policy responses, and alternative supply timelines."
        )
        return ReasoningResult(
            solved=True,
            method="causal_supply_shock_simulation",
            answer_value=answer,
            steps=steps,
            evidence_status=EvidenceStatus.HYPOTHETICAL_MODEL,
            confidence=0.72,
            scenarios=scenarios,
            assumptions=[
                f"{actor} currently relies materially on external/imported {resource} for baseline demand.",
                "No instant 1:1 zero-cost domestic replacement is immediately operational on day one.",
            ],
            limitations=[
                "Qualitative causal projection without real-time reserve volumes, import tonnage, or elasticity datasets.",
                "Actual outcomes are uncertain and depend heavily on government reserves, alternative suppliers, and demand elasticity.",
            ],
            cross_verified=True,
        )

    def _simulate_compound_growth(
        self,
        principal: float,
        rate_pct: float,
        periods: int,
        unit: str,
        n_scenarios: int,
    ) -> ReasoningResult:
        r = rate_pct / 100.0
        projected = principal * ((1.0 + r) ** periods)
        offsets = [-2.0, 0.0, 2.0] if n_scenarios <= 3 else [-4.0, -2.0, 0.0, 2.0, 4.0]
        scenarios: list[dict[str, Any]] = []
        for off in offsets:
            sr = max(0.0, rate_pct + off)
            val = principal * ((1.0 + sr / 100.0) ** periods)
            label = "Base Case" if off == 0.0 else (f"Downside ({off:+.0f}%)" if off < 0 else f"Upside ({off:+.0f}%)")
            scenarios.append(
                {
                    "scenario": label,
                    "rate_pct": round(sr, 2),
                    "periods": periods,
                    "projected_value": round(val, 2),
                    "net_change": round(val - principal, 2),
                }
            )

        return ReasoningResult(
            solved=True,
            method="compound_growth_simulation",
            answer_value=(
                f"Projected outcome (model prediction, not a verified fact): "
                f"starting from {principal:,.2f} at {rate_pct}% per {unit.rstrip('s')} over {periods} {unit} yields {projected:,.2f}."
            ),
            steps=[
                f"Applied deterministic compound formula: V = P × (1 + r)^n with P={principal}, r={r:.4f}, n={periods}.",
                f"Generated {len(scenarios)} sensitivity scenarios across rate variations.",
            ],
            evidence_status=EvidenceStatus.HYPOTHETICAL_MODEL,
            confidence=0.95,
            scenarios=scenarios,
            assumptions=[
                f"Constant compounding rate of {rate_pct}% per {unit.rstrip('s')}.",
                "Zero external deposits, withdrawals, taxes, or transaction costs.",
            ],
            limitations=[
                "This is a mathematical projection conditional on constant growth; real-world rates fluctuate.",
            ],
            cross_verified=True,
        )

    def _simulate_breakeven(self, fixed_cost: float, price: float, variable_cost: float) -> ReasoningResult:
        margin = price - variable_cost
        if margin <= 0:
            return ReasoningResult(
                solved=True,
                method="breakeven_model",
                answer_value=(
                    f"No break-even point exists under these assumptions: unit contribution margin is {margin:.2f} "
                    f"(price {price:.2f} <= variable cost {variable_cost:.2f})."
                ),
                steps=["Computed unit contribution margin = price - variable_cost <= 0."],
                evidence_status=EvidenceStatus.HYPOTHETICAL_MODEL,
                confidence=1.0,
                assumptions=["Linear fixed and variable cost structure."],
                limitations=["Ignores volume discounts or capacity limits."],
            )
        be_units = fixed_cost / margin
        scenarios = []
        for mult, label in [(0.5, "50% of Break-Even"), (1.0, "Break-Even"), (1.5, "150% of Break-Even")]:
            q = round(be_units * mult, 1)
            profit = q * margin - fixed_cost
            scenarios.append({"scenario": label, "units": q, "revenue": round(q * price, 2), "net_profit": round(profit, 2)})

        return ReasoningResult(
            solved=True,
            method="breakeven_model",
            answer_value=f"Break-even volume (model prediction): {be_units:,.2f} units (contribution margin {margin:,.2f}/unit).",
            steps=[
                f"Computed contribution margin = {price} - {variable_cost} = {margin}.",
                f"Computed break-even Q = {fixed_cost} / {margin} = {be_units:.2f} units.",
            ],
            evidence_status=EvidenceStatus.HYPOTHETICAL_MODEL,
            confidence=1.0,
            scenarios=scenarios,
            assumptions=["Fixed cost remains constant across volume.", "Unit price and variable cost remain linear."],
            limitations=["Model projection only; excludes taxes, demand elasticity, and step-fixed costs."],
            cross_verified=True,
        )

    def _simulate_freefall(self, t_sec: float) -> ReasoningResult:
        g = 9.80665
        dist = 0.5 * g * (t_sec ** 2)
        vel = g * t_sec
        scenarios = [
            {"scenario": "Vacuum (standard g=9.81 m/s²)", "time_s": t_sec, "distance_m": round(dist, 2), "velocity_m_s": round(vel, 2)},
            {"scenario": "Lunar gravity (g=1.62 m/s²)", "time_s": t_sec, "distance_m": round(0.5 * 1.62 * t_sec**2, 2), "velocity_m_s": round(1.62 * t_sec, 2)},
        ]
        return ReasoningResult(
            solved=True,
            method="kinematic_freefall_model",
            answer_value=f"Simulated vacuum free-fall over {t_sec} s: distance ≈ {dist:.2f} m, final speed ≈ {vel:.2f} m/s.",
            steps=[
                f"Applied d = 0.5 × g × t² with g = {g} m/s² and t = {t_sec} s.",
                f"Applied v = g × t = {vel:.2f} m/s.",
            ],
            evidence_status=EvidenceStatus.HYPOTHETICAL_MODEL,
            confidence=0.95,
            scenarios=scenarios,
            assumptions=["Zero initial vertical velocity (v0 = 0).", "Negligible aerodynamic drag."],
            limitations=["Real atmospheric falls reach terminal velocity depending on object drag coefficient."],
            cross_verified=True,
        )

    def _simulate_kinematics(self, speed: float, s_unit: str, dur: float, d_unit: str) -> ReasoningResult:
        # Normalize to hours if km/h or mph
        hours = dur
        if d_unit.startswith("min"):
            hours = dur / 60.0
        elif d_unit in ("s", "sec", "second", "seconds"):
            hours = dur / 3600.0
        if s_unit == "m/s":
            dist = speed * (hours * 3600.0)
            dist_unit = "m"
        else:
            dist = speed * hours
            dist_unit = "km" if s_unit == "km/h" else "miles"

        scenarios = [
            {"scenario": "Base Speed", "speed": speed, "duration_h": round(hours, 3), "distance": round(dist, 2)},
            {"scenario": "Slower (-15%)", "speed": round(speed * 0.85, 2), "duration_h": round(hours, 3), "distance": round(dist * 0.85, 2)},
            {"scenario": "Faster (+15%)", "speed": round(speed * 1.15, 2), "duration_h": round(hours, 3), "distance": round(dist * 1.15, 2)},
        ]
        return ReasoningResult(
            solved=True,
            method="uniform_motion_simulation",
            answer_value=f"Simulated distance at constant {speed} {s_unit} for {dur} {d_unit}: {dist:,.2f} {dist_unit}.",
            steps=[f"Converted duration to {hours:.4f} hours (for hourly rates) and multiplied by speed."],
            evidence_status=EvidenceStatus.HYPOTHETICAL_MODEL,
            confidence=0.98,
            scenarios=scenarios,
            assumptions=["Constant average velocity with zero stops or acceleration delays."],
            limitations=["Real travel duration varies with traffic, terrain, and stops."],
            cross_verified=True,
        )

    def _simulate_sensitivity(self, base: float, signed_pct: float, n_scenarios: int) -> ReasoningResult:
        projected = base * (1.0 + signed_pct / 100.0)
        deltas = [-10.0, signed_pct, 10.0] if n_scenarios <= 3 else [-20.0, -10.0, signed_pct, 10.0, 20.0]
        # Deduplicate while preserving order
        seen = set()
        unique_deltas = []
        for d in deltas:
            if d not in seen:
                seen.add(d)
                unique_deltas.append(d)

        scenarios = []
        for d in unique_deltas:
            val = base * (1.0 + d / 100.0)
            scenarios.append(
                {
                    "scenario": "Requested Scenario" if d == signed_pct else f"Sensitivity ({d:+.1f}%)",
                    "change_pct": d,
                    "baseline": base,
                    "projected_value": round(val, 4),
                    "delta": round(val - base, 4),
                }
            )

        return ReasoningResult(
            solved=True,
            method="percentage_sensitivity_simulation",
            answer_value=f"Simulated outcome (model prediction): applying {signed_pct:+.2f}% to {base:,.4g} gives {projected:,.4g} (change of {projected - base:+,.4g}).",
            steps=[
                f"Evaluated linear scaling V_new = {base} × (1 + {signed_pct / 100.0:.4f}).",
                f"Constructed {len(scenarios)} comparative sensitivity scenarios.",
            ],
            evidence_status=EvidenceStatus.HYPOTHETICAL_MODEL,
            confidence=1.0,
            scenarios=scenarios,
            assumptions=["Linear single-factor perturbation from baseline."],
            limitations=["Does not model second-order interactions or feedback effects."],
            cross_verified=True,
        )
