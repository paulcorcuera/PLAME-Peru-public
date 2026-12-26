# PLAME Perú · Planilla Electrónica del sector privado

[Español](#español) · [English](#english) · [Yarpuy](https://github.com/paulcorcuera/Yarpuy) · [MIT](LICENSE)

## Español

Este repositorio prepara los registros mensuales de [empleo formal asalariado privado del MTPE](https://www.datosabiertos.gob.pe/dataset/puestos-de-trabajo-registrados-en-el-sector-formal-asalariado-privado-periodo-primer-0) entre **enero de 2020 y diciembre de 2025**. Cada fila representa un puesto en un establecimiento durante un mes. Una persona puede ocupar varios puestos. Las remuneraciones se guardan en soles nominales del mes de referencia.

Puedes producir los archivos mensuales y una selección anual de empleadores en Stata o Python. Ambos leen los CSV originales del Ministerio de Trabajo y Promoción del Empleo (MTPE) y comparten el descargador. [Yarpuy](https://github.com/paulcorcuera/Yarpuy) usa estas bases para calcular indicadores, ajustar los pagos por el IPC y compararlos con la remuneración mínima vital (RMV).

### 1. Clonar el repositorio y elegir el período

Con Git instalado, abre una terminal y ejecuta los comandos desde la carpeta donde guardarás el proyecto.

~~~sh
git clone https://github.com/paulcorcuera/PLAME-Peru-public.git
cd PLAME-Peru-public
~~~

La copia incluye código, inventario y pruebas. Los originales y las bases generadas se guardan localmente y Git los excluye. Ejecuta los siguientes pasos desde la raíz del repositorio.

**Empieza por enero de 2025.** Su CSV ocupa 1,81 GB. Si omites los dos meses, los programas procesan los 72 originales (116,29 GB). Las salidas completas ocupan unos 123,2 GB en Python o 113,7 GB en Stata. Ambas rutas juntas requieren unos 353 GB con los originales compartidos, más espacio para temporales. Cada ruta carga un padrón mensual en memoria. Para la selección anual, Stata reúne cinco variables de los doce meses y Python agrupa pagos por trabajador en `work/`.

### 2. Descargar y procesar un mes

Elige una ruta. Escribe **ambos** meses en formato `AAAAMM`, con los extremos incluidos. Para un solo mes, repite el valor.

#### Python 3.12

Crea y activa un entorno virtual con Python 3.12. En Windows PowerShell puedes usar

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
~~~

En macOS o Linux usa

~~~sh
python3.12 -m venv .venv
source .venv/bin/activate
~~~

Instala las [versiones de NumPy y pandas del proyecto](requirements.txt) y ejecuta el [programa principal](code/python/0_master.py).

~~~sh
python -m pip install -r requirements.txt
python code/python/0_master.py 202501 202501
~~~

#### Stata 17 o posterior

Abre una sesión nueva, cambia el directorio de trabajo a la carpeta clonada y ejecuta el [programa principal](code/stata/0_master.do). El programa empieza con `clear all`.

~~~stata
do code/stata/0_master.do 202501 202501
~~~

Stata necesita su integración con Java. En Windows de 64 bits, el [auxiliar de descarga](code/download/fetch.do) instala y verifica una copia portátil de Python 3.12 en `.tools/` en la primera ejecución. En macOS y Linux usa `python3`. Para usar un intérprete ya instalado, define `YARPUY_PYTHON` con la ruta completa al ejecutable de Python 3.12 antes de abrir Stata. El auxiliar solo descarga y verifica archivos y usa la biblioteca estándar de Python. Stata realiza toda la preparación estadística.

**Resultado esperado.** Al terminar aparece `PLAME_OK 202501 202501`. Según los [controles mensuales](spec/controles.csv), el archivo `puestos_202501` debe contener 4 325 077 puestos y 3 662 397 pagos informados, incluidos los ceros. La selección de febrero requiere procesar el año completo en una misma ejecución.

### 3. Elegir otros meses o usar archivos locales

| Objetivo | Python | Stata |
|---|---|---|
| Todo 2025, incluida la selección de febrero | `python code/python/0_master.py 202501 202512` | `do code/stata/0_master.do 202501 202512` |
| Solo originales locales de 2025 | `python code/python/0_master.py 202501 202512 --no-download` | `do code/stata/0_master.do 202501 202512 local` |
| Toda la serie 2020–2025 | `python code/python/0_master.py` | `do code/stata/0_master.do` |

Puedes trabajar año por año. Un intervalo parcial actualiza los archivos mensuales de ese intervalo y deja intacta cualquier selección de febrero anterior. Para actualizarla, vuelve a ejecutar el año completo.

- **Descarga automática.** El [inventario](spec/sources.csv) contiene el período en `year` (`AAAAMM`), la URL de cada CSV del [catálogo del MTPE](https://www.datosabiertos.gob.pe/api/3/action/package_show?id=7d7fe267-9fdd-4800-b98c-07c124baade3), su nombre local y su huella SHA-256. Para descargar y verificar sin procesar, ejecuta `python code/download/fetch.py 202501 202501`. El [descargador](code/download/fetch.py) reutiliza originales verificados y guarda un comprobante `.source.json` junto a cada uno.
- **Descarga manual.** Si ya tienes los CSV o prefieres descargarlos desde las URL del inventario, crea `data/raw/` y guarda cada original con el nombre de la columna `path`, por ejemplo `data/raw/202501.csv`. Conserva los bytes originales. Abrir y volver a guardar el archivo en una hoja de cálculo puede cambiar la huella. En modo local deben estar presentes todos los meses solicitados. Stata sigue necesitando el auxiliar de Python para verificar los archivos, así que prepara el intérprete antes de trabajar sin conexión.
- **Si algo falla.** Tras una interrupción, repite el comando. Si cambia la huella o la URL registrada, la verificación se detiene. Comprueba la descarga y la versión del MTPE. Una nueva revisión requiere revisar en conjunto los tres archivos de `spec/`. En Stata puedes consultar `.tools/download.log`.

### 4. Interpretar los archivos

| Contenido | Ruta | Clave |
|---|---|---|
| Original del MTPE | `data/raw/AAAAMM.csv` | Línea física |
| Puestos en Python | `output/python/puestos_AAAAMM.csv` | `mes fila_csv` |
| Puestos en Stata | `output/stata/puestos_AAAAMM.dta` | `mes fila_csv` |
| Selección de febrero en Python | `output/python/febrero_AAAA.csv` | `anio uuid_trabajador uuid_empresa` |
| Selección de febrero en Stata | `output/stata/febrero_AAAA.dta` | `anio uuid_trabajador uuid_empresa` |

Los originales usan punto y coma como separador. Los CSV de salida usan UTF-8, coma como separador, punto decimal y celdas vacías para faltantes. Lee los dos identificadores como texto para conservar los ceros iniciales.

#### Puestos mensuales

- `mes` identifica el mes del puesto y del pago. `fecha_revision` es la fecha de procesamiento del MTPE (`AAAA-MM-DD`). `fila_csv` cuenta la cabecera como primera línea.
- `uuid_trabajador` y `uuid_empresa` son los identificadores publicados. El [diccionario del MTPE](https://www.datosabiertos.gob.pe/sites/default/files/Diccionario%20de%20datos_8.xlsx) describe el primero como identificador de puesto. Para interpretar coincidencias entre meses o empresas como una trayectoria individual debes suponer que el código es estable.
- Se conservan las categorías de `sexo`, `rango_edad`, `nivel_educativo`, `tipo_contrato`, `regimen_laboral`, `regimen_salud`, `regimen_pension`, `grupo_ocupacion`, `sector_economico`, `tamano_empresa` y `departamento`. El departamento corresponde al establecimiento.
- `remuneracion` es el pago mensual permanente declarado en soles. Se conservan los ceros y los faltantes quedan sin imputar. El MTPE ya aplicó un tope en el percentil 99 mensual.
- `uuid_incompleto` señala que falta algún identificador y `uuid_repetido` marca un par completo repetido en el mes. `elegible = 1` identifica pares completos y únicos, aun si falta el pago.
- `principal` elige una fila por código de trabajador conocido. Prefiere el mayor pago observado, luego el menor código textual de empresa y finalmente la primera línea. `principal_incierto` marca al grupo si hay claves incompletas o repetidas, o si entre varios puestos falta al menos un pago.

Los [seis registros irregulares](spec/incidencias.csv) de cinco archivos contienen fragmentos unidos. Los programas conservan una fila por línea, vacían los campos dañados y recuperan el mes a partir del nombre del archivo en agosto de 2024. Los originales se mantienen intactos.

#### Empleadores de febrero

Para cada par elegible, `meses_pagados` cuenta los meses con pago observado, incluidos los ceros. `pago_anual` suma esos pagos en millonésimas de sol para que el orden de suma no altere los empates. El monto mensual original se conserva.

- `primero_anual = 1` identifica a la empresa con mayor suma positiva entre **todas** las empresas del año, siempre que haya pagado un monto positivo en febrero. Si el ganador anual no cumple esa condición, ninguna empresa lo reemplaza.
- `primero_febrero = 1` identifica a la empresa con el mayor pago positivo de febrero (`febrero`).

El archivo reúne ambas selecciones. Si los ganadores son distintos, una persona puede aparecer dos veces. **Filtra por una de las dos marcas** para obtener una fila por trabajador seleccionado. `empate_anual` y `empate_febrero` indican empates en los máximos respectivos. Gana el menor código textual de empresa.

### 5. Verificar los resultados

Con las dependencias de Python instaladas, la primera prueba genera doce archivos ficticios en una carpeta temporal, sin conexión. Comprueba duplicados, faltantes, líneas dañadas, empates y el caso de un ganador anual sin pago en febrero. Para comparar ambas implementaciones, sustituye la ruta de Stata en el segundo comando. El tercero usa los doce originales locales de 2024 y añade las líneas irregulares a la muestra.

~~~sh
python tests/verificar.py
python tests/verificar.py --stata "RUTA_AL_EJECUTABLE_DE_STATA"
python tests/verificar.py --stata "RUTA_AL_EJECUTABLE_DE_STATA" --originales data/raw --anio 2024 --filas 5000
~~~

Si generaste las dos salidas, [comparar.py](tests/comparar.py) coteja todas las filas y columnas por clave sin abrir Stata ni descargar datos.

| Alcance | Comando |
|---|---|
| Un mes | `python tests/comparar.py 202501` |
| Doce padrones y la selección de febrero | `python tests/comparar.py 202501 202512` |
| Solo la selección de febrero | `python tests/comparar.py --febrero 2025` |
| Los 72 padrones y las seis selecciones | `python tests/comparar.py` |

Solo los montos admiten una diferencia absoluta de hasta 0,00000001 soles. El programa informa las filas y la máxima diferencia monetaria de cada par. Se detiene con error si falta un archivo, hay claves repetidas o encuentra discrepancias. Lee bloques de 50 000 filas que puedes reducir con `--bloque 10000`. Si cambia el orden de las filas, crea un índice temporal en `work/`, que requiere espacio adicional y se elimina al terminar.

### 6. Usar las bases en Yarpuy y citar la fuente

Coloca `PLAME-Peru-public/` y `Yarpuy/` en la misma carpeta o define `YARPUY_SOURCES` con la ruta a la carpeta que contiene `PLAME-Peru-public/`. Sigue la [guía de replicación de la planilla privada](https://github.com/paulcorcuera/Yarpuy/blob/main/replication/PLAME.md) con el mismo lenguaje que usaste aquí. Ahí se calculan y validan los indicadores completos.

El código original se distribuye con la [licencia MIT](LICENSE). Los datos y el diccionario del MTPE se rigen por las condiciones de la fuente. Al documentar tu análisis, cita al MTPE, el período, la revisión de los archivos y el commit del código (`git rev-parse HEAD`).

---

## English

[Volver al español](#español) · [Yarpuy](https://github.com/paulcorcuera/Yarpuy#english)

This repository prepares monthly [formal private-sector payroll records](https://www.datosabiertos.gob.pe/dataset/puestos-de-trabajo-registrados-en-el-sector-formal-asalariado-privado-periodo-primer-0) published by Peru’s Ministry of Labor and Employment Promotion (MTPE) from **January 2020 through December 2025**. Each row represents one job at an establishment in a given month. One person can hold several jobs. Pay is recorded in nominal Peruvian soles for the reference month.

You can produce monthly job files and an annual employer selection in Stata or Python. Both implementations read the original MTPE CSV files and share a downloader. [Yarpuy](https://github.com/paulcorcuera/Yarpuy) uses these files to calculate indicators, adjust pay using the consumer price index and compare pay with Peru’s statutory minimum wage (RMV).

### 1. Clone the repository and choose a period

With Git installed, open a terminal in the folder where you want to keep the project.

~~~sh
git clone https://github.com/paulcorcuera/PLAME-Peru-public.git
cd PLAME-Peru-public
~~~

The clone contains code, a source inventory and tests. Raw and generated data stay local and Git ignores them. Run the following steps from the repository root.

**Start with January 2025.** Its CSV takes 1.81 GB. Omitting both month arguments processes all 72 originals (116.29 GB). Full outputs take about 123.2 GB in Python or 113.7 GB in Stata. Both routes together need about 353 GB including shared originals, plus temporary space. Each implementation loads a monthly file into memory. For the annual selection, Stata combines five variables across all twelve months and Python groups payments by worker in `work/`.

### 2. Download and process one month

Choose one route. Supply **both** months in `YYYYMM` format. The range is inclusive. Repeat the month to process just one.

#### Python 3.12 setup

Create and activate a Python 3.12 virtual environment. In Windows PowerShell, run

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
~~~

On macOS or Linux, run

~~~sh
python3.12 -m venv .venv
source .venv/bin/activate
~~~

Install the [pinned NumPy and pandas versions](requirements.txt) and run the [main script](code/python/0_master.py).

~~~sh
python -m pip install -r requirements.txt
python code/python/0_master.py 202501 202501
~~~

#### Stata 17 or later

Open a fresh session, set the working directory to the cloned folder and run the [main do-file](code/stata/0_master.do). It starts with `clear all`.

~~~stata
do code/stata/0_master.do 202501 202501
~~~

Stata requires Java integration. On 64-bit Windows, the [download helper](code/download/fetch.do) installs and verifies a portable copy of Python 3.12 in `.tools/` on first use. On macOS and Linux it uses `python3`. To use an existing interpreter, set `YARPUY_PYTHON` to the full path of the Python 3.12 executable before launching Stata. The helper uses only the Python standard library to download and verify files. Stata performs all statistical processing.

**Expected result.** The run ends with `PLAME_OK 202501 202501`. The [monthly controls](spec/controles.csv) specify 4,325,077 jobs and 3,662,397 reported payments, including zeros, in `puestos_202501`. A February selection requires a complete calendar year in a single run.

### 3. Choose other periods or use local files

| Goal | Python | Stata |
|---|---|---|
| All of 2025, including the February selection | `python code/python/0_master.py 202501 202512` | `do code/stata/0_master.do 202501 202512` |
| Local originals only for 2025 | `python code/python/0_master.py 202501 202512 --no-download` | `do code/stata/0_master.do 202501 202512 local` |
| Entire 2020–2025 series | `python code/python/0_master.py` | `do code/stata/0_master.do` |

You can work one year at a time. A partial year updates only the monthly files in the requested range and leaves any existing February selection untouched. Rerun the full year to refresh it.

- **Automatic downloads.** The [inventory](spec/sources.csv) lists the period in `year` (`YYYYMM`), each CSV’s URL in the [MTPE catalog](https://www.datosabiertos.gob.pe/api/3/action/package_show?id=7d7fe267-9fdd-4800-b98c-07c124baade3), its local filename and its SHA-256 checksum. To download and verify without processing, run `python code/download/fetch.py 202501 202501`. The [downloader](code/download/fetch.py) reuses verified originals and stores a `.source.json` receipt next to each one.
- **Manual downloads.** If you already have the CSVs or prefer using the inventory URLs directly, create `data/raw/` and save each original under its `path` filename, such as `data/raw/202501.csv`. Keep the original bytes intact. Resaving a file in a spreadsheet can change its checksum. Local mode requires every requested month to be present. Stata still uses Python to verify files, so set up the interpreter before going offline.
- **Troubleshooting.** After an interruption, repeat the command. Verification stops if a checksum or recorded URL changes. Check the download and the MTPE release. Review all three files under `spec/` together when updating to a new release. Stata logs the download in `.tools/download.log`.

### 4. Read the outputs

| Contents | Path | Key |
|---|---|---|
| MTPE original | `data/raw/YYYYMM.csv` | Physical line |
| Monthly jobs in Python | `output/python/puestos_YYYYMM.csv` | `mes fila_csv` |
| Monthly jobs in Stata | `output/stata/puestos_YYYYMM.dta` | `mes fila_csv` |
| February selection in Python | `output/python/febrero_YYYY.csv` | `anio uuid_trabajador uuid_empresa` |
| February selection in Stata | `output/stata/febrero_YYYY.dta` | `anio uuid_trabajador uuid_empresa` |

The raw files use semicolon delimiters. Output CSVs use UTF-8, commas as separators, decimal points and empty cells for missing values. Read both IDs as text to preserve leading zeros.

#### Monthly jobs

- `mes` identifies the month of the job and payment. `fecha_revision` records the MTPE processing date (`YYYY-MM-DD`). `fila_csv` counts the header as line one.
- `uuid_trabajador` and `uuid_empresa` are the published identifiers. The [MTPE dictionary](https://www.datosabiertos.gob.pe/sites/default/files/Diccionario%20de%20datos_8.xlsx) describes the first as a job ID. Treating matches across months or employers as individual employment histories requires assuming that the code is stable.
- Original categories are preserved for `sexo`, `rango_edad`, `nivel_educativo`, `tipo_contrato`, `regimen_laboral`, `regimen_salud`, `regimen_pension`, `grupo_ocupacion`, `sector_economico`, `tamano_empresa` and `departamento`. The department refers to the establishment’s location.
- `remuneracion` is reported regular monthly pay in soles. Zeros are retained and missing amounts remain missing. The MTPE already capped pay at the monthly 99th percentile.
- `uuid_incompleto` flags a missing ID and `uuid_repetido` flags a complete pair repeated within the month. `elegible = 1` identifies complete, unique pairs even if pay is missing.
- `principal` chooses one row per known worker ID by highest observed pay, then lowest employer ID in text order, then earliest line. `principal_incierto` flags the group if any key is incomplete or repeated, or if a worker has multiple jobs with at least one payment missing.

[Six irregular lines](spec/incidencias.csv) in five files contain joined fragments. Both implementations keep one row per line, clear damaged fields and recover the month from the filename in August 2024. Originals remain intact.

#### February employers

For each eligible pair, `meses_pagados` counts months with observed pay, including zeros. `pago_anual` sums these payments in millionths of a sol so that addition order does not affect ties. Original monthly values are preserved.

- `primero_anual = 1` marks the employer with the highest positive annual total across **all** employers, provided it paid a positive amount in February. If the annual winner fails this condition, there is no substitute.
- `primero_febrero = 1` marks the employer with the highest positive February payment (`febrero`).

The file combines both selections. A worker may appear twice if the winners differ. **Filter by one of the flags** to get one row per selected worker. `empate_anual` and `empate_febrero` indicate ties for the respective maxima. The lowest employer ID in text order wins.

### 5. Verify results

With the Python dependencies installed, the first test creates twelve synthetic files in a temporary folder offline. It checks duplicates, missing values, damaged lines, ties and an annual winner without February pay. Replace the Stata path in the second command to compare both implementations. The third uses all twelve local originals for 2024 and adds the irregular lines to the sample.

~~~sh
python tests/verificar.py
python tests/verificar.py --stata "PATH_TO_STATA_EXECUTABLE"
python tests/verificar.py --stata "PATH_TO_STATA_EXECUTABLE" --originales data/raw --anio 2024 --filas 5000
~~~

If you produced both sets of outputs, [comparar.py](tests/comparar.py) compares every row and column by key without launching Stata or downloading data.

| Scope | Command |
|---|---|
| One month | `python tests/comparar.py 202501` |
| Twelve monthly files and the February selection | `python tests/comparar.py 202501 202512` |
| February selection only | `python tests/comparar.py --febrero 2025` |
| All 72 monthly files and six selections | `python tests/comparar.py` |

Only monetary amounts allow an absolute difference of up to 0.00000001 soles. The program reports the row count and maximum monetary difference for each pair. It exits with an error if a file is missing, a key repeats or any discrepancy exceeds the applicable tolerance. It reads 50,000 rows per block by default. Use `--bloque 10000` to reduce the block size. Differences in row order require extra disk space for a temporary index in `work/`, removed on completion.

### 6. Use the files in Yarpuy and cite the source

Place `PLAME-Peru-public/` and `Yarpuy/` side by side or set `YARPUY_SOURCES` to the folder containing `PLAME-Peru-public/`. Follow the [private payroll replication guide](https://github.com/paulcorcuera/Yarpuy/blob/main/replication/PLAME.md) using the same language you chose here. Yarpuy calculates and validates the full indicators.

The original code is distributed under the [MIT License](LICENSE). The MTPE data and dictionary remain subject to the source’s terms. When documenting an analysis, cite the MTPE, the period, the file revision and the code commit (`git rev-parse HEAD`).
