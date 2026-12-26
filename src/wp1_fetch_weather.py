
"""Phase B: Acquire raw hourly weather data from the NASA POWER API.

Downloads hourly weather data with configurable buffer days around the
target year. Preserves the original HTTP response body and writes a
retrieval metadata sidecar.

A cached response is reused only when its:
- JSON structure is valid;
- requested parameters match the current configuration;
- hourly timestamp coverage is complete;
- SHA-256 and file size match the metadata.

Use --force to download a fresh response.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests
import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]

DEFAULT_CONFIG = REPO_ROOT / "config" / "config.yaml"
DEFAULT_RAW_PATH = (
    REPO_ROOT / "data" / "raw" / "nasa_power_nhatrang_2025_raw.json"
)
DEFAULT_META_PATH = (
    REPO_ROOT / "data" / "raw" / "nasa_power_nhatrang_2025_metadata.json"
)

REQUEST_TIMEOUT = 60


def load_config(config_path: Path) -> dict[str, Any]:
    """Load and validate the project configuration."""

    if not config_path.is_file():
        raise FileNotFoundError(
            f"Config file not found: {config_path}"
        )

    with config_path.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise ValueError(
            "Configuration must contain a YAML mapping."
        )

    location = config.get("location")
    nasa = config.get("nasa_power")

    if not isinstance(location, dict):
        raise ValueError(
            "Missing or invalid 'location' configuration."
        )

    if not isinstance(nasa, dict):
        raise ValueError(
            "Missing or invalid 'nasa_power' configuration."
        )

    for key in [
        "target_year",
        "buffer_days",
        "latitude",
        "longitude",
    ]:
        if key not in location:
            raise ValueError(
                f"Missing location configuration: '{key}'."
            )

    for key in [
        "parameters",
        "community",
        "time_standard",
        "base_url",
    ]:
        if key not in nasa:
            raise ValueError(
                f"Missing NASA POWER configuration: '{key}'."
            )

    parameters = nasa["parameters"]

    if not isinstance(parameters, dict) or not parameters:
        raise ValueError(
            "'nasa_power.parameters' must be a non-empty mapping."
        )

    if not all(
        isinstance(name, str) and name.strip()
        for name in parameters
    ):
        raise ValueError(
            "NASA POWER parameter names must be non-empty strings."
        )

    for key in ["community", "time_standard", "base_url"]:
        value = nasa[key]

        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                f"'nasa_power.{key}' must be a non-empty string."
            )

    return config


def parse_integer(value: Any, name: str) -> int:
    """Parse an integer without silently truncating fractional values."""

    if isinstance(value, bool):
        raise ValueError(f"{name} must be an integer, not a boolean.")

    try:
        parsed = int(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be an integer.") from exc

    if isinstance(value, float) and not value.is_integer():
        raise ValueError(f"{name} must be a whole number.")

    if isinstance(value, str) and value.strip() != str(parsed):
        raise ValueError(f"{name} must be a whole-number string.")

    return parsed


def parse_finite_float(value: Any, name: str) -> float:
    """Parse a finite numeric value."""

    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be numeric.") from exc

    if not math.isfinite(parsed):
        raise ValueError(f"{name} must be finite.")

    return parsed


def sha256_bytes(content: bytes) -> str:
    """Calculate SHA-256 directly from bytes."""

    return hashlib.sha256(content).hexdigest()


def path_for_metadata(path: Path) -> str:
    """Return a portable path relative to the repository when possible."""

    resolved = path.resolve()

    try:
        return str(
            resolved.relative_to(REPO_ROOT)
        ).replace("\\", "/")
    except ValueError:
        return str(resolved)


def build_request(
    config: dict[str, Any],
) -> tuple[dict[str, Any], datetime, datetime]:
    """Build NASA POWER request parameters and expected date boundaries."""

    location = config["location"]
    nasa = config["nasa_power"]

    year = parse_integer(location["target_year"], "target_year")
    buffer_days = parse_integer(
        location["buffer_days"],
        "buffer_days",
    )
    latitude = parse_finite_float(
        location["latitude"],
        "latitude",
    )
    longitude = parse_finite_float(
        location["longitude"],
        "longitude",
    )

    if not 1 <= year <= 9998:
        raise ValueError(
            "target_year must be between 1 and 9998."
        )

    if buffer_days < 0:
        raise ValueError(
            "buffer_days cannot be negative."
        )

    if not -90 <= latitude <= 90:
        raise ValueError(
            "Latitude must be between -90 and 90."
        )

    if not -180 <= longitude <= 180:
        raise ValueError(
            "Longitude must be between -180 and 180."
        )

    try:
        start_date = (
            datetime(year, 1, 1)
            - timedelta(days=buffer_days)
        )
        end_date = (
            datetime(year, 12, 31)
            + timedelta(days=buffer_days)
        )
    except (OverflowError, ValueError) as exc:
        raise ValueError(
            "The configured year and buffer_days exceed "
            "supported calendar boundaries."
        ) from exc

    request_params = {
        "parameters": ",".join(nasa["parameters"].keys()),
        "community": nasa["community"],
        "longitude": longitude,
        "latitude": latitude,
        "start": start_date.strftime("%Y%m%d"),
        "end": end_date.strftime("%Y%m%d"),
        "format": "JSON",
        "time-standard": nasa["time_standard"],
    }

    return request_params, start_date, end_date


def expected_hourly_keys(
    start_date: datetime,
    end_date: datetime,
) -> set[str]:
    """Build expected YYYYMMDDHH keys for the complete requested period."""

    current = datetime(
        start_date.year,
        start_date.month,
        start_date.day,
    )
    final_hour = datetime(
        end_date.year,
        end_date.month,
        end_date.day,
        23,
    )

    keys: set[str] = set()

    while current <= final_hour:
        keys.add(current.strftime("%Y%m%d%H"))
        current += timedelta(hours=1)

    return keys


def validate_response(
    payload: Any,
    requested_parameters: list[str],
    start_date: datetime,
    end_date: datetime,
) -> dict[str, int]:
    """Validate response structure and complete hourly timestamp coverage."""

    if not isinstance(payload, dict):
        raise ValueError(
            "NASA POWER response is not a JSON object."
        )

    properties = payload.get("properties")

    if not isinstance(properties, dict):
        raise ValueError(
            "NASA POWER response is missing the 'properties' object."
        )

    parameter_data = properties.get("parameter")

    if not isinstance(parameter_data, dict):
        raise ValueError(
            "NASA POWER response is missing 'properties.parameter'. "
            f"API messages: {payload.get('messages')}"
        )

    missing_parameters = [
        name
        for name in requested_parameters
        if name not in parameter_data
    ]

    if missing_parameters:
        raise ValueError(
            "NASA POWER response is missing requested parameters: "
            + ", ".join(missing_parameters)
        )

    expected_keys = expected_hourly_keys(
        start_date,
        end_date,
    )

    record_counts: dict[str, int] = {}
    reference_keys: set[str] | None = None

    for parameter_name in requested_parameters:
        values = parameter_data[parameter_name]

        if not isinstance(values, dict) or not values:
            raise ValueError(
                f"Parameter '{parameter_name}' is empty or invalid."
            )

        actual_keys = set(values.keys())

        invalid_keys = [
            key
            for key in actual_keys
            if (
                not isinstance(key, str)
                or len(key) != 10
                or not key.isdigit()
            )
        ]

        if invalid_keys:
            raise ValueError(
                f"Invalid hourly timestamp keys in "
                f"'{parameter_name}': {invalid_keys[:5]}"
            )

        if reference_keys is None:
            reference_keys = actual_keys
        elif actual_keys != reference_keys:
            raise ValueError(
                f"Timestamp coverage differs for "
                f"parameter '{parameter_name}'."
            )

        missing_hours = expected_keys - actual_keys
        unexpected_hours = actual_keys - expected_keys

        if missing_hours or unexpected_hours:
            raise ValueError(
                f"Hourly coverage validation failed for "
                f"'{parameter_name}': "
                f"{len(missing_hours)} missing, "
                f"{len(unexpected_hours)} unexpected timestamps. "
                f"Missing examples: {sorted(missing_hours)[:5]}. "
                f"Unexpected examples: "
                f"{sorted(unexpected_hours)[:5]}."
            )

        record_counts[parameter_name] = len(values)

    return record_counts


def load_raw_json(
    raw_path: Path,
) -> tuple[bytes, dict[str, Any]]:
    """Read raw bytes and parse JSON without rewriting the source."""

    if not raw_path.is_file():
        raise FileNotFoundError(
            f"Raw file not found: {raw_path}"
        )

    raw_bytes = raw_path.read_bytes()

    if not raw_bytes:
        raise ValueError(
            f"Raw file is empty: {raw_path}"
        )

    try:
        payload = json.loads(raw_bytes)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(
            f"Raw file is not valid JSON: {raw_path}"
        ) from exc

    if not isinstance(payload, dict):
        raise ValueError(
            "Raw response must be a JSON object."
        )

    return raw_bytes, payload


def validate_cache(
    raw_path: Path,
    meta_path: Path,
    request_params: dict[str, Any],
    requested_parameters: list[str],
    start_date: datetime,
    end_date: datetime,
) -> tuple[dict[str, Any], dict[str, int]]:
    """Verify cached raw response, metadata, checksum, and coverage."""

    if not meta_path.is_file():
        raise ValueError(
            "Cached raw response has no metadata sidecar. "
            "Its original request and checksum cannot be verified. "
            "Run with --force to download again."
        )

    raw_bytes, payload = load_raw_json(raw_path)

    try:
        metadata = json.loads(
            meta_path.read_text(encoding="utf-8")
        )
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(
            "Cached metadata sidecar is invalid JSON. "
            "Run with --force to download again."
        ) from exc

    if not isinstance(metadata, dict):
        raise ValueError(
            "Cached metadata must be a JSON object."
        )

    cached_request = metadata.get("request_parameters")

    if cached_request is None:
        raise ValueError(
            "Cached metadata is from an older format and does not "
            "contain 'request_parameters'. "
            "Run with --force to download again."
        )

    if cached_request != request_params:
        raise ValueError(
            "Cached request parameters do not match the current config. "
            "Run with --force to download again."
        )

    expected_hash = metadata.get("raw_file_sha256")
    actual_hash = sha256_bytes(raw_bytes)

    if not isinstance(expected_hash, str):
        raise ValueError(
            "Cached metadata has no valid SHA-256 field. "
            "Run with --force to download again."
        )

    if expected_hash.lower() != actual_hash:
        raise ValueError(
            "Cached raw-file SHA-256 does not match metadata. "
            "Run with --force to download again."
        )

    if metadata.get("raw_file_bytes") != len(raw_bytes):
        raise ValueError(
            "Cached raw-file size does not match metadata. "
            "Run with --force to download again."
        )

    if metadata.get("http_status") != 200:
        raise ValueError(
            "Cached metadata does not record HTTP status 200. "
            "Run with --force to download again."
        )

    record_counts = validate_response(
        payload,
        requested_parameters,
        start_date,
        end_date,
    )

    cached_counts = metadata.get("record_counts_by_parameter")

    if cached_counts != record_counts:
        raise ValueError(
            "Cached parameter record counts do not match metadata. "
            "Run with --force to download again."
        )

    return metadata, record_counts


def write_bytes_atomically(
    path: Path,
    content: bytes,
) -> None:
    """Write bytes to a temporary file, then replace destination."""

    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(path.name + ".tmp")

    try:
        temp_path.write_bytes(content)
        temp_path.replace(path)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def write_json_atomically(
    path: Path,
    data: dict[str, Any],
) -> None:
    """Write formatted JSON metadata through a temporary file."""

    content = json.dumps(
        data,
        indent=2,
        ensure_ascii=False,
    ).encode("utf-8")

    write_bytes_atomically(path, content)


def fetch_nasa_power_hourly(
    config_path: Path = DEFAULT_CONFIG,
    raw_path: Path = DEFAULT_RAW_PATH,
    meta_path: Path = DEFAULT_META_PATH,
    force: bool = False,
) -> Path:
    """Fetch, validate, and preserve NASA POWER hourly weather data."""

    if raw_path.resolve() == meta_path.resolve():
        raise ValueError(
            "Raw data path and metadata path must be different files."
        )

    config = load_config(config_path)

    request_params, start_date, end_date = build_request(config)

    requested_parameters = list(
        config["nasa_power"]["parameters"].keys()
    )

    if raw_path.exists() and not force:
        metadata, record_counts = validate_cache(
            raw_path,
            meta_path,
            request_params,
            requested_parameters,
            start_date,
            end_date,
        )

        print(f"Using verified cached raw response: {raw_path}")
        print(f"  Bytes: {metadata['raw_file_bytes']:,}")
        print(f"  SHA-256: {metadata['raw_file_sha256']}")
        print("  Request configuration: MATCHED")
        print(f"  Parameter record counts: {record_counts}")
        print("  Hourly coverage: VALIDATED")
        print("Cache validation: PASSED")

        return raw_path

    url = config["nasa_power"]["base_url"]

    print(f"Requesting NASA POWER API: {url}")
    print(
        f"  Latitude: {request_params['latitude']}, "
        f"longitude: {request_params['longitude']}"
    )
    print(
        f"  Start: {request_params['start']}, "
        f"end: {request_params['end']}"
    )
    print(
        f"  Time standard: {request_params['time-standard']}"
    )
    print(
        f"  Parameters: {request_params['parameters']}"
    )

    try:
        response = requests.get(
            url,
            params=request_params,
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(
            f"NASA POWER API request failed: {exc}"
        ) from exc

    raw_bytes = response.content

    if not raw_bytes:
        raise ValueError(
            "NASA POWER returned an empty response."
        )

    try:
        payload = json.loads(raw_bytes)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(
            "NASA POWER returned invalid JSON. "
            "The existing raw file has not been replaced."
        ) from exc

    record_counts = validate_response(
        payload,
        requested_parameters,
        start_date,
        end_date,
    )

    header = payload.get("header", {})
    geometry = payload.get("geometry", {})
    parameter_metadata = payload.get("parameters", {})

    if not isinstance(header, dict):
        header = {}

    if not isinstance(geometry, dict):
        geometry = {}

    if not isinstance(parameter_metadata, dict):
        parameter_metadata = {}

    metadata = {
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "request_url": response.url,
        "request_parameters": request_params,
        "http_status": response.status_code,
        "raw_file": path_for_metadata(raw_path),
        "raw_file_bytes": len(raw_bytes),
        "raw_file_sha256": sha256_bytes(raw_bytes),
        "response_header": header,
        "response_geometry": geometry,
        "response_parameters_metadata": parameter_metadata,
        "record_counts_by_parameter": record_counts,
        "response_headers_subset": {
            key: response.headers.get(key)
            for key in [
                "Date",
                "Content-Type",
                "Content-Length",
                "Server",
            ]
            if response.headers.get(key) is not None
        },
    }

    # Each file is replaced atomically on its own.
    # The raw file is written first; metadata follows.
    write_bytes_atomically(raw_path, raw_bytes)
    write_json_atomically(meta_path, metadata)

    print(f"Saved raw JSON: {raw_path}")
    print(f"  Bytes: {len(raw_bytes):,}")
    print(f"  SHA-256: {metadata['raw_file_sha256']}")
    print(f"Saved metadata sidecar: {meta_path}")
    print(f"Returned geometry: {geometry.get('coordinates')}")
    print(f"Record counts: {record_counts}")

    api_info = header.get("api", {})

    if not isinstance(api_info, dict):
        api_info = {}

    print(
        f"API title/version: {header.get('title')} / "
        f"{api_info.get('version')}"
    )

    for name, details in parameter_metadata.items():
        if isinstance(details, dict):
            print(
                f"  {name}: units={details.get('units')}, "
                f"longname={details.get('longname')}"
            )

    print("Validation: PASSED")

    return raw_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch raw NASA POWER hourly weather data."
    )

    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download even if a cached raw file exists.",
    )

    args = parser.parse_args()

    fetch_nasa_power_hourly(force=args.force)


if __name__ == "__main__":
    main()
