import re

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.conocimiento.models import SECCIONES, Ficha
from apps.nlu.services import normalizar_consulta
from comun.permisos import EsEditor, EsRevisor

from .models import Aprendizaje, Consulta
from .services import enmascarar


class Propuesta(serializers.Serializer):
    consulta = serializers.IntegerField()
    ficha = serializers.IntegerField()
    seccion = serializers.ChoiceField(choices=SECCIONES)
    pregunta = serializers.CharField(max_length=400, min_length=8)


class Aprendizajes(viewsets.ViewSet):
    permission_classes = [EsEditor]
    serializer_class = Propuesta

    def fichas(self):
        qs = Ficha.objects.filter(
            proceso__activo=True, proceso__visible_en_portal=True, version_publicada__isnull=False, reemplazada_por=None
        ).select_related("version_publicada")
        u = self.request.user
        if u.facultad_id and u.rol != "superadmin":
            qs = qs.filter(proceso__programa__facultad_id=u.facultad_id)
        return qs

    def list(self, request):
        fichas = self.fichas()
        propuestas = Aprendizaje.objects.filter(ficha__in=fichas).select_related("ficha", "version").order_by("-creada")
        return Response(
            {
                "fichas": [
                    dict(id=f.id, codigo=f.codigo, titulo=f.version_publicada.contenido["titulo"]) for f in fichas
                ],
                "propuestas": [
                    dict(
                        id=p.pk,
                        pregunta=p.pregunta,
                        editor=p.editor_id,
                        estado=p.estado,
                        codigo=p.ficha.codigo,
                        seccion=p.seccion,
                        consulta=p.consulta_id,
                        respuesta=p.version.contenido[p.seccion],
                    )
                    for p in propuestas
                ],
            }
        )

    @transaction.atomic
    def create(self, request):
        s = Propuesta(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        consulta = get_object_or_404(Consulta.objects.select_for_update(), pk=d["consulta"])
        f = get_object_or_404(self.fichas(), pk=d["ficha"])
        if consulta.proceso_id and consulta.proceso.programa.facultad_id != f.proceso.programa.facultad_id:
            raise ValidationError("La consulta corresponde a otra facultad.")
        q = d["pregunta"]
        if enmascarar(q) != q or re.search(r"@|\[|\]|\d{7}", q) or len(normalizar_consulta(q)) > 500:
            raise ValidationError("Redacte una pregunta general sin identificadores personales.")
        if Aprendizaje.objects.filter(consulta=consulta, estado__in=["pendiente", "aprobada"]).exists():
            raise ValidationError("Esta pregunta ya tiene una propuesta.")
        Aprendizaje.objects.update_or_create(
            consulta=consulta,
            defaults=dict(
                editor=request.user,
                ficha=f,
                version=f.version_publicada,
                seccion=d["seccion"],
                pregunta=normalizar_consulta(q),
                estado="pendiente",
                revisor=None,
                revisada=None,
            ),
        )
        return Response(status=201)

    @action(detail=True, methods=["post"], permission_classes=[EsRevisor])
    @transaction.atomic
    def resolver(self, request, pk=None):
        p = get_object_or_404(Aprendizaje.objects.select_for_update(), pk=pk, ficha__in=self.fichas())
        op = request.data.get("accion")
        if op == "retirar" and p.estado == "aprobada":
            p.estado = "retirada"
        elif p.estado == "pendiente" and op in ("aprobar", "rechazar"):
            if request.user.pk == p.editor_id:
                raise ValidationError("Se requiere la revisión de otra persona.")
            if op == "aprobar":
                if p.ficha.version_publicada_id != p.version_id:
                    raise ValidationError("La ficha cambió. Rechace la propuesta y vuelva a verificarla.")
                if Aprendizaje.objects.filter(pregunta=p.pregunta, estado="aprobada").exists():
                    raise ValidationError("Ya existe una asociación aprobada para esta pregunta.")
            p.estado = "aprobada" if op == "aprobar" else "rechazada"
        else:
            raise ValidationError("Acción no disponible.")
        p.revisor = request.user
        p.revisada = timezone.now()
        p.save()
        return Response(status=204)
