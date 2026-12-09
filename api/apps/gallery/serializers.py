from rest_framework import serializers

from apps.gallery.models import DESCRIPTION_MAX_LENGTH, MAX_IMAGES_PER_PRODUCT

MAX_ID = 2**63 - 1  # PostgreSQL bigint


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


class SliderWriteSerializer(serializers.Serializer):
    """The whole content of the slider; the order of the list is the order shown."""

    # a slider cannot hold more images than the product may have
    image_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=MAX_ID),
        max_length=MAX_IMAGES_PER_PRODUCT,
    )

    def validate_image_ids(self, value: list[int]) -> list[int]:
        if len(set(value)) != len(value):
            raise serializers.ValidationError("Repeated image.", code="duplicate")
        return value
