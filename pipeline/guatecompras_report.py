#!/usr/bin/env python3
from __future__ import annotations
import argparse
import csv
import html
import json
import mimetypes
import os
import re
import shutil
import smtplib
import sys
import unicodedata
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime
from email.message import EmailMessage
from pathlib import Path
from urllib.request import Request, urlopen


TECH_TERMS = [
    "software",
    "licencia",
    "licencias",
    "licenciamiento",
    "informática",
    "informatica",
    "informático",
    "informatico",
    "tecnología",
    "tecnologia",
    "cómputo",
    "computo",
    "computadora",
    "computadoras",
    "laptop",
    "laptops",
    "notebook",
    "monitor para computadora",
    "monitores para computadora",
    "servidor",
    "servidores",
    "unidad de almacenamiento",
    "almacenamiento centralizado",
    "almacenamiento de datos",
    "disco duro",
    "ssd",
    "memoria ram",
    "teclado",
    "mouse",
    "impresora",
    "impresoras",
    "tóner",
    "toner",
    "router",
    "switch",
    "firewall",
    "internet",
    "telecomunicaciones",
    "telecomunicación",
    "telecomunicacion",
    "cctv",
    "cámara de seguridad",
    "camara de seguridad",
    "cámaras de seguridad",
    "camaras de seguridad",
    "videovigilancia",
    "ups",
    "scanner",
    "escáner",
    "escaner",
    "proyector",
    "tablet",
    "tablets",
    "hosting",
    "dominio",
    "base de datos",
    "ciberseguridad",
    "antivirus",
    "endpoint",
    "ofimática",
    "ofimatica",
    "office",
    "cloud",
    "nube",
    "fibra óptica",
    "fibra optica",
    "enlace de datos",
    "data center",
    "centro de datos",
    "equipo de cómputo",
    "equipo de computo",
    "equipos de cómputo",
    "equipos de computo",
    "soporte técnico informático",
    "soporte tecnico informatico",
    "mantenimiento informático",
    "mantenimiento informatico",
    "sistema informático",
    "sistema informatico",
    "sistema de información",
    "sistema de informacion",
    "sistemas informáticos",
    "sistemas informaticos",
    "sistema operativo",
    "sistema cctv",
    "sistema de videovigilancia",
    "sistema de redes",
    "sistema de internet",
    "desarrollo de sistema",
    "desarrollo de software",
    "red de telecomunicaciones",
    "infraestructura de red",
    "red informática",
    "red informatica",
    "red de datos",
    "redes informáticas",
    "redes informaticas",
    "equipo fortigate",
    "fortigate",
]

EXCLUDE_RE = re.compile(
    r"sistema de agua|agua potable|sistema de alcantarillado|sistema de drenaje|"
    r"anest[eé]sico dental|piperacilina|tableta|c[aá]psula|inyectable|"
    r"jab[oó]n|ap[oó]sito|cartucho de vidrio|signos vitales|pacientes neonatales|"
    r"medicamento|forma farmac[eé]utica|electrocardiograma|desfibrilador|"
    r"marcapaso|ritmo y funci[oó]n cardiaca|quir[uú]rgic|hospitalario|"
    r"cl[ií]nico|dental",
    re.I,
)

LETTERS = "A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9"
TECH_RE = re.compile(
    "|".join(
        rf"(?<![{LETTERS}]){re.escape(term)}(?![{LETTERS}])"
        for term in sorted(TECH_TERMS, key=len, reverse=True)
    ),
    re.I,
)

STRONG_SIGNALS = [
    "software",
    "licencia",
    "licenciamiento",
    "inform",
    "comput",
    "telecom",
    "internet",
    "cctv",
    "ciberseguridad",
    "antivirus",
    "office",
    "servidor",
    "switch",
    "router",
    "firewall",
    "fortigate",
    "fibra",
    "nube",
    "cloud",
]

