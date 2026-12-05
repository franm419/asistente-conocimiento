"""Genera los documentos de ejemplo en PDF y Word del corpus.

Los documentos de una empresa real llegan en formatos mezclados (Markdown, Word,
PDF, páginas de la intranet). Este script crea los .pdf y .docx de ejemplo para
que la ingesta tenga que leer de todo. Se corre una sola vez:

    uv run python scripts/crear_corpus_ejemplo.py
"""

from pathlib import Path

from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

CORPUS = Path(__file__).resolve().parent.parent / "corpus"

# Cada documento es una lista de bloques: ("h1"|"h2"|"p", texto) o ("tabla", filas)
TRABAJO_HIBRIDO = [
    ("h1", "Política de trabajo híbrido"),
    ("p", "Versión 2 · vigente desde el 1 de febrero de 2026 · Responsable: Recursos Humanos"),
    ("h2", "Quiénes pueden trabajar en modalidad híbrida"),
    (
        "p",
        "Pueden trabajar en modalidad híbrida las personas de áreas administrativas, "
        "comerciales y de sistemas con al menos 3 meses de antigüedad. El personal de "
        "depósito y de transporte trabaja de forma presencial por la naturaleza de sus tareas.",
    ),
    ("h2", "Cuántos días"),
    (
        "p",
        "La modalidad es de 3 días presenciales y 2 días remotos por semana. Los días "
        "remotos se acuerdan con el jefe directo y se registran en el portal Ceibo Personas. "
        "Los martes son presenciales para todo el equipo administrativo.",
    ),
    ("h2", "Equipamiento y compensación"),
    (
        "p",
        "La empresa entrega notebook, auriculares y un monitor para usar en casa. Además, "
        "paga una compensación mensual de $45.000 por gastos de conectividad, que se liquida "
        "junto con el sueldo.",
    ),
    ("h2", "Reglas para los días remotos"),
    (
        "p",
        "Durante el horario laboral tenés que estar disponible en Teams y conectarte a la VPN "
        "para usar los sistemas internos. No se puede trabajar en forma remota desde otro "
        "país sin autorización previa de RRHH.",
    ),
]

DESPACHO = [
    ("h1", "Procedimiento de despacho de mercadería"),
    ("p", "Procedimiento OP-11 · versión 6 · vigente desde el 5 de enero de 2026"),
    ("h2", "Preparación del pedido (picking)"),
    (
        "p",
        "El preparador toma la orden desde la terminal del WMS y recorre las ubicaciones en "
        "el orden que indica el sistema. Cada bulto se escanea al tomarlo. Si una ubicación "
        "no tiene stock, se informa con el código de faltante F1 y se sigue con la orden.",
    ),
    ("h2", "Control antes de cargar"),
    (
        "p",
        "Un controlador distinto del preparador verifica cantidad, lote y vencimiento de "
        "cada pallet. Los pedidos de más de 20 pallets llevan un segundo control al azar del "
        "10 % de los bultos.",
    ),
    ("h2", "Horarios de despacho"),
    (
        "tabla",
        [
            ["Tipo de envío", "Corte de pedidos", "Salida del camión"],
            ["Córdoba capital", "11:00", "14:00"],
            ["Interior de la provincia", "16:00", "06:00 del día siguiente"],
            ["Otras provincias", "13:00", "20:00"],
        ],
    ),
    ("h2", "Documentación"),
    (
        "p",
        "Cada camión sale con el remito electrónico y la hoja de ruta. Para mercadería "
        "refrigerada se agrega el registro de temperatura de la carga.",
    ),
]

VIATICOS_2026 = [
    ("h1", "Viáticos y rendición de gastos (2026)"),
    (
        "p",
        "Versión 6 · vigente desde el 1 de marzo de 2026 · Responsable: Administración y "
        "Finanzas · Reemplaza a la versión 5 (2025)",
    ),
    ("h2", "Montos de viáticos"),
    (
        "tabla",
        [
            ["Concepto", "Monto"],
            ["Comida (por día de viaje)", "$28.000"],
            ["Alojamiento (por noche, tope)", "$95.000"],
            ["Uso de auto particular (por kilómetro)", "$380"],
        ],
    ),
    ("h2", "Cómo se rinden los gastos"),
    (
        "p",
        "Los gastos se rinden dentro de los 10 días corridos de terminado el viaje, desde la "
        "app de gastos del ERP, con una foto de cada comprobante. Los comprobantes tienen que "
        "ser facturas a nombre de Logística Ceibo S.A. (CUIT de la empresa); los tickets sin "
        "datos fiscales no se reintegran.",
    ),
    ("h2", "Anticipos"),
    (
        "p",
        "Para viajes de más de 3 días se puede pedir un anticipo de hasta el 70 % del gasto "
        "estimado, con 5 días hábiles de anticipación.",
    ),
]

