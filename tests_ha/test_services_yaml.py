"""services.yaml must pass Home Assistant's own selector validation (hassfest checks the
same in CI – a stray key such as `unit_of_measurement` under a boolean selector slipped
through a plain YAML check in 3.0.0)."""
from pathlib import Path

import yaml
from homeassistant.helpers import selector

SERVICES = Path(__file__).resolve().parent.parent / "custom_components" / "intelligent_heating_control" / "services.yaml"


def test_every_selector_is_valid():
    spec = yaml.safe_load(SERVICES.read_text(encoding="utf-8"))
    bad = []
    for service, desc in spec.items():
        for field, fdesc in ((desc or {}).get("fields") or {}).items():
            sel = (fdesc or {}).get("selector")
            if sel is None:
                continue
            try:
                selector.validate_selector(sel)
            except Exception as exc:  # noqa: BLE001
                bad.append(f"{service}.{field}: {exc}")
    assert not bad, "\n".join(bad)


def test_every_registered_service_is_documented():
    from custom_components.intelligent_heating_control import const
    spec = yaml.safe_load(SERVICES.read_text(encoding="utf-8"))
    names = {v for k, v in vars(const).items() if k.startswith("SERVICE_") and isinstance(v, str)}
    assert names - set(spec) == set()
