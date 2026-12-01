#!/usr/bin/env python3
"""Escribe el README del export a partir del manifiesto. Los números nunca se desvían."""
from __future__ import annotations
import json, os, sys

DEFECTS = {
    "fecha_formato_mezclado": "Fechas en formatos mezclados (ISO, DD/MM/AAAA, DD-MM-AA, MM/DD/AAAA, con hora)",
    "nombre_mayusculas": "Nombres en MAYÚSCULAS",
    "espacios_sobrantes": "Espacios sobrantes al inicio o al final",
    "nulo_como_texto": "Nulos escritos como texto: N/A, -, NULL, n/a, SIN DATO",
    "cedula_duplicada": "Cédulas repetidas entre personas distintas",
    "decimal_con_coma": "Decimales con coma en vez de punto (3,45 en vez de 3.45)",
    "correo_con_tilde": "Correos con tildes en la parte local",
    "telefono_sin_formato": "Teléfonos en formatos distintos (+57, guiones, paréntesis, espacios)",
    "fk_huerfana_enrollments": "enrollments.section_id apunta a una sección inexistente",
    "fk_huerfana_grades": "grades.enrollment_id apunta a una matrícula inexistente",
}


def main(d):
    m = json.load(open(os.path.join(d, "manifest.json")))
    p = m["parametros"]
    rows = sorted(m["filas_por_tabla"].items(), key=lambda x: -x[1])
    L = []
    a = L.append
    a("# Export heredado de la CUL — datos sintéticos\n")
    a("Exportación simulada del sistema académico heredado, para probar la migración")
    a("de UniHub. **Todas las personas son ficticias.**\n")
    a("- **%.2f GB** en %d archivos CSV" % (m["gb"], len(m["filas_por_tabla"])))
    a("- **%s filas** en total" % format(m["filas_totales"], ",").replace(",", "."))
    a("- %s estudiantes · %d programas · %d períodos (2017-1 a 2026-2) · %s secciones"
      % (format(p["estudiantes"], ",").replace(",", "."), p["programas"], p["periodos"],
         format(p["secciones"], ",").replace(",", ".")))
    a("- Fecha de corte: %s (el período 2026-2 está en curso)" % p["fecha_corte"])
    a("- Semilla %d: regenerarlo con la misma semilla da los mismos bytes\n" % p["semilla"])

    a("## Importante antes de cargar\n")
    a("**La universidad y el rector NO están en el archivo.** Ya existen: los crea")
    a("`flask unihub setup-university`. El rector es quien sube este archivo, así que")
    a("el export empieza en `faculties` y baja. Si tu importador los espera, va a fallar.\n")
    a("**`section_schedules` no tiene modelo en UniHub todavía.** Es la tabla de horarios;")
    a("sin ella no hay forma de distinguir la jornada diurna de la nocturna. Tendrás que")
    a("crearla en `backend/app/models/academics.py`.\n")
    a("**`professors.csv` está en Latin-1.** Los demás archivos son UTF-8. Es a propósito:")
    a("es el defecto de encoding más común en una migración real.\n")

    a("## Correo personal\n")
    a("La columna `profiles.correo_personal` va vacía salvo en **cuatro filas**, una por")
    a("eslabón (decano, director, profesor, estudiante), todas con `%s`."
      % m["filas_protegidas"]["correo"])
    a("Es el canal por el que llegan las credenciales a quien todavía no tiene correo")
    a("institucional.\n")
    a("Esas cuatro filas están **excluidas de la suciedad**: salen limpias a propósito,")
    a("para que la prueba de entrega de credenciales no falle por un dato corrupto.\n")
    a("```")
    for pid in m["filas_protegidas"]["profile_ids"]:
        a("profiles.id = %s" % pid)
    a("```\n")

    a("## Archivos\n")
    a("| Archivo | Filas |")
    a("|---|---:|")
    for name, n in rows:
        a("| `%s.csv` | %s |" % (name, format(n, ",").replace(",", ".")))
    a("")

    a("## Defectos inyectados\n")
    a("Los datos se generan coherentes y se ensucian al escribir. Este es el catálogo")
    a("completo: si la carga falla, compara contra esta tabla para saber si fue tu")
    a("migrador o el dato.\n")
    a("| Defecto | Ocurrencias |")
    a("|---|---:|")
    for k, v in sorted(m["defectos_inyectados"].items(), key=lambda x: -x[1]):
        a("| %s | %s |" % (DEFECTS.get(k, k), format(v, ",").replace(",", ".")))
    a("")
    a("Además, `%s` está codificado en Latin-1.\n" % m["archivo_latin1"])

    a("## Verificar la integridad\n")
    a("`manifest.json` trae el SHA-256 de cada archivo y el conteo de filas por tabla.\n")
    a("```bash")
    a("python3 -c \"import json,hashlib,os;m=json.load(open('manifest.json'));\\")
    a("[print(('ok  ' if hashlib.sha256(open(f+'.csv','rb').read()).hexdigest()==h else 'MAL '),f)\\")
    a(" for f,h in m['sha256'].items()]\"")
    a("```\n")
    a("Generado el %s en %.0f s." % (m["generado"], m["segundos"]))

    with open(os.path.join(d, "README.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    print("README.md escrito (%d líneas)" % len(L))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/Documents/unihub-export-10gb"))
