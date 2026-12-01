import base64
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from xml.sax.saxutils import escape

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
OUTPUT = ROOT / "Продажа_авиабилетов_UseCase_StarUML_5.0.2.uml"

project = json.loads((ROOT / "Продажа_авиабилетов_UseCase.mdj").read_text(encoding="utf-8"))
domain = json.loads((BASE / "domain.json").read_text(encoding="utf-8"))


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


objects = list(walk(project))
by_id = {obj["_id"]: obj for obj in objects if "_id" in obj}


def ref_id(value):
    if isinstance(value, dict):
        return value["$ref"] if "$ref" in value else value["_id"]
    return value


def guid(object_id):
    digest = hashlib.sha256(("StarUML 5.0.2:" + object_id).encode("utf-8")).digest()
    return base64.b64encode(digest[:16] + b"\0\0").decode("ascii")


lines = ['<?xml version="1.0" encoding="UTF-8"?>']


def add(value):
    lines.append(value)


def attr(name, value_type, value):
    add(f'<XPD:ATTR name="{name}" type="{value_type}">{escape(str(value))}</XPD:ATTR>')


def string(name, value):
    if value is not None and value != "":
        attr(name, "string", value)


def boolean(name, value):
    attr(name, "boolean", "True" if value else "False")


def integer(name, value):
    attr(name, "integer", int(value))


def real(name, value):
    attr(name, "real", f"{float(value):.13g}".replace(".", ","))


def ref(name, object_id):
    add(f'<XPD:REF name="{name}">{guid(ref_id(object_id))}</XPD:REF>')


def obj_start(name, object_type, object_id):
    add(f'<XPD:OBJ name="{name}" type="{object_type}" guid="{guid(object_id)}">')


def obj_end():
    add("</XPD:OBJ>")


def ref_list(name, object_ids):
    if not object_ids:
        return
    integer("#" + name, len(object_ids))
    for index, object_id in enumerate(object_ids):
        ref(f"{name}[{index}]", object_id)


def points(value):
    return ";".join(
        f"{round(float(x))},{round(float(y))}"
        for x, y in (point.split(":") for point in value.split(";"))
    )


def subview(view, reference):
    return by_id[ref_id(view[reference])]


def name_compartment(view):
    compartment = subview(view, "nameCompartment")
    obj_start("NameCompartment", "UMLNameCompartmentView", compartment["_id"])
    name_label = subview(compartment, "nameLabel")
    obj_start("NameLabel", "LabelView", name_label["_id"])
    integer("FontStyle", 1)
    string("Text", name_label.get("text", ""))
    obj_end()
    for reference, name in (("stereotypeLabel", "StereotypeLabel"), ("propertyLabel", "PropertyLabel")):
        label = subview(compartment, reference)
        obj_start(name, "LabelView", label["_id"])
        boolean("Visible", False)
        obj_end()
    obj_end()


def hidden_compartment(name, object_type, compartment):
    obj_start(name, object_type, compartment["_id"])
    boolean("Visible", False)
    ref("Model", compartment["model"])
    obj_end()


def register_node_views(model_id, view, include_extension_points):
    model_views[model_id].append(view["_id"])
    for reference in ("attributeCompartment", "operationCompartment"):
        model_views[model_id].append(ref_id(view[reference]))
    if include_extension_points:
        model_views[model_id].append(ref_id(view["extensionPointCompartment"]))


def actor_view(view):
    obj_start(current_view_name, "UMLActorView", view["_id"])
    for name, key in (("Left", "left"), ("Top", "top"), ("Width", "width"), ("Height", "height")):
        integer(name, view[key])
    ref("Model", view["model"])
    name_compartment(view)
    hidden_compartment("AttributeCompartment", "UMLAttributeCompartmentView", subview(view, "attributeCompartment"))
    hidden_compartment("OperationCompartment", "UMLOperationCompartmentView", subview(view, "operationCompartment"))
    obj_end()
    register_node_views(ref_id(view["model"]), view, False)


