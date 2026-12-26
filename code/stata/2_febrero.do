* PLAME | Selección de febrero con dos criterios de empleo principal.
version 17
set more off
set varabbrev off
args carpeta anio

********************************************************************************
**# 1. Todas las empresas del año son candidatas, incluso sin pago en febrero
********************************************************************************
clear
forvalues m = 1/12 {
    local fecha = 100 * `anio' + `m'
    append using "`carpeta'/puestos_`fecha'.dta", ///
        keep(mes uuid_trabajador uuid_empresa remuneracion elegible)
}
assert inrange(mes, 100 * `anio' + 1, 100 * `anio' + 12)
keep if elegible & !missing(remuneracion) & remuneracion >= 0
drop elegible
isid uuid_trabajador uuid_empresa mes

* Las millonésimas de sol (10^-6 soles) evitan que el orden de suma deshaga
* un empate monetario por diferencias de representación en coma flotante.
generate double unidades = round(1000000 * remuneracion)
generate double febrero = remuneracion if mod(mes,100) == 2
collapse (sum) total=unidades (max) febrero (count) meses_pagados=remuneracion, ///
    by(uuid_trabajador uuid_empresa)
keep if total > 0
generate double pago_anual = total / 1000000
drop total

********************************************************************************
**# 2. Mayor suma nominal anual. Desempatar por código textual de empresa
********************************************************************************
gsort uuid_trabajador -pago_anual uuid_empresa
by uuid_trabajador: generate byte primero_anual = _n == 1
by uuid_trabajador: generate byte empate_anual = _N > 1 & pago_anual[1] == pago_anual[2]

********************************************************************************
**# 3. Comparar con el mayor pago de febrero sin sustituir al ganador anual
********************************************************************************
keep if febrero > 0 & !missing(febrero)
gsort uuid_trabajador -febrero uuid_empresa
by uuid_trabajador: generate byte primero_febrero = _n == 1
by uuid_trabajador: generate byte empate_febrero = _N > 1 & febrero[1] == febrero[2]
keep if primero_anual | primero_febrero
assert _N > 0
generate int anio = `anio'
label variable anio "Año del pago de febrero"
label variable primero_anual "Empleador con mayor pago en el año y pago positivo en febrero"
label variable primero_febrero "Empleador con mayor pago positivo en febrero"
label variable meses_pagados "Meses con remuneración válida, incluidos ceros"
label variable pago_anual "Pago nominal del año, soles"
label variable febrero "Pago nominal de febrero, soles"
isid uuid_trabajador uuid_empresa, sort
order anio uuid_trabajador uuid_empresa pago_anual meses_pagados febrero ///
    primero_anual primero_febrero empate_anual empate_febrero
save "`carpeta'/febrero_`anio'.dta", replace
