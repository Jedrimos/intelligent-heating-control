"""Weekly short report (v2.8) – HA-free, unit-tested."""
from __future__ import annotations

from typing import Optional


def text(consumption_kwh: Optional[float], saved_kwh: float, saved_eur: Optional[float],
         humid_events: dict, manual_changes: int, en: bool = False) -> str:
    def k(v):
        return f"{v:.0f}" if v >= 10 else f"{v:.1f}"
    lines = []
    if consumption_kwh is not None:
        lines.append(("Consumption: **" if en else "Verbrauch: **") + f"{k(consumption_kwh)} kWh**")
    eur = f" ≈ {saved_eur:.2f} €" if saved_eur else ""
    lines.append(("Saved by IHC: **" if en else "Durch IHC gespart: **") + f"{k(saved_kwh)} kWh**{eur}")
    humid = {r: n for r, n in (humid_events or {}).items() if n}
    if humid:
        rooms = ", ".join(f"{r} ({n}×)" for r, n in sorted(humid.items(), key=lambda x: -x[1]))
        lines.append(("Humid air: " if en else "Feuchte Luft: ") + rooms)
    if manual_changes:
        lines.append((f"Manual changes: {manual_changes}" if en else f"Von Hand verstellt: {manual_changes}×"))
    return "\n".join(f"- {line}" for line in lines)
