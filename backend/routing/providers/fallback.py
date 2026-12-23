from ..errors import WeatherError


class FallbackWeather:
    """Use the primary forecast source; if it fails, try the secondary. `used` names the one that answered."""

    def __init__(self, primary, secondary=None):
        self.primary, self.secondary = primary, secondary
        self.used = primary.name

    def fetch(self, points, start_date, end_date):
        points = list(points)
        self.used = self.primary.name
        try:
            return self.primary.fetch(points, start_date, end_date)
        except WeatherError as primary_error:
            if self.secondary is None:
                raise
            try:
                result = self.secondary.fetch(points, start_date, end_date)
            except WeatherError:
                raise primary_error from None
            self.used = self.secondary.name
            return result