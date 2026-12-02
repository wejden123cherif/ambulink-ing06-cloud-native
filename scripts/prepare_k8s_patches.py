"""Write environment-specific Kustomize patches as JSON (valid YAML)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path


def required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"Required GitHub Environment variable {name} is missing")
    if value.lower().endswith((".invalid", ".example")) or any(
        marker in value.lower() for marker in ("replace-me", "placeholder")
    ):
        raise ValueError(f"{name} contains an unresolved infrastructure placeholder")
    return value


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    if len(sys.argv) != 2:
        raise ValueError("Usage: prepare_k8s_patches.py <temporary-overlay-directory>")
    target = os.environ.get("TARGET", "")
    if target not in {"staging", "production"}:
        raise ValueError("TARGET must be staging or production")

    db_port = required("DB_PORT")
    if not db_port.isdecimal() or not 1 <= int(db_port) <= 65535:
        raise ValueError("DB_PORT must be an integer between 1 and 65535")
    sslmode = required("DB_SSLMODE")
    ca_path = required("DB_SSLROOTCERT")
    if sslmode != "verify-full" or ca_path != "/etc/ssl/db-ca/ca.crt":
        raise ValueError("Database TLS must use verify-full and /etc/ssl/db-ca/ca.crt")

    config = {
        "DB_HOST": required("DB_HOST"),
        "DB_PORT": db_port,
        "DB_NAME": required("DB_NAME"),
        "DB_SSLMODE": sslmode,
        "DB_SSLROOTCERT": ca_path,
    }
    image = required("FULL_IMAGE")
    if not re.fullmatch(r"ghcr\.io/[a-z0-9_.-]+/ambulink-api@sha256:[0-9a-f]{64}", image):
        raise ValueError("FULL_IMAGE must be a GHCR image pinned by SHA-256 digest")

    overlay = Path(sys.argv[1])
    if not (overlay / "kustomization.yaml").is_file():
        raise ValueError("Temporary overlay has no kustomization.yaml")
    write_json(
        overlay / "runtime-config-patch.json",
        {
            "apiVersion": "v1",
            "kind": "ConfigMap",
            "metadata": {"name": "ambulink-api-config"},
            "data": config,
        },
    )
    config_hash = hashlib.sha256(
        json.dumps(config, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    write_json(
        overlay / "runtime-deployment-patch.json",
        {
            "apiVersion": "apps/v1",
            "kind": "Deployment",
            "metadata": {"name": "ambulink-api"},
            "spec": {
                "template": {
                    "metadata": {"annotations": {"ambulink.io/config-sha256": config_hash}},
                    "spec": {"containers": [{"name": "api", "image": image}]},
                }
            },
        },
    )

    if target == "production":
        ingress_class = required("INGRESS_CLASS_NAME")
        ingress_host = required("INGRESS_HOST")
        if not re.fullmatch(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", ingress_host):
            raise ValueError("INGRESS_HOST must be a lowercase DNS hostname")
        write_json(
            overlay / "runtime-ingress-patch.json",
            [
                {"op": "replace", "path": "/spec/ingressClassName", "value": ingress_class},
                {"op": "replace", "path": "/spec/rules/0/host", "value": ingress_host},
                {"op": "replace", "path": "/spec/tls/0/hosts/0", "value": ingress_host},
            ],
        )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        print(f"Deployment configuration error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
