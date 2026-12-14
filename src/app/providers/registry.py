
from app.providers.base import Provider


class ProviderRegistry:
    def __init__(self, providers: list[Provider]) -> None:
        self._providers = {provider.id: provider for provider in providers}

    def all(self) -> list[Provider]:
        return list(self._providers.values())

    def get(self, provider_id: str) -> Provider | None:
        return self._providers.get(provider_id)

    def configured(self, provider_id: str) -> Provider | None:
        provider = self.get(provider_id)
        if provider is None or not provider.configured:
            return None
        return provider
