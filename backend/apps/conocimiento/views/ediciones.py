from io import BytesIO

from django.conf import settings
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils.text import slugify
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from comun.permisos import EsEditor, EsRevisor

from ..models import TITULOS_SECCION, Edicion, Proceso
from ..services import ediciones as servicio
from .panel import _filtrar_por_facultad


class Entrada(serializers.Serializer):
    proceso = serializers.IntegerField()
    titulo = serializers.CharField(max_length=200)
    serie = serializers.SlugField(max_length=100, required=False)
    archivo = serializers.FileField(max_length=255)


def resumen(ed, privado=False):
    datos = dict(
        id=ed.pk,
        proceso=ed.proceso_id,
        clave=ed.proceso.clave,
        serie=ed.serie,
        titulo=ed.titulo,
        nombre=ed.nombre,
        numero=ed.numero,
        publicada=ed.publicada,
        estado=ed.estado,
        motivo=ed.motivo,
        diferencias=ed.diferencias,
        cambios=ed.cambios,
    )
    if privado:
        datos.update(
            autor=ed.autor_id,
            editor=str(ed.autor or "Carga inicial"),
            revisor=str(ed.revisor or ""),
            creada=ed.creada,
            observacion=ed.observacion,
        )
    return datos


class Ediciones(viewsets.ViewSet):
    permission_classes = [EsEditor]
    serializer_class = Entrada

    def registros(self):
        return _filtrar_por_facultad(
            Edicion.objects.select_related("proceso", "autor", "revisor").defer("archivo", "texto"), self.request.user
        )

    def list(self, request):
        return Response([resumen(e, True) for e in self.registros().order_by("-id")])

    @action(detail=False, methods=["post"])
    def identificar(self, request):
        f = request.FILES.get("archivo")
        if not f or f.size > settings.ARCHIVO_MAX_MB * 1024 * 1024:
            raise ValidationError(f"Seleccione un archivo de hasta {settings.ARCHIVO_MAX_MB} MB.")
        datos = f.read()
        registros = _filtrar_por_facultad(Edicion.objects.all(), request.user)
        if registros.filter(huella=servicio.sha256(datos).hexdigest()).exclude(estado="rechazada").exists():
            raise ValidationError("El archivo ya está registrado.")
        return Response({"id": servicio.identificar(servicio.leer(f.name, datos), registros)})

    @action(detail=False, methods=["get"], permission_classes=[AllowAny], authentication_classes=[])
    def publicadas(self, request):
        qs = (
            Edicion.objects.filter(estado="publicada", proceso__activo=True, proceso__visible_en_portal=True)
            .select_related("proceso")
            .defer("archivo", "texto")
        )
        return Response([resumen(e) for e in qs.order_by("-publicada", "-id")])

    @action(detail=True, methods=["get"], permission_classes=[AllowAny], authentication_classes=[])
    def archivo(self, request, pk=None):
        ed = get_object_or_404(
            Edicion, pk=pk, estado="publicada", proceso__activo=True, proceso__visible_en_portal=True
        )
        return FileResponse(
            BytesIO(ed.archivo), as_attachment=True, filename=ed.nombre, content_type="application/octet-stream"
        )

    def retrieve(self, request, pk=None):
        ed = get_object_or_404(self.registros(), pk=pk)
        opciones = [
            dict(
                codigo=f.codigo,
                titulo=f.titulo,
                version=f.version_publicada_id,
                campos={k: f.version_publicada.contenido.get(k, "") for k in TITULOS_SECCION},
            )
            for f in servicio.fichas(ed.proceso)
        ]
        return Response(dict(**resumen(ed, True), texto=ed.texto, fichas=opciones))

    def create(self, request):
        s = Entrada(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        proceso = get_object_or_404(
            _filtrar_por_facultad(Proceso.objects.all(), request.user, "programa__facultad"), pk=d["proceso"]
        )
        serie = d.get("serie") or slugify(d["titulo"])[:100]
        if not serie:
            raise ValidationError("Indique un título identificable.")
        f = d["archivo"]
        if f.size > settings.ARCHIVO_MAX_MB * 1024 * 1024:
            raise ValidationError(f"El archivo supera {settings.ARCHIVO_MAX_MB} MB.")
        ed = servicio.crear(proceso, serie, d["titulo"], f.name, f.read(), request.user)
        return Response(resumen(ed, True), status=201)

    @action(detail=True, methods=["post"])
    def restaurar(self, request, pk=None):
        e = get_object_or_404(self.registros(), pk=pk, estado="publicada")
        nueva = servicio.crear(e.proceso, e.serie, e.titulo, e.nombre, bytes(e.archivo), request.user, e)
        return Response(resumen(nueva, True), status=201)

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def resolver(self, request, pk=None):
        e = get_object_or_404(self.registros().select_for_update(of=("self",)), pk=pk)
        op = request.data.get("accion")
        if e.estado == "borrador":
            if e.autor_id != request.user.pk:
                raise PermissionDenied()
            if op == "descartar":
                e.estado = "rechazada"
            elif op in ("guardar", "enviar"):
                e.motivo = str(request.data.get("motivo", "")).strip()[:500]
                e.cambios = request.data.get("cambios", [])
                servicio.comprobar(e, e.cambios)
                if op == "enviar":
                    if not e.motivo or (not e.cambios and request.data.get("solo_documento") is not True):
                        raise ValidationError("Explique el cambio y confirme si solo cambia el documento.")
                    e.estado = "revision"
            else:
                raise ValidationError("Acción no permitida.")
            e.save()
        elif e.estado == "revision" and EsRevisor().has_permission(request, self):
            if op == "aprobar":
                servicio.aprobar(e, request.user)
            elif op == "rechazar":
                e.observacion = str(request.data.get("observacion", "")).strip()[:500]
                if not e.observacion:
                    raise ValidationError("Explique qué debe corregirse.")
                e.estado = "borrador"
                e.revisor = request.user
                e.save()
            else:
                raise ValidationError("Acción no permitida.")
        else:
            raise PermissionDenied()
        return Response(resumen(e, True))
