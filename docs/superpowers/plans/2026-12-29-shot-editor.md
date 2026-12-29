# Editor de capturas: plan

**Spec:** ../specs/2026-12-29-shot-editor-design.md

**Arquitectura:** `src/lumen_annotate.py` (nuevo, a `share/lumen-wm`) guarda la lista de trazos y los pinta en una
capa transparente del tamaño de la selección; `src/lumen-shot.py.in` pone herramientas, ratón y teclado.

**Interfaz:** `Item(tool, colour, width, points, text="")`; `layer(source, items) -> cairo.ImageSurface`;
`compose(source, items) -> Pixbuf`; `icon(tool, colour) -> cairo.ImageSurface`. Coordenadas relativas a la selección.
Herramientas y teclas: pencil P, arrow A, text T, eraser E, mosaic M, blur B. Deshacer Ctrl+Z.

**Valores:** colores `#e5484d #f5c518 #30a46c #3b82f6 #000000 #ffffff`; grosores 3, 6, 12 (texto 18, 28, 48 px;
goma 4×); bloque de mosaico y difuminado 12 px.

**Casos a vigilar:** acentos con tecla muerta en el texto; Enter/Ctrl+C con un texto a medias (se incluye);
rectángulo arrastrado al revés o de menos de 12 px; trazo que sale de la selección (se recorta); deshacer sin nada.

1. `tests/shot/annotate_test.py` (falla) → `lumen_annotate.py` → pasa.
2. Casos de xdotool en `tests/shot/run.sh` (fallan) → barra, ratón y teclado → pasa todo.
3. Español en `po/es.po`, README, `meson.build`.