def use_case_view(view):
    obj_start(current_view_name, "UMLUseCaseView", view["_id"])
    for name, key in (("Left", "left"), ("Top", "top"), ("Width", "width"), ("Height", "height")):
        integer(name, view[key])
    ref("Model", view["model"])
    name_compartment(view)
    hidden_compartment("AttributeCompartment", "UMLAttributeCompartmentView", subview(view, "attributeCompartment"))
    hidden_compartment("OperationCompartment", "UMLOperationCompartmentView", subview(view, "operationCompartment"))
    compartment = subview(view, "extensionPointCompartment")
    obj_start("ExtensionPointCompartment", "UMLExtensionPointCompartmentView", compartment["_id"])
    boolean("Visible", bool(compartment.get("visible", True)))
    ref("Model", compartment["model"])
    obj_end()
    obj_end()
    register_node_views(ref_id(view["model"]), view, True)


def edge_label(name, label, visible, text=None, edge_position=None):
    obj_start(name, "EdgeLabelView", label["_id"])
    if not visible:
        boolean("Visible", False)
    real("Alpha", label.get("alpha", 1.5707963267949))
    real("Distance", label.get("distance", 15))
    if edge_position:
        attr("EdgePosition", "EdgePositionKind", edge_position)
    if text is not None:
        string("Text", text)
    ref("Model", label["model"])
    obj_end()


def register_relation_views(model_id, view):
    model_views[model_id].extend([
        view["_id"],
        ref_id(view["nameLabel"]),
        ref_id(view["stereotypeLabel"]),
        ref_id(view["propertyLabel"]),
    ])


def dependency_view(view, stereotype):
    obj_start(current_view_name, view["_type"], view["_id"])
    attr("Points", "Points", points(view["points"]))
    ref("Model", view["model"])
    ref("Head", view["head"])
    ref("Tail", view["tail"])
    edge_label("NameLabel", subview(view, "nameLabel"), False)
    edge_label("StereotypeLabel", subview(view, "stereotypeLabel"), stereotype is not None, stereotype)
    edge_label("PropertyLabel", subview(view, "propertyLabel"), False)
    obj_end()
    register_relation_views(ref_id(view["model"]), view)


def qualifier_compartment(name, compartment, model_id):
    obj_start(name, "UMLQualifierCompartmentView", compartment["_id"])
    boolean("Visible", False)
    integer("Left", -1000)
    integer("Top", -1000)
    integer("Width", 50)
    integer("Height", 8)
    ref("Model", model_id)
    obj_end()


def association_view(view):
    association = by_id[ref_id(view["model"])]
    end1 = by_id[ref_id(association["end1"])]
    end2 = by_id[ref_id(association["end2"])]
    obj_start(current_view_name, "UMLAssociationView", view["_id"])
    attr("Points", "Points", points(view["points"]))
    ref("Model", view["model"])
    ref("Head", view["head"])
    ref("Tail", view["tail"])
    edge_label("NameLabel", subview(view, "nameLabel"), False)
    edge_label("StereotypeLabel", subview(view, "stereotypeLabel"), False)
    edge_label("PropertyLabel", subview(view, "propertyLabel"), False)
    label_specs = (
        ("HeadRoleNameLabel", "headRoleNameLabel", end2, "epHead"),
        ("TailRoleNameLabel", "tailRoleNameLabel", end1, "epTail"),
        ("HeadMultiplicityLabel", "headMultiplicityLabel", end2, "epHead"),
        ("TailMultiplicityLabel", "tailMultiplicityLabel", end1, "epTail"),
        ("HeadPropertyLabel", "headPropertyLabel", end2, "epHead"),
        ("TailPropertyLabel", "tailPropertyLabel", end1, "epTail"),
    )
    for name, reference, end, position in label_specs:
        edge_label(name, subview(view, reference), False, edge_position=position)
        end_views[end["_id"]].append(ref_id(view[reference]))
    qualifier_specs = (
        ("HeadQualifierCompartment", "headQualifiersCompartment", end2),
        ("TailQualifierCompartment", "tailQualifiersCompartment", end1),
    )
    for name, reference, end in qualifier_specs:
        compartment = subview(view, reference)
        qualifier_compartment(name, compartment, end["_id"])
        end_views[end["_id"]].append(compartment["_id"])
    obj_end()
    register_relation_views(association["_id"], view)


def note_view(view):
    obj_start(current_view_name, "UMLNoteView", view["_id"])
    for name, key in (("Left", "left"), ("Top", "top"), ("Width", "width"), ("Height", "height")):
        integer(name, view[key])
    string("Text", view.get("text", ""))
    obj_end()


def note_link_view(view):
    obj_start(current_view_name, "UMLNoteLinkView", view["_id"])
    attr("Points", "Points", points(view["points"]))
    ref("Head", view["head"])
    ref("Tail", view["tail"])
    obj_end()


