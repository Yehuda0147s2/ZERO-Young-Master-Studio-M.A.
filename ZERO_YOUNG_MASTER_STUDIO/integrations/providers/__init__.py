"""Unified AI provider interface and capability definitions for ZERO."""

from __future__ import annotations

from integrations.providers.base import (
    AIProvider,
    ModelCapabilities,
    ProviderEndpointInfo,
    ProviderHealthReport,
)
from integrations.providers.config import (
    EndpointValidationResult,
    OllamaDeploymentConfig,
    OllamaEndpointConfig,
    ProviderConfiguration,
    SecretStore,
    SlidingWindowRateLimiter,
    load_provider_configuration,
    redact_dict,
    redact_secret,
    save_provider_configuration,
    validate_ollama_url,
)

__all__ = [
    "AIProvider",
    "EndpointValidationResult",
    "ModelCapabilities",
    "OllamaDeploymentConfig",
    "OllamaEndpointConfig",
    "ProviderConfiguration",
    "ProviderEndpointInfo",
    "ProviderHealthReport",
    "SecretStore",
    "SlidingWindowRateLimiter",
    "load_provider_configuration",
    "redact_dict",
    "redact_secret",
    "save_provider_configuration",
    "validate_ollama_url",
]
