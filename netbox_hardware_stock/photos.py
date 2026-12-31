"""Decode only supported raster formats and never serve the original upload."""
from io import BytesIO

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Prefetch
from PIL import Image, ImageOps

from .models import CatalogPhoto

MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 24_000_000


def jpeg(image, edge):
    """Return a downscaled JPEG without the source filename, EXIF or GPS data."""
    image.thumbnail((edge, edge), Image.Resampling.LANCZOS)
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=86)
    return buffer.getvalue()


class CatalogImageField(forms.FileField):
    """Validate the actual decoder and dimensions before allocating the raster."""

    def __init__(self, **kwargs):
        super().__init__(required=False, widget=forms.FileInput(attrs={"accept": "image/jpeg,image/png"}),
                         help_text="JPEG or PNG, up to 8 MiB and 24 megapixels. Shared by all units of this model.",
                         **kwargs)

    def clean(self, data, initial=None):
        upload = super().clean(data, initial)
        if not upload:
            return None
        if upload.size > MAX_BYTES:
            raise ValidationError("Photo exceeds 8 MiB.")
        try:
            with Image.open(upload, formats=("JPEG", "PNG")) as source:
                if source.width * source.height > MAX_PIXELS or getattr(source, "is_animated", False):
                    raise ValidationError("Use a still photo up to 24 megapixels.")
                source.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
                upright = ImageOps.exif_transpose(source).convert("RGBA")
                image = Image.new("RGB", upright.size, "white")
                image.paste(upright, mask=upright.getchannel("A"))
                # Generate the thumbnail last because thumbnail() resizes in place.
                return {"image": jpeg(image, 1600), "thumbnail": jpeg(image, 240)}
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
            raise ValidationError("Upload a valid JPEG or PNG photo.") from exc


def photo_slots(path="photos"):
    """Prefetch identifiers for the gallery without loading any binary data."""
    return Prefetch(path, queryset=CatalogPhoto.objects.only("pk", "part_id", "slot"))
