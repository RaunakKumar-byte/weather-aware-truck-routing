class AnalysisError(Exception):
    """Raised for problems we can describe to the user. `status` is the HTTP code."""
    status = 400


class RoutingError(AnalysisError):
    status = 502


class WeatherError(AnalysisError):
    status = 502


class GeocodeError(AnalysisError):
    status = 502
