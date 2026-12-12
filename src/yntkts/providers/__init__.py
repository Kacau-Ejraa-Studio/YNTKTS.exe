"""Provider adapters, discovery, and multi-provider routing."""

from .catalog import APIStyle, PROVIDERS, ProviderSpec, get_provider, search_providers
from .client import Completion, ProviderClient, ProviderError
from .dispatch import DispatchReport, ProviderRouter, ProviderTarget

__all__ = [
    "APIStyle", "PROVIDERS", "ProviderSpec", "get_provider", "search_providers",
    "Completion", "ProviderClient", "ProviderError",
    "DispatchReport", "ProviderRouter", "ProviderTarget",
]