ITEM_EXCLUDE_TERMS = [
    "proyector",
    "proyectores",
    "impresora",
    "impresoras",
    "purificador de agua",
    "purificadores de agua",
    "telefono",
    "telefonos",
    "computadora de escritorio",
    "computadoras de escritorio",
    "computadora portatil",
    "computadoras portatiles",
    "computador portatil",
    "computadores portatiles",
    "estacion de trabajo",
    "estaciones de trabajo",
    "toner",
    "toneres",
    "escaner",
    "escaneres",
    "scanner",
    "scanners",
    "disco duro",
    "discos duros",
    "pantalon",
    "pantalones",
    "camisa",
    "camisas",
    "cinta",
    "cintas",
    "circuito cerrado",
    "camara de seguridad",
    "camaras de seguridad",
    "unidad de poder",
    "unidades de poder",
    "balanza",
    "balanzas",
    "internet movil",
    "switch",
    "switch core",
    "grabador de video",
    "grabadores de video",
    "enlace de datos",
    "enlaces de datos",
    "resonancia magnetica",
    "resonancias magneticas",
    "oximetro",
    "alternador",
    "alternadores",
    "aparato auxiliar auditivo",
    "aparatos auxiliares auditivos",
    "auxiliar auditivo",
    "auxiliares auditivos",
    "tomografia",
    "tomografo",
    "tomografos",
    "tableta",
    "tabletas",
    "tablet",
    "tablets",
]


@dataclass
class Tender:
    ocid: str
    nog: str
    title: str
    buyer: str
    status: str
    date_published: str
    method: str
    items: list[tuple[str, str]] = field(default_factory=list)
    hits: set[str] = field(default_factory=set)
    reasons: list[str] = field(default_factory=list)
    score: int = 0


def clean(value: str | None) -> str:
    text = html.unescape(value or "")
    text = text.replace("<br />", " ").replace("<br/>", " ").replace("<br>", " ")
    text = re.sub(r"\s+", " ", text).strip()
    if text.startswith("¿") and text.endswith("¿"):
        text = text[1:-1].strip()
    return text


def normalize_text(value: str) -> str:
    text = unicodedata.normalize("NFKD", value.lower())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", text).strip()


def has_excluded_main_item(tender: Tender) -> bool:
    main_items = " ".join(description for description, _ in tender.items[:3])
    normalized = normalize_text(main_items)
    return any(term in normalized for term in ITEM_EXCLUDE_TERMS)


def read_csv_from_zip(zip_path: Path, member: str):
    with zipfile.ZipFile(zip_path) as archive:
        with archive.open(member) as handle:
            # Guatecompras' CSV exports are Windows-1252/Latin-1 compatible.
            lines = (line.decode("latin-1", errors="replace") for line in handle)
            yield from csv.DictReader(lines)


def month_zip_url(year: int, month: int) -> str:
    return f"https://ocds.guatecompras.gt/file/csv/{year}/{month}"


