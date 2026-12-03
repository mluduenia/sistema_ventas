import base64
import json
from datetime import datetime, timezone as dt_timezone
from types import SimpleNamespace

from django.test import SimpleTestCase

from .arca_utils import (
    URL_QR_ARCA,
    armar_url_qr_arca,
    establecer_condicion_receptor,
    generar_qr_arca,
)


def _venta(**kw):
    base = dict(
        id=1,
        cae="86485571029156",
        numero_comprobante=11,
        tipo_comprobante=11,
        total=374400,
        fecha=datetime(2026, 12, 1, 21, 28, tzinfo=dt_timezone.utc),
        cliente=SimpleNamespace(numero_documento="20-25019788-9"),
    )
    base.update(kw)
    return SimpleNamespace(**base)


CONFIG = SimpleNamespace(cuit="20-29512424-6", punto_de_venta=3)


class QrArcaTests(SimpleTestCase):
    def _datos(self, url):
        self.assertTrue(url.startswith(URL_QR_ARCA))
        return json.loads(base64.b64decode(url[len(URL_QR_ARCA):]))

    def test_campos_del_qr(self):
        d = self._datos(armar_url_qr_arca(_venta(), CONFIG))
        self.assertEqual(d["ver"], 1)
        self.assertEqual(d["fecha"], "2026-12-01")
        self.assertEqual(d["cuit"], 20295124246)
        self.assertEqual(d["ptoVta"], 3)
        self.assertEqual(d["tipoCmp"], 11)
        self.assertEqual(d["nroCmp"], 11)
        self.assertEqual(d["importe"], 374400.0)
        self.assertEqual(d["moneda"], "PES")
        self.assertEqual(d["ctz"], 1)
        self.assertEqual((d["tipoDocRec"], d["nroDocRec"]), (80, 20250197889))
        self.assertEqual(d["tipoCodAut"], "E")
        self.assertEqual(d["codAut"], 86485571029156)

    def test_consumidor_final_sin_documento(self):
        d = self._datos(armar_url_qr_arca(_venta(cliente=None), CONFIG))
        self.assertEqual((d["tipoDocRec"], d["nroDocRec"]), (99, 0))

    def test_dni(self):
        v = _venta(cliente=SimpleNamespace(numero_documento="30123456"))
        d = self._datos(armar_url_qr_arca(v, CONFIG))
        self.assertEqual((d["tipoDocRec"], d["nroDocRec"]), (96, 30123456))

    def test_sin_cae_no_genera_qr(self):
        self.assertIsNone(armar_url_qr_arca(_venta(cae=None), CONFIG))
        self.assertIsNone(generar_qr_arca(_venta(tipo_comprobante=0), CONFIG))

    def test_nunca_rompe_el_comprobante(self):
        self.assertIsNone(generar_qr_arca(_venta(cae="no-numerico"), CONFIG))

    def test_genera_png(self):
        self.assertTrue(generar_qr_arca(_venta(), CONFIG).startswith("data:image/png;base64,"))


class CondicionReceptorTests(SimpleTestCase):
    def test_ok(self):
        class WS:
            def EstablecerCampoFactura(self, campo, valor):
                self.args = (campo, valor)
                return True
        ws = WS()
        establecer_condicion_receptor(ws, 1)
        self.assertEqual(ws.args, ("condicion_iva_receptor_id", "1"))

    def test_campo_no_soportado(self):
        ws = SimpleNamespace(EstablecerCampoFactura=lambda c, v: False)
        with self.assertRaises(RuntimeError):
            establecer_condicion_receptor(ws, 5)

    def test_excepcion(self):
        def boom(c, v):
            raise ValueError("x")
        with self.assertRaises(RuntimeError):
            establecer_condicion_receptor(SimpleNamespace(EstablecerCampoFactura=boom), 5)
