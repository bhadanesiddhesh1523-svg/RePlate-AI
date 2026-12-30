"""Production & staging smoke test script for RescueBite AI.

Usage:
    python scripts/smoke_test.py \
      --frontend-url https://app.example.com \
      --backend-url https://api.example.com \
      --require-https
"""

from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass

import requests
from scripts.seed_demo import verify_no_demo_data


@dataclass(frozen=True)
class SmokeCheckResult:
    name: str
    passed: bool
    detail: str


def run_smoke_checks(
    *,
    backend_url: str,
    frontend_url: str | None = None,
    require_https: bool = False,
    cron_secret: str | None = None,
    check_no_demo_db_url: str | None = None,
    timeout_seconds: float = 15.0,
) -> list[SmokeCheckResult]:
    """Run non-destructive end-to-end smoke checks against live URLs."""
    results: list[SmokeCheckResult] = []
    backend = backend_url.rstrip("/")
    frontend = frontend_url.rstrip("/") if frontend_url else None

    if require_https:
        https_ok = backend.startswith("https://") and (
            frontend is None or frontend.startswith("https://")
        )
        results.append(
            SmokeCheckResult(
                "https_urls",
                https_ok,
                "Target URLs use https://" if https_ok else "Non-HTTPS URL supplied",
            )
        )

    # 1. Backend /health & /api/v1/health
    for path in ("/health", "/api/v1/health"):
        try:
            resp = requests.get(f"{backend}{path}", timeout=timeout_seconds)
            data = resp.json()
            has_headers = (
                resp.headers.get("X-Content-Type-Options") == "nosniff"
                and resp.headers.get("X-Frame-Options") == "DENY"
                and bool(resp.headers.get("X-Request-ID"))
            )
            hsts_ok = (not require_https) or (
                "max-age=" in resp.headers.get("Strict-Transport-Security", "")
            )
            ok = resp.status_code == 200 and data.get("status") == "ok" and has_headers and hsts_ok
            results.append(
                SmokeCheckResult(
                    f"backend_{path}",
                    ok,
                    (
                        f"HTTP {resp.status_code}, status={data.get('status')}, "
                        f"headers={has_headers}, hsts={hsts_ok}"
                    ),
                )
            )
        except Exception as exc:
            results.append(SmokeCheckResult(f"backend_{path}", False, str(exc)))

    # 2. Backend /api/v1/ready
    try:
        resp = requests.get(f"{backend}/api/v1/ready", timeout=timeout_seconds)
        data = resp.json()
        db_check = data.get("checks", {}).get("database")
        ok = resp.status_code == 200 and data.get("status") == "ok" and db_check == "ok"
        results.append(
            SmokeCheckResult(
                "backend_ready",
                ok,
                f"HTTP {resp.status_code}, status={data.get('status')}, database={db_check}",
            )
        )
    except Exception as exc:
        results.append(SmokeCheckResult("backend_ready", False, str(exc)))

    # 3. CORS exact allowlist check (reject untrusted origin, allow frontend origin if given)
    try:
        blocked = requests.options(
            f"{backend}/api/v1/health",
            headers={
                "Origin": "https://untrusted.example.invalid",
                "Access-Control-Request-Method": "GET",
            },
            timeout=timeout_seconds,
        )
        blocked_ok = "access-control-allow-origin" not in {
            k.lower(): v for k, v in blocked.headers.items()
        }
        allow_ok = True
        detail = f"untrusted_blocked={blocked_ok}"
        if frontend:
            allowed = requests.options(
                f"{backend}/api/v1/health",
                headers={
                    "Origin": frontend,
                    "Access-Control-Request-Method": "GET",
                },
                timeout=timeout_seconds,
            )
            acao = allowed.headers.get("access-control-allow-origin")
            allow_ok = acao == frontend
            detail += f", allowed_origin={acao!r}"
        results.append(SmokeCheckResult("cors_allowlist", blocked_ok and allow_ok, detail))
    except Exception as exc:
        results.append(SmokeCheckResult("cors_allowlist", False, str(exc)))

    # 4. Unauthenticated protected endpoint rejection
    try:
        resp = requests.get(f"{backend}/api/v1/me", timeout=timeout_seconds)
        ok = resp.status_code == 401
        results.append(
            SmokeCheckResult("auth_boundary", ok, f"/api/v1/me -> HTTP {resp.status_code}")
        )
    except Exception as exc:
        results.append(SmokeCheckResult("auth_boundary", False, str(exc)))

    # 5. Internal cron endpoint rejects invalid secret
    try:
        resp = requests.post(
            f"{backend}/api/v1/internal/jobs/expire_listings",
            headers={"X-Cron-Secret": "invalid-smoke-test-secret"},
            timeout=timeout_seconds,
        )
        ok = resp.status_code == 403
        results.append(
            SmokeCheckResult("cron_secret_guard", ok, f"invalid secret -> HTTP {resp.status_code}")
        )
    except Exception as exc:
        results.append(SmokeCheckResult("cron_secret_guard", False, str(exc)))

    # 6. Optional authorized cron check_invariants run
    if cron_secret:
        try:
            resp = requests.post(
                f"{backend}/api/v1/internal/jobs/check_invariants",
                headers={"X-Cron-Secret": cron_secret},
                timeout=timeout_seconds,
            )
            ok = resp.status_code == 200
            results.append(
                SmokeCheckResult("cron_check_invariants", ok, f"HTTP {resp.status_code}")
            )
        except Exception as exc:
            results.append(SmokeCheckResult("cron_check_invariants", False, str(exc)))

    # 7. Frontend public routes + Next.js /api rewrite to backend
    if frontend:
        for path in ("/", "/login"):
            try:
                resp = requests.get(f"{frontend}{path}", timeout=timeout_seconds)
                hsts_ok = (not require_https) or (
                    "max-age=" in resp.headers.get("Strict-Transport-Security", "")
                )
                ok = resp.status_code == 200 and hsts_ok
                results.append(
                    SmokeCheckResult(
                        f"frontend_{path}",
                        ok,
                        f"HTTP {resp.status_code}, hsts={hsts_ok}",
                    )
                )
            except Exception as exc:
                results.append(SmokeCheckResult(f"frontend_{path}", False, str(exc)))

        try:
            resp = requests.get(f"{frontend}/api/v1/health", timeout=timeout_seconds)
            data = resp.json()
            ok = resp.status_code == 200 and data.get("status") == "ok"
            results.append(
                SmokeCheckResult(
                    "nextjs_api_rewrite",
                    ok,
                    f"{frontend}/api/v1/health -> HTTP {resp.status_code}",
                )
            )
        except Exception as exc:
            results.append(SmokeCheckResult("nextjs_api_rewrite", False, str(exc)))

    # 8. Optional DB verification that no DEMO seed data exists
    if check_no_demo_db_url:
        try:
            findings = verify_no_demo_data(check_no_demo_db_url)
            ok = len(findings) == 0
            results.append(
                SmokeCheckResult(
                    "no_demo_data",
                    ok,
                    "No DEMO records found" if ok else f"Found DEMO records: {findings}",
                )
            )
        except Exception as exc:
            results.append(SmokeCheckResult("no_demo_data", False, str(exc)))

    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Run RescueBite AI smoke checks.")
    parser.add_argument("--backend-url", required=True, help="Backend base URL")
    parser.add_argument("--frontend-url", default=None, help="Frontend base URL")
    parser.add_argument("--require-https", action="store_true", help="Assert HTTPS and HSTS")
    parser.add_argument(
        "--cron-secret",
        default=None,
        help="Optional cron secret to test check_invariants",
    )
    parser.add_argument(
        "--check-no-demo",
        action="store_true",
        help="Verify DATABASE_URL_DIRECT contains no DEMO seed records",
    )
    args = parser.parse_args()

    db_url = os.environ.get("DATABASE_URL_DIRECT") if args.check_no_demo else None
    if args.check_no_demo and not db_url:
        print(
            "ERROR: --check-no-demo requires DATABASE_URL_DIRECT in environment.",
            file=sys.stderr,
        )
        return 1

    results = run_smoke_checks(
        backend_url=args.backend_url,
        frontend_url=args.frontend_url,
        require_https=args.require_https,
        cron_secret=args.cron_secret,
        check_no_demo_db_url=db_url,
    )
    failed = 0
    for item in results:
        label = "PASS" if item.passed else "FAIL"
        print(f"[{label}] {item.name}: {item.detail}")
        if not item.passed:
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
