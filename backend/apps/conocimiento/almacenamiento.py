from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.db import IntegrityError, transaction

from .models.almacenamiento import ArchivoPersistente


class AlmacenamientoPostgres(Storage):
    def _open(self, name, mode="rb"):
        try:
            archivo = ArchivoPersistente.objects.get(pk=name)
        except ArchivoPersistente.DoesNotExist as exc:
            raise FileNotFoundError(name) from exc
        return ContentFile(bytes(archivo.contenido), name=name)

    def _save(self, name, content):
        datos = content.read()
        original = name
        while True:
            try:
                with transaction.atomic():
                    ArchivoPersistente.objects.create(nombre=name, contenido=datos)
            except IntegrityError:
                if not self.exists(name):
                    raise
                name = self.get_available_name(original, max_length=len(original))
            else:
                return name

    def exists(self, name):
        return ArchivoPersistente.objects.filter(pk=name).exists()

    def delete(self, name):
        ArchivoPersistente.objects.filter(pk=name).delete()