def system_boundary_view(view, name):
    obj_start(current_view_name, "UMLSystemBoundaryView", view["_id"])
    for attr_name, key in (("Left", "left"), ("Top", "top"), ("Width", "width"), ("Height", "height")):
        integer(attr_name, view[key])
    string("Text", name)
    obj_end()


model_views = defaultdict(list)
end_views = defaultdict(list)
diagram_xml = []
diagrams = [obj for obj in objects if obj.get("_type") == "UMLUseCaseDiagram"]
subject = next(obj for obj in objects if obj.get("_type") == "UMLUseCaseSubject")

for diagram in diagrams:
    diagram_lines = lines
    lines = []
    obj_start("DiagramView", "UMLUseCaseDiagramView", diagram["_id"] + ":view")
    ref("Diagram", diagram["_id"])
    integer("#OwnedViews", len(diagram.get("ownedViews", [])))
    for index, view in enumerate(diagram.get("ownedViews", [])):
        current_view_name = f"OwnedViews[{index}]"
        view_type = view["_type"]
        if view_type == "UMLActorView":
            actor_view(view)
        elif view_type == "UMLUseCaseView":
            use_case_view(view)
        elif view_type == "UMLUseCaseSubjectView":
            system_boundary_view(view, subject["name"])
        elif view_type == "UMLAssociationView":
            association_view(view)
        elif view_type == "UMLGeneralizationView":
            dependency_view(view, None)
        elif view_type == "UMLIncludeView":
            dependency_view(view, "<<include>>")
        elif view_type == "UMLExtendView":
            dependency_view(view, "<<extend>>")
        elif view_type == "UMLNoteView":
            note_view(view)
        elif view_type == "UMLNoteLinkView":
            note_link_view(view)
        else:
            raise ValueError(f"Unsupported view type: {view_type}")
    obj_end()
    diagram_xml.append((diagram, lines))
    lines = diagram_lines


def diagram_element(diagram, view_lines, index):
    obj_start(f"OwnedDiagrams[{index}]", "UMLUseCaseDiagram", diagram["_id"])
    string("Name", diagram["name"])
    if diagram.get("defaultDiagram"):
        boolean("DefaultDiagram", True)
    ref("DiagramOwner", model["_id"])
    lines.extend(view_lines)
    obj_end()


model = next(obj for obj in objects if obj.get("_type") == "UMLModel")
actors = [obj for obj in objects if obj.get("_type") == "UMLActor"]
use_cases = [obj for obj in objects if obj.get("_type") == "UMLUseCase"]
associations = [obj for obj in objects if obj.get("_type") == "UMLAssociation"]
includes = [obj for obj in objects if obj.get("_type") == "UMLInclude"]
extends = [obj for obj in objects if obj.get("_type") == "UMLExtend"]
generalizations = [obj for obj in objects if obj.get("_type") == "UMLGeneralization"]
relationship_elements = associations + includes + extends + generalizations

conditions = {(item["from"], item["to"]): item["condition"] for item in domain["topExtends"]}
for top in domain["topUseCases"]:
    for sub in top["subs"]:
        if sub["kind"] == "extend":
            conditions[(sub["name"], sub["baseName"])] = sub["condition"]

participant_ends = defaultdict(list)
includes_out = defaultdict(list)
includers = defaultdict(list)
extends_out = defaultdict(list)
extenders = defaultdict(list)
specializations = defaultdict(list)
generalizations_out = defaultdict(list)

for association in associations:
    for reference in ("end1", "end2"):
        end = by_id[ref_id(association[reference])]
        participant_ends[ref_id(end["reference"])].append(end["_id"])
for relation in includes:
    includes_out[ref_id(relation["source"])].append(relation["_id"])
    includers[ref_id(relation["target"])].append(relation["_id"])
for relation in extends:
    extends_out[ref_id(relation["source"])].append(relation["_id"])
    extenders[ref_id(relation["target"])].append(relation["_id"])
for relation in generalizations:
    specializations[ref_id(relation["source"])].append(relation["_id"])
    generalizations_out[ref_id(relation["target"])].append(relation["_id"])


def model_element_start(name, element):
    obj_start(name, element["_type"], element["_id"])
    string("Name", element.get("name"))
    string("Documentation", element.get("documentation"))
    ref("Namespace", model["_id"])
    ref_list("Views", model_views[element["_id"]])


