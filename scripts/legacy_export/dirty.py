"""La suciedad de una exportación heredada real.

Los datos se generan coherentes y se ensucian al escribir. Cada defecto se
cuenta para que el manifiesto sirva de verdad de referencia: si la carga falla,
se sabe si fue el migrador o el dato.

Las filas protegidas (las cuatro que llevan el correo personal real) no se
tocan nunca.
"""
from __future__ import annotations

import unicodedata

NULL_TOKENS = ("N/A", "-", "", "NULL", "n/a", "SIN DATO")


class Dirt:
    def __init__(self, rng, enabled=True):
        self.rng = rng
        self.enabled = enabled
        self.counts = {}

    def _hit(self, kind, rate):
        if not self.enabled or self.rng.random() >= rate:
            return False
        self.counts[kind] = self.counts.get(kind, 0) + 1
        return True

    def date(self, value):
        """15 % de las fechas salen en un formato distinto al ISO."""
        if value is None:
            return ""
        if not self._hit("fecha_formato_mezclado", 0.15):
            return value.isoformat()
        style = self.rng.choice(("dmy_slash", "dmy_dash_short", "mdy", "con_hora"))
        if style == "dmy_slash":
            return value.strftime("%d/%m/%Y")
        if style == "dmy_dash_short":
            return value.strftime("%d-%m-%y")
        if style == "mdy":
            return value.strftime("%m/%d/%Y")
        return value.strftime("%Y-%m-%d 00:00:00")

    def name(self, value):
        if self._hit("nombre_mayusculas", 0.08):
            value = value.upper()
        if self._hit("espacios_sobrantes", 0.05):
            value = self.rng.choice(("  %s", "%s  ", " %s ")) % value
        return value

    def optional(self, value):
        """Los opcionales vacíos salen como 'N/A', '-', 'NULL'… no como nulo."""
        if value in (None, ""):
            if self._hit("nulo_como_texto", 0.10):
                return self.rng.choice(NULL_TOKENS)
            return ""
        return value

    def decimal(self, value):
        """12 % de los decimales con coma, como los exporta Excel en es-CO."""
        text = ("%.2f" % value)
        if self._hit("decimal_con_coma", 0.12):
            return text.replace(".", ",")
        return text

    def email(self, value):
        """3 % de los correos con tildes: inválidos para la mayoría de validadores."""
        if self._hit("correo_con_tilde", 0.03):
            local, _, domain = value.partition("@")
            swapped = local.replace("a", "á", 1).replace("e", "é", 1).replace("o", "ó", 1)
            return "%s@%s" % (swapped, domain)
        return value

    def phone(self, value):
        if not self._hit("telefono_sin_formato", 0.20):
            return value
        style = self.rng.choice(("espacios", "guiones", "indicativo", "parentesis"))
        if style == "espacios":
            return "%s %s %s" % (value[:3], value[3:6], value[6:])
        if style == "guiones":
            return "%s-%s-%s" % (value[:3], value[3:6], value[6:])
        if style == "indicativo":
            return "+57 " + value
        return "(%s) %s" % (value[:3], value[3:])

    def ascii_fold(self, value):
        """Para el archivo que sale en Latin-1: lo que no cabe se pierde."""
        return unicodedata.normalize("NFKD", value).encode("latin-1", "replace").decode("latin-1")

    def note(self, kind, n=1):
        self.counts[kind] = self.counts.get(kind, 0) + n
