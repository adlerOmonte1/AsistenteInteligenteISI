from collections import defaultdict
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.conocimiento.models import EjemploIntent
from apps.evaluacion.models import Evaluacion
from apps.evaluacion.services import calcular_metricas
from apps.nlu.services import normalizar_consulta

CAMPOS = ["exactitud_intent", "exactitud_ficha", "clave_contenida", "datos_inventados"]


def fila(nombre, metricas):
    valores = [str(metricas["casos"])]
    for campo in CAMPOS:
        valor = metricas[campo]
        valores.append("—" if valor is None else str(valor))
    return "| " + " | ".join([nombre, *valores]) + " |"


class Command(BaseCommand):
    help = "Exporta resultados por proceso y preguntas de evaluación que requieren revisión."

    def add_arguments(self, parser):
        parser.add_argument("id", type=int)
        parser.add_argument("salida", type=Path)
        parser.add_argument("--inicial", type=int)

    def handle(self, *args, **opciones):
        qs = Evaluacion.objects.filter(estado="completada")
        ev = qs.filter(pk=opciones["id"]).first()
        if not ev:
            raise CommandError("La evaluación no existe o no se completó.")
        grupos = defaultdict(list)
        ejemplos = {
            normalizar_consulta(q)
            for q in EjemploIntent.objects.filter(intent__activo=True).values_list("texto", flat=True)
        }
        independientes = []
        fallos = []
        for r in ev.resultados.select_related("caso__proceso").order_by("caso__proceso__clave", "caso__codigo"):
            grupos[r.caso.proceso.clave].append(r)
            if normalizar_consulta(r.caso.pregunta) not in ejemplos:
                independientes.append(r)
            errores = [
                k
                for k, v in (("intención", r.acierto_intent), ("ficha", r.acierto_ficha), ("clave", r.clave_contenida))
                if v is False
            ]
            if r.dato_inventado:
                errores.append("validación")
            if errores:
                ficha = ", ".join(r.fichas_obtenidas) or "—"
                pregunta = r.caso.pregunta.replace("|", "/").replace("\n", " ")
                esperado = r.caso.ficha_esperada.replace("|", " o ") or "—"
                fallos.append(f"| {r.caso.codigo} | {pregunta} | {', '.join(errores)} | {esperado} | {ficha} |")
        lineas = [
            f"# Evaluación del asistente · ejecución {ev.id}",
            "",
            "Los porcentajes se calculan solo cuando hay un valor esperado. Se cuenta como acierto de ficha "
            "si al menos una de las fichas citadas coincide. El indicador de clave admite coincidencia literal "
            "o cobertura del 70 % de palabras. Un fallo de clave requiere revisar tanto la respuesta como el criterio.",
            "",
            "| Grupo | Casos | Intención (%) | Ficha (%) | Clave (%) | Alertas del validador |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        if opciones["inicial"]:
            base = qs.get(pk=opciones["inicial"])
            lineas.append(fila(f"Inicial · {base.pk}", base.metricas))
        lineas.append(fila("Resultado global", ev.metricas))
        lineas.extend(fila(k, calcular_metricas(v)) for k, v in grupos.items())
        lineas.append(fila("Sin coincidencia exacta con ejemplos activos", calcular_metricas(independientes)))
        lineas.extend(
            [
                "",
                "La última fila excluye preguntas idénticas tras normalización. No garantiza independencia "
                "de paráfrasis. Cero alertas no certifica exactitud institucional. Las metas son 90 % en "
                "intención y ficha y 95 % en clave.",
                "",
                f"## Preguntas por revisar ({len(fallos)})",
                "",
                "| Caso | Pregunta | Revisar | Ficha esperada | Fichas citadas |",
                "|---|---|---|---|---|",
                *fallos,
            ]
        )
        opciones["salida"].write_text("\n".join(lineas) + "\n", encoding="utf8")
        self.stdout.write("\n".join(lineas[6:10]))
