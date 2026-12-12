# Borrador de arquitectura de Cvstodia3DS

Propuesta M0 para revisar con el informe de conversión. El único ejecutable de esta fase es la prueba sintética de `platform/3ds/smoke`.

## Núcleo y plataforma

| Área | Responsabilidad propuesta |
| --- | --- |
| `engine/` | C portátil para recursos decodificados, estado de simulación, animación, cámara y colisión. Recibe acciones y tiempo desde el exterior, y produce estado de dibujo y peticiones de audio con identificadores. Las estructuras de libctru y Citro2D quedan en el backend. |
| `platform/3ds/` | Ciclo de vida APT y eventos HID, reloj monotónico, lectura de datos locales, presentación de ambas pantallas, carga y liberación de memoria GPU y, cuando corresponda, salida NDSP. Consultar el modelo y la memoria efectiva del proceso por separado. |
| `tests/engine/` | Ejecutar el mismo código portátil con reloj, input y datos sintéticos. Para reproducir un caso, conservar la secuencia de acciones, pasos, semilla si aplica y resumen de estado. Un backend de inspección puede volcar comandos de dibujo sin depender de la GPU. |

Un acumulador con paso fijo y límite de recuperación permitiría conservar la lógica al variar el ritmo de presentación. La frecuencia de simulación queda pendiente de medir y de contrastar con la semántica del juego original. El objetivo inicial de presentación del proyecto es 30 FPS estables, con un intervalo de aproximadamente 33,3 ms entre fotogramas. Medir por separado actualización, espera GPU, envío de dibujo, carga de sala y máximos de heap y memoria lineal. Empezar con el heap del SDK y 400×240 en la pantalla superior para M1. Evaluar cambios cuando exista una carga reproducible.

## Intercambio de datos propuesto

Usar un manifiesto legible durante la investigación, con versión y archivos relativos a su paquete local. Para la primera prueba de sprite conviene mantener una imagen sintética y un atlas pequeño. La consola puede consumir el atlas en el formato nativo de las herramientas del SDK y un descriptor corto generado por el conversor. Un mismo fixture sintético debe poder pasar por el conversor y por el lector portátil.

| Datos | Información a acordar |
| --- | --- |
| Atlas y frame | Identificador estable, rectángulo de texels, pivote, tamaño antes del recorte, offset de recorte y bandera de rotación si se necesita. Especificar origen, tratamiento de alfa y padding. |
| Clip de animación | Secuencia de frames y sus duraciones, repetición, eventos de frame y política de reflejo. Conservar la distinción entre avance visual y efectos de simulación. |
| Sala y colisión | Extensiones en unidades declaradas, geometría estática, volúmenes de disparo, capas, apariciones y enlaces por identificador. Seleccionar rejilla, contornos o ambas según las formas observadas. Expresar cámara y parallax por separado. |
| Audio | ID, duración, canales, frecuencia y puntos de bucle si existen. Probar latencia con muestras sintéticas al añadir el backend. |

Si se adopta un descriptor binario, declarar endianidad, versión, tamaños máximos y longitud de cada sección. Validar desbordamientos y referencias antes de reservar memoria o crear texturas. Mantener la propiedad de recursos por sala para poder abortar una carga y liberar reservas. Considerar caché y precarga según las mediciones. El paquete de la prueba M0 contiene solo código y metadatos de Homebrew Launcher. Los recursos privados de pruebas posteriores residen fuera de Git.

## Pruebas por etapa

1. M0 comprueba enlace ARM, empaquetado 3DSX/SMDH y ausencia de RomFS incrustada. En consola se comprueban modelo, dibujo y texto en ambas pantallas, y salida con START.
2. Tras revisión conjunta, M1 puede comprobar un atlas sintético con pivote asimétrico, frame recortado y espejo. Comparar el rectángulo y el punto de anclaje calculados en host con los píxeles observados en la 3DS.
3. Cuando se abran las fases siguientes, usar geometría y clips sintéticos para probar bordes, pendientes, tick de eventos y entradas repetibles. Añadir casos de descriptor truncado, versiones incompatibles y referencias fuera de rango al implementar el lector.

## Preguntas para Antigravity

1. ¿Qué escala de sprites respecto a las unidades del mundo se observa? ¿Es constante por escena, atlas o cámara? ¿Dónde están el origen y los ejes de la geometría exportada?
2. ¿Los pivotes exportados están en píxeles o normalizados? ¿Se pueden recuperar el frame original, el recorte, la rotación y el espejo con un caso verificable?
3. ¿Qué formas intervienen en suelo y paredes, pendientes, plataformas de un sentido, daño y disparadores? ¿Cómo se distingue la geometría activa y bajo qué condiciones cambia?
4. ¿Cómo se almacenan la duración, los bucles y los eventos de animación? ¿Qué datos quedan en los clips y cuáles se deciden en runtime? ¿Hay hitboxes ligadas a frames o a estados?
5. ¿Qué dimensiones y agrupaciones tienen los atlas, qué alfa y padding usan, y qué tamaño máximo resulta de empacar un solo sprite o la primera sala?
6. ¿Qué identificadores se mantienen al repetir la exportación de la misma build? ¿Qué metadatos mínimos necesita un fixture sintético para validar escala, pivote y un clip sin usar contenido del juego?
