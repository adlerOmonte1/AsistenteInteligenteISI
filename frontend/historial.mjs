import { copyFileSync, mkdirSync } from 'node:fs';
import { dirname } from 'node:path';

// Publicar únicamente los documentos incluidos en el historial del portal.
const entrega = 'titulacion/2026-12-16';
for (const archivo of [
  ...['tesis.pdf', 'tesis.md', 'suficiencia.pdf', 'suficiencia.md'].map(
    (nombre) => `titulacion/anteriores/${nombre}`,
  ),
  ...['practicas-2021.docx', 'convalidacion-ppp.docx', 'traslados.docx', 'bachiller.jpg'].flatMap(
    (nombre) => [nombre, nombre.replace(/\.[^.]+$/, '.md')].map((f) => `tramites/2026-12-16/${f}`),
  ),
  'Proceso_Optar_Titulo_MST.md',
  'TrabajoSuficiencia.md',
  ...['tesis.pdf', 'tesis.md', 'suficiencia.docx', 'suficiencia.md'].map(
    (nombre) => `${entrega}/${nombre}`,
  ),
]) {
  const destino = `projects/portal/public/historial/${archivo}`;
  mkdirSync(dirname(destino), { recursive: true });
  copyFileSync(`../docs/01-levantamiento/${archivo}`, destino);
}
