"""Build raw records by hand, as graph reading would get them from GraphRAG."""

from rag4c.pipeline.stages.graph_reading import RawRecord, parse_attributes

OBS = ("term=x ; kind=mass ; statistic=none ; aggregation=none ; over=none ; state=none ; "
       "scope=none ; symbol=none ; unit_as_written=kg ; enum_type=none ; definition=none ; evidence=e")


def ent(file, name, type_, attrs, unit=None):
    r = RawRecord(kind="entity", file=file, text_unit_id=unit or f"tu-{file}", name=name.upper(), type=type_,
                  description=attrs)
    r.attributes = parse_attributes(attrs)
    return r


def rel(file, src, dst, type_, attrs, unit=None):
    r = RawRecord(kind="relationship", file=file, text_unit_id=unit or f"tu-{file}", source=src.upper(),
                  target=dst.upper(), type=type_, description=f"{type_}: {attrs}")
    r.attributes = parse_attributes(attrs)
    return r


def obs(name, kind="mass", unit="kg", file="a.txt", **extra):
    attrs = OBS.replace("kind=mass", f"kind={kind}").replace("unit_as_written=kg", f"unit_as_written={unit}")
    for k, v in extra.items():
        attrs = attrs.replace("term=x", f"term={v}") if k == "term" else attrs.replace(f"{k}=none", f"{k}={v}")
    return ent(file, name, "OBSERVABLE", attrs)


def req(rid, then, when="none", modality="shall", file="a.txt"):
    return ent(file, rid, "REQUIREMENT",
               f"modality={modality} ; when={when} ; when_text=none ; then={then} ; evidence=e")


def relation(rid, expression, symbols, file="a.txt"):
    return ent(file, rid, "RELATION",
               f"expression={expression} ; symbols={symbols} ; when=none ; when_text=none ; evidence=e")
