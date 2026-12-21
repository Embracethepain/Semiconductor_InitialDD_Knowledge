"""Recover JSON data from inert viewer markup. No JavaScript parser or runtime."""

import json
import re


class Number(str):
    """Preserve numeric spelling and the distinction between text and numbers."""


def literal(value):
    if isinstance(value, Number):
        return str(value)
    if isinstance(value, dict):
        return (
            "{"
            + ",".join(literal(k) + ":" + literal(v) for k, v in value.items())
            + "}"
        )
    if isinstance(value, list):
        return "[" + ",".join(map(literal, value)) + "]"
    return json.dumps(value, ensure_ascii=False)


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def invalid(_):
    raise ValueError


DECODER = json.JSONDecoder(
    parse_int=Number,
    parse_float=Number,
    parse_constant=invalid,
    object_pairs_hook=unique,
)
BINDING = re.compile(
    r"(?:^|[;\n])\s*(?:const|let|var)\s+(data|dataset|names|headers|head)\s*=\s*(?=[\[{])|,\s*(head)\s*=\s*(?=\[)"
)


def groups(path, data):
    if isinstance(data, dict) and any(isinstance(v, list) for v in data.values()):
        for key, val in data.items():
            yield from groups(
                path + "/" + key.replace("~", "~0").replace("/", "~1"), val
            )
    elif (
        isinstance(data, list)
        and data
        and all(isinstance(v, list) and v and isinstance(v[0], dict) for v in data)
        or isinstance(data, list)
        and data
        and all(
            isinstance(v, dict) and {"h", "r"} <= v.keys() and isinstance(v["r"], list)
            for v in data
        )
    ):
        for i, val in enumerate(data):
            yield from groups(path + "/" + str(i), val)
    else:
        yield path, data


def aliases(body, offset):
    """Only flat identifier-to-label lists, no escapes, expressions or nested values."""
    match = re.match(r"\{([^{}]{1,4096})\}\s*;", body[offset:])
    if not match:
        raise ValueError
    labels = []
    for pair in match[1].split(","):
        field = re.fullmatch(r"\s*([A-Za-z_]\w*)\s*:\s*'([A-Za-z0-9._ -]+)'\s*", pair)
        if not field:
            raise ValueError
        labels.append(field.groups())
    return unique(labels), offset + match.end() - 1


def embedded(doc, result):
    result.meta["embedded_groups"] = []
    result.meta["embedded_items"] = 0
    for i, tag in enumerate(doc.find_all("script"), 1):
        if tag.get("src"):
            result.warn(f"Script {i} external content omitted.")
            continue
        body = tag.get_text().strip()
        inert = tag.get("type", "").lower() in (
            "application/json",
            "application/ld+json",
        )
        if inert:
            bindings = [("json", 0)]
        else:
            bindings = [
                (m.group(1) or m.group(2), m.end()) for m in BINDING.finditer(body)
            ]
        end = 0
        for name, offset in bindings:
            if offset < end:
                continue
            try:
                try:
                    value, end = DECODER.raw_decode(body, offset)
                except json.JSONDecodeError:
                    if name != "names":
                        raise
                    value, end = aliases(body, offset)
                rest = body[end:].lstrip()
                if rest and (inert or rest[0] not in ";,"):
                    raise ValueError
            except ValueError:
                result.warn(
                    f"Script {i} contains an unsupported data expression. Check original."
                )
                continue
            for path, group in groups(name, value):
                label = f"Script {i} " + json.dumps(path, ensure_ascii=False)
                array = (
                    isinstance(group, list)
                    and bool(group)
                    and isinstance(group[0], (dict, list))
                )
                items = group if array else [group]
                result.meta["embedded_groups"].append(
                    {"path": label, "items": len(items), "indexed": array}
                )
                result.meta["embedded_items"] += len(items)
                for n, item in enumerate(items):
                    result.units.append(
                        (label + (f" item {n}" if array else ""), literal(item))
                    )
