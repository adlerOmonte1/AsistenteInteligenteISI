import { copyFileSync, mkdirSync, readdirSync, rmSync } from 'node:fs';
import { dirname, join } from 'node:path';

const destinoHistorial = 'projects/portal/public/historial';
mkdirSync(destinoHistorial, { recursive: true });
for (const archivo of readdirSync(destinoHistorial, { recursive: true, withFileTypes: true })) {
  if (archivo.isFile() && /\.md$/i.test(archivo.name)) {
    rmSync(join(archivo.parentPath, archivo.name));
  }
}

for (const archivo of [
  ...['tesis.pdf', 'suficiencia.pdf'].map((nombre) => `titulacion/anteriores/${nombre}`),
  ...['practicas-2021.docx', 'convalidacion-ppp.docx', 'traslados.docx', 'bachiller.jpg'].map(
    (nombre) => `tramites/2026-12-16/${nombre}`,
  ),
  'titulacion/2026-12-16/tesis.pdf',
  'titulacion/2026-12-16/suficiencia.docx',
]) {
  const destino = `${destinoHistorial}/${archivo}`;
  mkdirSync(dirname(destino), { recursive: true });
  copyFileSync(`../docs/01-levantamiento/${archivo}`, destino);
}
