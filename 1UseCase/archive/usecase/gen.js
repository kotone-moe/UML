const fs = require("fs");
const path = require("path");
const data = require("./data");

/* ---------- ids ---------- */
let idCounter = 0;
const usedIds = new Set();
function uid() {
  let id;
  do {
    id = "AAAAAAG" + (++idCounter).toString(36).toUpperCase().padStart(13, "0");
  } while (usedIds.has(id));
  usedIds.add(id);
  return id;
}
const ref = (id) => ({ $ref: id });

/* ---------- helpers ---------- */
const byActorKey = Object.fromEntries(data.actors.map((a) => [a.key, a]));
const allUcs = [];
data.ucs.forEach((top) => {
  allUcs.push({ ...top, level: 1, topKey: top.key, parentKey: null });
  top.subs.forEach((s) => allUcs.push({ ...s, level: 2, topKey: top.key, parentKey: top.key }));
});
const byUcKey = Object.fromEntries(allUcs.map((u) => [u.key, u]));
const ucName = (key) => byUcKey[key].name;

const ucWidthMap = require("./uc-widths.json");
const ucWidth = (name) => {
  const measured = ucWidthMap[name];
  if (measured) return Math.max(190, measured);
  return Math.max(190, Math.round(name.length * 7.4 + 44));
};
const ucHeight = (eps) => (eps.length ? 38 + eps.length * 15 : 35);

function includeDoc(from, to, reason) {
  return `Тип отношения зависимости между прецедентами «${ucName(from)}» и «${ucName(to)}» выбран «include», потому что при реализации прецедента «${ucName(from)}» функциональность прецедента «${ucName(to)}» используется безусловно: ${reason}`;
}
function extendDoc(from, base, condition) {
  return `Тип отношения зависимости между прецедентами «${ucName(from)}» и «${ucName(base)}» выбран «extend», потому что при реализации прецедента «${ucName(base)}» функциональность прецедента «${ucName(from)}» используется только при выполнении условия [${condition}].`;
}
const noteText = (condition, epName) => `[${condition}] (${epName})`;

/* ---------- project / model ---------- */
const project = {
  _type: "Project",
  _id: uid(),
  name: data.projectName,
  ownedElements: [],
  documentVersion: 1
};
const model = {
  _type: "UMLModel",
  _id: uid(),
  _parent: ref(project._id),
  name: "Use case",
  ownedElements: []
};
project.ownedElements.push(model);

/* ---------- actors ---------- */
const actorModel = {};
data.actors.forEach((a) => {
  actorModel[a.key] = {
    _type: "UMLActor",
    _id: uid(),
    _parent: ref(model._id),
    name: a.name,
    documentation: a.doc,
    ownedElements: []
  };
  model.ownedElements.push(actorModel[a.key]);
});

/* ---------- subject + use cases ---------- */
const subject = {
  _type: "UMLUseCaseSubject",
  _id: uid(),
  _parent: ref(model._id),
  name: data.systemName,
  ownedElements: []
};
model.ownedElements.push(subject);

const ucModel = {};
data.ucs.forEach((top) => {
  const topModel = {
    _type: "UMLUseCase",
    _id: uid(),
    _parent: ref(subject._id),
    name: top.name,
    documentation: top.doc,
    ownedElements: []
  };
  subject.ownedElements.push(topModel);
  ucModel[top.key] = { model: topModel, eps: [], level: 1, topKey: top.key };

  top.subs.forEach((s) => {
    const subModel = {
      _type: "UMLUseCase",
      _id: uid(),
      _parent: ref(topModel._id),
      name: s.name,
      documentation: s.doc,
      ownedElements: []
    };
    topModel.ownedElements.push(subModel);
    ucModel[s.key] = { model: subModel, eps: [], level: 2, topKey: top.key };
  });
});

/* ---------- relationships ---------- */
const relations = []; // {kind, from, to, doc, condition, epName, model, level, topKey}

function addExtensionPoint(baseKey, epName, extendKey) {
  const base = ucModel[baseKey];
  const ep = {
    _type: "UMLExtensionPoint",
    _id: uid(),
    _parent: ref(base.model._id),
    name: epName
  };
  if (!base.model.extensionPoints) base.model.extensionPoints = [];
  base.model.extensionPoints.push(ep);
  base.eps.push({ id: ep._id, name: epName, extendKey });
}

