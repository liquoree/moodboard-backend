import argparse
import json
import time
from typing import Any
from urllib.request import Request, urlopen


class SmokeError(RuntimeError):
    pass


def _get_json(base_url: str, path: str, timeout: float) -> Any:
    request = Request(f"{base_url.rstrip('/')}{path}", headers={"Accept": "application/json"})
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise SmokeError(f"{path}: expected HTTP 200, got {response.status}")
            return json.load(response)
    except (OSError, ValueError) as exc:
        raise SmokeError(f"{path}: {exc}") from exc


def check_api(base_url: str, timeout: float = 5.0) -> list[str]:
    checks: list[tuple[str, str]] = [
        ("/health/live", "status"),
        ("/health/ready", "status"),
        ("/cards?limit=1", "items"),
        ("/tags?limit=1", "list"),
        ("/collections?limit=1", "items"),
    ]
    passed: list[str] = []
    for path, expected in checks:
        data = _get_json(base_url, path, timeout)
        if expected == "status" and data != {"status": "ok"}:
            raise SmokeError(f"{path}: expected status ok")
        if expected == "items" and (not isinstance(data, dict) or not isinstance(data.get("items"), list)):
            raise SmokeError(f"{path}: expected an items array")
        if expected == "list" and not isinstance(data, list):
            raise SmokeError(f"{path}: expected a JSON array")
        passed.append(path)
    return passed


def main() -> int:
    parser = argparse.ArgumentParser(description="Check Moodboard deployment endpoints")
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--timeout", type=float, default=5.0)
    parser.add_argument("--attempts", type=int, default=10)
    parser.add_argument("--delay", type=float, default=1.0)
    args = parser.parse_args()
    if args.attempts < 1 or args.delay < 0 or args.timeout <= 0:
        parser.error("attempts must be positive, delay nonnegative, and timeout positive")
    for attempt in range(args.attempts):
        try:
            passed = check_api(args.url, timeout=args.timeout)
        except SmokeError as exc:
            if attempt == args.attempts - 1:
                print(f"FAIL after {args.attempts} attempts: {exc}")
                return 1
            print(f"WAIT {attempt + 1}/{args.attempts}: {exc}", flush=True)
            time.sleep(args.delay)
        else:
            for path in passed:
                print(f"OK: {path}")
            print("Moodboard smoke checks passed")
            return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
