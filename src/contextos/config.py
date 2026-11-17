"""
ContextOS Configuration Management
Loads settings from YAML files or environments and initializes directory structure.
"""

from pathlib import Path
from typing import Any, Dict, Optional
import yaml
from pydantic import BaseModel, Field

class StorageSettings(BaseModel):
    root_dir: str = "contextos"
    global_dir: str = "contextos/global"
    projects_dir: str = "contextos/projects"
    backups_dir: str = "contextos/backups"
    logs_dir: str = "contextos/logs"
    indexes_dir: str = "contextos/indexes"
    default_page_size: int = 4096
    journal_mode: str = "WAL"
    synchronous: str = "NORMAL"
    foreign_keys: bool = True
    busy_timeout_ms: int = 10000

class ModelSettings(BaseModel):
    embedding_provider: str = "fastembed"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_dimensions: int = 384
    cache_dir: str = "contextos/indexes/model-cache"
    top_k_default: int = 10
    fts_weight: float = 0.4
    vector_weight: float = 0.4
    recency_weight: float = 0.1
    confidence_weight: float = 0.1

class ExecutionSettings(BaseModel):
    default_mode: str = "deep"
    allow_quick_prompt: bool = True
    enforce_verification_passes: bool = True
    token_budget_threshold: float = 0.85
    max_working_tokens: int = 32000

class ContextOSConfig(BaseModel):
    version: str = "1.0.0"
    storage: StorageSettings = Field(default_factory=StorageSettings)
    models: ModelSettings = Field(default_factory=ModelSettings)
    execution: ExecutionSettings = Field(default_factory=ExecutionSettings)

def load_config(config_dir: Optional[Path] = None) -> ContextOSConfig:
    """Load configuration from YAML files or return defaults."""
    if config_dir is None:
        # Check standard location relative to project root
        candidate = Path("contextos/config")
        if candidate.exists():
            config_dir = candidate
        else:
            config_dir = Path(__file__).resolve().parent.parent.parent / "contextos" / "config"

    cfg = ContextOSConfig()

    if config_dir and config_dir.exists():
        settings_file = config_dir / "settings.yaml"
        storage_file = config_dir / "storage.yaml"
        models_file = config_dir / "models.yaml"

        if settings_file.exists():
            with open(settings_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                if "execution" in data:
                    cfg.execution = ExecutionSettings(**data["execution"])

        if storage_file.exists():
            with open(storage_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                cfg.storage = StorageSettings(
                    root_dir=data.get("root_dir", cfg.storage.root_dir),
                    global_dir=data.get("global_dir", cfg.storage.global_dir),
                    projects_dir=data.get("projects_dir", cfg.storage.projects_dir),
                    backups_dir=data.get("backups_dir", cfg.storage.backups_dir),
                    logs_dir=data.get("logs_dir", cfg.storage.logs_dir),
                    indexes_dir=data.get("indexes_dir", cfg.storage.indexes_dir),
                    journal_mode=data.get("sqlite", {}).get("journal_mode", "WAL"),
                    synchronous=data.get("sqlite", {}).get("synchronous", "NORMAL"),
                    foreign_keys=data.get("sqlite", {}).get("foreign_keys", True),
                    busy_timeout_ms=data.get("sqlite", {}).get("busy_timeout_ms", 10000),
                )

        if models_file.exists():
            with open(models_file, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
                emb = data.get("embedding", {})
                ret = data.get("retrieval", {})
                cfg.models = ModelSettings(
                    embedding_provider=emb.get("provider", cfg.models.embedding_provider),
                    embedding_model=emb.get("model_id", cfg.models.embedding_model),
                    embedding_dimensions=emb.get("dimensions", cfg.models.embedding_dimensions),
                    cache_dir=emb.get("cache_dir", cfg.models.cache_dir),
                    top_k_default=ret.get("top_k_default", cfg.models.top_k_default),
                    fts_weight=ret.get("fts_weight", cfg.models.fts_weight),
                    vector_weight=ret.get("vector_weight", cfg.models.vector_weight),
                    recency_weight=ret.get("recency_weight", cfg.models.recency_weight),
                    confidence_weight=ret.get("confidence_weight", cfg.models.confidence_weight),
                )

    return cfg
