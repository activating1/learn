import json

from typing import Callable, Any


class ConfigNotPresent(Exception):
    pass


class ConfigManagerService:
    def __init__(self, config_repository):
        self.config_repository = config_repository

    def add_config(self, fn_to_load_config: Callable[[Any], dict] = None, config: json = None):
        if config:
            return self.config_repository.add_config(config=config)

        if fn_to_load_config:
            config_to_load = fn_to_load_config()
            return self.config_repository.add_config(config=config_to_load)

        raise ConfigNotPresent("either config should be present or a callable method to load the config.")

    def search_config(self, key):
        return self.config_repository.search_key(key=key)
