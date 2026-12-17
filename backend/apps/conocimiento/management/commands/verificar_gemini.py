"""Comprueba las dos conexiones antes de cambiar el índice del chatbot."""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.generacion.proveedores.base import ErrorProveedor
from apps.generacion.proveedores.gemini import EmbeddingsGemini, LLMGemini


class Command(BaseCommand):
    help = "Prueba Gemini con texto sintético, sin modificar las fichas ni los embeddings locales."

    def handle(self, *args, **options):
        llm, emb = settings.LLM, settings.EMBEDDINGS
        if not llm["API_KEY"] or not emb["API_KEY"]:
            raise CommandError("Configure LLM_API_KEY en backend/.env antes de probar Gemini.")
        try:
            modelo = LLMGemini(api_key=llm["API_KEY"], modelo=llm["MODELO"], url_base=llm["URL_BASE"])
            vectores = EmbeddingsGemini(
                api_key=emb["API_KEY"], modelo=emb["MODELO"], dimensiones=emb["DIMENSIONES"], url_base=emb["URL_BASE"]
            )
            respuesta = modelo.generar("Responda brevemente.", "Escriba la palabra prueba.", max_tokens=64)
            if not respuesta.texto.strip():
                raise CommandError("Gemini no devolvió texto.")
            for tipo in ("documento", "consulta"):
                (vector,) = vectores.embeber(["Solicitud de trámite académico"], tipo=tipo)
                if len(vector) != emb["DIMENSIONES"] or not any(vector):
                    raise CommandError("El vector recibido no es compatible con el índice.")
        except ErrorProveedor as exc:
            raise CommandError("Falló la prueba de Gemini. Revise credenciales, modelos y cuota.") from exc
        self.stdout.write(self.style.SUCCESS("Gemini respondió y generó vectores compatibles. Índice sin cambios."))
