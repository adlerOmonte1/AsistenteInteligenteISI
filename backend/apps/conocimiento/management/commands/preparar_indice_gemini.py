"""Prepara por lotes y activa el índice completo en una sola transacción."""
import hashlib
import json
from pathlib import Path
import sys
from django.core.management.base import BaseCommand,CommandError
from django.db import transaction
from apps.conocimiento.models import EjemploIntent
from apps.generacion.proveedores.fabrica import obtener_embeddings
from apps.nlu.services import normalizar_consulta
from apps.recuperacion.models import SeccionIndexada


class Command(BaseCommand):
    help = "Prepara el índice Gemini conservando cada lote recibido para reanudar tras límites diarios."

    def handle(self,*args,**options):
        proveedor=obtener_embeddings()
        if proveedor.nombre!="gemini":
            raise CommandError("Seleccione EMBED_PROVEEDOR=gemini para esta ejecución.")
        carpeta=Path(sys.prefix)/"cache-indice"/proveedor.modelo
        carpeta.mkdir(parents=True,exist_ok=True)
        grupos=[
            (SeccionIndexada.objects.filter(vigente=True,proceso__activo=True),"documento",lambda x:x.texto,348),
            (EjemploIntent.objects.filter(intent__activo=True),"consulta",lambda x:normalizar_consulta(x.texto),881),
        ]

        def ruta(tipo,texto):
            return carpeta/hashlib.sha256((tipo+"\n"+texto).encode()).hexdigest()

        for qs,tipo,leer,cantidad in grupos:
            filas=list(qs.order_by("id"))
            if len(filas)!=cantidad:
                raise CommandError("Cambió el alcance autorizado del índice.")
            pendientes=list(dict.fromkeys(leer(f) for f in filas if not ruta(tipo,leer(f)).exists()))
            for inicio in range(0,len(pendientes),40):
                lote=pendientes[inicio:inicio+40]
                for texto,vector in zip(lote,proveedor.embeber(lote,tipo=tipo,reintentos=5),strict=True):
                    if len(vector)!=768 or not any(vector):
                        raise CommandError("Vector incompatible.")
                    destino=ruta(tipo,texto)
                    temporal=destino.with_suffix(".tmp")
                    temporal.write_text(json.dumps(vector),encoding="utf8")
                    temporal.replace(destino)
                self.stdout.write(f"{tipo} · {min(inicio+40,len(pendientes))}/{len(pendientes)}")
        with transaction.atomic():
            for qs,tipo,leer,cantidad in grupos:
                filas=list(qs.select_for_update(of=("self",)))
                if len(filas)!=cantidad:
                    raise CommandError("Cambió el alcance durante la preparación.")
                for fila in filas:
                    fila.embedding=json.loads(ruta(tipo,leer(fila)).read_text())
                    fila.proveedor_embedding=proveedor.nombre
                qs.model.objects.bulk_update(filas,["embedding","proveedor_embedding"],batch_size=40)
