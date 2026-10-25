from __future__ import annotations

import os
import ipaddress
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    root_dir: Path = ROOT
    config_dir: Path = ROOT / "config"
    data_dir: Path = ROOT / "data"
    inbox_dir: Path = ROOT / "data" / "inbox"
    organized_dir: Path = ROOT / "data" / "organized"
    review_dir: Path = ROOT / "data" / "review"
    failed_dir: Path = ROOT / "data" / "failed"
    samples_dir: Path = ROOT / "data" / "samples"
    database_path: Path = ROOT / "data" / "database" / "docvault.db"
    logs_dir: Path = ROOT / "logs"
    host: str = "127.0.0.1"
    port: int = 8000
    api_token: str = "dev-local-token"
    simulation_mode: bool = True
    max_upload_bytes: int = 50 * 1024 * 1024
    local_assistant_enabled: bool = False
    local_generation_enabled: bool = False
    local_model_url: str = "http://127.0.0.1:11434/api/generate"
    local_model_name: str = "llama3.2"


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Missing configuration file: {path}")
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if not isinstance(data, dict):
        raise ValueError(f"YAML root must be a mapping: {path}")
    return data


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    load_dotenv(ROOT / ".env")
    host = os.getenv("DOCVAULT_HOST", "127.0.0.1")
    api_token = os.getenv("DOCVAULT_API_TOKEN", "dev-local-token")
    max_upload_bytes = int(os.getenv("DOCVAULT_MAX_UPLOAD_BYTES", str(50 * 1024 * 1024)))
    if max_upload_bytes < 1:
        raise ValueError("DOCVAULT_MAX_UPLOAD_BYTES must be greater than zero")
    is_loopback = host.lower() == "localhost"
    try:
        is_loopback = is_loopback or ipaddress.ip_address(host).is_loopback
    except ValueError:
        pass
    if not is_loopback and (
        len(api_token) < 32
        or api_token in {"dev-local-token", "change-me-local-token", "change-me"}
    ):
        raise ValueError(
            "Set a unique DOCVAULT_API_TOKEN of at least 32 characters before binding beyond localhost"
        )
    local_assistant_enabled = os.getenv("DOCVAULT_LOCAL_ASSISTANT_ENABLED", "false").lower() == "true"
    local_generation_enabled = os.getenv("DOCVAULT_LOCAL_GENERATION_ENABLED", "false").lower() == "true"
    local_model_url = os.getenv(
        "DOCVAULT_LOCAL_MODEL_URL", "http://127.0.0.1:11434/api/generate"
    )
    model_parts = urlsplit(local_model_url)
    try:
        model_is_local = model_parts.hostname is not None and (
            model_parts.hostname.lower() == "localhost"
            or ipaddress.ip_address(model_parts.hostname).is_loopback
        )
    except ValueError:
        model_is_local = False
    if local_generation_enabled and (
        not local_assistant_enabled
        or model_parts.scheme != "http"
        or not model_is_local
        or model_parts.username is not None
        or model_parts.password is not None
    ):
        raise ValueError("Optional generation requires a loopback-only local model HTTP endpoint")
    data_dir_env = os.getenv("DOCVAULT_DATA_DIR")
    data_dir = Path(data_dir_env).resolve() if data_dir_env else ROOT / "data"
    settings = Settings(
        root_dir=ROOT,
        config_dir=ROOT / "config",
        data_dir=data_dir,
        inbox_dir=data_dir / "inbox",
        organized_dir=data_dir / "organized",
        review_dir=data_dir / "review",
        failed_dir=data_dir / "failed",
        samples_dir=data_dir / "samples",
        database_path=data_dir / "database" / "docvault.db",
        logs_dir=ROOT / "logs",
        host=host,
        port=int(os.getenv("DOCVAULT_PORT", "8000")),
        api_token=api_token,
        simulation_mode=os.getenv("DOCVAULT_SIMULATION_MODE", "true").lower() == "true",
        max_upload_bytes=max_upload_bytes,
        local_assistant_enabled=local_assistant_enabled,
        local_generation_enabled=local_generation_enabled,
        local_model_url=local_model_url,
        local_model_name=os.getenv("DOCVAULT_LOCAL_MODEL", "llama3.2"),
    )
    for directory in [
        settings.inbox_dir,
        settings.organized_dir,
        settings.review_dir,
        settings.failed_dir,
        settings.samples_dir,
        settings.database_path.parent,
        settings.logs_dir,
    ]:
        directory.mkdir(parents=True, exist_ok=True)
    return settings


@lru_cache(maxsize=1)
def get_doc_types() -> dict[str, Any]:
    return load_yaml(get_settings().config_dir / "doc_types.yaml")


@lru_cache(maxsize=1)
def get_thresholds() -> dict[str, Any]:
    return load_yaml(get_settings().config_dir / "thresholds.yaml")


@lru_cache(maxsize=1)
def get_naming_config() -> dict[str, Any]:
    return load_yaml(get_settings().config_dir / "naming.yaml")