function addInclude(fromKey, toKey, doc, level, topKey) {
  const from = ucModel[fromKey].model;
  const rel = {
    _type: "UMLInclude",
    _id: uid(),
    _parent: ref(from._id),
    documentation: doc,
    source: ref(from._id),
    target: ref(ucModel[toKey].model._id)
  };
  from.ownedElements.push(rel);
  relations.push({ kind: "include", from: fromKey, to: toKey, doc, model: rel, level, topKey });
}

function addExtend(fromKey, baseKey, condition, epName, doc, level, topKey) {
  const from = ucModel[fromKey].model;
  const rel = {
    _type: "UMLExtend",
    _id: uid(),
    _parent: ref(from._id),
    documentation: doc,
    source: ref(from._id),
    target: ref(ucModel[baseKey].model._id)
  };
  from.ownedElements.push(rel);
  addExtensionPoint(baseKey, epName, fromKey);
  relations.push({
    kind: "extend",
    from: fromKey,
    to: baseKey,
    doc,
    condition,
    epName,
    model: rel,
    level,
    topKey
  });
}

// top level
data.topIncludes.forEach((r) => addInclude(r.from, r.to, r.doc, 1, r.from));
data.topExtends.forEach((r) =>
  addExtend(r.from, r.to, r.condition, r.epName, r.doc, 1, r.from)
);

// level 2
data.ucs.forEach((top) => {
  top.subs.forEach((s) => {
    if (s.kind === "include") {
      addInclude(top.key, s.key, includeDoc(top.key, s.key, s.reason), 2, top.key);
    } else {
      addExtend(
        s.key,
        s.base,
        s.condition,
        s.epName,
        extendDoc(s.key, s.base, s.condition),
        2,
        top.key
      );
    }
  });
});

/* ---------- associations + generalization ---------- */
data.associations.forEach((a) => {
  const actor = actorModel[a.actor];
  const uc = ucModel[a.uc].model;
  const assoc = {
    _type: "UMLAssociation",
    _id: uid(),
    _parent: ref(actor._id),
    documentation: a.doc,
    end1: {
      _type: "UMLAssociationEnd",
      _id: uid(),
      _parent: ref("ASSOC_PLACEHOLDER"),
      reference: ref(actor._id)
    },
    end2: {
      _type: "UMLAssociationEnd",
      _id: uid(),
      _parent: ref("ASSOC_PLACEHOLDER"),
      reference: ref(uc._id)
    }
  };
  assoc.end1._parent = ref(assoc._id);
  assoc.end2._parent = ref(assoc._id);
  if (a.directed) assoc.end2.navigable = "navigable";
  actor.ownedElements.push(assoc);
  a._model = assoc;
  a._end1 = assoc.end1._id;
  a._end2 = assoc.end2._id;
});

const genModel = {
  _type: "UMLGeneralization",
  _id: uid(),
  _parent: ref(actorModel[data.generalization.child]._id),
  documentation: data.generalization.doc,
  source: ref(actorModel[data.generalization.child]._id),
  target: ref(actorModel[data.generalization.parent]._id)
};
actorModel[data.generalization.child].ownedElements.push(genModel);

/* ---------- view builders ---------- */
function label(parentId, modelId, o) {
  const l = {
    _type: "LabelView",
    _id: uid(),
    _parent: ref(parentId),
    font: o.font || "Arial;13;0",
    parentStyle: true,
    left: o.left,
    top: o.top,
    width: o.width === undefined ? 0 : o.width,
    height: o.height === undefined ? 13 : o.height
  };
  if (modelId) l.model = ref(modelId);
  if (o.visible === false) l.visible = false;
  if (o.text !== undefined) l.text = o.text;
  if (o.align !== undefined) l.horizontalAlignment = o.align;
  return l;
}

function hiddenCompartment(type, parentId, modelId, x, y) {
  return {
    _type: type,
    _id: uid(),
    _parent: ref(parentId),
    model: ref(modelId),
    visible: false,
    font: "Arial;13;0",
    parentStyle: true,
    left: x + 5,
    top: y + 5,
    width: 10,
    height: 10
  };
}

