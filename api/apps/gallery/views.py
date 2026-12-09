from rest_framework import status
from rest_framework.generics import GenericAPIView
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import SAFE_METHODS, AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from apps.catalog.models import Product
from apps.catalog.permissions import CanManageProduct
from apps.catalog.services import visible_products
from apps.core.exceptions import AppError
from apps.gallery.permissions import RequireUploadHeader
from apps.gallery.serializers import (
    ImageDescriptionSerializer,
    ImageSerializer,
    ImageUploadSerializer,
    SliderWriteSerializer,
)
from apps.gallery.services import (
    add_image,
    delete_image,
    set_slider,
    slider_images,
    update_description,
)


class ProductScopedView(GenericAPIView):
    """Base for /products/{product_id}/...: finds the product the same way catalog does
    (404 when it does not exist for the user), then runs the object permissions on it."""

    def get_product(self) -> Product:
        product = visible_products(self.request.user).filter(pk=self.kwargs["product_id"]).first()
        if product is None:
            raise AppError("PRODUCT_NOT_FOUND", 404)
        # GenericAPIView runs object permissions only from get_object(), so call them here
        self.check_object_permissions(self.request, product)
        return product

    def image_data(self, images, **kwargs):
        return ImageSerializer(images, context={"request": self.request}, **kwargs).data


class ProductImagesView(ProductScopedView):
    """The photo base of a product, for those who manage it."""

    permission_classes = [CanManageProduct, RequireUploadHeader]
    # The only multipart endpoint of the API; the rest stays JSON only (see settings)
    parser_classes = [MultiPartParser]

    def get(self, request: Request, product_id: int) -> Response:
        return Response(self.image_data(self.get_product().images.all(), many=True))

    def post(self, request: Request, product_id: int) -> Response:
        product = self.get_product()
        data = ImageUploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        image = add_image(
            request.user,
            product.pk,
            upload=data.validated_data["file"],
            description=data.validated_data["description"],
        )
        return Response(self.image_data(image), status=status.HTTP_201_CREATED)


class ProductImageView(ProductScopedView):
    permission_classes = [CanManageProduct]

    def patch(self, request: Request, product_id: int, image_id: int) -> Response:
        product = self.get_product()
        data = ImageDescriptionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        image = update_description(
            request.user, product.pk, image_id, data.validated_data["description"]
        )
        return Response(self.image_data(image))

    def delete(self, request: Request, product_id: int, image_id: int) -> Response:
        delete_image(request.user, self.get_product().pk, image_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ProductSliderView(ProductScopedView):
    """The slider of a product: everyone who sees the product reads it, managers set it."""

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [AllowAny()]  # get_product() still hides drafts
        return [CanManageProduct()]

    def slider_response(self, images) -> Response:
        return Response({"items": self.image_data(images, many=True)})

    def get(self, request: Request, product_id: int) -> Response:
        return self.slider_response(slider_images(self.get_product()))

    def put(self, request: Request, product_id: int) -> Response:
        product = self.get_product()
        data = SliderWriteSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        images = set_slider(request.user, product.pk, data.validated_data["image_ids"])
        return self.slider_response(images)
