import logging

from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import service
from .errors import AnalysisError
from .providers.nominatim import NominatimClient
from .providers.openmeteo import OpenMeteoClient
from .providers.osrm import OsrmClient
from .serializers import AnalyzeRequestSerializer

log = logging.getLogger(__name__)


def health(request):
    return JsonResponse({"status": "ok"})


@api_view(["GET"])
def geocode(request):
    client = NominatimClient(settings.GEOCODER_USER_AGENT, settings.GEOCODER_COUNTRIES, cache=cache)
    try:
        return Response({"results": client.search(request.query_params.get("q", ""))})
    except AnalysisError as exc:
        return Response({"error": str(exc)}, status=exc.status)


@api_view(["POST"])
def analyze_route(request):
    serializer = AnalyzeRequestSerializer(data=request.data)
    if not serializer.is_valid():
        return Response({"error": "Invalid request.", "fields": serializer.errors}, status=400)

    router = OsrmClient(settings.ROUTING_BASE_URL, settings.ROUTING_PROFILE, settings.MAPBOX_TOKEN)
    weather = OpenMeteoClient(cache=cache)
    try:
        result = service.analyze(
            serializer.validated_data, router, weather,
            truck_factor=settings.TRUCK_TIME_FACTOR, wind_metric=settings.WIND_METRIC,
        )
    except AnalysisError as exc:
        log.warning("analysis failed: %s", exc)
        return Response({"error": str(exc)}, status=exc.status)
    return Response(result)