function nameCompartment(parentId, modelId, x, y, w, name, fontSizeBold) {
  const nc = {
    _type: "UMLNameCompartmentView",
    _id: uid(),
    _parent: ref(parentId),
    model: ref(modelId),
    subViews: [],
    font: "Arial;13;0",
    parentStyle: true,
    left: x,
    top: y,
    width: w,
    height: 25
  };
  const l1 = label(nc._id, modelId, {
    left: x + 2,
    top: y + 2,
    width: w - 4,
    visible: false
  });
  const l2 = label(nc._id, modelId, {
    left: x + 4,
    top: y + 6,
    width: w - 8,
    text: name,
    font: "Arial;13;1",
    align: 2
  });
  const l3 = label(nc._id, modelId, {
    left: x + 2,
    top: y + 2,
    width: w - 4,
    visible: false,
    text: "(from Use case)"
  });
  const l4 = label(nc._id, modelId, {
    left: x + 2,
    top: y + 2,
    width: w - 4,
    visible: false,
    align: 1
  });
  nc.subViews.push(l1, l2, l3, l4);
  nc.stereotypeLabel = ref(l1._id);
  nc.nameLabel = ref(l2._id);
  nc.namespaceLabel = ref(l3._id);
  nc.propertyLabel = ref(l4._id);
  return nc;
}

function actorView(diagramId, modelId, name, x, y, w = 220, h = 80) {
  const v = {
    _type: "UMLActorView",
    _id: uid(),
    _parent: ref(diagramId),
    model: ref(modelId),
    subViews: [],
    font: "Arial;13;0",
    parentStyle: false,
    containerChangeable: true,
    left: x,
    top: y,
    width: w,
    height: h,
    suppressAttributes: true,
    suppressOperations: true
  };
  const nc = nameCompartment(v._id, modelId, x, y + h - 25, w, name);
  v.subViews.push(
    nc,
    hiddenCompartment("UMLAttributeCompartmentView", v._id, modelId, x, y),
    hiddenCompartment("UMLOperationCompartmentView", v._id, modelId, x, y),
    hiddenCompartment("UMLReceptionCompartmentView", v._id, modelId, x, y),
    hiddenCompartment("UMLTemplateParameterCompartmentView", v._id, modelId, x, y)
  );
  v.nameCompartment = ref(nc._id);
  v.attributeCompartment = ref(v.subViews[1]._id);
  v.operationCompartment = ref(v.subViews[2]._id);
  v.receptionCompartment = ref(v.subViews[3]._id);
  v.templateParameterCompartment = ref(v.subViews[4]._id);
  return v;
}

function useCaseView(diagramId, modelId, name, x, y, eps) {
  const w = ucWidth(name);
  const h = ucHeight(eps);
  const v = {
    _type: "UMLUseCaseView",
    _id: uid(),
    _parent: ref(diagramId),
    model: ref(modelId),
    subViews: [],
    font: "Arial;13;0",
    parentStyle: false,
    containerChangeable: true,
    left: x,
    top: y,
    width: w,
    height: h,
    suppressAttributes: true,
    suppressOperations: true
  };
  const nc = nameCompartment(v._id, modelId, x + 8, y + 6, w - 16, name);
  const epComp = {
    _type: "UMLExtensionPointCompartmentView",
    _id: uid(),
    _parent: ref(v._id),
    model: ref(modelId),
    subViews: [],
    visible: eps.length > 0,
    font: "Arial;13;0",
    parentStyle: true,
    left: x + 8,
    top: y + 33,
    width: w - 16,
    height: eps.length ? eps.length * 15 + 5 : 0
  };
  eps.forEach((ep, i) => {
    const epv = {
      _type: "UMLExtensionPointView",
      _id: uid(),
      _parent: ref(epComp._id),
      model: ref(ep.id),
      font: "Arial;13;0",
      parentStyle: true,
      left: x + 12,
      top: y + 36 + i * 15,
      width: w - 24,
      height: 13,
      text: ep.name,
      horizontalAlignment: 0
    };
    epComp.subViews.push(epv);
  });
  v.subViews.push(
    nc,
    hiddenCompartment("UMLAttributeCompartmentView", v._id, modelId, x, y),
    hiddenCompartment("UMLOperationCompartmentView", v._id, modelId, x, y),
    hiddenCompartment("UMLReceptionCompartmentView", v._id, modelId, x, y),
    hiddenCompartment("UMLTemplateParameterCompartmentView", v._id, modelId, x, y),
    epComp
  );
  v.nameCompartment = ref(nc._id);
  v.attributeCompartment = ref(v.subViews[1]._id);
  v.operationCompartment = ref(v.subViews[2]._id);
  v.receptionCompartment = ref(v.subViews[3]._id);
  v.templateParameterCompartment = ref(v.subViews[4]._id);
  v.extensionPointCompartment = ref(epComp._id);
  return v;
}

