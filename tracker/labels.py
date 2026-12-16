import qrcode
from django.conf import settings
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from qrcode.image.svg import SvgPathImage

from .access import access, page
from .models import Device


@access("manage")
def label(request, pk, image=False):
    d = get_object_or_404(Device, pk=pk)
    target = f"{settings.PUBLIC_URL}/fault/{d.token}/"
    if image:
        qr = qrcode.make(target, image_factory=SvgPathImage)
        return HttpResponse(qr.to_string(), content_type="image/svg+xml")
    return page(request, "Equipment label", "label.html", d=d, target=target)
