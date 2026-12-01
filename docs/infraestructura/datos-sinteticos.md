# Datos sintéticos y configuración de la institución

UniHub tiene dos comandos para poblar la base:

| Comando | Para qué | ¿En producción? |
| --- | --- | --- |
| `flask unihub setup-university` | Crear una institución **real** y la cuenta de su rector. | Sí. Es el primer paso de toda instalación. |
| `flask unihub seed-demo` | Llenar una institución con estructura, personas, historial académico y finanzas **inventados** y coherentes entre sí. | **No.** Solo desarrollo, pruebas y demostraciones. |

Código: `backend/app/cli/__init__.py`, `backend/app/seed/generator.py`, `backend/app/seed/catalog.py`, `backend/app/seed/names.py`.

## Todas las personas son ficticias

`seed-demo` combina al azar nombres comunes en español y apellidos colombianos (`seed/names.py`). Ninguna combinación describe a una persona real; los números de documento son aleatorios. Todos los perfiles que crea tienen **`is_synthetic = true`**, de modo que se pueden identificar y borrar antes de cargar datos reales:

```sql
SELECT count(*) FROM profiles WHERE is_synthetic;
```

El perfil del rector creado con `setup-university` **no** es sintético (`is_synthetic = false`).

## `setup-university`

```bash
docker compose exec api flask unihub setup-university \
  --name "Corporación Universitaria Latinoamericana" \
  --short-name CUL \
  --domain cul.edu.co \
  --city Barranquilla \
  --rector-given-names "Nombres" \
  --rector-first-surname "PrimerApellido" \
  --rector-second-surname "SegundoApellido" \
  --rector-document 1234567890
```

| Opción | Obligatoria | Descripción |
| --- | :-: | --- |
| `--name` | Sí | Nombre completo de la institución. |
| `--short-name` | Sí | Sigla. |
| `--domain` | Sí | Dominio institucional (se guarda en minúsculas). Debe ser único. |
| `--city` | No | Ciudad. |
| `--rector-given-names` | Sí | Nombres del rector. |
| `--rector-first-surname` | Sí | Primer apellido. |
| `--rector-second-surname` | No | Segundo apellido. |
| `--rector-document` | Sí | Número de documento (tipo CC). |

Crea la universidad, el perfil del rector, la cuenta **`rector@<dominio>`** en estado pendiente, el rol `rector` (desde hoy) y un código de activación que se imprime **una sola vez**:

```
Universidad creada: Corporación Universitaria Latinoamericana (cul.edu.co)
Cuenta del rector: rector@cul.edu.co
Código de activación (se muestra una sola vez): XXXX-XXXX
```

El rector entra en la aplicación con ese correo y código y elige su contraseña. Falla si ya existe una universidad con ese dominio.

## `seed-demo`

```bash
docker compose exec api flask unihub seed-demo --domain cul.edu.co
```

| Opción | Por defecto | Descripción |
| --- | --- | --- |
| `--domain` | *(obligatoria)* | Dominio de una universidad ya creada con `setup-university`. |
| `--students` | `500` | Número de estudiantes (entre 10 y 20.000) que ingresan a lo largo de toda la historia simulada. |
| `--seed` | `2026` | Semilla del generador aleatorio. |
| `--as-of` | hoy | Fecha de referencia `AAAA-MM-DD`: decide el período vigente y hasta dónde hay notas, asistencia y pagos. "Hoy" es la fecha del contenedor `api` (`TZ=America/Bogota`). |
| `--reset` | — | Borra primero los datos de la universidad y los vuelve a generar. |

- Si la universidad ya tiene facultades y no se pasa `--reset`, el comando se detiene: "La universidad ya tiene datos. Usa --reset para regenerarlos."
- **`--reset` borra todo lo de esa universidad excepto la fila de la universidad y la cuenta del rector**: períodos, facultades, programas, asignaturas, pénsum, grupos, notas, asistencia, historial, finanzas, usuarios, perfiles, estudiantes y profesores (`purge_institution_data` en `seed/generator.py`).
- **Protección:** antes de borrar, `--reset` cuenta las personas con cuenta que **no** son sintéticas (`profiles.is_synthetic = false`) y no son el rector. Si hay alguna, se niega: "Hay N personas no sintéticas en esta universidad; --reset las borraría. Operación cancelada." Así no puede borrar personas reales cargadas en la institución. Aun así, `seed-demo` no tiene lugar en una base de producción.
- Todo ocurre en una transacción: si falla, no queda nada a medias.