function subjectView(diagramId, modelId, x, y, w, h) {
  const v = {
    _type: "UMLUseCaseSubjectView",
    _id: uid(),
    _parent: ref(diagramId),
    model: ref(modelId),
    subViews: [],
    containedViews: [],
    font: "Arial;13;0",
    parentStyle: false,
    showShadow: false,
    left: x,
    top: y,
    width: w,
    height: h
  };
  const nc = nameCompartment(v._id, modelId, x + 8, y + 8, w - 16, data.systemName);
  v.subViews.push(nc);
  v.nameCompartment = ref(nc._id);
  return v;
}

function edgeLabel(parentId, modelId, o) {
  const l = {
    _type: "EdgeLabelView",
    _id: uid(),
    _parent: ref(parentId),
    model: ref(modelId),
    visible: o.visible === undefined ? false : o.visible,
    font: "Arial;13;0",
    parentStyle: false,
    left: o.left,
    top: o.top,
    width: o.width || 0,
    height: 13,
    alpha: o.alpha === undefined ? 1.5707963267948966 : o.alpha,
    distance: o.distance === undefined ? 15 : o.distance,
    hostEdge: ref(parentId),
    edgePosition: o.edgePosition || 1
  };
  if (o.text !== undefined) l.text = o.text;
  if (o.modelId) l.model = ref(o.modelId);
  return l;
}

function midpoint(points) {
  const pts = points.split(";").map((p) => p.split(":").map(Number));
  const p1 = pts[0];
  const p2 = pts[pts.length - 1];
  return { x: (p1[0] + p2[0]) / 2, y: (p1[1] + p2[1]) / 2 };
}

function pointAlong(points, t) {
  const pts = points.split(";").map((p) => p.split(":").map(Number));
  const p1 = pts[0];
  const p2 = pts[pts.length - 1];
  return {
    x: p1[0] + (p2[0] - p1[0]) * t,
    y: p1[1] + (p2[1] - p1[1]) * t
  };
}

function edgeView(diagramId, type, modelId, tail, head, points, labelText) {
  const mid = midpoint(points);
  const v = {
    _type: type,
    _id: uid(),
    _parent: ref(diagramId),
    model: ref(modelId),
    subViews: [],
    font: "Arial;13;0",
    parentStyle: false,
    head: ref(head._id),
    tail: ref(tail._id),
    lineStyle: 1,
    points,
    showVisibility: true
  };
  const nl = edgeLabel(v._id, modelId, {
    left: mid.x,
    top: mid.y,
    visible: false
  });
  const sl = edgeLabel(v._id, modelId, {
    left: mid.x - 25,
    top: mid.y - 14,
    width: 70,
    visible: Boolean(labelText),
    text: labelText || "",
    alpha: -1.08,
    distance: 36,
    edgePosition: 1
  });
  const pl = edgeLabel(v._id, modelId, {
    left: mid.x,
    top: mid.y + 14,
    visible: false,
    alpha: -1.5707963267948966
  });
  v.subViews.push(nl, sl, pl);
  v.nameLabel = ref(nl._id);
  v.stereotypeLabel = ref(sl._id);
  v.propertyLabel = ref(pl._id);
  return v;
}

function generalizationView(diagramId, modelId, tail, head, points) {
  const v = edgeView(diagramId, "UMLGeneralizationView", modelId, tail, head, points, "");
  v.stereotypeLabel && (v.subViews[1].visible = false);
  return v;
}

