from cosell.enterpret.repository import InMemoryConfigRepository
from cosell.enterpret.config_manager_service import ConfigManagerService


def create_config_manager():
    config_repository = InMemoryConfigRepository()
    return ConfigManagerService(config_repository=config_repository)

