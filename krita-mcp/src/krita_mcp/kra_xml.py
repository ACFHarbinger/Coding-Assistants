"""Krita .kra XML inspection and template rendering."""

from __future__ import annotations

import datetime
import xml.etree.ElementTree as ET
import zipfile
from string import Template
from typing import Any

from mcp_common import error_response, load_text_asset, ok_response

from .discovery import resolve_path


def _strip_ns(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _xml_escape(val: str) -> str:
    return (
        val.replace("&", "&amp;")
        .replace('"', "&quot;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _parse_layer_element(elem: ET.Element) -> dict[str, Any]:
    """Recursively parse a Krita <layer> or <mask> XML element."""
    opacity_raw = elem.attrib.get("opacity", "255")
    try:
        opacity = int(opacity_raw)
    except ValueError:
        opacity = 255

    def _int_attr(key: str, default: int = 0) -> int:
        try:
            return int(elem.attrib.get(key, str(default)))
        except ValueError:
            return default

    node: dict[str, Any] = {
        "name": elem.attrib.get("name", ""),
        "nodetype": elem.attrib.get("nodetype", _strip_ns(elem.tag)),
        "filename": elem.attrib.get("filename", ""),
        "visible": elem.attrib.get("visible", "1") == "1",
        "opacity": opacity,
        "opacity_percent": round(opacity / 255.0 * 100.0, 1),
        "compositeop": elem.attrib.get("compositeop", "normal"),
        "locked": elem.attrib.get("locked", "0") == "1",
        "collapsed": elem.attrib.get("collapsed", "0") == "1",
        "x": _int_attr("x", 0),
        "y": _int_attr("y", 0),
        "colorspacename": elem.attrib.get("colorspacename", ""),
        "colorlabel": _int_attr("colorlabel", 0),
        "uuid": elem.attrib.get("uuid", ""),
    }

    children: list[dict[str, Any]] = []
    for child in elem:
        tag = _strip_ns(child.tag)
        if tag in ("layers", "masks"):
            for sub in child:
                sub_tag = _strip_ns(sub.tag)
                if sub_tag in ("layer", "mask"):
                    children.append(_parse_layer_element(sub))
        elif tag in ("layer", "mask"):
            children.append(_parse_layer_element(child))
    if children:
        node["children"] = children
    return node


def _count_layers(layers: list[dict[str, Any]]) -> int:
    total = 0
    for layer in layers:
        total += 1
        if "children" in layer:
            total += _count_layers(layer["children"])
    return total


def _parse_documentinfo_xml(xml_bytes: bytes) -> dict[str, Any]:
    """Parse Krita documentinfo.xml metadata."""
    info: dict[str, Any] = {}
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return info

    for section in root:
        sec_name = _strip_ns(section.tag)
        if sec_name in ("about", "author"):
            data: dict[str, str] = {}
            for child in section:
                key = _strip_ns(child.tag).replace("-", "_")
                val = (child.text or "").strip()
                if val:
                    data[key] = val
            if data:
                info[sec_name] = data
    return info


def build_maindoc_xml(
    doc_name: str,
    width: int,
    height: int,
    dpi: int,
    layer_records_top_first: list[dict[str, Any]],
) -> str:
    """Render Krita maindoc.xml from external XML templates."""
    layer_tpl = Template(
        load_text_asset(__file__, "templates", "layer.xml").rstrip("\r\n")
    )
    maindoc_tpl = Template(load_text_asset(__file__, "templates", "maindoc.xml"))

    layer_lines: list[str] = []
    for rec in layer_records_top_first:
        layer_lines.append(
            layer_tpl.substitute(
                locked="1" if rec["locked"] else "0",
                filename=_xml_escape(rec["filename"]),
                compositeop=_xml_escape(rec["compositeop"]),
                opacity=rec["opacity"],
                y=rec["y"],
                uuid=_xml_escape(rec["uuid"]),
                x=rec["x"],
                name=_xml_escape(rec["name"]),
                visible="1" if rec["visible"] else "0",
            )
        )

    return maindoc_tpl.substitute(
        height=height,
        dpi=dpi,
        width=width,
        doc_name=_xml_escape(doc_name),
        layers_block="\n".join(layer_lines),
    )


def build_documentinfo_xml(title: str = "", author: str = "") -> str:
    """Render Krita documentinfo.xml from its external XML template."""
    now = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H:%M:%S")
    docinfo_tpl = Template(load_text_asset(__file__, "templates", "documentinfo.xml"))
    return docinfo_tpl.substitute(
        title=_xml_escape(title),
        initial_creator=_xml_escape(author or "krita-mcp"),
        date=now,
        creation_date=now,
        author=_xml_escape(author),
    )


def inspect_kra_impl(kra_path: str) -> dict[str, Any]:
    path = resolve_path(kra_path)
    if not path.is_file():
        return error_response(f"File not found: {path}")

    if not zipfile.is_zipfile(path):
        return error_response(f"Not a valid .kra/zip archive: {path}")

    try:
        with zipfile.ZipFile(path, "r") as zf:
            names = zf.namelist()
            if "maindoc.xml" not in names:
                return error_response(
                    f"Archive is missing maindoc.xml (not a valid .kra): {path}"
                )

            maindoc_bytes = zf.read("maindoc.xml")
            root = ET.fromstring(maindoc_bytes)

            image_elem = None
            for child in root:
                if _strip_ns(child.tag) == "IMAGE":
                    image_elem = child
                    break

            if image_elem is None:
                return error_response(
                    f"maindoc.xml contains no <IMAGE> element: {path}"
                )

            layers: list[dict[str, Any]] = []
            animation: dict[str, Any] = {}
            for child in image_elem:
                tag = _strip_ns(child.tag)
                if tag == "layers":
                    for layer_elem in child:
                        if _strip_ns(layer_elem.tag) in ("layer", "mask"):
                            layers.append(_parse_layer_element(layer_elem))
                elif tag == "animation":
                    for anim_child in child:
                        atag = _strip_ns(anim_child.tag)
                        if atag == "framerate" and "value" in anim_child.attrib:
                            animation["framerate"] = int(anim_child.attrib["value"])
                        elif atag == "range":
                            animation["range_from"] = int(
                                anim_child.attrib.get("from", "0")
                            )
                            animation["range_to"] = int(
                                anim_child.attrib.get("to", "0")
                            )
                        elif atag == "currentTime" and "value" in anim_child.attrib:
                            animation["current_time"] = int(anim_child.attrib["value"])

            doc_info = (
                _parse_documentinfo_xml(zf.read("documentinfo.xml"))
                if "documentinfo.xml" in names
                else {}
            )
            mimetype = (
                zf.read("mimetype").decode("utf-8", errors="replace").strip()
                if "mimetype" in names
                else None
            )

            return ok_response(
                path=str(path),
                file_size_bytes=path.stat().st_size,
                mimetype=mimetype,
                krita_version=root.attrib.get("kritaVersion"),
                syntax_version=root.attrib.get("syntaxVersion"),
                image={
                    "name": image_elem.attrib.get("name", ""),
                    "width": int(image_elem.attrib.get("width", "0")),
                    "height": int(image_elem.attrib.get("height", "0")),
                    "x_res": float(image_elem.attrib.get("x-res", "72")),
                    "y_res": float(image_elem.attrib.get("y-res", "72")),
                    "colorspacename": image_elem.attrib.get("colorspacename", ""),
                    "profile": image_elem.attrib.get("profile", ""),
                    "description": image_elem.attrib.get("description", ""),
                },
                layer_count=_count_layers(layers),
                layers=layers,
                animation=animation or None,
                document_info=doc_info or None,
                has_mergedimage="mergedimage.png" in names,
                has_preview="preview.png" in names,
                archive_entries_count=len(names),
            )
    except (zipfile.BadZipFile, ET.ParseError, OSError, ValueError) as exc:
        return error_response(f"Failed to inspect .kra: {exc}")