function associationView(diagramId, assoc, tail, head, points) {
  const mid = midpoint(points);
  const v = {
    _type: "UMLAssociationView",
    _id: uid(),
    _parent: ref(diagramId),
    model: ref(assoc._model._id),
    subViews: [],
    font: "Arial;13;0",
    parentStyle: false,
    head: ref(head._id),
    tail: ref(tail._id),
    lineStyle: 1,
    points,
    showVisibility: true
  };
  const mk = (modelId, o) =>
    edgeLabel(v._id, modelId, Object.assign({ modelId }, o));
  const nameL = mk(assoc._model._id, { left: mid.x, top: mid.y, visible: false });
  const sterL = mk(assoc._model._id, {
    left: mid.x,
    top: mid.y + 15,
    visible: false,
    distance: 30
  });
  const propL = mk(assoc._model._id, {
    left: mid.x,
    top: mid.y - 15,
    visible: false,
    alpha: -1.5707963267948966
  });
  v.subViews.push(nameL, sterL, propL);

  const tailLabels = [];
  const headLabels = [];
  const conf = [
    { alpha: 0.5235987755982988, distance: 30 },
    { alpha: 0.7853981633974483, distance: 40 },
    { alpha: -0.5235987755982988, distance: 25 }
  ];
  conf.forEach((c) => {
    const l = mk(assoc._end1, {
      left: mid.x - 12,
      top: mid.y,
      visible: false,
      alpha: c.alpha,
      distance: c.distance,
      edgePosition: 2
    });
    v.subViews.push(l);
    tailLabels.push(l);
  });
  conf.forEach((c) => {
    const l = mk(assoc._end2, {
      left: mid.x + 12,
      top: mid.y,
      visible: false,
      alpha: -c.alpha,
      distance: c.distance,
      edgePosition: 2
    });
    v.subViews.push(l);
    headLabels.push(l);
  });
  const q1 = {
    _type: "UMLQualifierCompartmentView",
    _id: uid(),
    _parent: ref(v._id),
    model: ref(assoc._end1),
    visible: false,
    font: "Arial;13;0",
    parentStyle: true,
    left: tail.left + 5,
    top: tail.top + 5,
    width: 10,
    height: 10
  };
  const q2 = Object.assign({}, q1, {
    _id: uid(),
    model: ref(assoc._end2),
    left: head.left + 5,
    top: head.top + 5
  });
  v.subViews.push(q1, q2);
  v.showEndOrder = "hide";
  v.nameLabel = ref(nameL._id);
  v.stereotypeLabel = ref(sterL._id);
  v.propertyLabel = ref(propL._id);
  v.tailRoleNameLabel = ref(tailLabels[0]._id);
  v.tailPropertyLabel = ref(tailLabels[1]._id);
  v.tailMultiplicityLabel = ref(tailLabels[2]._id);
  v.headRoleNameLabel = ref(headLabels[0]._id);
  v.headPropertyLabel = ref(headLabels[1]._id);
  v.headMultiplicityLabel = ref(headLabels[2]._id);
  v.tailQualifiersCompartment = ref(q1._id);
  v.headQualifiersCompartment = ref(q2._id);
  return v;
}

function noteView(diagramId, text, x, y, w = 320, h = 50) {
  return {
    _type: "UMLNoteView",
    _id: uid(),
    _parent: ref(diagramId),
    font: "Arial;13;0",
    parentStyle: false,
    left: x,
    top: y,
    width: w,
    height: h,
    text
  };
}

function noteLinkView(diagramId, note, edge, points) {
  return {
    _type: "UMLNoteLinkView",
    _id: uid(),
    _parent: ref(diagramId),
    font: "Arial;13;0",
    parentStyle: false,
    head: ref(edge._id),
    tail: ref(note._id),
    lineStyle: 1,
    points
  };
}

function pointsBetween(a, b) {
  const ac = { x: a.left + a.width / 2, y: a.top + a.height / 2 };
  const bc = { x: b.left + b.width / 2, y: b.top + b.height / 2 };
  let sx, sy, ex, ey;
  if (Math.abs(bc.x - ac.x) >= Math.abs(bc.y - ac.y)) {
    sx = bc.x > ac.x ? a.left + a.width : a.left;
    ex = bc.x > ac.x ? b.left : b.left + b.width;
    sy = ac.y;
    ey = bc.y;
  } else {
    sx = ac.x;
    ex = bc.x;
    sy = bc.y > ac.y ? a.top + a.height : a.top;
    ey = bc.y > ac.y ? b.top : b.top + b.height;
  }
  return `${Math.round(sx)}:${Math.round(sy)};${Math.round(ex)}:${Math.round(ey)}`;
}

