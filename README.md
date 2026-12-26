# PLAME Perú · Puestos asalariados formales del sector privado

Este repositorio prepara las bases intermedias de la [Planilla Electrónica del MTPE](https://www.datosabiertos.gob.pe/dataset/puestos-de-trabajo-registrados-en-el-sector-formal-asalariado-privado-periodo-primer-0). Cada fila representa un puesto mensual en un establecimiento. Una persona puede tener varios puestos. Las remuneraciones se conservan en soles nominales junto con su mes de referencia. [Yarpuy](https://github.com/paulcorcuera/Yarpuy) aplica el IPC, compara los montos con la RMV y calcula los indicadores.

## Empezar con un mes

Ejecuta los comandos desde la raíz del repositorio. Elige una de las dos rutas. Los programas comparten el inventario de insumos y el descargador. Cada lenguaje lee directamente los CSV del MTPE, prepara sus propios puestos y selecciona los empleadores de febrero.

**Stata 17 o posterior**

~~~stata
do code/stata/0_master.do 202501 202501
~~~

En Windows de 64 bits basta tener Stata con su integración Java. En la primera ejecución, el descargador instala una copia portátil verificada de Python en `.tools/`, sin paquetes adicionales. Si ya tienes Python 3.12, puedes indicar la ruta del ejecutable con la variable de entorno `YARPUY_PYTHON` antes de abrir Stata. En macOS y Linux se usa `python3` si esa variable está vacía. El auxiliar solo descarga y verifica archivos. Toda la preparación estadística se hace en Stata.

**Python 3.12**

~~~sh
python -m pip install -r requirements.txt
python code/python/0_master.py 202501 202501
~~~

Ambos comandos reciben el primer y último mes, incluidos, en formato AAAAMM. Para producir también la selección de febrero, solicita un año completo en la misma ejecución.

| Período | Stata | Python |
|---|---|---|
| Todo 2025 | `do code/stata/0_master.do 202501 202512` | `python code/python/0_master.py 202501 202512` |
| Enero de 2020 a diciembre de 2025 | `do code/stata/0_master.do` | `python code/python/0_master.py` |
| Usar solo originales locales de 2025 | `do code/stata/0_master.do 202501 202512 local` | `python code/python/0_master.py 202501 202512 --no-download` |

Los **72 originales ocupan 116,29 GB**. Reserva espacio adicional para las bases de salida y los temporales. Stata carga un padrón por vez y, para febrero, cinco variables de los doce meses. Python reparte los pagos anuales en grupos de trabajadores dentro de `work/`. Si tienes poco espacio, trabaja por año. Un intervalo parcial solo actualiza sus bases mensuales. Las selecciones de febrero que existan de una ejecución anterior se regeneran al volver a ejecutar el año completo.

## Archivos y claves

| Contenido | Ruta | Clave |
|---|---|---|
| Original del MTPE | `data/raw/AAAAMM.csv` | Línea física del archivo |
| Puestos en Stata | `output/stata/puestos_AAAAMM.dta` | `mes fila_csv` |
| Puestos en Python | `output/python/puestos_AAAAMM.csv` | `mes fila_csv` |
| Selección de febrero en Stata | `output/stata/febrero_AAAA.dta` | `anio uuid_trabajador uuid_empresa` |
| Selección de febrero en Python | `output/python/febrero_AAAA.csv` | `anio uuid_trabajador uuid_empresa` |

Los CSV de salida son UTF-8 con coma como separador, punto decimal y celdas vacías para faltantes. Lee ambos identificadores como texto para conservar los ceros iniciales. Git excluye los microdatos, las bases generadas, las bitácoras y los temporales.

### Puestos mensuales

- `mes` identifica el mes del puesto y del pago. `fecha_revision` es la fecha de procesamiento del MTPE en formato AAAA-MM-DD. `fila_csv` cuenta la cabecera como primera línea.
- `uuid_trabajador` y `uuid_empresa` son los identificadores publicados. El [diccionario del MTPE](https://www.datosabiertos.gob.pe/sites/default/files/Diccionario%20de%20datos_8.xlsx) describe el primero como identificador de puesto. Interpretar sus coincidencias en distintos meses o empresas como una trayectoria individual requiere suponer que el código es estable.
- `sexo`, `rango_edad`, `nivel_educativo`, `tipo_contrato`, `regimen_laboral`, `regimen_salud`, `regimen_pension`, `grupo_ocupacion`, `sector_economico`, `tamano_empresa` y `departamento` conservan las categorías de origen. El departamento corresponde al establecimiento.
- `remuneracion` es el pago mensual permanente declarado, en soles. Los ceros se conservan y los faltantes quedan sin imputar. El MTPE ya aplicó un tope en el percentil 99 mensual.
- `uuid_incompleto` señala que falta algún identificador. `uuid_repetido` señala un par completo que aparece varias veces ese mes. `elegible` vale uno para los pares completos y únicos, aun si falta la remuneración.
- `principal` elige una fila por código de trabajador conocido. Prefiere el mayor pago observado, luego el menor código textual de empresa y por último la primera línea. `principal_incierto` marca a todo el grupo si hay claves incompletas o repetidas, o si entre varios puestos falta al menos un pago.

### Febrero y el empleador anual

En cada `anio` se suman por par los meses elegibles con remuneración observada, incluidos los ceros. `meses_pagados` los cuenta y `pago_anual` recoge su suma. Para que el orden de suma no decida un empate, ambos programas suman en millonésimas de sol. El monto mensual original queda intacto.

Se elige la empresa con mayor suma positiva del año entre **todas** las empresas. Si el ganador pagó un monto positivo en febrero, su fila lleva `primero_anual = 1`. Si carece de ese pago, ninguna empresa lo reemplaza. La alternativa `primero_febrero = 1` selecciona por el mayor pago positivo de febrero, registrado en `febrero`. Se conserva la unión de ambas selecciones. Para obtener una sola observación por trabajador, filtra por la marca que corresponda al análisis. `empate_anual` y `empate_febrero` identifican empates en el máximo respectivo. En ambos casos gana el menor código textual de empresa.

## Verificar los insumos y la preparación

[El inventario](spec/sources.csv) fija la URL pública y la huella SHA-256 de cada mes del [catálogo del MTPE](https://www.datosabiertos.gob.pe/api/3/action/package_show?id=7d7fe267-9fdd-4800-b98c-07c124baade3). La columna `year` contiene AAAAMM. Si el archivo local o el descargado tiene otra huella, el proceso se detiene. Para una nueva revisión del MTPE, revisa juntos los archivos de `spec/` antes de cambiar las huellas.

[Los controles](spec/controles.csv) registran filas y pagos informados por mes. [Seis líneas irregulares](spec/incidencias.csv) contienen fragmentos unidos en cinco archivos. Los programas conservan una fila por línea y vacían solo los campos dañados. En agosto de 2024 se recupera el mes por el nombre del archivo. Los originales quedan intactos.

La prueba siguiente genera doce archivos ficticios en una carpeta temporal sin acceso a la red. Verifica duplicados, faltantes, empates y el caso de un ganador anual sin pago en febrero. Agrega `--stata` con la ruta al ejecutable para contrastar las dos implementaciones. Si ya tienes los originales, también puedes comparar una muestra que incluye las líneas irregulares del año.

~~~sh
python tests/verificar.py
python tests/verificar.py --stata "RUTA_AL_EJECUTABLE_DE_STATA"
python tests/verificar.py --stata "RUTA_AL_EJECUTABLE_DE_STATA" --originales data/raw --anio 2024 --filas 5000
~~~

La comparación exige las mismas claves, categorías y marcas. Los valores monetarios admiten una diferencia absoluta de hasta 0,00000001 soles. Esta prueba cubre las filas seleccionadas. La validación de los indicadores completos se hace en Yarpuy.

## Cotejar las bases completas de Stata y Python

Si ya generaste ambas salidas, ejecuta `python tests/comparar.py` desde la raíz para cotejar los 72 padrones y las seis selecciones de febrero. El programa solo lee las salidas locales y los controles de filas y pagos. Usa las mismas dependencias de Python que la preparación. No necesita abrir Stata ni volver a descargar originales.

| Alcance | Comando |
|---|---|
| Un mes | `python tests/comparar.py 202501` |
| Doce padrones y la selección anual | `python tests/comparar.py 202501 202512` |
| Solo la selección de febrero | `python tests/comparar.py --febrero 2025` |

El intervalo incluye la selección de febrero de cada año completo. Se comparan todas las columnas por las claves de la tabla anterior, incluidos los ceros iniciales, los pagos ausentes y las marcas de selección. Solo los montos admiten la tolerancia de 0,00000001 soles. El programa informa las filas y la máxima diferencia monetaria de cada par. Se detiene con código de error si falta un archivo, hay claves repetidas o encuentra una diferencia.

La lectura se hace en bloques de 50 000 filas. Puedes reducirlos con `--bloque 10000`. Si las filas están en distinto orden, el programa crea un índice temporal en `work/` para ese par y lo elimina al terminar. En ese caso reserva espacio adicional en disco.
