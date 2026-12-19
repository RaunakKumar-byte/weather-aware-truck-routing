from rest_framework import serializers


class PlaceSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lon = serializers.FloatField(min_value=-180, max_value=180)
    label = serializers.CharField(required=False, allow_blank=True, max_length=300)


class AnalyzeRequestSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    departure = serializers.DateTimeField()          # ISO 8601 with offset, e.g. 2026-12-20T14:00:00Z
    load_lb = serializers.IntegerField(min_value=0, max_value=120_000)
    interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)

    def to_internal_value(self, data):
        # ChoiceField returns strings; keep the interval numeric.
        out = super().to_internal_value(data)
        out["interval_miles"] = int(out["interval_miles"])
        return out
