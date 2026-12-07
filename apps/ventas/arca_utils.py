"""
Utilidades de facturación ARCA.

- establecer_condicion_receptor: informa la condición frente al IVA del
  receptor, obligatoria desde el 1/12/2026. Si no se puede informar, lanza
  una excepción para NO pedir el CAE (el llamador ya maneja excepciones).
- generar_qr_arca: arma el QR que debe llevar el comprobante electrónico
  (RG 4291) y lo devuelve como imagen PNG en data URI. Nunca lanza
  excepciones: si algo falla devuelve None y el comprobante se imprime igual.
"""
import base64
import io
import json
import logging
from decimal import Decimal
from datetime import timezone as dt_timezone

logger = logging.getLogger(__name__)

URL_QR_ARCA = "https://www.afip.gob.ar/fe/qr/?p="


def establecer_condicion_receptor(wsfev1, cond_iva_receptor):
    """Informa CondicionIVAReceptorId a ARCA o lanza RuntimeError."""
    try:
        ok = wsfev1.EstablecerCampoFactura(
            "condicion_iva_receptor_id", str(cond_iva_receptor)
        )
    except Exception as e:
        raise RuntimeError(
            f"No se pudo informar la condición IVA del receptor a ARCA: {e}"
        ) from e
    if ok is False:
        raise RuntimeError(
            "La versión de PyAfipWs instalada no admite 'condicion_iva_receptor_id'. "
            "Actualizá la librería antes de facturar."
        )


def _documento_receptor(cliente):
    """Mismo criterio que se usa al pedir el CAE: 11 dígitos CUIT, 8 DNI, si no 99/0."""
    if cliente is not None and getattr(cliente, "numero_documento", None):
        nro = str(cliente.numero_documento).replace("-", "").strip()
        if nro.isdigit():
            if len(nro) == 11:
                return 80, int(nro)
            if len(nro) == 8:
                return 96, int(nro)
    return 99, 0


def armar_url_qr_arca(venta, config):
    """Devuelve la URL de verificación de ARCA para la venta, o None si no corresponde."""
    if not (venta.cae and venta.numero_comprobante and venta.tipo_comprobante):
        return None
    if not (config and config.cuit and config.punto_de_venta):
        return None

    tipo_doc, nro_doc = _documento_receptor(venta.cliente)
    # La fecha del comprobante se envió a ARCA como fecha UTC (timezone.now()).
    fecha = venta.fecha.astimezone(dt_timezone.utc).strftime("%Y-%m-%d")

    datos = {
        "ver": 1,
        "fecha": fecha,
        "cuit": int(str(config.cuit).replace("-", "").strip()),
        "ptoVta": int(config.punto_de_venta),
        "tipoCmp": int(venta.tipo_comprobante),
        "nroCmp": int(venta.numero_comprobante),
        "importe": round(float(venta.total), 2),
        "moneda": "PES",
        "ctz": 1,
        "tipoDocRec": tipo_doc,
        "nroDocRec": nro_doc,
        "tipoCodAut": "E",
        "codAut": int(venta.cae),
    }
    texto = json.dumps(datos, separators=(",", ":"))
    return URL_QR_ARCA + base64.b64encode(texto.encode("utf-8")).decode("ascii")


def generar_qr_arca(venta, config):
    """PNG del QR como 'data:image/png;base64,...' o None si no corresponde o falla."""
    try:
        url = armar_url_qr_arca(venta, config)
        if not url:
            return None
        import qrcode

        qr = qrcode.QRCode(
            version=None,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=8,
            border=2,
        )
        qr.add_data(url)
        qr.make(fit=True)
        buf = io.BytesIO()
        qr.make_image(fill_color="black", back_color="white").save(buf, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        logger.exception("No se pudo generar el QR de ARCA para la venta %s", getattr(venta, "id", "?"))
        return None


def documento_identifica_receptor(cliente):
    """True si el cliente tiene un DNI (8) o CUIT/CUIL (11) válido y no es todo ceros."""
    if cliente is None:
        return False
    nro = str(getattr(cliente, "numero_documento", "") or "").replace("-", "").strip()
    return nro.isdigit() and len(nro) in (8, 11) and set(nro) != {"0"}


def validar_identificacion_consumidor_final(total, cliente, config):
    """
    Devuelve un mensaje de error (str) si la factura no puede emitirse porque el
    importe alcanza el tope de ARCA y el receptor no está identificado.
    Devuelve None si se puede emitir.
    """
    umbral = Decimal(str(getattr(config, "umbral_identificacion_cf", None) or 0))
    if umbral <= 0:
        return None
    if Decimal(str(total)) < umbral:
        return None
    if documento_identifica_receptor(cliente):
        return None
    return (
        f"Esta venta es de ${Decimal(str(total)):,.2f} y alcanza el tope de ${umbral:,.2f} "
        "a partir del cual ARCA exige identificar al comprador. "
        "Cargá un cliente con DNI o CUIT válido para poder facturar."
    )
