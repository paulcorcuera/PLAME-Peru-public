* PLAME | Una observación por puesto. El maestro verifica la huella del archivo.
version 17
set more off
set varabbrev off
args archivo periodo destino controles incidencias
if "`controles'" == "" local controles "spec/controles.csv"
if "`incidencias'" == "" local incidencias "spec/incidencias.csv"

********************************************************************************
**# 1. Revisión y cobertura del mes
********************************************************************************
import delimited "`controles'", clear varnames(1) encoding("utf-8")
keep if mes == `periodo'
assert _N == 1
local filas = puestos[1]
local pagos = salarios_validos[1]
local casos = irregulares[1]

import delimited "`incidencias'", clear varnames(1) encoding("utf-8")
keep if mes == `periodo'
assert _N == `casos'
if `casos' > 0 {
    forvalues i = 1/`casos' {
        local fila`i' = fila_csv[`i'] - 1
        local inicio`i' = campos_conservados[`i'] + 1
        local campos`i' = campos_origen[`i']
    }
}

* Leer como texto para no perder ceros iniciales en los identificadores.
import delimited "`archivo'", clear delimiters(";") varnames(1) case(lower) ///
    stringcols(_all) encoding("utf-8")
assert _N == `filas'
capture confirm variable tipo_ocupacion
if !_rc rename tipo_ocupacion grupo_ocupacion
capture confirm variable tamaño_empresa
if !_rc rename tamaño_empresa tamano_empresa

local claves "uuid_trabajador uuid_empresa"
local categorias "sexo rango_edad nivel_educativo tipo_contrato regimen_laboral regimen_salud"
local categorias "`categorias' regimen_pension grupo_ocupacion sector_economico tamano_empresa departamento"
local originales "fecha_procesamiento `claves' mes `categorias' remuneracion"
unab columnas : _all
local ancho : word count `columnas'
forvalues j = 1/16 {
    local nombre : word `j' of `columnas'
    local previsto : word `j' of `originales'
    assert "`nombre'" == "`previsto'"
}

********************************************************************************
**# 2. Los fragmentos unidos por el MTPE no representan un segundo puesto
********************************************************************************
generate long fila_csv = _n + 1
generate byte corregida = 0
if `casos' > 0 {
    forvalues i = 1/`casos' {
        local fila = `fila`i''
        assert `ancho' >= `campos`i''
        replace corregida = 1 in `fila'
        forvalues j = `inicio`i''/16 {
            local campo : word `j' of `columnas'
            replace `campo' = "" in `fila'
        }
        * En agosto de 2024 el período se recupera del archivo mensual.
        if `inicio`i'' <= 4 {
            assert !missing(uuid_trabajador, fecha_procesamiento) in `fila'
            replace mes = "`periodo'" in `fila'
        }
    }
}
if `ancho' > 16 {
    forvalues j = 17/`ancho' {
        local campo : word `j' of `columnas'
        assert `campo' == "" if !corregida
        drop `campo'
    }
}
drop corregida

********************************************************************************
**# 3. Mes de referencia, fecha de revisión y monto nominal
********************************************************************************
assert mes == "`periodo'"
destring mes, replace
generate str10 fecha_revision = string(date(fecha_procesamiento,"YMD"), "%tdCCYY-NN-DD")
assert !missing(date(fecha_procesamiento, "YMD"))
drop fecha_procesamiento
label variable mes "Mes del puesto y referencia de la remuneración, AAAAMM"
label variable fila_csv "Línea del CSV con la cabecera en la primera fila"
label variable fecha_revision "Fecha de procesamiento del MTPE"

* Respetar el tope del P99 de origen y conservar incluso los ceros declarados.
replace remuneracion = strtrim(remuneracion)
replace remuneracion = "" if inlist(ustrupper(remuneracion), "NA", "N/A", "NULL", ///
    "SIN INFORMACIÓN", "NO DETERMINADO")
replace remuneracion = subinstr(remuneracion, ",", ".", .)
generate double pago = real(remuneracion)
assert missing(pago) == (remuneracion == "")
assert pago >= 0 if !missing(pago)
drop remuneracion
rename pago remuneracion
quietly count if !missing(remuneracion)
assert r(N) == `pagos'
label variable remuneracion "Pago mensual permanente nominal en soles"

********************************************************************************
**# 4. Vínculos y puesto principal del mes
********************************************************************************
foreach id of local claves {
    replace `id' = strtrim(`id')
}
generate byte uuid_incompleto = missing(uuid_trabajador, uuid_empresa)
bysort `claves': generate byte uuid_repetido = _N > 1 & !uuid_incompleto
generate byte elegible = !uuid_incompleto & !uuid_repetido
label variable elegible "Par trabajador y empleador completo y único en el mes"

* Con varios puestos, si falta un pago no se puede confirmar cuál es el mayor.
generate byte sin_pago = missing(remuneracion)
by uuid_trabajador: generate byte duda = !elegible | (_N > 1 & sin_pago)
by uuid_trabajador: egen byte principal_incierto = max(duda)

* Mayor pago observado. Desempatar por código textual de empresa y luego por fila.
gsort uuid_trabajador sin_pago -remuneracion uuid_empresa fila_csv
by uuid_trabajador: generate byte principal = _n == 1 & !missing(uuid_trabajador)
label variable principal "Primera fila del orden por persona. Revisar principal_incierto"
label variable principal_incierto "Clave incompleta, repetida o varios puestos con pagos faltantes"
drop sin_pago duda
isid mes fila_csv, sort
order mes fila_csv fecha_revision `claves' `categorias' remuneracion ///
    uuid_incompleto uuid_repetido elegible principal principal_incierto
compress
save "`destino'", replace
