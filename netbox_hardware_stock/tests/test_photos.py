"""Model photos are shared, permission checked and transactionally replaced."""
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import SimpleUploadedFile
from django.http import Http404
from django.test import RequestFactory, TestCase
from PIL import Image

from ..forms import PartForm
from ..models import CatalogPhoto, HardwarePart
from ..views import edit, photo


def upload(color, fmt="PNG"):
    # A generated test raster avoids bundling third-party product photography.
    output = BytesIO()
    Image.new("RGB", (480, 320), color).save(output, fmt)
    return SimpleUploadedFile("model.png", output.getvalue(), content_type="image/png")


class PhotoTest(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user = get_user_model().objects.create_superuser(username="photo-test", password=None)
        self.part = HardwarePart.objects.create(name="H730P Mini test")
        self.data = {"name": self.part.name, "category": "RAID"}

    def post(self, **fields):
        request = self.factory.post("/", {**self.data, **fields})
        request.user = self.user
        response = edit(request, "parts", self.part.pk)
        self.assertEqual(response.status_code, 302)

    def test_upload_display_replace_remove(self):
        self.post(photo_1=upload("blue"), photo_2=upload("red", "JPEG"))
        self.assertEqual(self.part.photos.count(), 2)
        request = self.factory.get("/?thumb=1")
        request.user = self.user
        result = photo(request, self.part.pk, 1)
        self.assertEqual(result["Content-Type"], "image/jpeg")
        self.assertEqual(Image.open(BytesIO(result.content)).size, (240, 160))
        first = bytes(self.part.photos.get(slot=1).image)
        self.post(photo_2=upload("green"))
        self.assertEqual(bytes(self.part.photos.get(slot=1).image), first)
        self.post(remove_1="on")
        self.assertEqual(list(self.part.photos.values_list("slot", flat=True)), [2])
        with self.assertRaises(Http404):
            photo(request, self.part.pk, 1)

    def test_reject_unsupported_or_corrupt_images(self):
        for file in [upload("green", "GIF"), SimpleUploadedFile("bad.jpg", b"not a photo")]:
            form = PartForm(self.data, {"photo_1": file}, instance=self.part)
            self.assertIn("photo_1", form.errors)
        self.assertFalse(CatalogPhoto.objects.filter(part=self.part).exists())

    def test_private_image_requires_part_access(self):
        self.post(photo_1=upload("blue"))
        request = self.factory.get("/")
        request.user = get_user_model().objects.create_user(username="photo-denied")
        with self.assertRaises(PermissionDenied):
            photo(request, self.part.pk, 1)
