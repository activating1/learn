class ConfigAlreadyStored(Exception):
    pass


class KeyNotFoundError(Exception):
    pass


class InMemoryConfigRepository:
    def __init__(self):
        self.config = None

    def add_config(self, config):
        if self.config is not None:
            raise ConfigAlreadyStored("Config already stored")
        self.config = config

    def search_key(self, key):
        config = self.config
        keys = key.split(".")

        for key in keys:
            config = config.get(key)
            if config is None:
                raise KeyNotFoundError(f"Key {key} not found in the {config}")

        return config

