"""Turn raw Mendix model JSON into a compact, agent-readable form.

Raw unit JSON is mostly defaults, layout and pluggable-widget type definitions
repeated in every widget. Agents pay for every byte they read, so this module:
- drops empty/default values and layout noise
- shortens "$Type": "Forms$LayoutGrid" to "type": "LayoutGrid"
- turns pluggable widgets into {widget: <id>, props: {key: value}} without their type definitions
- turns microflows into an ordered list of steps with next/branches instead of a graph of pointers
"""
import collections
import re

NOISE = {
    "Location", "Size", "RelativeMiddlePoint", "Line", "OriginBezierVector", "DestinationBezierVector",
    "OriginConnectionIndex", "DestinationConnectionIndex", "CanvasHeight", "CanvasWidth", "TabIndex",
    "ExportLevel", "Autofocus", "DisabledDuringExecution", "MarkAsUsed", "Excluded", "GUID",
    "IsDefault", "ConditionalVisibilitySettings", "ConditionalEditabilitySettings", "LabelTemplate",
    "Appearance", "DesignProperties", "PopupWidth", "PopupHeight", "PopupResizable", "RenderMode",
    "AutoGenerateCaption", "BackgroundColor", "StableId", "FormattingInfo", "NativeTextStyle",
}
KEEP_APPEARANCE = {"Class", "Style"}
DEFAULTS = {("PhoneWeight", -1), ("TabletWeight", -1), ("PreviewWidth", -1), ("Weight", -1),
            ("AriaRole", "Button"), ("RenderType", "Button"), ("ButtonStyle", "Default"),
            ("Editability", "Always"), ("Editable", "Always"), ("ReadOnlyStyle", "Inherit"),
            ("ErrorHandlingType", "Rollback"), ("AllowConcurrentExecution", True), ("Caption", "Activity")}
NO_ACTION = {"type": "NoAction"}
AUTO_NAME = re.compile(r"^[a-z][a-zA-Z]*\d+$")  # Studio Pro's generated names: label7, dataView6
UNTYPED = ("Ref", "Source", "Settings", "Row", "Column", "Argument", "Translation", "Template", "Pointer")


def _text(o):
    """Translatable text -> 'Save' (one language) or {en_US: Save, de_DE: Speichern}."""
    items = [i for i in o.get("Items") or [] if isinstance(i, dict) and i.get("Text")]
    if not items:
        return None
    if len(items) == 1:
        return items[0]["Text"]
    return {i.get("LanguageCode", "?"): i["Text"] for i in items}


def short_type(t):
    return t.split("$", 1)[1] if isinstance(t, str) and "$" in t else t


def _empty(v):
    return v in ("", None, False, [], {}) or (isinstance(v, str) and v == "None")


def compact(o, ctx=None):
    if isinstance(o, list):
        out = [compact(x, ctx) for x in o]
        return [x for x in out if not _empty(x)]
    if isinstance(o, str):
        return o.strip()
    if not isinstance(o, dict):
        return o
    t = o.get("$Type", "")
    if t == "CustomWidgets$CustomWidget":
        return _widget(o)
    if t == "Texts$Text":
        return _text(o)
    if t in ("Forms$ClientTemplate", "Microflows$StringTemplate", "Forms$StringTemplate"):
        tpl = compact(o.get("Template"), ctx) if t == "Forms$ClientTemplate" else o.get("Text")
        params = compact(o.get("Parameters") or [], ctx)
        return {"template": tpl, "params": params} if params else tpl
    out = {}
    st = short_type(t)
    if t and not st.endswith(UNTYPED):
        out["type"] = st
    for k, v in o.items():
        if k in ("$Type", "$ID", "TypePointer") or k in NOISE:
            if k == "Appearance" and isinstance(v, dict):
                a = {x: v[x] for x in KEEP_APPEARANCE if v.get(x)}
                if a:
                    out["Appearance"] = a
            continue
        v = compact(v, ctx)
        if _empty(v) or v == NO_ACTION or (not isinstance(v, (dict, list)) and (k, v) in DEFAULTS):
            continue
        if k == "Name" and isinstance(v, str) and AUTO_NAME.match(v) and t.startswith(("Forms$", "Pages$")) and t != "Forms$Page":
            continue
        out[k] = v
    return out


# ---------- pluggable widgets ----------