def extension_point_elements(element):
    extension_points = element.get("extensionPoints", [])
    if not extension_points:
        return
    integer("#ExtensionPoints", len(extension_points))
    for index, extension_point in enumerate(extension_points):
        obj_start(f"ExtensionPoints[{index}]", "UMLExtensionPoint", extension_point["_id"])
        string("Name", extension_point["name"])
        string("Location", extension_point["name"])
        ref("UseCase", element["_id"])
        obj_end()


add('<XPD:PROJECT xmlns:XPD="http://www.staruml.com" version="1">')
add("<XPD:HEADER>")
add("<XPD:SUBUNITS>")
add("</XPD:SUBUNITS>")
add("<XPD:PROFILES>")
add("<XPD:PROFILE>UMLStandard</XPD:PROFILE>")
add("</XPD:PROFILES>")
add("</XPD:HEADER>")
add("<XPD:BODY>")
obj_start("DocumentElement", "UMLProject", project["_id"])
string("Title", project.get("name", domain["projectName"]))
integer("#OwnedElements", 1)
obj_start("OwnedElements[0]", "UMLModel", model["_id"])
string("Name", model.get("name", "Use case"))
string("StereotypeProfile", "UMLStandard")
string("StereotypeName", "useCaseModel")
ref("Namespace", project["_id"])
integer("#OwnedDiagrams", len(diagram_xml))
for index, (diagram, view_lines) in enumerate(diagram_xml):
    diagram_element(diagram, view_lines, index)

all_elements = actors + use_cases + relationship_elements
integer("#OwnedElements", len(all_elements))
element_index = 0

for element in actors + use_cases:
    model_element_start(f"OwnedElements[{element_index}]", element)
    ref_list("Associations", participant_ends[element["_id"]])
    if element["_type"] == "UMLUseCase":
        ref_list("Includes", includes_out[element["_id"]])
        ref_list("Includers", includers[element["_id"]])
        ref_list("Extends", extends_out[element["_id"]])
        ref_list("Extenders", extenders[element["_id"]])
        extension_point_elements(element)
    ref_list("Specializations", specializations[element["_id"]])
    ref_list("Generalizations", generalizations_out[element["_id"]])
    obj_end()
    element_index += 1

for element in associations:
    model_element_start(f"OwnedElements[{element_index}]", element)
    integer("#Connections", 2)
    for index, reference in enumerate(("end1", "end2")):
        end = by_id[ref_id(element[reference])]
        obj_start(f"Connections[{index}]", "UMLAssociationEnd", end["_id"])
        directed = end.get("navigable") == "navigable"
        boolean("IsNavigable", directed)
        ref("Association", element["_id"])
        ref("Participant", end["reference"])
        ref_list("Views", end_views[end["_id"]])
        obj_end()
    obj_end()
    element_index += 1

for element in includes:
    model_element_start(f"OwnedElements[{element_index}]", element)
    ref("Addition", element["target"])
    ref("Base", element["source"])
    obj_end()
    element_index += 1

for element in extends:
    source_name = by_id[ref_id(element["source"])]["name"]
    target_name = by_id[ref_id(element["target"])]["name"]
    condition = conditions.get((source_name, target_name))
    if not condition:
        raise ValueError(f"Missing extend condition: {source_name} -> {target_name}")
    model_element_start(f"OwnedElements[{element_index}]", element)
    ref("Base", element["target"])
    ref("Extension", element["source"])
    string("Condition", condition)
    obj_end()
    element_index += 1

for element in generalizations:
    model_element_start(f"OwnedElements[{element_index}]", element)
    ref("Child", element["source"])
    ref("Parent", element["target"])
    obj_end()
    element_index += 1

obj_end()
obj_end()
add("</XPD:BODY>")
add("</XPD:PROJECT>")

OUTPUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(json.dumps({
    "output": str(OUTPUT),
    "diagrams": len(diagrams),
    "actors": len(actors),
    "useCases": len(use_cases),
    "includes": len(includes),
    "extends": len(extends),
    "associations": len(associations),
    "generalizations": len(generalizations),
    "extensionPoints": sum(len(uc.get("extensionPoints", [])) for uc in use_cases),
    "notes": sum(1 for obj in objects if obj.get("_type") == "UMLNoteView"),
    "noteLinks": sum(1 for obj in objects if obj.get("_type") == "UMLNoteLinkView"),
}, ensure_ascii=False, indent=2))