Al terminar imprime un resumen. Con la CUL, 19.800 estudiantes, `--seed 2026` y fecha de referencia 2026-10-10 (verificado el 2026-10-10 en la base de desarrollo; tarda unos 3 minutos):

```
Datos sintéticos creados:
           periods: 16
         faculties: 5
          programs: 10
          subjects: 288
        professors: 60
          students: 19800
   active_students: 11235
          sections: 5403
       enrollments: 181440
            grades: 476910
        attendance: 2700810
           charges: 60480
          payments: 75392
        activities: 1992
       submissions: 23445
    offer_sections: 576
```

`offer_sections` son los grupos publicados del período siguiente (matrícula abierta). Resumen anterior, con 500 estudiantes y fecha 2026-10-01 (antes de la migración `0004`; las cifras de la tabla siguiente corresponden a esa corrida):

```
Datos sintéticos creados:
           periods: 16
         faculties: 5
          programs: 10
          subjects: 288
        professors: 60
          students: 500
   active_students: 285
          sections: 1581
       enrollments: 4629
            grades: 12177
        attendance: 68079
           charges: 1543
          payments: 1897
```

### Cifras resultantes para la CUL

| Indicador | Valor |
| --- | --- |
| Estudiantes generados (toda la historia) | 500 (hoy: 285 activos, 118 graduados, 93 retirados, 4 aplazados) |
| Estudiantes matriculados en 2026-2 (activo + graduado) | **285** |
| Estudiantes matriculados en 2026-1 | **269** (250 activos + 19 graduados) |
| Crecimiento 2026-2 vs. 2026-1 | **+5,9 %** |
| Deserción 2026-2 | **4,4 %** (11 de los 250 activos de 2026-1 no continuaron) |
| Profesores | 60 (6 por programa) |
| Facultades / programas / asignaturas | 5 / 10 / 288 |
| Decanos / directores | 5 / 10 |
| Períodos | 16 (2019-1 a 2026-2); 6 con historial completo (2024-1 a 2026-2) |

### Qué se crea, paso a paso

1. **Períodos** (`build_periods`): de 2019-1 a 2026-2. Término 1: 2 de febrero a 12 de junio; término 2: 3 de agosto a 4 de diciembre. Es vigente el período que contiene la fecha de referencia o, si cae entre períodos, el último que ya empezó. Los períodos posteriores se crean pero no tienen datos.
2. **Estructura** (`build_structure`, a partir de `seed/catalog.py`):

   | Facultad | Programas (semestres) |
   | --- | --- |
   | Facultad de Ingeniería (ING) | Ingeniería de Sistemas (10), Ingeniería Industrial (10), Ingeniería Civil (10) |
   | Facultad de Ciencias de la Salud (SAL) | Medicina (12), Enfermería (8), Psicología (10) |
   | Facultad de Ciencias Económicas y Administrativas (CEA) | Administración de Empresas (9), Contaduría Pública (9) |
   | Facultad de Derecho y Ciencias Políticas (DER) | Derecho (10) |
   | Facultad de Educación (EDU) | Licenciatura en Educación Infantil (8) |

   Tres asignaturas por semestre y programa (nombres típicos de pénsumes colombianos): 288 asignaturas, cada una propia de su programa, con código `<PROGRAMA><semestre de 2 dígitos><1-3>` (p. ej. `SIS011`). Créditos (`credits_for`): 6 para trabajo de grado, internado, práctica y judicatura; 2 para electivas, ética y seminarios; 4 para las asignaturas marcadas como difíciles (`*` en el catálogo, p. ej. cálculos, anatomía); 3 para el resto. Las electivas quedan como no obligatorias.
