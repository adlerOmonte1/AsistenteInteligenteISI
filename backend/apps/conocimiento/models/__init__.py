from .almacenamiento import ArchivoPersistente
from .catalogo import Facultad, Proceso, Programa
from .documento import CargaDocumento, Documento, Edicion
from .ficha import SECCIONES, TITULOS_SECCION, Ficha, VersionFicha
from .intent import EjemploIntent, Intent, Pendiente, Plantilla

__all__ = [
    "SECCIONES",
    "TITULOS_SECCION",
    "ArchivoPersistente",
    "CargaDocumento",
    "Documento",
    "Edicion",
    "EjemploIntent",
    "Facultad",
    "Ficha",
    "Intent",
    "Pendiente",
    "Plantilla",
    "Proceso",
    "Programa",
    "VersionFicha",
]