def download_file(url: str, destination: Path) -> None:
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": "application/zip,text/csv,application/octet-stream,*/*",
        "Accept-Language": "es-GT,es;q=0.9,en;q=0.8",
        "Referer": "https://ocds.guatecompras.gt/",
    }
    request = Request(url, headers=headers)
    temp_path = destination.with_suffix(destination.suffix + ".tmp")
    try:
        with urlopen(request, timeout=120) as response, temp_path.open("wb") as output:
            shutil.copyfileobj(response, output)
        temp_path.replace(destination)
    finally:
        if temp_path.exists():
            temp_path.unlink()


def load_env_file(path: Path):
    if not path.exists():
        raise SystemExit(f"Env file not found: {path}")
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def ensure_month_zip(year: int, month: int, work_dir: Path, force: bool) -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    zip_path = work_dir / f"ocds_{year}_{month:02d}_csv.zip"
    if zip_path.exists() and not force:
        return zip_path

    url = month_zip_url(year, month)
    print(f"Downloading {url}", file=sys.stderr)
    download_file(url, zip_path)
    return zip_path


def load_tenders(zip_path: Path) -> dict[str, Tender]:
    tenders: dict[str, Tender] = {}
    for row in read_csv_from_zip(zip_path, "records.csv"):
        method = clean(row.get("compiledRelease/tender/procurementMethodDetails"))
        if "Compra Directa con Oferta Electrónica" not in method:
            continue

        status = clean(row.get("compiledRelease/tender/statusDetails"))
        if status.lower() != "vigente":
            continue

        tender_id = clean(row.get("compiledRelease/tender/id"))
        nog = tender_id.replace("GT-NOG-", "") if tender_id.startswith("GT-NOG-") else tender_id
        ocid = row["ocid"]
        tenders[ocid] = Tender(
            ocid=ocid,
            nog=nog,
            title=clean(row.get("compiledRelease/tender/title")),
            buyer=clean(
                row.get("compiledRelease/buyer/name")
                or row.get("compiledRelease/tender/procuringEntity/name")
            ),
            status=status,
            date_published=clean(row.get("compiledRelease/tender/datePublished")),
            method=method,
        )

    for row in read_csv_from_zip(zip_path, "com_ten_items.csv"):
        tender = tenders.get(row["ocid"])
        if not tender:
            continue
        description = clean(row.get("compiledRelease/tender/items/0/description"))
        classification = clean(row.get("compiledRelease/tender/items/0/classification/id"))
        if description:
            tender.items.append((description, classification))

    return tenders


def classify(tenders: dict[str, Tender]) -> list[Tender]:
    candidates: list[Tender] = []
    for tender in tenders.values():
        if has_excluded_main_item(tender):
            continue

        fields = [
            ("título", tender.title),
            ("entidad", tender.buyer),
            ("modalidad", tender.method),
        ]
        for description, classification in tender.items[:80]:
            fields.append(("ítem", description))
            fields.append(("clasificación", classification))

        full_text = " ".join(value for _, value in fields if value)
        matches = [match.group(0).lower() for match in TECH_RE.finditer(full_text)]
        if not matches:
            continue

        joined_matches = " ".join(matches)
        strong_signal = any(signal in joined_matches for signal in STRONG_SIGNALS)
        if EXCLUDE_RE.search(full_text) and not strong_signal:
            continue

        reasons = []
        for label, value in fields:
            if value and TECH_RE.search(value) and len(reasons) < 3:
                reasons.append(f"{label}: {value}")

        tender.hits = set(matches)
        tender.reasons = reasons
        tender.score = len(tender.hits) + sum(
            2
            for hit in tender.hits
            if hit
            in {
                "software",
                "licencia",
                "licencias",
                "licenciamiento",
                "informática",
                "informatica",
                "computadora",
                "computadoras",
                "servidor",
                "servidores",
                "internet",
                "telecomunicaciones",
                "cctv",
                "ciberseguridad",
                "antivirus",
                "endpoint",
                "office",
                "cloud",
                "nube",
                "fortigate",
            }
        )
        candidates.append(tender)

    candidates.sort(key=lambda item: (item.date_published, item.score), reverse=True)
    return candidates


def guatecompras_url(nog: str) -> str:
    return f"https://www.guatecompras.gt/concursos/consultaConcurso.aspx?nog={nog}&o=1&d=0"


def write_reports(candidates: list[Tender], all_count: int, report_date: date, output_dir: Path):
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = f"reporte_guatecompras_vigente_compra_directa_informatica_{report_date.isoformat()}"
    csv_path = output_dir / f"{stem}.csv"
    md_path = output_dir / f"{stem}.md"
    meta_path = output_dir / f"{stem}.metadata.json"

    with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            [
                "NOG",
                "Estado",
                "Fecha publicación OCDS",
                "Modalidad",
                "Entidad",
                "Título",
                "Ítems principales",
                "Coincidencias",
                "Razón",
                "Link",
            ]
        )
        for tender in candidates:
            writer.writerow(
                [
                    tender.nog,
                    tender.status,
                    tender.date_published,
                    tender.method,
                    tender.buyer,
                    tender.title,
                    "; ".join(description for description, _ in tender.items[:3]),
                    ", ".join(sorted(tender.hits)),
                    " | ".join(tender.reasons[:2]),
                    guatecompras_url(tender.nog),
                ]
            )

    with md_path.open("w", encoding="utf-8") as handle:
        handle.write("# Reporte Guatecompras - Vigentes de Compra Directa informática\n\n")
        handle.write(f"Fecha de generación: {report_date.isoformat()}\n\n")
        handle.write(
            "Alcance: solo estado `Vigente`, modalidad "
            "`Compra Directa con Oferta Electrónica (Art. 43 LCE Inciso b)` "
            "y señales de informática/TIC.\n\n"
        )
        handle.write(
            "Nota: las fechas de OCDS son referencia de publicación. Para ofertar, "
            "validar fechas de recepción/cierre directamente en Guatecompras.\n\n"
        )
        handle.write(
            f"Registros vigentes de compra directa revisados: {all_count}. "
            f"Candidatos TIC vigentes: {len(candidates)}.\n\n"
        )
        handle.write("## Publicados Más Recientemente\n\n")

        for tender in candidates[:25]:
            handle.write(f"### NOG {tender.nog} - {tender.status}\n")
            handle.write(f"- Fecha publicación OCDS: {tender.date_published}\n")
            handle.write(f"- Entidad: {tender.buyer}\n")
            handle.write(f"- Modalidad: {tender.method}\n")
            handle.write(f"- Objeto: {tender.title}\n")
            handle.write(
                f"- Ítems: {'; '.join(description for description, _ in tender.items[:3])}\n"
            )
            handle.write(f"- Señales TIC: {', '.join(sorted(tender.hits))}\n")
            handle.write(f"- Link: {guatecompras_url(tender.nog)}\n\n")

    metadata = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "report_date": report_date.isoformat(),
        "vigente_compra_directa_count": all_count,
        "tic_candidates_count": len(candidates),
        "csv": str(csv_path),
        "markdown": str(md_path),
    }
    meta_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return csv_path, md_path, meta_path, metadata


def env(name: str, required: bool = True, default: str | None = None) -> str | None:
    value = os.environ.get(name, default)
    if required and not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def attach_file(message: EmailMessage, path: Path):
    data = path.read_bytes()
    mime_type, _ = mimetypes.guess_type(path.name)
    maintype, subtype = (mime_type or "application/octet-stream").split("/", 1)
    message.add_attachment(data, maintype=maintype, subtype=subtype, filename=path.name)


def send_email(paths: list[Path], metadata: dict, recipients: list[str]):
    host = env("SMTP_HOST")
    port = int(env("SMTP_PORT", default="587"))
    username = env("SMTP_USERNAME")
    password = env("SMTP_PASSWORD")
    from_email = env("SMTP_FROM", default=username)
    use_ssl = (env("SMTP_SSL", required=False, default="false") or "").lower() == "true"

    subject = f"Reporte Guatecompras informática - {metadata['report_date']}"
    body = (
        "Hola,\n\n"
        "Adjunto el reporte diario de Guatecompras para procesos vigentes de "
        "Compra Directa relacionados con informática/TIC.\n\n"
        f"Resumen:\n"
        f"- Compras directas vigentes revisadas: {metadata['vigente_compra_directa_count']}\n"
        f"- Candidatos TIC vigentes encontrados: {metadata['tic_candidates_count']}\n"
        "- Nota: validar fechas de recepción/cierre directamente en Guatecompras antes de ofertar.\n\n"
        "Saludos,\n"
        "Reporte automatizado EW Consulting\n"
    )

    message = EmailMessage()
    message["From"] = from_email
    message["To"] = ", ".join(recipients)
    message["Subject"] = subject
    message.set_content(body)

    for path in paths:
        attach_file(message, path)

    if use_ssl:
        with smtplib.SMTP_SSL(host, port) as smtp:
            smtp.login(username, password)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(host, port) as smtp:
            smtp.starttls()
            smtp.login(username, password)
            smtp.send_message(message)


def main():
    parser = argparse.ArgumentParser(description="Generate Guatecompras TIC report.")
    parser.add_argument("--year", type=int, default=date.today().year)
    parser.add_argument("--month", type=int, default=date.today().month)
    parser.add_argument("--report-date", default=date.today().isoformat())
    parser.add_argument("--work-dir", default="work")
    parser.add_argument("--output-dir", default="outputs")
    parser.add_argument("--force-download", action="store_true")
    parser.add_argument("--send-email", action="store_true")
    parser.add_argument("--env-file")
    parser.add_argument("--to", action="append", default=[])
    args = parser.parse_args()

    if args.env_file:
        load_env_file(Path(args.env_file))

    report_date = date.fromisoformat(args.report_date)
    zip_path = ensure_month_zip(args.year, args.month, Path(args.work_dir), args.force_download)
    tenders = load_tenders(zip_path)
    candidates = classify(tenders)
    csv_path, md_path, meta_path, metadata = write_reports(
        candidates, len(tenders), report_date, Path(args.output_dir)
    )

    print(json.dumps(metadata, ensure_ascii=False, indent=2))

    if args.send_email:
        recipients = args.to or [
            "ewconsultingltda@gmail.com",
            "info@ew-consulting.org",
        ]
        try:
            send_email([csv_path, md_path, meta_path], metadata, recipients)
        except RuntimeError as exc:
            raise SystemExit(f"Email not sent: {exc}") from exc
        print(f"Sent email to: {', '.join(recipients)}")


if __name__ == "__main__":
    main()