3. **Profesores** (`build_staff`): 6 por programa, adscritos a la facultad del programa; 60 % de planta y 40 % de cátedra; título entre especialización, maestría (más probable) y doctorado; vinculados entre 2008 y 2023. **Decano** de cada facultad: el profesor de mayor título (desempate por primer apellido). **Director** de cada programa: otro profesor de la misma facultad. Nombramientos desde el 15 de enero de 2024.
4. **Estudiantes y trayectorias** (`build_students`): ver abajo.
5. **Vida académica** (`build_academics`), solo en los últimos 6 períodos (2024-1 a 2026-2):
   - por cada asignatura del semestre de cada (programa, semestre) que tenga estudiantes, tantos grupos (`A`, `B`, `C`…) como hagan falta para no superar 40 estudiantes por grupo; cada estudiante conserva la misma letra en todas sus asignaturas del semestre; cada asignatura conserva su profesor entre períodos, con 15 % de probabilidad de cambio;
   - **horario sin choques** (`_place`): cada grupo recibe dos franjas semanales de 2 horas (bloques de 7:00 a 22:00, lunes a sábado; la segunda en otro día y, si se puede, en el mismo bloque) y un aula `<FACULTAD>-1NN`. Ningún profesor, cohorte (programa, semestre y letra) ni aula queda en dos lugares a la vez; si un profesor no tiene franjas libres, se elige otro de la misma facultad. 8 % de los grupos son virtuales (sin aula);
   - una **sesión de clase** (`class_sessions`) por cada fecha en que el grupo tuvo clase hasta la fecha de referencia; la asistencia de cada estudiante cuelga de su sesión;
   - tres evaluaciones por grupo: Primer corte 30 % (semana 5), Segundo corte 30 % (semana 10), Examen final 40 % (semana 17);
   - notas solo para evaluaciones cuya fecha ya pasó respecto a la fecha de referencia; nota ~ Normal(1,5 + 3,4 × habilidad − 0,35 si la asignatura es difícil − dificultad del programa; desviación 0,55), limitada a 0–5 y redondeada a 1 decimal;
   - nota final y `passed` solo si el período está cerrado y las tres evaluaciones están calificadas;
   - asistencia en cada sesión hasta la fecha de referencia: presente con probabilidad 0,70 + 0,27 × habilidad, luego tarde 5 %, justificada 3 % y el resto ausente;
   - un registro en `student_period_records` por estudiante y período, con promedio del período ponderado por créditos y créditos inscritos y aprobados.
6. **Finanzas** (`build_finances`), en los mismos 6 períodos:
   - `tuition_fees` por programa y período: valor 2026 de `TUITION_2026` deflactado **6,5 % por año** hacia atrás (`YEARLY_TUITION_INCREASE`) y redondeado al millar: `valor_2026 / 1,065^(2026 − año)`. Ejemplo, Ingeniería de Sistemas: 2026 = 11.887.000; 2025 = 11.162.000; 2024 = 10.480.000;
   - un cobro de `matricula` por estudiante en cada período en que estuvo `activo` o `graduado`; bruto = tarifa del programa; descuento = beca del estudiante (20 % de los estudiantes tienen beca de 10, 15, 20, 25, 30 o 50 %); vencimiento 15 días después del inicio;
   - pagos: en períodos cerrados, 94 % paga todo, 4,5 % paga entre 35 % y 80 % y 1,5 % no paga; en el período en curso, 80 %, 12 % y 8 %. El 30 % de los pagos completos se hace en dos cuotas. Medios: transferencia 45 %, tarjeta 30 %, crédito educativo 20 %, efectivo 5 %. Ninguna fecha de pago supera la fecha de referencia;
   - estado del cobro: `pagado`, `parcial` o `pendiente` según lo pagado.
7. **Actividades del período vigente** (`build_coursework`): por grupo, un taller ya vencido (con entregas reales: entrega con probabilidad 0,25 + 0,7 × habilidad, 10 % tardías, 60 % ya revisadas con nota y retroalimentación) y un proyecto próximo a vencer. No se generan archivos.
8. **Oferta del período siguiente** (`build_offer`): crea el período siguiente si no existe, **abre su matrícula** y publica dos grupos por asignatura del pénsum: el `A` desde la mañana y el `B` desde la tarde (desplazamiento `AFTERNOON`), con profesor, aula y franjas sin choques. Sirve para probar la matrícula del estudiante de inmediato.
9. **Valoraciones**: no se generan; las valoraciones son percepción real de estudiantes y la aplicación muestra «Sin información suficiente» mientras no haya respuestas.
10. **Cuentas**: todos los profesores y estudiantes reciben correo institucional con la regla real (ver [seguridad-y-permisos.md](seguridad-y-permisos.md)), con estado `pending` y **sin** código de activación. Para entrar como uno de ellos:

   ```bash
   docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT u.email FROM users u JOIN role_assignments r ON r.user_id = u.id WHERE r.role = '"'"'decano'"'"' AND r.ends_on IS NULL"'
   docker compose exec api flask unihub issue-activation-code <correo>
   ```

