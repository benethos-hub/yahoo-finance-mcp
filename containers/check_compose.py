"""Check the Compose files as compose resolves them, for the docker job of CI.

Takes the folder that holds ``development.json`` and ``production.json``, the
output of ``docker compose config --format json`` for each, and asserts four
things. That they are valid at all. That every service drops every
capability and cannot gain new privileges. That every published port stays
on the loopback address, Caddy in production excepted, which publishes 443
and no other port. And that each folder is what its name says: development
builds from the checkout, production pulls the published image and builds
nothing, and both keep the root file system read-only.

Run by ``.github/workflows/ci.yml``, which explains why. Standard library only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# The proxy in production, the only service that may publish beyond the
# loopback address, and only these ports.
PROXY = ("production", "caddy")
PROXY_PORTS = {("443", "tcp"), ("443", "udp")}
IMAGE = "ghcr.io/benethos-hub/benethos-yahoo-finance-mcp:"


def check(rendered: Path) -> None:
    for folder in ("development", "production"):
        text = (rendered / f"{folder}.json").read_text(encoding="utf-8")
        services = json.loads(text)["services"]
        assert services, f"the {folder} Compose file defines no services"
        if folder == "production":
            assert "caddy" in services, "production renders without its Caddy"
        for name, service in services.items():
            where = f"{folder}: {name}"
            assert service.get("cap_drop") == ["ALL"], f"{where} keeps capabilities"
            assert "no-new-privileges:true" in (service.get("security_opt") or []), (
                f"{where} may gain new privileges"
            )
            print(f"OK: {where} drops every capability, no new privileges")
            if (folder, name) == PROXY:
                published = {
                    (port.get("published"), port.get("protocol"))
                    for port in service.get("ports") or []
                }
                assert published == PROXY_PORTS, (
                    f"{where} publishes {sorted(published)}, not 443 alone"
                )
                assert service.get("read_only") is True, f"{where} is not read-only"
                assert "build" not in service, f"{where} builds instead of pulling"
                print(f"OK: {where} publishes 443 only, read-only, pulls")
                continue
            for port in service.get("ports") or []:
                host_ip = port.get("host_ip")
                assert host_ip in ("127.0.0.1", "::1"), (
                    f"{where} publishes port {port.get('published')} on "
                    f"{host_ip or 'every interface'}, not on the loopback address"
                )
                print(f"OK: {where} publishes {host_ip}:{port.get('published')}")
            assert service.get("read_only") is True, f"{where} is not read-only"
            if folder == "development":
                assert "build" in service, f"{where} does not build from the checkout"
            else:
                assert "build" not in service, f"{where} builds instead of pulling"
                assert service["image"].startswith(IMAGE), (
                    f"{where} runs {service['image']}, not the published image"
                )
            built = "builds" if folder == "development" else "pulls"
            print(f"OK: {where} is read-only and {built}")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
