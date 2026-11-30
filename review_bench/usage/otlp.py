"""Build OpenTelemetry (OTLP/HTTP JSON) log payloads with the standard library only.

One usage event = one OTLP log record. Counting people and commands happens in the
backend (for example Grafana Loki), so no metric state is kept on the user's machine.
Spec: https://opentelemetry.io/docs/specs/otlp/#otlphttp
"""

from __future__ import annotations

import time

SERVICE = "review-bench"
EVENT = "review_bench.command"


def _value(v) -> dict:
    if isinstance(v, bool):
        return {"boolValue": v}
    if isinstance(v, int):
        return {"intValue": str(v)}
    if isinstance(v, float):
        return {"doubleValue": v}
    if isinstance(v, (list, tuple)):
        return {"arrayValue": {"values": [_value(x) for x in v]}}
    return {"stringValue": str(v)}


def _attrs(d: dict) -> list[dict]:
    return [{"key": k, "value": _value(v)} for k, v in d.items() if v is not None]


def logs_payload(event: dict, version: str, install_id: str) -> dict:
    """event: the fields from ping.build_event(). Resource carries who (anonymous) and what version."""
    now = str(time.time_ns())
    body = f"{event.get('command')} {'ok' if event.get('ok') else 'failed'}"
    return {
        "resourceLogs": [{
            "resource": {"attributes": _attrs({
                "service.name": SERVICE,
                "service.version": version,
                "service.instance.id": install_id,
                "os.type": event.get("os"),
            })},
            "scopeLogs": [{
                "scope": {"name": "review_bench.usage", "version": version},
                "logRecords": [{
                    "timeUnixNano": now,
                    "observedTimeUnixNano": now,
                    "severityNumber": 9,
                    "severityText": "INFO",
                    "body": {"stringValue": body},
                    "eventName": EVENT,
                    "attributes": _attrs({"event.name": EVENT, **{k: v for k, v in event.items() if k not in ("os",)}}),
                }],
            }],
        }]
    }
