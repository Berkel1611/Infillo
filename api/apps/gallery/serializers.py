from rest_framework import serializers

from apps.gallery.models import DESCRIPTION_MAX_LENGTH


class ImageSerializer(serializers.Serializer):
    """Output. Needs `request` in the context: the frontend runs on another origin, so it
    gets full addresses, not paths."""

    id = serializers.IntegerField()
    url = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()
    width = serializers.IntegerField()
    height = serializers.IntegerField()
    description = serializers.CharField()

    def get_url(self, image) -> str:
        return self.context["request"].build_absolute_uri(image.file.url)

    def get_thumbnail_url(self, image) -> str:
        return self.context["request"].build_absolute_uri(image.thumbnail.url)


class ImageUploadSerializer(serializers.Serializer):
    # FileField, not ImageField: processing.py decides what an image is and gives our codes
    file = serializers.FileField()
    description = serializers.CharField(
        required=False, default="", allow_blank=True, max_length=DESCRIPTION_MAX_LENGTH
    )


class ImageDescriptionSerializer(serializers.Serializer):
    description = serializers.CharField(allow_blank=True, max_length=DESCRIPTION_MAX_LENGTH)
