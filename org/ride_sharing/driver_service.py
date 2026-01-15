class DriverService:
    def __init__(self, driver_repository):
        self.driver_repository = driver_repository

    def add_driver(self, driver):
        self.driver_repository.add_a_driver(driver=driver)
        return driver