### Cómo funciona la simulación de trayectorias

Cada estudiante sigue **una sola trayectoria** simulada, y todas las métricas (crecimiento, deserción, retención, rendimiento, finanzas) se derivan de ella; por eso cuadran entre sí.

1. **Programa**: elegido al azar con pesos por programa (Sistemas 70, Administración y Derecho 60, Industrial y Psicología 55, Medicina, Enfermería y Contaduría 45, Civil 40, Licenciatura 25).
2. **Período de ingreso**: entre 2019-1 y el período vigente, con pesos `1,045^i`: cada cohorte es ~4,5 % mayor que la anterior, como una universidad que crece.
3. **Habilidad**: Normal(0,63; 0,16) limitada a [0,12; 0,98]. Influye en notas, asistencia y riesgo de deserción.
4. **Cada período desde el ingreso**:
   - si en el período anterior estuvo `activo`, sube un semestre;
   - riesgo de retiro = `0,022 + 0,18 × max(0; 0,62 − habilidad) + 0,035 si está en los semestres 1 a 3`;
   - con probabilidad igual al riesgo → `retirado` (la trayectoria termina);
   - con probabilidad 0,012 adicional → `aplazado` (ese período no avanza);
   - si no, `activo`; pero si el estudiante está en el último semestre del programa y el período no es el vigente, ese período queda como `graduado` (lo cursó y se graduó al final) y la trayectoria termina. En el período vigente nadie aparece como graduado todavía.
5. El estado y semestre finales de la trayectoria son los de la tabla `students`; el rol `estudiante` se cierra (`ends_on`) al final del último período de los retirados y graduados.
6. Código estudiantil: `<año><término de ingreso><PROGRAMA><consecutivo>`, p. ej. `20252SIS004`.

### Determinismo

- Con la misma `--seed`, la misma `--as-of`, el mismo `--students`, el mismo catálogo y los mismos usuarios previos (el correo del rector), el resultado es el mismo: mismas personas, notas, asistencia, cobros y pagos. La prueba `test_synthetic_data.py` lo comprueba generando dos veces y comparando el resumen.
- Los **UUID** sí cambian en cada ejecución (se generan con `uuid4()`, fuera de la semilla). No guardes UUID de datos sintéticos en enlaces o pruebas.
- Sin `--as-of`, la fecha de referencia es "hoy": el mismo comando corrido otro día puede producir otro período vigente y más notas, asistencia y pagos. Para demos reproducibles, fija `--as-of`.

```bash
docker compose exec api flask unihub seed-demo --domain cul.edu.co --seed 2026 --as-of 2026-10-01 --reset
```

### Quitar los datos sintéticos