/* ---------- diagrams ---------- */
const diagrams = [];

function newDiagram(name, isDefault) {
  const d = {
    _type: "UMLUseCaseDiagram",
    _id: uid(),
    _parent: ref(model._id),
    name,
    ownedViews: []
  };
  if (isDefault) d.defaultDiagram = true;
  diagrams.push(d);
  model.ownedElements.push(d);
  return d;
}

/* ===== main diagram ===== */
const main = newDiagram("UseCaseDiagram 1 уровень", true);
const mainViews = {};

const mainSubject = subjectView(main._id, subject._id, 240, 110, 1030, 700);
main.ownedViews.push(mainSubject);

const actorPos = {
  passenger: [10, 140],
  registered: [10, 310],
  employee: [10, 500],
  payment: [1320, 140],
  schedule: [1320, 490]
};
data.actors.forEach((a) => {
  const p = actorPos[a.key];
  const v = actorView(main._id, actorModel[a.key]._id, a.name, p[0], p[1]);
  main.ownedViews.push(v);
  mainViews[a.key] = v;
});

const topPos = {
  uc1: [300, 170],
  uc2: [770, 170],
  uc3: [300, 350],
  uc4: [770, 350],
  uc5: [300, 530],
  uc6: [770, 530],
  uc7: [300, 710],
  uc8: [770, 710],
  uc9: [770, 245]
};
data.ucs.forEach((top) => {
  const p = topPos[top.key];
  const v = useCaseView(
    main._id,
    ucModel[top.key].model._id,
    top.name,
    p[0],
    p[1],
    top.key === "uc5" ? [] : ucModel[top.key].eps
  );
  v.containerView = ref(mainSubject._id);
  if (top.key === "uc5") {
    const epComp = v.subViews.find(
      (sv) => sv._type === "UMLExtensionPointCompartmentView"
    );
    if (epComp) epComp.visible = false;
  }
  main.ownedViews.push(v);
  mainViews[top.key] = v;
  mainSubject.containedViews.push(ref(v._id));
});

// associations
const mainAssocCustomPoints = {
  "registered->uc4": "230:350;275:350;275:225;810:225;810:350",
  "employee->uc8": "230:540;230:640;660:640;660:727;770:727"
};
data.associations.forEach((a) => {
  const tail = mainViews[a.actor];
  const head = mainViews[a.uc];
  const custom = mainAssocCustomPoints[`${a.actor}->${a.uc}`];
  const pts = custom || pointsBetween(tail, head);
  main.ownedViews.push(associationView(main._id, a, tail, head, pts));
});

// generalization between actors
const genView = generalizationView(
  main._id,
  genModel._id,
  mainViews[data.generalization.child],
  mainViews[data.generalization.parent],
  "120:310;120:220"
);
main.ownedViews.push(genView);

// top-level include / extend
const mainRelViews = {};
relations
  .filter((r) => r.level === 1)
  .forEach((r) => {
    const tail = mainViews[r.from];
    const head = mainViews[r.to];
    const type = r.kind === "include" ? "UMLIncludeView" : "UMLExtendView";
    const label = r.kind === "include" ? "«include»" : "«extend»";
    const pts = pointsBetween(tail, head);
    const v = edgeView(main._id, type, r.model._id, tail, head, pts, label);
    main.ownedViews.push(v);
    mainRelViews[`${r.kind}:${r.from}->${r.to}`] = v;
  });

// note for top-level extend
relations
  .filter((r) => r.level === 1 && r.kind === "extend")
  .forEach((r) => {
    const v = mainRelViews[`extend:${r.from}->${r.to}`];
    const note = noteView(
      main._id,
      noteText(r.condition, r.epName),
      430,
      252,
      330,
      55
    );
    main.ownedViews.push(note);
    const p = pointAlong(v.points, 0.9);
    main.ownedViews.push(
      noteLinkView(
        main._id,
        note,
        v,
        `${Math.round(note.left + note.width / 2)}:${note.top + note.height};${Math.round(p.x)}:${Math.round(p.y)}`
      )
    );
  });

