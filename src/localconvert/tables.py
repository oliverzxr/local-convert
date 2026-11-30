"""Delimited table and spreadsheet conversion using csv and openpyxl."""

import csv
import re
from collections.abc import Iterator
from io import TextIOWrapper
from typing import BinaryIO
from zipfile import ZIP_DEFLATED, ZipFile

from defusedxml.ElementTree import fromstring
from openpyxl import Workbook, load_workbook

from .conversion import MIB, Task, check_archive, read_regular
from .core import ConversionError, Issue, Notice, Result

TABLE_IN = ("CSV", "TSV", "XLSX", "ODS")
TABLE_OUT = ("CSV", "TSV", "XLSX")
TABLE_NS = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
TEXT_NS = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
MAX_CELLS = 250_000
MAX_ROWS = 50_000
MAX_COLS = 512
NUMBER = re.compile(r"-?\d+(\.\d+)?([eE][+-]?\d+)?")


def _safe_cell(value: object) -> str:
    text = "" if value is None else str(value)
    stripped = text.lstrip()
    if stripped and stripped[0] in "=+-@" and NUMBER.fullmatch(stripped) is None:
        return "'" + text
    return text


def _ods_rows(table) -> Iterator[list[str]]:
    for row in table.findall(f"{TABLE_NS}table-row"):
        cells: list[str] = []
        for cell in row:
            if cell.tag not in (f"{TABLE_NS}table-cell", f"{TABLE_NS}covered-table-cell"):
                continue
            repeat = int(cell.get(f"{TABLE_NS}number-columns-repeated", "1"))
            value = "\n".join("".join(node.itertext()) for node in cell.iter(f"{TEXT_NS}p"))
            expression = cell.get(f"{TABLE_NS}formula")
            if expression:
                value = "=" + expression
            if repeat < 1 or len(cells) + repeat > MAX_COLS:
                raise ConversionError(Issue.RESOURCE_LIMIT)
            cells.extend([value] * repeat)
        repeat = int(row.get(f"{TABLE_NS}number-rows-repeated", "1"))
        if not 1 <= repeat <= MAX_ROWS:
            raise ConversionError(Issue.RESOURCE_LIMIT)
        for _ in range(repeat):
            yield cells


def _sheets(stream: BinaryIO, kind: str) -> Iterator[tuple[str, Iterator]]:
    if kind in ("CSV", "TSV"):
        with TextIOWrapper(stream, encoding="utf-8-sig", newline="") as text:
            yield "Sheet 1", csv.reader(text, delimiter="," if kind == "CSV" else "\t", strict=True)
        return
    with ZipFile(stream) as archive:
        check_archive(archive)
        if kind == "ODS":
            root = fromstring(archive.read("content.xml"), forbid_dtd=True)
            for index, table in enumerate(root.iter(f"{TABLE_NS}table"), 1):
                yield table.get(f"{TABLE_NS}name", f"Sheet {index}"), _ods_rows(table)
            return
    stream.seek(0)
    workbook = load_workbook(stream, read_only=True, data_only=False, keep_links=False)
    try:
        for sheet in workbook.worksheets:
            if (sheet.max_column or 0) > MAX_COLS or (sheet.max_row or 0) > MAX_ROWS:
                raise ConversionError(Issue.RESOURCE_LIMIT)
            yield sheet.title, sheet.iter_rows(values_only=True)
    finally:
        workbook.close()


def _write_delimited(output: BinaryIO, rows: Iterator, delimiter: str) -> None:
    text = TextIOWrapper(output, encoding="utf-8", newline="", write_through=True)
    try:
        csv.writer(text, delimiter=delimiter).writerows(map(_safe_cell, row) for row in rows)
        text.flush()
    finally:
        text.detach()


def _collect(task: Task) -> list[tuple[str, list[tuple]]]:
    count = 0
    sheets: list[tuple[str, list[tuple]]] = []
    with read_regular(task.source, 24 * MIB) as stream:
        for name, rows in _sheets(stream, task.kind):
            if len(sheets) >= 64:
                raise ConversionError(Issue.RESOURCE_LIMIT)
            data = []
            for row in rows:
                if task.cancelled.is_set():
                    return []
                count += len(row)
                if len(data) >= MAX_ROWS or len(row) > MAX_COLS or count > MAX_CELLS:
                    raise ConversionError(Issue.RESOURCE_LIMIT)
                data.append(tuple(row))
            sheets.append((name, data))
    return sheets


def convert(task: Task) -> Result | None:
    sheets = _collect(task)
    if task.cancelled.is_set():
        return None
    if not sheets:
        raise ConversionError(Issue.INVALID)
    target = task.settings.target
    extension = f".{target.lower()}"
    delimiter = "," if target == "CSV" else "\t"

    def encode(output: BinaryIO) -> None:
        if target == "XLSX":
            workbook = Workbook()
            workbook.remove(workbook.active)
            for index, (_, rows) in enumerate(sheets, 1):
                sheet = workbook.create_sheet(f"Sheet {index}")
                for row_index, row in enumerate(rows, 1):
                    if task.cancelled.is_set():
                        return
                    for col, value in enumerate(row, 1):
                        cell = sheet.cell(row_index, col, _safe_cell(value))
                        cell.data_type = "s"
            workbook.save(output)
        elif len(sheets) == 1:
            _write_delimited(output, iter(sheets[0][1]), delimiter)
        else:
            with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
                for index, (_, rows) in enumerate(sheets, 1):
                    if task.cancelled.is_set():
                        return
                    with archive.open(f"sheet-{index:03d}{extension}", "w") as member:
                        _write_delimited(member, iter(rows), delimiter)

    suffix = ".zip" if target != "XLSX" and len(sheets) > 1 else extension
    return task.publish(suffix, [Notice.TABLE_FORMULAS], encode)
