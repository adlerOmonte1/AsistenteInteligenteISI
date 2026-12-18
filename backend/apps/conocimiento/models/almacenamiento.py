from django.db import models


class ArchivoPersistente(models.Model):
    nombre = models.CharField(max_length=255, primary_key=True)
    contenido = models.BinaryField()

    def __str__(self):
        return self.nombre
