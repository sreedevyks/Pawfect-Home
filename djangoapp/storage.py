import os

import cloudinary
import cloudinary.uploader
from cloudinary.utils import cloudinary_url
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class CloudinaryMediaStorage(Storage):

    def _save(self, name, content):
        name = name.replace("\\", "/").lstrip("/")
        extension = os.path.splitext(name)[1].lower()

        image_extensions = {
            ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"
        }

        resource_type = (
            "image" if extension in image_extensions else "raw"
        )

        public_id = os.path.splitext(name)[0] if resource_type == "image" else name

        content.seek(0)

        cloudinary.uploader.upload(
            content,
            public_id=public_id,
            resource_type=resource_type,
            overwrite=True,
            invalidate=True,
        )

        return name

    def _resource_details(self, name):
        name = name.replace("\\", "/").lstrip("/")
        extension = os.path.splitext(name)[1].lower()

        image_extensions = {
            ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"
        }

        if extension in image_extensions:
            return os.path.splitext(name)[0], "image", extension.lstrip(".")

        return name, "raw", None

    def url(self, name):
        public_id, resource_type, file_format = self._resource_details(name)

        url, _ = cloudinary_url(
            public_id,
            resource_type=resource_type,
            format=file_format,
            secure=True,
        )

        return url

    def exists(self, name):
        return False

    def delete(self, name):
        public_id, resource_type, _ = self._resource_details(name)

        cloudinary.uploader.destroy(
            public_id,
            resource_type=resource_type,
            invalidate=True,
        )
