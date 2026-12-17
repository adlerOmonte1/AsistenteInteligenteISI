import { Component, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { HttpClient } from '@angular/common/http';
import { toSignal } from '@angular/core/rxjs-interop';
import { finalize, Observable } from 'rxjs';
import { API_URL, Edicion, TITULOS_SECCION } from 'shared';
import { Auth } from '../../core/auth/auth';
import { Notificaciones } from '../../core/http/notificaciones';
import { ConocimientoApi } from './data-access/conocimiento-api';

interface Registro extends Edicion {
  autor: number | null;
  editor: string;
  revisor: string;
  creada: string;
  observacion: string;
}
interface Detalle extends Registro {
  texto: string;
  fichas: { codigo: string; titulo: string; version: number; campos: Record<string, string> }[];
}

@Component({
  selector: 'app-ediciones',
  imports: [FormsModule, DatePipe],
  templateUrl: './ediciones.html',
  styles: `
    .tarjeta {
      padding: 20px;
      margin-bottom: 16px;
    }
    .fila {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 12px;
    }
    .campo {
      flex: 1;
      min-width: min(240px, 100%);
    }
    select,
    textarea,
    input {
      max-width: 100%;
    }
    textarea {
      width: 100%;
      font: inherit;
      padding: 10px;
    }
    pre {
      white-space: pre-wrap;
      overflow-wrap: anywhere;
      max-height: 340px;
      overflow: auto;
      font: inherit;
    }
    .par {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(min(260px, 100%), 1fr));
      gap: 12px;
      margin: 12px 0;
    }
    .par > div {
      background: #fff2ea;
      color: #522d1e;
      padding: 14px;
      border-radius: 8px;
      min-width: 0;
    }
    .par > div + div {
      background: #e8f6ef;
      color: #124634;
    }
    summary {
      cursor: pointer;
      font-weight: 700;
      padding: 12px 0;
    }
    article {
      border-top: 1px solid #ccd6df;
      padding: 12px 0;
    }
    .registro {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }
    h2 {
      font-size: 1.15rem;
    }
    .alerta {
      padding: 12px;
      background: #fff3cf;
      color: #533700;
    }
  `,
})
export class Ediciones {
  readonly auth = inject(Auth);
  private http = inject(HttpClient);
  private avisos = inject(Notificaciones);
  readonly url = inject(API_URL) + '/ediciones/';
  readonly procesos = toSignal(inject(ConocimientoApi).procesos(), { initialValue: [] });
  readonly lista = signal<Registro[]>([]);
  readonly detalle = signal<Detalle | null>(null);
  readonly ocupado = signal(false);
  readonly campos = Object.entries(TITULOS_SECCION);
  seleccion = 0;
  proceso = 0;
  titulo = '';
  archivo?: File;
  sugerencia = signal('');
  identificar(archivo?: File) {
    this.archivo = archivo;
    this.sugerencia.set('');
    this.error.set('');
    if (!archivo || archivo.size > 10485760) {
      this.error.set('Seleccione un archivo de hasta 10 MB.');
      return;
    }
    const data = new FormData();
    data.set('archivo', archivo);
    this.ocupado.set(true);
    this.http
      .post<{ id: number | null }>(this.url + 'identificar/', data)
      .pipe(finalize(() => this.ocupado.set(false)))
      .subscribe({
        next: (r) => {
          if (r.id) this.seleccion = r.id;
          this.sugerencia.set(
            r.id
              ? 'Coincidencia encontrada. Confirme el documento seleccionado antes de comparar.'
              : 'Sin coincidencia clara. Seleccione el documento o indique el trámite y el título.',
          );
        },
        error: (r) => this.error.set(this.mensaje(r.error)),
      });
  }
  mensaje(msg: any): string {
    return (
      (msg?.errores && Object.values(msg.errores).flat().join(' ')) ||
      msg?.detalle ||
      'No fue posible procesar el documento.'
    );
  }
  solo = false;
  nota = '';
  error = signal('');
  constructor() {
    this.recargar();
  }
  recargar() {
    this.http.get<Registro[]>(this.url).subscribe((r) => this.lista.set(r));
  }
  actual(r: Registro) {
    return (
      r.estado === 'publicada' &&
      !this.lista().some(
        (x) => x.proceso === r.proceso && x.serie === r.serie && (x.numero ?? 0) > (r.numero ?? 0),
      )
    );
  }
  editable(e: Registro) {
    return e.estado === 'borrador' && e.autor === this.auth.usuario()?.id;
  }
  abrir(id: number) {
    this.error.set('');
    this.solo = false;
    this.nota = '';
    this.http.get<Detalle>(this.url + id + '/').subscribe((d) => this.detalle.set(d));
  }
  ejecutar(p: Observable<Registro>, abrir = false) {
    if (this.ocupado()) return;
    this.ocupado.set(true);
    this.error.set('');
    p.pipe(finalize(() => this.ocupado.set(false))).subscribe({
      next: (e) => {
        this.recargar();
        this.detalle.set(null);
        if (abrir) this.abrir(e.id);
        this.avisos.exito('Versión registrada · ' + e.estado);
      },
      error: (r) => {
        this.error.set(this.mensaje(r.error));
      },
    });
  }
  subir() {
    const ref = this.lista().find((r) => r.id === this.seleccion);
    if (!this.archivo || this.archivo.size > 10485760) {
      this.error.set('Seleccione un archivo de hasta 10 MB.');
      return;
    }
    const data = new FormData();
    data.set('archivo', this.archivo);
    data.set('proceso', String(ref?.proceso || this.proceso));
    data.set('titulo', ref?.titulo || this.titulo);
    if (ref) data.set('serie', ref.serie);
    this.ejecutar(this.http.post<Registro>(this.url, data), true);
  }
  agregar(e: Detalle, codigo: string, campo: string) {
    const f = e.fichas.find((x) => x.codigo === codigo);
    if (!f || e.cambios.some((c) => c.codigo === codigo && c.campo === campo)) return;
    e.cambios.push({
      codigo,
      campo,
      version: f.version,
      antes: f.campos[campo],
      despues: f.campos[campo],
    });
  }
  resolver(e: Detalle, accion: string) {
    this.ejecutar(
      this.http.post<Registro>(this.url + e.id + '/resolver/', {
        accion,
        cambios: e.cambios,
        motivo: e.motivo,
        solo_documento: this.solo,
        observacion: this.nota,
      }),
      accion === 'guardar',
    );
  }
  restaurar(id: number) {
    this.ejecutar(this.http.post<Registro>(this.url + id + '/restaurar/', {}), true);
  }
}
