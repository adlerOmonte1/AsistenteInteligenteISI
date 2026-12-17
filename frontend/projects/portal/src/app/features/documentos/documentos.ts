import { API_URL, Edicion } from 'shared';
import { HttpClient } from '@angular/common/http';
import { DatePipe } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { toObservable, toSignal } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import { catchError, combineLatest, debounceTime, map, of, startWith, switchMap } from 'rxjs';
import { Documento, TIPOS_DOCUMENTO, TipoDocumento } from 'shared';
import { PortalApi } from '../../core/portal-api';

/** Biblioteca normativa: resoluciones, reglamentos, formatos y guías de cada trámite. */
@Component({
  selector: 'app-documentos',
  imports: [DatePipe],
  templateUrl: './documentos.html',
  styleUrl: './documentos.scss',
  changeDetection: ChangeDetectionStrategy.OnPush,
})
export class Documentos {
  protected readonly url = inject(API_URL) + '/ediciones/';
  protected readonly versiones = toSignal(
    inject(HttpClient)
      .get<Edicion[]>(this.url + 'publicadas/')
      .pipe(catchError(() => of([] as Edicion[]))),
    { initialValue: [] },
  );
  protected readonly grupos = computed(() => {
    const grupos = new Map<string, Edicion[]>();
    for (const e of this.versiones()) {
      const key = e.proceso + '-' + e.serie;
      const lista = grupos.get(key) ?? [];
      lista.push(e);
      grupos.set(key, lista);
    }
    return [...grupos.values()].map((v) => v.sort((a, b) => (b.numero ?? 0) - (a.numero ?? 0)));
  });
  protected readonly nuevos = [
    {
      titulo: 'Prácticas preprofesionales · Plan 2021',
      proceso: 'ppp',
      archivo: 'practicas-2021',
      formato: 'docx',
      detalle: 'Carta de presentación, plan e informe final. Plazos de 15 y 20 días.',
    },
    {
      titulo: 'Convalidación de prácticas preprofesionales',
      proceso: 'bachiller_conv_ppp',
      archivo: 'convalidacion-ppp',
      formato: 'docx',
      detalle: 'Experiencia laboral mínima de 16 meses, anexos 08 y 09 y sustentación.',
    },
    {
      titulo: 'Convalidación por traslado interno y externo',
      proceso: 'traslados',
      archivo: 'traslados',
      formato: 'docx',
      detalle:
        'La guía anterior indicaba fotocopia autenticada para ambos traslados. Ahora se pide el certificado original para externo y la fotocopia autenticada para interno. Derecho de trámite de S/ 5.00.',
    },
    {
      titulo: 'Trámite virtual de bachiller',
      proceso: 'bachiller_conv_ppp',
      archivo: 'bachiller',
      formato: 'jpg',
      detalle:
        'Fotografías, envío del DNI y seguimiento del expediente hasta el Consejo Universitario.',
    },
  ];
  protected readonly rutaNuevos = '/historial/tramites/2026-12-16/';
  protected readonly historial = [
    {
      proceso: 'titulo_tesis',
      titulo: 'Sustentación de tesis',
      anterior: 'Proceso_Optar_Titulo_MST.md',
      archivo: 'tesis',
      formato: 'pdf',
      cambios: [
        [
          'Jurado objetante · fase 2',
          'La guía recogía un plazo de 1 a 4 meses.',
          'El PDF fija hasta 2 meses para subsanar observaciones. Al excederlos se reinicia el trámite y se asumen las tasas.',
        ],
        [
          'Informe final · fases 4 y 5',
          'La guía indicaba 30 días y hasta dos revisiones en ambas fases.',
          'El PDF indica 30 días para subsanar en la fase 4. No precisa el número de revisiones. Confirme con Coordinación desde cuándo se cuentan los 6 meses para reiniciar con otro proyecto.',
        ],
        [
          'Pre­sustentación · fase 6',
          'La guía incluía un plazo de 15 días.',
          'El artículo 68 indica que tras aprobar debe solicitar la declaración de aptitud. Tiene hasta 30 días desde esa solicitud para pedir fecha y hora.',
        ],
      ],
    },
    {
      proceso: 'titulo_tsp',
      titulo: 'Trabajo de suficiencia profesional',
      anterior: 'TrabajoSuficiencia.md',
      archivo: 'suficiencia',
      formato: 'docx',
      cambios: [
        [
          'Experiencia previa',
          'Se pedían 2 años de experiencia.',
          'Se precisa que deben ser posteriores al grado de bachiller y con continuidad.',
        ],
        [
          'Evidencias',
          'Se mencionaban contratos, boletas y documentación de continuidad.',
          'Se pide un archivo comprimido con dos carpetas anuales y evidencias por mes. Las órdenes de servicio requieren firmas, notificación y constancia con plazo de ejecución.',
        ],
        [
          'Evaluación · fase 2',
          'La guía indicaba 15 días.',
          'El artículo 105 precisa 15 días hábiles para evaluar el plan y hasta 2 meses para subsanar.',
        ],
      ],
    },
  ];
  protected readonly carpeta = '/historial/titulacion/2026-12-16/';
  private readonly api = inject(PortalApi);
  private readonly router = inject(Router);

  /** Filtro inicial desde la URL (?proceso=ppp). */
  readonly proceso = input<string>('');

  protected readonly tipos = Object.entries(TIPOS_DOCUMENTO) as [TipoDocumento, string][];
  protected readonly nombresTipo = TIPOS_DOCUMENTO;
  protected readonly tipo = signal('');
  protected readonly q = signal('');

  protected readonly procesos = toSignal(this.api.procesos().pipe(catchError(() => of([]))), {
    initialValue: [],
  });

  private readonly resultado = toSignal(
    combineLatest([
      toObservable(this.proceso),
      toObservable(this.tipo),
      toObservable(this.q).pipe(debounceTime(300)),
    ]).pipe(
      switchMap(([proceso, tipo, q]) =>
        this.api.documentos({ proceso, tipo, q }).pipe(
          map((r) => ({ cargando: false, documentos: r.results, total: r.count, error: false })),
          catchError(() =>
            of({ cargando: false, documentos: [] as Documento[], total: 0, error: true }),
          ),
          startWith({ cargando: true, documentos: [] as Documento[], total: 0, error: false }),
        ),
      ),
    ),
    { initialValue: { cargando: true, documentos: [] as Documento[], total: 0, error: false } },
  );

  protected readonly cargando = computed(() => this.resultado().cargando);
  protected readonly documentos = computed(() => this.resultado().documentos);
  protected readonly total = computed(() => this.resultado().total);
  protected readonly error = computed(() => this.resultado().error);

  protected cambiarProceso(evento: Event) {
    const proceso = (evento.target as HTMLSelectElement).value;
    void this.router.navigate([], {
      queryParams: { proceso: proceso || null },
      queryParamsHandling: 'merge',
    });
  }

  protected cambiarTipo(evento: Event) {
    this.tipo.set((evento.target as HTMLSelectElement).value);
  }

  protected cambiarTexto(evento: Event) {
    this.q.set((evento.target as HTMLInputElement).value.trim());
  }
}
