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


# ============================================================
# Tope de identificación del consumidor final
# ============================================================
from decimal import Decimal  # noqa: E402

from .arca_utils import (  # noqa: E402
    documento_identifica_receptor,
    validar_identificacion_consumidor_final,
)


def _cli(doc):
    return SimpleNamespace(numero_documento=doc)


class UmbralConsumidorFinalTests(SimpleTestCase):
    cfg = SimpleNamespace(umbral_identificacion_cf=Decimal("10000000"))

    def test_debajo_del_tope_se_puede_facturar_sin_identificar(self):
        self.assertIsNone(validar_identificacion_consumidor_final(9999999.99, None, self.cfg))

    def test_en_el_tope_exacto_exige_identificar(self):
        self.assertIsNotNone(validar_identificacion_consumidor_final(10000000, None, self.cfg))

    def test_sobre_el_tope_sin_cliente_exige_identificar(self):
        msg = validar_identificacion_consumidor_final(Decimal("12500000.50"), None, self.cfg)
        self.assertIn("12,500,000.50", msg)

    def test_sobre_el_tope_con_dni_o_cuit_valido_pasa(self):
        self.assertIsNone(validar_identificacion_consumidor_final(20000000, _cli("30123456"), self.cfg))
        self.assertIsNone(validar_identificacion_consumidor_final(20000000, _cli("20-12345678-6"), self.cfg))

    def test_documento_en_ceros_o_invalido_no_identifica(self):
        for doc in ("00000000", "00000000000", "", None, "123", "ABC12345"):
            self.assertFalse(documento_identifica_receptor(_cli(doc)), doc)

    def test_umbral_cero_desactiva_la_validacion(self):
        cfg = SimpleNamespace(umbral_identificacion_cf=Decimal("0"))
        self.assertIsNone(validar_identificacion_consumidor_final(99999999, None, cfg))

    def test_config_sin_el_campo_usa_sin_validar(self):
        self.assertIsNone(validar_identificacion_consumidor_final(99999999, None, SimpleNamespace()))


# ============================================================
# QR en el ticket térmico
# ============================================================
class _Detalles:
    def all(self):
        return []


class _VentaTicket(SimpleNamespace):
    detalles = _Detalles()
    es_nota_credito = False
    es_remito = False
    nombre_retiro = None
    vendedor = None
    cliente = None
    monto_recibido = 0
    vuelto = 0
    estado = "COMPLETADO"

    def get_tipo_comprobante_display(self):
        return "Factura C"

    def get_metodo_pago_display(self):
        return "Efectivo"


class TicketQrTests(SimpleTestCase):
    def _venta(self, cae="86485571029156"):
        return _VentaTicket(
            id=7, cae=cae, numero_comprobante=11, tipo_comprobante=11, total=1500,
            fecha=datetime(2026, 12, 7, 15, 0, tzinfo=dt_timezone.utc),
            vencimiento_cae=None,
        )

    def _config(self, qr):
        return SimpleNamespace(
            nombre_fantasia="Negocio", razon_social="Negocio SA", cuit="20-12345678-6",
            direccion="", telefono="", punto_de_venta=3, imprimir_qr_ticket=qr,
        )

    def test_con_toggle_activo_y_cae_agrega_marcador_qr(self):
        from .views import generar_ticket_texto
        texto = generar_ticket_texto(self._venta(), self._config(True))
        self.assertIn("[QR:" + URL_QR_ARCA, texto)
        self.assertIn("[BARCODE:0007]", texto)

    def test_con_toggle_apagado_no_hay_qr(self):
        from .views import generar_ticket_texto
        self.assertNotIn("[QR:", generar_ticket_texto(self._venta(), self._config(False)))

    def test_sin_cae_no_hay_qr_aunque_este_activo(self):
        from .views import generar_ticket_texto
        self.assertNotIn("[QR:", generar_ticket_texto(self._venta(cae=None), self._config(True)))