LICENCIAS = [
    ("h1", "Licencias especiales"),
    ("p", "Versión 4 · vigente desde el 1 de enero de 2026 · Responsable: Recursos Humanos"),
    ("h2", "Días por cada licencia"),
    (
        "tabla",
        [
            ["Motivo", "Días", "Comprobante"],
            ["Casamiento o unión convivencial", "10 días corridos", "Acta o certificado"],
            [
                "Nacimiento o adopción (persona no gestante)",
                "10 días corridos",
                "Partida de nacimiento o resolución",
            ],
            ["Fallecimiento de cónyuge, hijo o padre", "3 días corridos", "Certificado"],
            ["Fallecimiento de hermano", "1 día", "Certificado"],
            [
                "Examen de estudios secundarios o universitarios",
                "2 días por examen, hasta 10 por año",
                "Constancia de examen",
            ],
            ["Mudanza", "1 día por año", "No requiere"],
        ],
    ),
    ("h2", "Cómo se piden"),
    (
        "p",
        "Avisá a tu jefe directo y cargá la licencia en el portal Ceibo Personas dentro de "
        "las 48 horas, con el comprobante escaneado.",
    ),
    ("h2", "Día de cumpleaños"),
    (
        "p",
        "Además de las licencias de ley, la empresa otorga el día de tu cumpleaños libre. "
        "Si cae sábado, domingo o feriado, se toma el día hábil siguiente.",
    ),
]

MERCANCIAS_PELIGROSAS = [
    ("h1", "Manipulación de mercancías peligrosas"),
    ("p", "Instructivo OP-15 · versión 2 · vigente desde el 1 de marzo de 2026"),
    ("h2", "Quién puede manipularlas"),
    (
        "p",
        "Solo personal con el curso de cargas peligrosas vigente (se renueva cada 2 años) "
        "puede mover, almacenar o cargar mercancías peligrosas.",
    ),
    ("h2", "Almacenamiento"),
    (
        "p",
        "Se guardan en el sector D, separadas por clase de riesgo según la tabla de "
        "segregación. Los inflamables (clase 3) nunca se ubican junto a los oxidantes "
        "(clase 5.1).",
    ),
    (
        "tabla",
        [
            ["Clase", "Ejemplo", "Ubicación"],
            ["3 - Líquidos inflamables", "Pinturas, solventes", "Sector D1"],
            ["5.1 - Oxidantes", "Cloro granulado", "Sector D3"],
            ["8 - Corrosivos", "Ácidos de limpieza", "Sector D4"],
        ],
    ),
    ("h2", "En caso de derrame"),
    (
        "p",
        "Aislá la zona, avisá a la jefatura de depósito (interno 410) y usá el kit de "
        "derrames del sector. No intentes limpiar sin los elementos de protección personal.",
    ),
]


def crear_pdf(ruta: Path, bloques: list) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)  # crea la carpeta si no existe
    estilos = getSampleStyleSheet()
    elementos = []
    for tipo, contenido in bloques:
        if tipo == "tabla":
            elementos.append(Table(contenido))
        else:
            estilo = {"h1": "Title", "h2": "Heading2", "p": "BodyText"}[tipo]
            elementos.append(Paragraph(contenido, estilos[estilo]))
        elementos.append(Spacer(1, 8))
    SimpleDocTemplate(str(ruta), pagesize=A4, title=bloques[0][1]).build(elementos)


def crear_docx(ruta: Path, bloques: list) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)  # crea la carpeta si no existe
    documento = Document()
    documento.core_properties.title = bloques[0][1]
    for tipo, contenido in bloques:
        if tipo == "h1":
            documento.add_heading(contenido, level=1)
        elif tipo == "h2":
            documento.add_heading(contenido, level=2)
        elif tipo == "p":
            documento.add_paragraph(contenido)
        else:
            tabla = documento.add_table(rows=len(contenido), cols=len(contenido[0]))
            for i, fila in enumerate(contenido):
                for j, celda in enumerate(fila):
                    tabla.cell(i, j).text = celda
    documento.save(ruta)


def main() -> None:
    crear_pdf(CORPUS / "rrhh" / "trabajo_hibrido.pdf", TRABAJO_HIBRIDO)
    crear_pdf(CORPUS / "operaciones" / "despacho_mercaderia.pdf", DESPACHO)
    crear_pdf(CORPUS / "finanzas" / "viaticos_2026.pdf", VIATICOS_2026)
    crear_docx(CORPUS / "rrhh" / "licencias_especiales.docx", LICENCIAS)
    crear_docx(CORPUS / "operaciones" / "mercancias_peligrosas.docx", MERCANCIAS_PELIGROSAS)
    print("Documentos de ejemplo creados en", CORPUS)


if __name__ == "__main__":
    main()