`seed-demo --reset` siempre vuelve a generar después de borrar, así que no sirve para dejar la institución vacía. La forma limpia es recrear la base (ver [base-de-datos.md](base-de-datos.md#recrear-la-base)) y ejecutar solo `setup-university`. Mejor aún: no uses nunca `seed-demo` en la base que recibirá datos reales.

## Valores de matrícula

### Decisión

Los valores de `TUITION_2026` en `backend/app/seed/catalog.py` usan la columna **"Promedio todas las privadas"** (promedio nacional de universidades privadas para cada programa), por instrucción del responsable de producto. Los años anteriores se obtienen deflactando 6,5 % por año. Programas sin valor investigado usan `DEFAULT_TUITION_2026 = 6.000.000`.

| Programa (código) | `TUITION_2026` (COP por semestre) |
| --- | ---: |
| Ingeniería de Sistemas (SIS) | 11.887.000 |
| Ingeniería Industrial (IND) | 11.523.000 |
| Ingeniería Civil (CIV) | 13.663.000 |
| Medicina (MED) | 28.915.000 |
| Enfermería (ENF) | 8.395.000 |
| Psicología (PSI) | 12.855.000 |
| Administración de Empresas (ADM) | 14.926.000 |
| Contaduría Pública (CON) | 5.724.000 |
| Derecho (DER) | 13.899.000 |
| Licenciatura en Educación Infantil (LEI) | 6.775.000 |

**Advertencia:** los precios reales 2026 de la propia CUL son mucho más bajos que estos promedios: Contaduría Pública **2.524.600**; Ingeniería de Sistemas **2.950.300**; Ingeniería Industrial **3.343.200**; Licenciatura en Pedagogía Infantil **2.950.300** [A]. Los datos financieros de la demo no representan a la CUL real.

### Cambiar los valores

1. Edita el diccionario `TUITION_2026` en `backend/app/seed/catalog.py` (código de programa → pesos por semestre de 2026). Si quieres otra inflación hacia atrás, cambia `YEARLY_TUITION_INCREASE`.
2. Regenera los datos de demostración (borra y vuelve a crear los datos de la universidad; ver la advertencia de `--reset`):

   ```bash
   docker compose exec api flask unihub seed-demo --domain cul.edu.co --seed 2026 --as-of 2026-10-01 --reset
   ```

   En producción la imagen no monta el código: reconstruye la imagen antes (`docker compose -f compose.yaml -f compose.prod.yaml up -d --build api`). Aun así, `seed-demo` no debe correr en producción.

Valores alternativos listos para copiar:

```python
# Promedio Caribe (incluye Uninorte)
TUITION_2026 = {"SIS": 7_082_000, "IND": 7_681_000, "CIV": 9_405_000, "MED": 20_870_000, "ENF": 6_540_000,
                "PSI": 7_379_000, "ADM": 8_182_000, "CON": 5_017_000, "DER": 7_108_000, "LEI": 5_692_000}

# Promedio gama media (excluye Uninorte)
TUITION_2026 = {"SIS": 5_784_000, "IND": 5_889_000, "CIV": 7_320_000, "MED": 18_350_000, "ENF": 6_010_000,
                "PSI": 6_230_000, "ADM": 5_541_000, "CON": 4_431_000, "DER": 5_529_000, "LEI": 4_187_000}
```

Para usar los precios reales de la CUL, toma sus cuatro valores (SIS 2.950.300, IND 3.343.200, CON 2.524.600, LEI 2.950.300) y define los demás programas con otra fuente: la CUL no ofrece todos los programas del catálogo de la demo.

### Investigación de matrículas 2026 (universidades privadas)

Valores en COP por semestre, 2026, precio del primer semestre.

#### Fuentes

- **[A]** CUL, Acuerdo 214-25 (+5,51 % para 2026): https://ul.edu.co/images/pdf/DocumentosInstitucionales/ACUERDO_214_-2025_POR_MEDIO_DEL_CUAL_SE_APRUEBA_EN_AUMENTO_EN_LOS_VALORES_DE_MATRICULA_Y_DERECHOS_PECUNIARIOS_CUL_2026.pdf
- **[B]** Universidad Simón Bolívar, Barranquilla, Acuerdo 65/2025: https://barranquillas.unisimon.edu.co/web/index.php/showimagen/showpdf/centrodocumentos/20251203153243_0.pdf
- **[C]** Universidad Autónoma del Caribe: https://www.uac.edu.co/admisiones/valores-de-matricula-pregrados/
- **[D]** Universidad Libre, Resolución 43/2025: https://www.unilibre.edu.co/wp-content/uploads/2025/11/Resolucion-43-25-Fija-los-derechos-pecuniarios-2026-w.pdf
- **[E]** Universidad de la Costa (CUC), Acuerdo CD-644 (valor por crédito; las estimaciones son valor × 16 créditos): https://www.cuc.edu.co/wp-content/uploads/2025/11/AC-No.-CD-644-DERECHOS-PECUNIARIOS-2026.pdf
- **[F]** Uninorte, carta oficial de aprobación de valores 2026 (13 de diciembre de 2025): https://www.uninorte.edu.co/documents/19420483/68546913/Aprobaci%C3%B3n+incremento+valores+de+matriculas+y+otros+derechos+pecuniarios+a%C3%B1o+2026.pdf/c1e2dac0-0a91-79d0-e8b0-7fed8fd63f61?t=1790810062188
- **[G]** Infobae, 17 de abril de 2026: https://www.infobae.com/colombia/2026/04/17/las-carreras-universitarias-mas-costosas-en-colombia-matriculas-que-superan-los-38-millones-por-semestre/
- **[H]** Universidad Metropolitana, páginas de programas (pueden ser precios 2027-1): https://unimetro.edu.co/pregrados/medicina/
- **[I]** Pontificia Universidad Javeriana, Acuerdo 781: https://www.javeriana.edu.co/recursosdb/20125/12161151/acuerdo-valores-de-matricula-y-otros-derechos-pecunarios-universidad-javeriana.pdf
- **[J]** Universidad del Rosario: https://urosario.edu.co/en/node/70911 , https://urosario.edu.co/en/node/70926
- **[K]** Universidad de La Sabana: https://www.unisabana.edu.co/programas/pregrados/
- **[L]** Universidad de los Andes (tarifa plana, salvo Medicina): https://matriculas.uniandes.edu.co/pregrado/valores-pregrado
- **[M]** Universidad Externado de Colombia: https://www.uexternado.edu.co/wp-content/uploads/2025/12/Resolucio%CC%81n-Rectoral-2026_signed_signed-1.pdf

#### Datos por programa

**Ingeniería de Sistemas**

| Universidad | Valor | Fuente |
| --- | ---: | :-: |
| CUL | 2.950.300 | A |
| Unilibre Barranquilla | 5.418.000 | D |
| Unisimón | 5.914.000 | B |
| Autónoma del Caribe | 6.589.604 | C |
| CUC (estimado) | 8.048.000 | E |
| Uninorte | 13.574.400 | F |
| Sabana | 18.395.000 | G |
| Javeriana | 19.235.000 | I |
| Andes | 26.860.000 | L |

**Ingeniería Industrial**

| Universidad | Valor | Fuente |
| --- | ---: | :-: |
| CUL | 3.343.200 | A |
| Unilibre Barranquilla | 5.621.000 | D |
| Autónoma del Caribe | 6.135.715 | C |
| Unisimón | 6.297.200 | B |
| CUC (estimado) | 8.048.000 | E |
| Uninorte | 16.641.300 | F |
| Javeriana | 19.235.000 | I |
| Andes | 26.860.000 | L |

**Ingeniería Civil**

| Universidad | Valor | Fuente |
| --- | ---: | :-: |
| Unisimón | 6.592.400 | B |
| Unilibre Cali | 7.671.000 | D |
| CUC (estimado) | 8.048.000 | E |
| Uninorte | 13.574.400 | F |
| Javeriana | 19.235.000 | I |
| Andes | 26.860.000 | L |

**Medicina**

| Universidad | Valor | Fuente |
| --- | ---: | :-: |
| U. Metropolitana | 14.226.000 | H |
| Unisimón | 19.297.800 | B |
| Unilibre Barranquilla | 21.526.000 | D |
| Uninorte | 28.431.000 | F |
| Sabana | 34.419.000 | G |
| Javeriana | 37.322.000 | I |
| Rosario | 37.881.000 | J |
| Andes | 38.220.000 | L |

**Enfermería**

| Universidad | Valor | Fuente |
| --- | ---: | :-: |
| U. Metropolitana | 5.300.000 | H |
| Unisimón | 6.719.400 | B |
| Uninorte | 7.601.500 | F |
| Unilibre Cali | 8.892.000 | D |
| Javeriana | 10.761.000 | I |
| Sabana | 11.096.000 | K |

**Psicología**

| Universidad | Valor | Fuente |
| --- | ---: | :-: |
| Autónoma del Caribe | 5.535.260 | C |
| U. Metropolitana | 5.829.000 | H |
| Unisimón | 6.434.700 | B |
| CUC (estimado) | 7.120.000 | E |
| Uninorte | 11.976.300 | F |
| Rosario | 16.430.000 | J |
| Javeriana | 17.199.000 | I |
| Sabana | 18.308.000 | K |
| Andes | 26.860.000 | L |

**Administración de Empresas**

| Universidad | Valor | Fuente |
| --- | ---: | :-: |
| Unisimón | 5.055.500 | B |
| Autónoma del Caribe | 5.391.807 | C |
| CUC (estimado) | 6.176.000 | E |
| Uninorte | 16.105.200 | F |
| Externado | 15.154.000 | M |
| Javeriana | 18.755.000 | I |
| Sabana | 20.321.000 | K |
| Rosario | 20.511.000 | J |
| Andes | 26.860.000 | L |

**Contaduría Pública**

| Universidad | Valor | Fuente |
| --- | ---: | :-: |
| CUL | 2.524.600 | A |
| Unilibre Barranquilla | 3.986.000 | D |
| Autónoma del Caribe | 4.553.610 | C |
| Unisimón | 4.915.300 | B |
| CUC (estimado) | 6.176.000 | E |
| Uninorte | 7.945.700 | F |
| Unilibre Bogotá | 6.038.000 | D |
| Javeriana | 9.651.000 | I |

**Derecho**

| Universidad | Valor | Fuente |
| --- | ---: | :-: |
| Autónoma del Caribe | 4.878.491 | C |
| Unisimón | 5.150.900 | B |
| Unilibre Barranquilla | 5.910.000 | D |
| CUC (estimado) | 6.176.000 | E |
| Uninorte | 13.422.900 | F |
| Externado | 16.733.000 | M |
| Sabana | 18.917.000 | K |
| Javeriana | 19.514.000 | I |
| Rosario | 21.424.000 | J |
| Andes | 26.860.000 | L |

**Licenciatura (Educación / Pedagogía Infantil)**

| Universidad | Valor | Fuente |
| --- | ---: | :-: |
| CUL | 2.950.300 | A |
| CUC (estimado) | 5.424.000 | E |
| Uninorte | 8.703.000 | F |
| Unilibre Bogotá | 4.855.000 | D |
| Javeriana | 8.419.000 | I |
| Sabana (precio 2027) | 10.301.000 | K |

#### Resumen

| Programa | Promedio todas las privadas | Promedio Caribe (incl. Uninorte) | Promedio gama media (sin Uninorte) | Mínimo | Máximo | n todas / Caribe / gama media |
| --- | ---: | ---: | ---: | ---: | ---: | :-: |
| Ing. Sistemas | **11.887.000** | 7.082.000 | 5.784.000 | 2.950.300 | 26.860.000 | 9 / 6 / 5 |
| Ing. Industrial | **11.523.000** | 7.681.000 | 5.889.000 | 3.343.200 | 26.860.000 | 8 / 6 / 5 |
| Ing. Civil | **13.663.000** | 9.405.000 | 7.320.000 | 6.592.400 | 26.860.000 | 6 / 3 / 2 |
| Medicina | **28.915.000** | 20.870.000 | 18.350.000 | 14.226.000 | 38.220.000 | 8 / 4 / 3 |
| Enfermería | **8.395.000** | 6.540.000 | 6.010.000 | 5.300.000 | 11.096.000 | 6 / 3 / 2 |
| Psicología | **12.855.000** | 7.379.000 | 6.230.000 | 5.535.260 | 26.860.000 | 9 / 5 / 4 |
| Administración | **14.926.000** | 8.182.000 | 5.541.000 | 5.055.500 | 26.860.000 | 9 / 4 / 3 |
| Contaduría | **5.724.000** | 5.017.000 | 4.431.000 | 2.524.600 | 9.651.000 | 8 / 6 / 5 |
| Derecho | **13.899.000** | 7.108.000 | 5.529.000 | 4.878.491 | 26.860.000 | 10 / 5 / 4 |
| Licenciatura | **6.775.000** | 5.692.000 | 4.187.000 | 2.950.300 | 10.301.000 | 6 / 3 / 2 |

En negrita, la columna que usa la demo.

#### Salvedades

- Se excluyen las universidades públicas (matrícula cero).
- Los valores de la CUC son estimaciones a partir del valor por crédito (× 16 créditos).
- Los PDF escaneados (Javeriana, Unisimón, Externado, Uninorte) se transcribieron visualmente.
- La tarifa plana de los Andes eleva los máximos.
- Hay pocas observaciones en Ingeniería Civil, Enfermería y Licenciatura.