def _prop_types(t):
    """Map every WidgetPropertyType/ObjectType $ID inside a widget type to (key, default)."""
    keys = {}

    def walk(o):
        if isinstance(o, dict):
            if o.get("$Type") == "CustomWidgets$WidgetPropertyType" and o.get("$ID"):
                vt = o.get("ValueType") or {}
                keys[o["$ID"]] = (o.get("PropertyKey"), vt.get("DefaultValue"))
                if vt.get("$ID"):
                    keys[vt["$ID"]] = (o.get("PropertyKey"), vt.get("DefaultValue"))
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(t)
    return keys


def _widget_obj(obj, keys):
    props = {}
    for p in (obj or {}).get("Properties") or []:
        key, default = keys.get(p.get("TypePointer"), (None, None))
        val = p.get("Value") or {}
        nested = val.get("Objects") or []
        c = compact({k: v for k, v in val.items() if k not in ("Objects", "PrimitiveValue")})
        c.pop("type", None)
        prim = val.get("PrimitiveValue")
        if nested:
            c["items"] = [_widget_obj(n, keys) for n in nested]
        if prim not in ("", None) and prim != default:
            c = prim if not c else {**c, "value": prim}
        if not _empty(c):
            props[key or p.get("TypePointer")] = c
    return props


def _widget(o):
    t = o.get("Type") or {}
    keys = _prop_types(t)
    out = {"type": "PluggableWidget", "widget": t.get("WidgetId"), "Name": o.get("Name")}
    if o.get("Editable") not in (None, "Always"):
        out["Editable"] = o.get("Editable")
    props = _widget_obj(o.get("Object"), keys)
    if props:
        out["props"] = props
    app = {x: (o.get("Appearance") or {}).get(x) for x in KEEP_APPEARANCE if (o.get("Appearance") or {}).get(x)}
    if app:
        out["Appearance"] = app
    return out


# ---------- microflows ----------

def microflow(d):
    objs = (d.get("ObjectCollection") or {}).get("Objects") or []
    by_id = {o.get("$ID"): o for o in objs}
    outgoing = collections.defaultdict(list)
    for f in d.get("Flows") or []:
        if f.get("$Type") == "Microflows$SequenceFlow":
            cases = [c.get("Value") for c in (f.get("CaseValues") or []) if isinstance(c, dict) and c.get("Value")]
            outgoing[f.get("OriginPointer")].append((f.get("DestinationPointer"), cases, f.get("IsErrorHandler")))
    start = next((o for o in objs if o.get("$Type") == "Microflows$StartEvent"), None)
    order, seen, queue = [], set(), [start.get("$ID")] if start else []
    while queue:
        i = queue.pop(0)
        if i in seen or i not in by_id:
            continue
        seen.add(i)
        order.append(i)
        queue += [dst for dst, _, _ in outgoing.get(i, [])]
    order += [i for i in by_id if i not in seen]
    ids = {}
    for i in order:
        ids[i] = f"s{len(ids) + 1}"
    params, steps, notes = [], [], []
    for i in order:
        o = by_id[i]
        t = o.get("$Type")
        if t == "Microflows$MicroflowParameterObject":
            params.append(compact({k: o.get(k) for k in ("Name", "VariableType", "Documentation")}))
            continue
        if t == "Microflows$Annotation":
            if o.get("Caption") and o.get("Caption").strip() != "Add your annotation here.":
                notes.append(o.get("Caption").strip())
            continue
        s = {"id": ids[i]}
        body = compact(o)
        if t == "Microflows$ActionActivity" and isinstance(body.get("Action"), dict):
            act = body.pop("Action")
            body["type"] = act.pop("type", "Action")
            body.update(act)
        s.update(body)
        nxt = outgoing.get(i, [])
        if len(nxt) == 1 and not nxt[0][1] and not nxt[0][2]:
            s["next"] = ids.get(nxt[0][0])
        elif nxt:
            br = {}
            for dst, cases, err in nxt:
                label = "on_error" if err else (",".join(cases) or "default")
                br[label] = ids.get(dst)
            s["branches"] = br
        steps.append(s)
    head = compact({k: v for k, v in d.items() if k not in ("ObjectCollection", "Flows")})
    if params:
        head["parameters"] = params
    if notes:
        head["notes"] = notes
    head["steps"] = steps
    return head


def unit(d):
    if d.get("$Type") in ("Microflows$Microflow", "Microflows$Nanoflow", "Microflows$Rule"):
        return microflow(d)
    return compact(d)