/* ===== level-2 diagrams ===== */
data.ucs.forEach((top) => {
  const d = newDiagram(`UseCaseDiagram 2 уровень ${top.name}`);
  const views = {};

  const root = useCaseView(
    d._id,
    ucModel[top.key].model._id,
    top.name,
    560,
    40,
    ucModel[top.key].eps
  );
  d.ownedViews.push(root);
  views[top.key] = root;

  const includes = top.subs.filter((s) => s.kind === "include");
  const extendsList = top.subs.filter((s) => s.kind === "extend");

  const incPos = {};
  const extPos = {};

  if (!extendsList.length) {
    includes.forEach((s, i) => {
      incPos[s.key] = [120 + (i % 2) * 600, 220 + Math.floor(i / 2) * 145];
    });
  } else {
    // Bases of extend relations go into the right column so extend arrows stay short
    const baseKeys = new Set(extendsList.map((s) => s.base));
    const leftIncludes = includes.filter((s) => !baseKeys.has(s.key));
    const rightIncludes = includes.filter((s) => baseKeys.has(s.key));
    leftIncludes.forEach((s, i) => {
      incPos[s.key] = [120, 220 + i * 145];
    });
    rightIncludes.forEach((s, i) => {
      incPos[s.key] = [720, 220 + i * 145];
    });
  }

  const groupByBase = new Map();
  extendsList.forEach((s) => {
    if (!groupByBase.has(s.base)) groupByBase.set(s.base, []);
    groupByBase.get(s.base).push(s);
  });
  const occupied = [];
  groupByBase.forEach((group, baseKey) => {
    const baseTop = baseKey === top.key ? 220 : incPos[baseKey][1];
    let ys = group.map((_, j) => baseTop + j * 145);
    while (ys.some((y) => occupied.some((o) => Math.abs(o - y) < 145))) {
      ys = ys.map((y) => y + 145);
    }
    occupied.push(...ys);
    group.forEach((s, j) => {
      extPos[s.key] = [1240, ys[j]];
    });
  });

  top.subs.forEach((s) => {
    const p = s.kind === "include" ? incPos[s.key] : extPos[s.key];
    const v = useCaseView(
      d._id,
      ucModel[s.key].model._id,
      s.name,
      p[0],
      p[1],
      ucModel[s.key].eps
    );
    d.ownedViews.push(v);
    views[s.key] = v;
  });

  // include/extend views
  const relViewByKey = {};
  relations
    .filter((r) => r.level === 2 && r.topKey === top.key)
    .forEach((r) => {
      const tail = views[r.from];
      const head = views[r.to];
      if (!tail || !head) return;
      const type = r.kind === "include" ? "UMLIncludeView" : "UMLExtendView";
      const label = r.kind === "include" ? "«include»" : "«extend»";
      const pts = pointsBetween(tail, head);
      const v = edgeView(d._id, type, r.model._id, tail, head, pts, label);
      d.ownedViews.push(v);
      relViewByKey[`${r.kind}:${r.from}->${r.to}`] = v;
    });

  // notes for every extend
  relations
    .filter((r) => r.level === 2 && r.topKey === top.key && r.kind === "extend")
    .forEach((r) => {
      const edge = relViewByKey[`extend:${r.from}->${r.to}`];
      if (!edge) return;
      const src = views[r.from];
      const note = noteView(
        d._id,
        noteText(r.condition, r.epName),
        src.left - 50,
        src.top + src.height + 14,
        330,
        52
      );
      d.ownedViews.push(note);
      const p = pointAlong(edge.points, 0.25);
      d.ownedViews.push(
        noteLinkView(
          d._id,
          note,
          edge,
          `${note.left + 20}:${note.top};${Math.round(p.x)}:${Math.round(p.y)}`
        )
      );
    });
});

/* ---------- output ---------- */
const outDir = path.resolve(__dirname, "../../models");
const mdjPath = path.join(outDir, "use-case-staruml7.mdj");
fs.writeFileSync(mdjPath, JSON.stringify(project, null, "\t"), "utf8");

