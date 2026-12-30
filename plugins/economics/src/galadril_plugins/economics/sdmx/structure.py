"""Decode the enumerated dimensions of an ESTAT SDMX-ML 2.1 structure."""

from dataclasses import dataclass
from hashlib import sha256
from xml.etree import ElementTree as ET

MAX_BYTES = 8 * 1024 * 1024
_NS = {
    "m": "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/message",
    "s": "http://www.sdmx.org/resources/sdmxml/schemas/v2_1/structure",
}


@dataclass(frozen=True, slots=True)
class Codelist:
    """Versioned enumeration with exact source codes."""

    identifier: str
    version: str
    codes: frozenset[str]


@dataclass(frozen=True, slots=True)
class DataStructure:
    """Pinned structure and complete original bytes including translated labels."""

    identifier: str
    version: str
    dimensions: tuple[tuple[str, Codelist], ...]
    attributes: tuple[tuple[str, Codelist], ...]
    payload: bytes

    @property
    def digest(self) -> str:
        """Return the raw structure identity, independent of the dataflow version."""
        return sha256(self.payload).hexdigest()


def _tree(payload: bytes) -> ET.Element:
    if not 0 < len(payload) <= MAX_BYTES:
        raise ValueError("invalid SDMX structure size")
    document = payload.decode("utf-8-sig")
    if "<!" in document or "\x00" in document:
        raise ValueError("XML declarations beyond the prolog are forbidden")
    parser: ET.XMLPullParser[ET.Element] = ET.XMLPullParser(
        events=("start", "end")
    )
    depth = count = 0
    root: ET.Element | None = None
    try:
        for index in range(0, len(document), 8192):
            parser.feed(document[index : index + 8192])
            for item in parser.read_events():
                if len(item) != 2 or not isinstance(item[1], ET.Element):
                    raise ValueError("unexpected SDMX XML event")
                event, node = item[0], item[1]
                if root is None:
                    root = node
                depth += 1 if event == "start" else -1
                count += 1
                if depth > 32 or count > 300_000:
                    raise ValueError("structure budget exceeded")
        parser.close()
    except ET.ParseError as error:
        raise ValueError("invalid SDMX XML") from error
    if root is None or root.tag != "{" + _NS["m"] + "}Structure":
        raise ValueError("expected an SDMX-ML 2.1 structure")
    return root


def _attribute(node: ET.Element, name: str) -> str:
    value = node.get(name)
    if not value or len(value) > 256:
        raise ValueError("missing or oversized SDMX attribute")
    return value


def _one(parent: ET.Element, path: str) -> ET.Element:
    matches = parent.findall(path, _NS)
    if len(matches) != 1:
        raise ValueError("missing or ambiguous SDMX component")
    return matches[0]


def _identity(node: ET.Element) -> tuple[str, str]:
    if node.get("agencyID") != "ESTAT":
        raise ValueError("unexpected SDMX agency")
    return _attribute(node, "id"), _attribute(node, "version")


def _enumerations(root: ET.Element) -> dict[tuple[str, str], Codelist]:
    lists: dict[tuple[str, str], Codelist] = {}
    for node in root.findall("m:Structures/s:Codelists/s:Codelist", _NS):
        key = _identity(node)
        items = node.findall("s:Code", _NS)
        codes = frozenset(_attribute(item, "id") for item in items)
        if key in lists or not codes or len(codes) != len(items):
            raise ValueError("duplicate or empty SDMX enumeration")
        lists[key] = Codelist(*key, codes)
    return lists


def _resolve(
    nodes: list[ET.Element], lists: dict[tuple[str, str], Codelist]
) -> tuple[tuple[str, Codelist], ...]:
    result: dict[str, Codelist] = {}
    for node in nodes:
        name = _attribute(node, "id")
        reference = _one(node, "s:LocalRepresentation/s:Enumeration/Ref")
        codes = lists.get(_identity(reference))
        if (
            name in result
            or reference.get("class") != "Codelist"
            or codes is None
        ):
            raise ValueError("unresolved or duplicate SDMX field")
        result[name] = codes
    return tuple(result.items())


def data_structure(payload: bytes) -> DataStructure:
    """Resolve a single ESTAT DSD with children, rejecting absent references."""
    root = _tree(payload)
    structure = _one(root, "m:Structures/s:DataStructures/s:DataStructure")
    components = _one(structure, "s:DataStructureComponents")
    dims = components.findall("s:DimensionList/s:Dimension", _NS)
    time = _one(components, "s:DimensionList/s:TimeDimension")
    measure = _one(components, "s:MeasureList/s:PrimaryMeasure")
    if time.get("id") != "TIME_PERIOD" or measure.get("id") != "OBS_VALUE":
        raise ValueError("unexpected time or measure")
    for position, field in enumerate([*dims, time], 1):
        if field.get("position") != str(position):
            raise ValueError("invalid dimension order")
    lists = _enumerations(root)
    attrs = components.findall("s:AttributeList/s:Attribute", _NS)
    return DataStructure(
        *_identity(structure),
        _resolve(dims, lists),
        _resolve(attrs, lists),
        payload,
    )
