* PLAME | Descargar y preparar los puestos del MTPE en soles nominales.
* Ejecutar desde la raíz del repositorio. Ejemplo: do code/stata/0_master.do 202501 202512
version 17
clear all
set more off
set varabbrev off

********************************************************************************
**# 0. Configuración
********************************************************************************
args desde hasta modo
if "`desde'" == "" local desde 202001
if "`hasta'" == "" local hasta 202512
local originales "data/raw"
local salida "output/stata"

foreach mes in `desde' `hasta' {
    confirm integer number `mes'
    assert inrange(`mes', 202001, 202512) & inrange(mod(`mes', 100), 1, 12)
}
assert `desde' <= `hasta'
assert inlist("`modo'", "", "local")
capture mkdir "output"
capture mkdir "`salida'"

********************************************************************************
**# 1. Descargar los meses solicitados y verificar los CSV originales
********************************************************************************
import delimited "spec/sources.csv", clear encoding("utf-8") varnames(1)
keep if inrange(year, `desde', `hasta')
isid year, sort
local inicio = ym(floor(`desde' / 100), mod(`desde', 100))
local fin    = ym(floor(`hasta' / 100), mod(`hasta', 100))
assert _N == `fin' - `inicio' + 1
assert ym(floor(year / 100), mod(year, 100)) == `inicio' + _n - 1
levelsof year, local(meses)
if "`modo'" == "local" {
    foreach mes of local meses {
        confirm file "`originales'/`mes'.csv"
    }
}
do "code/download/fetch.do" `desde' `hasta'

********************************************************************************
**# 2. Conservar los puestos y marcar los vínculos identificables
********************************************************************************
foreach mes of local meses {
    display as text "PLAME | Puestos y empleo principal de `mes'"
    do "code/stata/1_puestos.do" "`originales'/`mes'.csv" `mes' "`salida'/puestos_`mes'.dta"
}

********************************************************************************
**# 3. Seleccionar el empleador principal únicamente para años completos
********************************************************************************
forvalues anio = 2020/2025 {
    if `desde' <= 100 * `anio' + 1 & `hasta' >= 100 * `anio' + 12 {
        display as text "PLAME | Selección de febrero de `anio'"
        do "code/stata/2_febrero.do" "`salida'" `anio'
    }
}
display as result "PLAME_OK `desde' `hasta'"