/* ---------- documentation data ---------- */
const docData = {
  projectName: data.projectName,
  systemName: data.systemName,
  generatedAt: "03.11.2026",
  actors: data.actors.map((a) => ({
    name: a.name,
    type: a.type,
    doc: a.doc,
    parentName: a.parent ? byActorKey[a.parent].name : null
  })),
  generalization: {
    child: byActorKey[data.generalization.child].name,
    parent: byActorKey[data.generalization.parent].name,
    doc: data.generalization.doc
  },
  associations: data.associations.map((a) => ({
    actor: byActorKey[a.actor].name,
    uc: ucName(a.uc),
    directed: a.directed,
    doc: a.doc
  })),
  topRelations: [],
  topUseCases: data.ucs.map((top) => {
    const subs = top.subs.map((s) => {
      const isInc = s.kind === "include";
      return {
        name: s.name,
        kind: s.kind,
        baseName: isInc ? top.name : ucName(s.base),
        condition: isInc ? null : s.condition,
        epName: isInc ? null : s.epName,
        note: isInc ? null : noteText(s.condition, s.epName),
        doc: s.doc,
        relationDoc: isInc
          ? includeDoc(top.key, s.key, s.reason)
          : extendDoc(s.key, s.base, s.condition)
      };
    });
    return {
      key: top.key,
      name: top.name,
      actors: top.actors.map((k) => byActorKey[k].name),
      doc: top.doc,
      diagram: `UseCaseDiagram 2 уровень ${top.name}`,
      extensionPoints: ucModel[top.key].eps.map((e) => e.name),
      subs
    };
  }),
  diagrams: ["UseCaseDiagram 1 уровень", ...data.ucs.map((t) => `UseCaseDiagram 2 уровень ${t.name}`)],
  topIncludes: data.topIncludes.map((r) => ({
    from: ucName(r.from),
    to: ucName(r.to),
    doc: r.doc
  })),
  topExtends: data.topExtends.map((r) => ({
    from: ucName(r.from),
    to: ucName(r.to),
    condition: r.condition,
    epName: r.epName,
    note: noteText(r.condition, r.epName),
    doc: r.doc
  })),
  counts: {
    topUseCases: data.ucs.length,
    subUseCases: data.ucs.reduce((n, t) => n + t.subs.length, 0),
    includes:
      data.topIncludes.length +
      data.ucs.reduce((n, t) => n + t.subs.filter((s) => s.kind === "include").length, 0),
    extends:
      data.topExtends.length +
      data.ucs.reduce((n, t) => n + t.subs.filter((s) => s.kind === "extend").length, 0),
    associations: data.associations.length,
    actors: data.actors.length,
    diagrams: 1 + data.ucs.length
  }
};
fs.writeFileSync(
  path.join(__dirname, "domain.json"),
  JSON.stringify(docData, null, 2),
  "utf8"
);

/* ---------- validation ---------- */
const ids = new Map();
function collect(obj) {
  if (!obj || typeof obj !== "object") return;
  if (obj._type && obj._id) {
    if (ids.has(obj._id)) throw new Error("Duplicate id " + obj._id);
    ids.set(obj._id, obj._type);
  }
  for (const [k, v] of Object.entries(obj)) {
    if (k === "_parent") continue;
    if (Array.isArray(v)) v.forEach(collect);
    else if (v && typeof v === "object") collect(v);
  }
}
collect(project);
function checkRefs(obj, trail) {
  if (!obj || typeof obj !== "object") return;
  if (obj.$ref && !ids.has(obj.$ref)) {
    throw new Error("Unresolved ref " + obj.$ref + " at " + trail);
  }
  for (const [k, v] of Object.entries(obj)) {
    if (k === "_parent") continue;
    if (Array.isArray(v)) v.forEach((x, i) => checkRefs(x, trail + "." + k + "[" + i + "]"));
    else if (v && typeof v === "object") checkRefs(v, trail + "." + k);
  }
}
checkRefs(project, "project");

console.log("OK");
console.log("elements:", ids.size);
console.log("diagrams:", diagrams.length);
console.log("views main:", main.ownedViews.length);
console.log("file:", mdjPath);
console.log("counts:", docData.counts);
