const H = globalThis, Q = H.ShadowRoot && (H.ShadyCSS === void 0 || H.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, Z = /* @__PURE__ */ Symbol(), re = /* @__PURE__ */ new WeakMap();
let Se = class {
  constructor(e, t, i) {
    if (this._$cssResult$ = !0, i !== Z) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = t;
  }
  get styleSheet() {
    let e = this.o;
    const t = this.t;
    if (Q && e === void 0) {
      const i = t !== void 0 && t.length === 1;
      i && (e = re.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && re.set(t, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
};
const Fe = (l) => new Se(typeof l == "string" ? l : l + "", void 0, Z), ee = (l, ...e) => {
  const t = l.length === 1 ? l[0] : e.reduce((i, s, a) => i + ((r) => {
    if (r._$cssResult$ === !0) return r.cssText;
    if (typeof r == "number") return r;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + r + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(s) + l[a + 1], l[0]);
  return new Se(t, l, Z);
}, Le = (l, e) => {
  if (Q) l.adoptedStyleSheets = e.map((t) => t instanceof CSSStyleSheet ? t : t.styleSheet);
  else for (const t of e) {
    const i = document.createElement("style"), s = H.litNonce;
    s !== void 0 && i.setAttribute("nonce", s), i.textContent = t.cssText, l.appendChild(i);
  }
}, oe = Q ? (l) => l : (l) => l instanceof CSSStyleSheet ? ((e) => {
  let t = "";
  for (const i of e.cssRules) t += i.cssText;
  return Fe(t);
})(l) : l;
const { is: Ne, defineProperty: ze, getOwnPropertyDescriptor: Oe, getOwnPropertyNames: De, getOwnPropertySymbols: Me, getPrototypeOf: Ue } = Object, B = globalThis, ne = B.trustedTypes, Ie = ne ? ne.emptyScript : "", qe = B.reactiveElementPolyfillSupport, z = (l, e) => l, X = { toAttribute(l, e) {
  switch (e) {
    case Boolean:
      l = l ? Ie : null;
      break;
    case Object:
    case Array:
      l = l == null ? l : JSON.stringify(l);
  }
  return l;
}, fromAttribute(l, e) {
  let t = l;
  switch (e) {
    case Boolean:
      t = l !== null;
      break;
    case Number:
      t = l === null ? null : Number(l);
      break;
    case Object:
    case Array:
      try {
        t = JSON.parse(l);
      } catch {
        t = null;
      }
  }
  return t;
} }, Ee = (l, e) => !Ne(l, e), le = { attribute: !0, type: String, converter: X, reflect: !1, useDefault: !1, hasChanged: Ee };
Symbol.metadata ??= /* @__PURE__ */ Symbol("metadata"), B.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
let C = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, t = le) {
    if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
      const i = /* @__PURE__ */ Symbol(), s = this.getPropertyDescriptor(e, i, t);
      s !== void 0 && ze(this.prototype, e, s);
    }
  }
  static getPropertyDescriptor(e, t, i) {
    const { get: s, set: a } = Oe(this.prototype, e) ?? { get() {
      return this[t];
    }, set(r) {
      this[t] = r;
    } };
    return { get: s, set(r) {
      const h = s?.call(this);
      a?.call(this, r), this.requestUpdate(e, h, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? le;
  }
  static _$Ei() {
    if (this.hasOwnProperty(z("elementProperties"))) return;
    const e = Ue(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(z("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(z("properties"))) {
      const t = this.properties, i = [...De(t), ...Me(t)];
      for (const s of i) this.createProperty(s, t[s]);
    }
    const e = this[Symbol.metadata];
    if (e !== null) {
      const t = litPropertyMetadata.get(e);
      if (t !== void 0) for (const [i, s] of t) this.elementProperties.set(i, s);
    }
    this._$Eh = /* @__PURE__ */ new Map();
    for (const [t, i] of this.elementProperties) {
      const s = this._$Eu(t, i);
      s !== void 0 && this._$Eh.set(s, t);
    }
    this.elementStyles = this.finalizeStyles(this.styles);
  }
  static finalizeStyles(e) {
    const t = [];
    if (Array.isArray(e)) {
      const i = new Set(e.flat(1 / 0).reverse());
      for (const s of i) t.unshift(oe(s));
    } else e !== void 0 && t.push(oe(e));
    return t;
  }
  static _$Eu(e, t) {
    const i = t.attribute;
    return i === !1 ? void 0 : typeof i == "string" ? i : typeof e == "string" ? e.toLowerCase() : void 0;
  }
  constructor() {
    super(), this._$Ep = void 0, this.isUpdatePending = !1, this.hasUpdated = !1, this._$Em = null, this._$Ev();
  }
  _$Ev() {
    this._$ES = new Promise((e) => this.enableUpdating = e), this._$AL = /* @__PURE__ */ new Map(), this._$E_(), this.requestUpdate(), this.constructor.l?.forEach((e) => e(this));
  }
  addController(e) {
    (this._$EO ??= /* @__PURE__ */ new Set()).add(e), this.renderRoot !== void 0 && this.isConnected && e.hostConnected?.();
  }
  removeController(e) {
    this._$EO?.delete(e);
  }
  _$E_() {
    const e = /* @__PURE__ */ new Map(), t = this.constructor.elementProperties;
    for (const i of t.keys()) this.hasOwnProperty(i) && (e.set(i, this[i]), delete this[i]);
    e.size > 0 && (this._$Ep = e);
  }
  createRenderRoot() {
    const e = this.shadowRoot ?? this.attachShadow(this.constructor.shadowRootOptions);
    return Le(e, this.constructor.elementStyles), e;
  }
  connectedCallback() {
    this.renderRoot ??= this.createRenderRoot(), this.enableUpdating(!0), this._$EO?.forEach((e) => e.hostConnected?.());
  }
  enableUpdating(e) {
  }
  disconnectedCallback() {
    this._$EO?.forEach((e) => e.hostDisconnected?.());
  }
  attributeChangedCallback(e, t, i) {
    this._$AK(e, i);
  }
  _$ET(e, t) {
    const i = this.constructor.elementProperties.get(e), s = this.constructor._$Eu(e, i);
    if (s !== void 0 && i.reflect === !0) {
      const a = (i.converter?.toAttribute !== void 0 ? i.converter : X).toAttribute(t, i.type);
      this._$Em = e, a == null ? this.removeAttribute(s) : this.setAttribute(s, a), this._$Em = null;
    }
  }
  _$AK(e, t) {
    const i = this.constructor, s = i._$Eh.get(e);
    if (s !== void 0 && this._$Em !== s) {
      const a = i.getPropertyOptions(s), r = typeof a.converter == "function" ? { fromAttribute: a.converter } : a.converter?.fromAttribute !== void 0 ? a.converter : X;
      this._$Em = s;
      const h = r.fromAttribute(t, a.type);
      this[s] = h ?? this._$Ej?.get(s) ?? h, this._$Em = null;
    }
  }
  requestUpdate(e, t, i, s = !1, a) {
    if (e !== void 0) {
      const r = this.constructor;
      if (s === !1 && (a = this[e]), i ??= r.getPropertyOptions(e), !((i.hasChanged ?? Ee)(a, t) || i.useDefault && i.reflect && a === this._$Ej?.get(e) && !this.hasAttribute(r._$Eu(e, i)))) return;
      this.C(e, t, i);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, t, { useDefault: i, reflect: s, wrapped: a }, r) {
    i && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, r ?? t ?? this[e]), a !== !0 || r !== void 0) || (this._$AL.has(e) || (this.hasUpdated || i || (t = void 0), this._$AL.set(e, t)), s === !0 && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
  }
  async _$EP() {
    this.isUpdatePending = !0;
    try {
      await this._$ES;
    } catch (t) {
      Promise.reject(t);
    }
    const e = this.scheduleUpdate();
    return e != null && await e, !this.isUpdatePending;
  }
  scheduleUpdate() {
    return this.performUpdate();
  }
  performUpdate() {
    if (!this.isUpdatePending) return;
    if (!this.hasUpdated) {
      if (this.renderRoot ??= this.createRenderRoot(), this._$Ep) {
        for (const [s, a] of this._$Ep) this[s] = a;
        this._$Ep = void 0;
      }
      const i = this.constructor.elementProperties;
      if (i.size > 0) for (const [s, a] of i) {
        const { wrapped: r } = a, h = this[s];
        r !== !0 || this._$AL.has(s) || h === void 0 || this.C(s, void 0, a, h);
      }
    }
    let e = !1;
    const t = this._$AL;
    try {
      e = this.shouldUpdate(t), e ? (this.willUpdate(t), this._$EO?.forEach((i) => i.hostUpdate?.()), this.update(t)) : this._$EM();
    } catch (i) {
      throw e = !1, this._$EM(), i;
    }
    e && this._$AE(t);
  }
  willUpdate(e) {
  }
  _$AE(e) {
    this._$EO?.forEach((t) => t.hostUpdated?.()), this.hasUpdated || (this.hasUpdated = !0, this.firstUpdated(e)), this.updated(e);
  }
  _$EM() {
    this._$AL = /* @__PURE__ */ new Map(), this.isUpdatePending = !1;
  }
  get updateComplete() {
    return this.getUpdateComplete();
  }
  getUpdateComplete() {
    return this._$ES;
  }
  shouldUpdate(e) {
    return !0;
  }
  update(e) {
    this._$Eq &&= this._$Eq.forEach((t) => this._$ET(t, this[t])), this._$EM();
  }
  updated(e) {
  }
  firstUpdated(e) {
  }
};
C.elementStyles = [], C.shadowRootOptions = { mode: "open" }, C[z("elementProperties")] = /* @__PURE__ */ new Map(), C[z("finalized")] = /* @__PURE__ */ new Map(), qe?.({ ReactiveElement: C }), (B.reactiveElementVersions ??= []).push("2.1.2");
const te = globalThis, ce = (l) => l, W = te.trustedTypes, de = W ? W.createPolicy("lit-html", { createHTML: (l) => l }) : void 0, Ce = "$lit$", k = `lit$${Math.random().toFixed(9).slice(2)}$`, Te = "?" + k, je = `<${Te}>`, E = document, O = () => E.createComment(""), D = (l) => l === null || typeof l != "object" && typeof l != "function", ie = Array.isArray, He = (l) => ie(l) || typeof l?.[Symbol.iterator] == "function", Y = `[ 	
\f\r]`, F = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, he = /-->/g, pe = />/g, A = RegExp(`>|${Y}(?:([^\\s"'>=/]+)(${Y}*=${Y}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`, "g"), ue = /'/g, _e = /"/g, Pe = /^(?:script|style|textarea|title)$/i, We = (l) => (e, ...t) => ({ _$litType$: l, strings: e, values: t }), n = We(1), P = /* @__PURE__ */ Symbol.for("lit-noChange"), c = /* @__PURE__ */ Symbol.for("lit-nothing"), fe = /* @__PURE__ */ new WeakMap(), S = E.createTreeWalker(E, 129);
function Re(l, e) {
  if (!ie(l) || !l.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return de !== void 0 ? de.createHTML(e) : e;
}
const Be = (l, e) => {
  const t = l.length - 1, i = [];
  let s, a = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", r = F;
  for (let h = 0; h < t; h++) {
    const o = l[h];
    let d, p, u = -1, f = 0;
    for (; f < o.length && (r.lastIndex = f, p = r.exec(o), p !== null); ) f = r.lastIndex, r === F ? p[1] === "!--" ? r = he : p[1] !== void 0 ? r = pe : p[2] !== void 0 ? (Pe.test(p[2]) && (s = RegExp("</" + p[2], "g")), r = A) : p[3] !== void 0 && (r = A) : r === A ? p[0] === ">" ? (r = s ?? F, u = -1) : p[1] === void 0 ? u = -2 : (u = r.lastIndex - p[2].length, d = p[1], r = p[3] === void 0 ? A : p[3] === '"' ? _e : ue) : r === _e || r === ue ? r = A : r === he || r === pe ? r = F : (r = A, s = void 0);
    const y = r === A && l[h + 1].startsWith("/>") ? " " : "";
    a += r === F ? o + je : u >= 0 ? (i.push(d), o.slice(0, u) + Ce + o.slice(u) + k + y) : o + k + (u === -2 ? h : y);
  }
  return [Re(l, a + (l[t] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
};
class M {
  constructor({ strings: e, _$litType$: t }, i) {
    let s;
    this.parts = [];
    let a = 0, r = 0;
    const h = e.length - 1, o = this.parts, [d, p] = Be(e, t);
    if (this.el = M.createElement(d, i), S.currentNode = this.el.content, t === 2 || t === 3) {
      const u = this.el.content.firstChild;
      u.replaceWith(...u.childNodes);
    }
    for (; (s = S.nextNode()) !== null && o.length < h; ) {
      if (s.nodeType === 1) {
        if (s.hasAttributes()) for (const u of s.getAttributeNames()) if (u.endsWith(Ce)) {
          const f = p[r++], y = s.getAttribute(u).split(k), _ = /([.?@])?(.*)/.exec(f);
          o.push({ type: 1, index: a, name: _[2], strings: y, ctor: _[1] === "." ? Ke : _[1] === "?" ? Ve : _[1] === "@" ? Ye : G }), s.removeAttribute(u);
        } else u.startsWith(k) && (o.push({ type: 6, index: a }), s.removeAttribute(u));
        if (Pe.test(s.tagName)) {
          const u = s.textContent.split(k), f = u.length - 1;
          if (f > 0) {
            s.textContent = W ? W.emptyScript : "";
            for (let y = 0; y < f; y++) s.append(u[y], O()), S.nextNode(), o.push({ type: 2, index: ++a });
            s.append(u[f], O());
          }
        }
      } else if (s.nodeType === 8) if (s.data === Te) o.push({ type: 2, index: a });
      else {
        let u = -1;
        for (; (u = s.data.indexOf(k, u + 1)) !== -1; ) o.push({ type: 7, index: a }), u += k.length - 1;
      }
      a++;
    }
  }
  static createElement(e, t) {
    const i = E.createElement("template");
    return i.innerHTML = e, i;
  }
}
function R(l, e, t = l, i) {
  if (e === P) return e;
  let s = i !== void 0 ? t._$Co?.[i] : t._$Cl;
  const a = D(e) ? void 0 : e._$litDirective$;
  return s?.constructor !== a && (s?._$AO?.(!1), a === void 0 ? s = void 0 : (s = new a(l), s._$AT(l, t, i)), i !== void 0 ? (t._$Co ??= [])[i] = s : t._$Cl = s), s !== void 0 && (e = R(l, s._$AS(l, e.values), s, i)), e;
}
class Ge {
  constructor(e, t) {
    this._$AV = [], this._$AN = void 0, this._$AD = e, this._$AM = t;
  }
  get parentNode() {
    return this._$AM.parentNode;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  u(e) {
    const { el: { content: t }, parts: i } = this._$AD, s = (e?.creationScope ?? E).importNode(t, !0);
    S.currentNode = s;
    let a = S.nextNode(), r = 0, h = 0, o = i[0];
    for (; o !== void 0; ) {
      if (r === o.index) {
        let d;
        o.type === 2 ? d = new U(a, a.nextSibling, this, e) : o.type === 1 ? d = new o.ctor(a, o.name, o.strings, this, e) : o.type === 6 && (d = new Je(a, this, e)), this._$AV.push(d), o = i[++h];
      }
      r !== o?.index && (a = S.nextNode(), r++);
    }
    return S.currentNode = E, s;
  }
  p(e) {
    let t = 0;
    for (const i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, t), t += i.strings.length - 2) : i._$AI(e[t])), t++;
  }
}
class U {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(e, t, i, s) {
    this.type = 2, this._$AH = c, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = i, this.options = s, this._$Cv = s?.isConnected ?? !0;
  }
  get parentNode() {
    let e = this._$AA.parentNode;
    const t = this._$AM;
    return t !== void 0 && e?.nodeType === 11 && (e = t.parentNode), e;
  }
  get startNode() {
    return this._$AA;
  }
  get endNode() {
    return this._$AB;
  }
  _$AI(e, t = this) {
    e = R(this, e, t), D(e) ? e === c || e == null || e === "" ? (this._$AH !== c && this._$AR(), this._$AH = c) : e !== this._$AH && e !== P && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : He(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== c && D(this._$AH) ? this._$AA.nextSibling.data = e : this.T(E.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    const { values: t, _$litType$: i } = e, s = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = M.createElement(Re(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === s) this._$AH.p(t);
    else {
      const a = new Ge(s, this), r = a.u(this.options);
      a.p(t), this.T(r), this._$AH = a;
    }
  }
  _$AC(e) {
    let t = fe.get(e.strings);
    return t === void 0 && fe.set(e.strings, t = new M(e)), t;
  }
  k(e) {
    ie(this._$AH) || (this._$AH = [], this._$AR());
    const t = this._$AH;
    let i, s = 0;
    for (const a of e) s === t.length ? t.push(i = new U(this.O(O()), this.O(O()), this, this.options)) : i = t[s], i._$AI(a), s++;
    s < t.length && (this._$AR(i && i._$AB.nextSibling, s), t.length = s);
  }
  _$AR(e = this._$AA.nextSibling, t) {
    for (this._$AP?.(!1, !0, t); e !== this._$AB; ) {
      const i = ce(e).nextSibling;
      ce(e).remove(), e = i;
    }
  }
  setConnected(e) {
    this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
  }
}
class G {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, t, i, s, a) {
    this.type = 1, this._$AH = c, this._$AN = void 0, this.element = e, this.name = t, this._$AM = s, this.options = a, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = c;
  }
  _$AI(e, t = this, i, s) {
    const a = this.strings;
    let r = !1;
    if (a === void 0) e = R(this, e, t, 0), r = !D(e) || e !== this._$AH && e !== P, r && (this._$AH = e);
    else {
      const h = e;
      let o, d;
      for (e = a[0], o = 0; o < a.length - 1; o++) d = R(this, h[i + o], t, o), d === P && (d = this._$AH[o]), r ||= !D(d) || d !== this._$AH[o], d === c ? e = c : e !== c && (e += (d ?? "") + a[o + 1]), this._$AH[o] = d;
    }
    r && !s && this.j(e);
  }
  j(e) {
    e === c ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}
class Ke extends G {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === c ? void 0 : e;
  }
}
class Ve extends G {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== c);
  }
}
class Ye extends G {
  constructor(e, t, i, s, a) {
    super(e, t, i, s, a), this.type = 5;
  }
  _$AI(e, t = this) {
    if ((e = R(this, e, t, 0) ?? c) === P) return;
    const i = this._$AH, s = e === c && i !== c || e.capture !== i.capture || e.once !== i.once || e.passive !== i.passive, a = e !== c && (i === c || s);
    s && this.element.removeEventListener(this.name, this, i), a && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
  }
}
class Je {
  constructor(e, t, i) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = i;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    R(this, e);
  }
}
const Xe = te.litHtmlPolyfillSupport;
Xe?.(M, U), (te.litHtmlVersions ??= []).push("3.3.3");
const Qe = (l, e, t) => {
  const i = t?.renderBefore ?? e;
  let s = i._$litPart$;
  if (s === void 0) {
    const a = t?.renderBefore ?? null;
    i._$litPart$ = s = new U(e.insertBefore(O(), a), a, void 0, t ?? {});
  }
  return s._$AI(l), s;
};
const se = globalThis;
class T extends C {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    const e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    const t = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = Qe(t, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return P;
  }
}
T._$litElement$ = !0, T.finalized = !0, se.litElementHydrateSupport?.({ LitElement: T });
const Ze = se.litElementPolyfillSupport;
Ze?.({ LitElement: T });
(se.litElementVersions ??= []).push("4.2.2");
function w(l) {
  const e = l.replaceAll("_", " ").trim();
  return e ? e.charAt(0).toUpperCase() + e.slice(1) : l;
}
const et = {
  // Display names only: the stored keys stay, so existing policies need no migration.
  claude_chat: "Chat",
  claude_code: "Developer",
  log_agent: "Read only"
};
function m(l) {
  return et[l] ?? w(l);
}
function g(l) {
  if (typeof l == "string") return l;
  if (l !== null && typeof l == "object") {
    const e = l.message;
    if (typeof e == "string" && e) return e;
    const t = l.code;
    if (typeof t == "string" && t) return t.replaceAll("_", " ");
  }
  return "Something went wrong. Try again.";
}
const tt = {
  automation: "mdi:robot",
  binary_sensor: "mdi:checkbox-marked-circle-outline",
  button: "mdi:gesture-tap-button",
  camera: "mdi:cctv",
  climate: "mdi:thermostat",
  cover: "mdi:window-shutter",
  device_tracker: "mdi:map-marker",
  event: "mdi:calendar-star",
  fan: "mdi:fan",
  humidifier: "mdi:air-humidifier",
  input_boolean: "mdi:toggle-switch",
  input_number: "mdi:ray-vertex",
  input_select: "mdi:format-list-bulleted",
  light: "mdi:lightbulb",
  lock: "mdi:lock",
  media_player: "mdi:cast",
  number: "mdi:ray-vertex",
  person: "mdi:account",
  scene: "mdi:palette",
  script: "mdi:script-text",
  select: "mdi:format-list-bulleted",
  sensor: "mdi:gauge",
  switch: "mdi:toggle-switch",
  update: "mdi:package-up",
  vacuum: "mdi:robot-vacuum",
  weather: "mdi:weather-partly-cloudy"
};
function it(l) {
  return tt[l] ?? "mdi:shape-outline";
}
const st = ee`
  :host {
    color: var(--primary-text-color);
  }
  *,
  *::before,
  *::after {
    box-sizing: border-box;
  }
  .stack {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  ha-card {
    overflow: hidden;
  }
  .card-head {
    align-items: center;
    border-bottom: 1px solid var(--divider-color);
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    justify-content: space-between;
    padding: 16px 20px;
  }
  .card-title {
    font-size: 16px;
    font-weight: 500;
    line-height: 1.35;
    margin: 0;
  }
  .card-subtitle {
    color: var(--secondary-text-color);
    font-size: 13px;
    line-height: 1.4;
    margin: 2px 0 0;
  }
  .card-body {
    padding: 4px 20px;
  }
  .card-body.padded {
    padding: 16px 20px;
  }
  .secondary {
    color: var(--secondary-text-color);
    font-size: 12.5px;
  }
  .badge {
    background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
    border-radius: 999px;
    color: var(--secondary-text-color);
    display: inline-flex;
    font-size: 11px;
    font-weight: 500;
    line-height: 18px;
    padding: 0 8px;
    white-space: nowrap;
  }
  .badge.allow {
    background: color-mix(in srgb, var(--success-color, #43a047) 12%, transparent);
    color: var(--success-color, #43a047);
  }
  .badge.deny {
    background: color-mix(in srgb, var(--error-color, #db4437) 12%, transparent);
    color: var(--error-color, #db4437);
  }
  .badge.ask {
    background: color-mix(in srgb, var(--warning-color, #ff9800) 14%, transparent);
    color: var(--warning-color, #ff9800);
  }
  .empty {
    align-items: center;
    color: var(--secondary-text-color);
    display: flex;
    flex-direction: column;
    gap: 6px;
    padding: 36px 16px;
    text-align: center;
  }
  .empty ha-icon {
    --mdc-icon-size: 34px;
    opacity: 0.7;
  }
  .empty-title {
    color: var(--primary-text-color);
    font-size: 14px;
    font-weight: 500;
  }
  .empty-text {
    font-size: 13px;
    line-height: 1.45;
    max-width: 420px;
  }
`, j = [
  { kind: "labels", title: "Labels", icon: "mdi:label-outline" },
  { kind: "areas", title: "Areas", icon: "mdi:texture-box" },
  { kind: "floors", title: "Floors", icon: "mdi:home-floor-1" },
  { kind: "integrations", title: "Integrations", icon: "mdi:puzzle-outline" },
  { kind: "domains", title: "Domains", icon: "mdi:shape-outline" },
  { kind: "entity_ids", title: "Entities", icon: "mdi:format-list-bulleted" }
], J = {
  labels: "Label",
  areas: "Area",
  floors: "Floor",
  integrations: "Integration",
  domains: "Domain",
  entity_ids: "Entity"
}, at = { read: ["allow", "deny"], control: ["allow", "ask", "deny"] }, me = { allow: "Allow", ask: "Ask first", deny: "Deny" }, rt = {
  read: {
    allow: "Agents can see these entities, their state and history.",
    ask: "",
    deny: "Hidden even if an allow rule matches."
  },
  control: {
    allow: "Agents can switch these directly.",
    ask: "Agents must get your approval on your phone first.",
    deny: "Never switched, even if an allow or ask rule matches."
  }
}, L = {
  ai_read: "AI read",
  ai_control: "AI control",
  ai_ask: "AI ask",
  ai_never: "AI never"
}, ot = {
  ai_read: "mdi:eye-outline",
  ai_control: "mdi:gesture-tap",
  ai_ask: "mdi:cellphone-check",
  ai_never: "mdi:cancel"
}, nt = { allow: 0, ask: 1, read: 2, hidden: 3 }, lt = { allow: "Switch", ask: "Ask to switch", read: "See only", hidden: "Hidden" }, ge = {
  unlabelled: "Not labelled",
  denied_domain: "Always denied domain",
  never_label: "Labelled AI never",
  profile_rule: "Denied by a rule",
  mcpguard: "MCP Guard itself",
  ha_hidden: "Hidden or disabled in Home Assistant"
}, ct = /* @__PURE__ */ new Set(["get_logs"]), dt = /^[a-z][a-z0-9_]{0,31}$/, ht = 150;
function x(l) {
  return JSON.parse(JSON.stringify(l));
}
function ve(l, e) {
  return JSON.stringify(l) === JSON.stringify(e);
}
function pt(l) {
  const e = l.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
  return /^[a-z]/.test(e) ? e.slice(0, 32) : `p_${e}`.slice(0, 32);
}
function N(l, e, t = []) {
  const i = l.profiles[e];
  if (!i || t.includes(e)) return {};
  if (!i.inherit) return i;
  const s = N(l, i.inherit, [...t, e]), a = { ...s };
  for (const [r, h] of Object.entries(i))
    r !== "inherit" && (r === "read" || r === "control" ? a[r] = { ...s[r] ?? {}, ...h } : a[r] = h);
  return a;
}
class ut extends T {
  constructor() {
    super(), this._checkSeq = 0, this._entitiesSeq = 0, this._started = !1, this.narrow = !1, this.view = "profiles", this._checking = !1, this._saving = !1, this._unlocked = [], this._message = "", this._error = "", this._profile = "", this._entitiesLoading = !1, this._yaml = "", this._yamlDirty = !1, this._pickerKind = "labels", this._pickerSearch = "", this._pickerSelected = /* @__PURE__ */ new Set(), this._filters = { search: "", domain: "", area: "", floor: "", integration: "", access: "", ai: "", anytime: "" }, this._selected = [], this._bulkBusy = !1, this._showFilters = !1;
  }
  static {
    this.properties = {
      hass: { attribute: !1 },
      narrow: { type: Boolean },
      view: { type: String },
      _data: { state: !0 },
      _draft: { state: !0 },
      _check: { state: !0 },
      _checking: { state: !0 },
      _saving: { state: !0 },
      _unlocked: { state: !0 },
      _message: { state: !0 },
      _error: { state: !0 },
      _profile: { state: !0 },
      _entities: { state: !0 },
      _entitiesLoading: { state: !0 },
      _yaml: { state: !0 },
      _yamlDirty: { state: !0 },
      _picker: { state: !0 },
      _pickerKind: { state: !0 },
      _pickerSearch: { state: !0 },
      _pickerSelected: { state: !0 },
      _newProfile: { state: !0 },
      _filters: { state: !0 },
      _selected: { state: !0 },
      _showFilters: { state: !0 },
      _bulkBusy: { state: !0 }
    };
  }
  /** Called by the panel when the integration reloads or the user refreshes. */
  async reload() {
    if (this.hass) {
      try {
        const e = await this.hass.callWS({ type: "mcpguard/policy/get" }), t = this._draft !== void 0 && this._dirty;
        if (this._data = e, t || (this._draft = x(e.policy), this._check = void 0, this._yamlDirty || (this._yaml = e.yaml)), !this._profile || !this._draft?.profiles[this._profile]) {
          const i = Object.keys(this._draft?.profiles ?? {});
          this._profile = i.includes("claude_chat") ? "claude_chat" : i[0] ?? "";
        }
        this._entities = void 0, this.view === "entities" && this._loadEntities();
      } catch (e) {
        this._error = g(e);
      }
      await this._loadUnlocked();
    }
  }
  async _loadUnlocked() {
    if (this.hass)
      try {
        const e = await this.hass.callWS({ type: "mcpguard/connections/list" });
        this._unlocked = e.connections.filter((t) => t.unlocked_until !== null).map((t) => ({ id: t.id, name: t.client_name, until: t.unlocked_until }));
      } catch {
        this._unlocked = [];
      }
  }
  async _lockAll() {
    if (this.hass) {
      try {
        await this.hass.callWS({ type: "mcpguard/connections/lock" });
      } catch (e) {
        this._error = g(e);
      }
      await this._loadUnlocked();
    }
  }
  updated(e) {
    !this._started && this.hass && this._data === void 0 && (this._started = !0, this.reload()), e.has("view") && (e.get("view") === "config" && this.view !== "config" && this._yamlDirty && this._applyYaml(), this.view === "config" && !this._yamlDirty && this._syncYaml(), this.view === "entities" && this._loadEntities());
  }
  get _dirty() {
    return this._data !== void 0 && this._draft !== void 0 && !ve(this._draft, this._data.policy);
  }
  // ---- draft editing ---------------------------------------------------------------------
  _edit(e) {
    if (!this._draft) return;
    !this._dirty && !this._yamlDirty && this._loadUnlocked();
    const t = x(this._draft);
    e(t), this._draft = t, this._yamlDirty = !1, this._message = "", this._scheduleCheck();
  }
  _editProfile(e) {
    this._edit((t) => {
      const i = t.profiles[this._profile];
      i && e(i);
    });
  }
  _scheduleCheck() {
    this._checkTimer !== void 0 && window.clearTimeout(this._checkTimer), this._checkTimer = window.setTimeout(() => {
      this._checkTimer = void 0, this._runCheck(), this.view === "entities" && this._loadEntities();
    }, 450);
  }
  async _runCheck() {
    if (!this.hass || !this._draft) return;
    const e = ++this._checkSeq;
    this._checking = !0;
    try {
      const t = await this.hass.callWS({
        type: "mcpguard/policy/save",
        policy: this._draft,
        validate_only: !0
      });
      e === this._checkSeq && (this._check = t);
    } catch (t) {
      e === this._checkSeq && (this._check = { valid: !1, errors: [g(t)] });
    } finally {
      e === this._checkSeq && (this._checking = !1);
    }
  }
  _setRule(e, t, i) {
    this._editProfile((s) => {
      const a = { ...s[e] ?? {} };
      if (i === null) delete a[t];
      else {
        const r = {};
        for (const { kind: h } of j) {
          const o = [...new Set(i[h] ?? [])].sort();
          o.length && (r[h] = o);
        }
        a[t] = r;
      }
      Object.keys(a).length ? s[e] = a : delete s[e];
    });
  }
  _effectiveRule(e, t) {
    return this._draft ? N(this._draft, this._profile)[e]?.[t] ?? {} : {};
  }
  _ownsRule(e, t) {
    return this._draft?.profiles[this._profile]?.[e]?.[t] !== void 0;
  }
  _removeFromRule(e, t, i, s) {
    const a = x(this._effectiveRule(e, t));
    a[i] = (a[i] ?? []).filter((r) => r !== s), this._setRule(e, t, a);
  }
  // ---- saving ------------------------------------------------------------------------------
  async _save() {
    if (!this.hass || this._saving) return;
    this._saving = !0, this._error = "";
    const e = this._yamlDirty;
    try {
      const t = await this.hass.callWS(
        e ? { type: "mcpguard/policy/save", yaml: this._yaml } : { type: "mcpguard/policy/save", policy: this._draft }
      );
      if (this._check = t, !t.valid) {
        this._error = "Not saved. Fix the problems listed below.";
        return;
      }
      this._yamlDirty = !1, t.policy && (this._draft = x(t.policy)), this._data && t.policy && (this._data = { ...this._data, policy: x(t.policy), yaml: t.yaml ?? "" }), this._yaml = t.yaml ?? this._yaml, this._message = "Saved. MCP Guard reloaded with the new policy.", window.setTimeout(() => {
        this.reload();
      }, 1200);
    } catch (t) {
      this._error = g(t);
    } finally {
      this._saving = !1;
    }
  }
  _discard() {
    this._data && (this._draft = x(this._data.policy), this._yaml = this._data.yaml, this._yamlDirty = !1, this._check = void 0, this._error = "", this._draft.profiles[this._profile] || (this._profile = Object.keys(this._draft.profiles)[0] ?? ""), this.view === "entities" && this._loadEntities());
  }
  // ---- YAML ------------------------------------------------------------------------------
  async _syncYaml() {
    if (!this.hass || !this._data) return;
    if (!this._dirty) {
      this._yaml = this._data.yaml;
      return;
    }
    const e = await this.hass.callWS({
      type: "mcpguard/policy/save",
      policy: this._draft,
      validate_only: !0
    });
    e.yaml && !this._yamlDirty && (this._yaml = e.yaml), this._check = e;
  }
  /** Validate the YAML; if it is valid, it becomes the draft (so the builder shows it too). */
  async _applyYaml() {
    if (!this.hass) return !1;
    this._checking = !0;
    try {
      const e = await this.hass.callWS({
        type: "mcpguard/policy/save",
        yaml: this._yaml,
        validate_only: !0
      });
      return this._check = e, e.valid && e.policy ? (this._draft = x(e.policy), this._yamlDirty = !1, this._draft.profiles[this._profile] || (this._profile = Object.keys(this._draft.profiles)[0] ?? ""), !0) : !1;
    } catch (e) {
      return this._check = { valid: !1, errors: [g(e)] }, !1;
    } finally {
      this._checking = !1;
    }
  }
  _downloadYaml() {
    const e = URL.createObjectURL(new Blob([this._yaml], { type: "application/yaml" })), t = document.createElement("a");
    t.href = e, t.download = "mcpguard-policy.yaml", t.click(), window.setTimeout(() => URL.revokeObjectURL(e), 1e3);
  }
  // ---- entities ------------------------------------------------------------------------------
  async _loadEntities() {
    if (!this.hass || !this._profile || !this._draft) return;
    const e = `${this._profile}|${JSON.stringify(this._draft)}`;
    if (this._entities?.key === e) return;
    const t = ++this._entitiesSeq;
    this._entitiesLoading = !0;
    try {
      const i = { type: "mcpguard/policy/entities", profile: this._profile };
      this._dirty && (i.policy = this._draft);
      const s = await this.hass.callWS(i);
      if (t !== this._entitiesSeq) return;
      const a = (b) => s.columns.indexOf(b), [r, h, o, d, p, u, f, y, _, v] = [
        "entity_id",
        "name",
        "area",
        "integration",
        "read",
        "read_rule",
        "control",
        "control_rule",
        "ai",
        "anytime"
      ].map(a), $ = s.rows.map((b) => {
        const K = String(b[r]), V = b[o] ?? null, ae = V ? s.areas[V] : void 0, I = ae?.[1] ?? null, q = b[d] ?? null;
        return {
          entity_id: K,
          name: String(b[h] ?? K),
          domain: K.split(".")[0] ?? "",
          area_id: V,
          area: ae?.[0] ?? "",
          floor_id: I,
          floor: I ? s.floors[I] ?? I : "",
          platform: q,
          integration: q ? s.integrations[q] ?? q : "",
          read: String(b[p]),
          read_rule: b[u] ?? null,
          control: String(b[f]),
          control_rule: b[y] ?? null,
          ai: b[_] ?? [],
          anytime: v >= 0 && b[v] === !0
        };
      });
      this._entities = { key: e, rows: $, hidden: s.hidden };
    } catch (i) {
      t === this._entitiesSeq && (this._error = g(i));
    } finally {
      t === this._entitiesSeq && (this._entitiesLoading = !1);
    }
  }
  _filteredRows() {
    const e = this._entities?.rows ?? [], t = this._filters, i = (t.search ?? "").trim().toLowerCase();
    return e.filter((s) => !(i && !s.entity_id.includes(i) && !s.name.toLowerCase().includes(i) || t.domain && s.domain !== t.domain || t.area && s.area_id !== t.area || t.floor && s.floor_id !== t.floor || t.integration && s.platform !== t.integration || t.access === "read" && s.read === "deny" || t.access === "hidden" && s.read !== "deny" || t.access === "allow" && s.control !== "allow" || t.access === "ask" && s.control !== "ask" || t.anytime === "yes" && !s.anytime || t.anytime === "no" && s.anytime || t.ai === "none" && s.ai.length || t.ai && t.ai !== "none" && !s.ai.includes(t.ai)));
  }
  async _applyLabel(e, t) {
    if (!(!this.hass || !this._selected.length)) {
      this._bulkBusy = !0, this._error = "";
      try {
        const i = await this.hass.callWS({
          type: "mcpguard/labels/apply",
          entity_ids: this._selected,
          ...t === void 0 ? { role: e } : { anytime: t }
        }), s = t === void 0 ? `${e ? "labelled " : "have "}${e ? L[e] : "no AI label"}` : t ? "usable while locked (AI anytime)" : "no longer AI anytime";
        this._message = `${i.changed} ${i.changed === 1 ? "entity" : "entities"} now ${s}.` + (i.skipped ? ` ${i.skipped} skipped (no registry entry).` : "") + " Labels apply to every profile.", this._selected = [], this.shadowRoot?.querySelector("ha-data-table")?.clearSelection?.(), this._entities = void 0, await this.reload();
      } catch (i) {
        this._error = g(i);
      } finally {
        this._bulkBusy = !1;
      }
    }
  }
  // ---- naming helpers --------------------------------------------------------------------------
  _choiceLabel(e, t) {
    if (e === "entity_ids") {
      const i = this._entities?.rows.find((a) => a.entity_id === t), s = this.hass?.states?.[t];
      return i?.name ?? s?.attributes.friendly_name ?? t;
    }
    return e === "domains" ? w(t) : this._data?.choices[e]?.find((i) => i.value === t)?.label ?? t;
  }
  _choiceCount(e, t) {
    if (e !== "entity_ids")
      return this._data?.choices[e]?.find((i) => i.value === t)?.count;
  }
  _ruleText(e) {
    if (!e) return "";
    if (ge[e]) return ge[e];
    if (e === "read_denied") return "Not visible (read is denied)";
    if (e === "no_ask_tier") return "Ask, but this profile has no approval prompts";
    if (e === "default") return "Not labelled";
    if (e === "invariant") return "Always denied";
    const [t, ...i] = e.split(":"), s = i.join(":"), a = { label: "labels", area: "areas", floor: "floors", integration: "integrations", domain: "domains", entity: "entity_ids" }[t ?? ""];
    return a ? `${J[a]}: ${this._choiceLabel(a, s)}` : w(e);
  }
  // ---- render: shared -----------------------------------------------------------------------
  _renderNotices() {
    const e = this._check && !this._check.valid ? this._check.errors ?? [] : [];
    return n`
      ${this._error ? n`<ha-alert alert-type="error" class="notice">${this._error}</ha-alert>` : c}
      ${e.length ? n`<ha-alert alert-type="warning" class="notice" title="This policy cannot be saved yet">
            <ul class="errors">
              ${e.map((t) => n`<li>${t}</li>`)}
            </ul>
          </ha-alert>` : c}
      ${this._message ? n`<ha-alert alert-type="success" class="notice">${this._message}</ha-alert>` : c}
      ${this._data && !this._data.valid ? n`<ha-alert alert-type="error" class="notice" title="The saved policy is invalid, so every agent call is denied">
            ${this._data.error ?? ""}
          </ha-alert>` : c}
    `;
  }
  _renderSaveBar() {
    if (!(this._dirty || this._yamlDirty)) return c;
    const t = this._check !== void 0 && !this._check.valid, i = Date.now() / 1e3, s = this._unlocked.filter((r) => r.until > i), a = (r) => new Date(r * 1e3).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    return n`
      <div class="save-bar" role="region" aria-label="Unsaved changes">
        <ha-icon icon="mdi:pencil-circle-outline"></ha-icon>
        <div class="save-text">
          <strong>Unsaved changes</strong>
          <span class="secondary">
            ${this._checking ? "Checking…" : t ? "Fix the problems above before saving." : this._yamlDirty ? "Edited as YAML." : "Agents keep the old policy until you save. Saving reloads MCP Guard; pending connection requests are cleared."}
          </span>
          ${s.length ? n`<span class="secondary">
                ${s.map((r) => `${r.name} until ${a(r.until)}`).join(", ")}
                ${s.length === 1 ? "stays" : "stay"} unlocked under the new policy.
                <a
                  href="#"
                  @click=${(r) => {
      r.preventDefault(), this._lockAll();
    }}
                  >Lock all</a
                >
              </span>` : c}
        </div>
        <ha-button appearance="plain" ?disabled=${this._saving} @click=${this._discard}>Discard</ha-button>
        <ha-button appearance="accent" ?disabled=${this._saving || t || this._checking} @click=${() => {
      this._save();
    }}>
          ${this._saving ? "Saving…" : "Save"}
        </ha-button>
      </div>
    `;
  }
  _renderProfileSelect(e = "Profile") {
    const t = Object.keys(this._draft?.profiles ?? {});
    return n`<ha-select
      class="profile-select"
      .label=${e}
      .options=${t.map((i) => ({ value: i, label: m(i) }))}
      .value=${this._profile}
      @selected=${(i) => {
      i.stopPropagation();
      const s = i.detail.value;
      typeof s == "string" && s !== this._profile && (this._profile = s, this._selected = [], this.view === "entities" && this._loadEntities());
    }}
    ></ha-select>`;
  }
  // ---- render: profile builder --------------------------------------------------------------
  _impactFor(e) {
    return { now: this._check?.valid ? this._check.impact?.[e] : void 0, saved: this._data?.impact[e] };
  }
  _renderStat(e, t, i, s) {
    const { now: a, saved: r } = this._impactFor(i), h = a?.[t] ?? r?.[t], o = a && r ? a[t] - r[t] : 0;
    return n`
      <div class="stat ${s}">
        <div class="stat-value">
          ${h ?? "–"}
          ${o ? n`<span class="delta ${o > 0 ? "up" : "down"}">${o > 0 ? "+" : ""}${o}</span>` : c}
        </div>
        <div class="stat-label">${e}</div>
      </div>
    `;
  }
  _renderProfileList() {
    const e = Object.keys(this._draft?.profiles ?? {});
    return n`
      <ha-card class="profile-list">
        <div class="card-head">
          <div>
            <h2 class="card-title">Profiles</h2>
          </div>
          <ha-button appearance="plain" size="s" @click=${() => this._newProfile = { name: "", start: "empty" }}>
            <ha-icon slot="start" icon="mdi:plus"></ha-icon>
            New
          </ha-button>
        </div>
        <div class="list" role="listbox" aria-label="Profiles">
          ${e.map((t) => {
      const i = this._draft?.profiles[t] ?? {}, s = this._draft ? N(this._draft, t) : {}, a = this._impactFor(t).now ?? this._impactFor(t).saved, r = !ve(i, this._data?.policy.profiles[t]);
      return n`
              <button
                class="list-item ${t === this._profile ? "selected" : ""}"
                role="option"
                aria-selected=${t === this._profile}
                @click=${() => {
        this._profile = t;
      }}
              >
                <span class="list-title">
                  ${m(t)}
                  ${r ? n`<span class="dot" title="Unsaved changes"></span>` : c}
                </span>
                <span class="secondary">
                  ${i.inherit ? `Inherits ${m(i.inherit)} · ` : ""}${s.ask_tier === !1 ? "No approvals" : "Approvals"}
                  ${a ? n` · ${a.read} read · ${a.allow + a.ask} control` : c}
                </span>
              </button>
            `;
    })}
        </div>
      </ha-card>
    `;
  }
  _renderGeneral(e) {
    const t = this._draft, i = t.profiles[e] ?? {}, s = N(t, e), a = this._data?.usage[e] ?? [], r = a.some((_) => _.kind === "static"), h = [...new Set(a.filter((_) => _.kind !== "client").map((_) => _.name))], o = Object.entries(t.profiles).filter(([, _]) => _.inherit === e).map(([_]) => _), d = Object.keys(t.profiles).filter((_) => _ !== e), p = this._data?.tools ?? [], u = new Set(s.tools ?? p.map((_) => _.name).filter((_) => !ct.has(_))), f = s.ask_tier ?? !0, y = a.length === 0 && o.length === 0;
    return n`
      <ha-card>
        <div class="card-head">
          <div>
            <h2 class="card-title">${m(e)}</h2>
            <p class="card-subtitle">${h.length ? `Used by ${h.join(", ")}` : "Not used by any connection"}</p>
          </div>
          ${y ? n`<ha-button
            appearance="plain"
            variant="danger"
            size="s"
            @click=${() => {
      this._edit((_) => {
        delete _.profiles[e];
      }), this._profile = Object.keys(this._draft?.profiles ?? {})[0] ?? "";
    }}
          >
            <ha-icon slot="start" icon="mdi:delete-outline"></ha-icon>
            Delete
          </ha-button>` : c}
        </div>
        <div class="stats">
          ${this._renderStat("Can read", "read", e, "")} ${this._renderStat("Control directly", "allow", e, "allow")}
          ${this._renderStat("Control after approval", "ask", e, "ask")}
          <ha-button appearance="plain" size="s" class="stats-link" @click=${() => this._go("entities")}>
            See entities
            <ha-icon slot="end" icon="mdi:arrow-right"></ha-icon>
          </ha-button>
        </div>
        <div class="card-body">
          <ha-settings-row .narrow=${this.narrow}>
            <span slot="heading">Inherits from</span>
            <span slot="description">Rules this profile does not set come from the parent.</span>
            <ha-select
              .label=${"Parent"}
              .options=${[{ value: "_none", label: "Nothing" }, ...d.map((_) => ({ value: _, label: m(_) }))]}
              .value=${i.inherit ?? "_none"}
              @selected=${(_) => {
      _.stopPropagation();
      const v = _.detail.value;
      typeof v != "string" || v === (i.inherit ?? "_none") || this._editProfile(($) => {
        v !== "_none" ? $.inherit = v : delete $.inherit;
      });
    }}
            ></ha-select>
          </ha-settings-row>
          <ha-settings-row .narrow=${this.narrow}>
            <span slot="heading">Approval prompts</span>
            <span slot="description">
              ${r ? "A static token uses this profile, so it cannot ask for approval." : "Off: actions that would need approval are denied instead."}
              ${i.ask_tier === void 0 && i.inherit ? n` Inherited from ${m(i.inherit)}.` : c}
            </span>
            <ha-switch
              .checked=${f}
              .disabled=${r && !f}
              @change=${(_) => {
      const v = _.target.checked;
      this._editProfile(($) => {
        $.ask_tier = v;
      });
    }}
            ></ha-switch>
          </ha-settings-row>
          <ha-settings-row .narrow=${this.narrow} class="tools-row">
            <span slot="heading">Tools</span>
            <span slot="description">
              ${i.tools === void 0 ? i.inherit ? `Inherited from ${m(i.inherit)}.` : "Default set." : "Custom set."}
            </span>
            <div class="tool-chips">
              ${p.filter((_) => _.available).map(
      (_) => n`
                  <ha-filter-chip
                    .label=${_.name}
                    .selected=${u.has(_.name)}
                    @click=${() => {
        const v = new Set(u);
        v.has(_.name) ? v.delete(_.name) : v.add(_.name), this._editProfile(($) => {
          $.tools = [...v].sort();
        });
      }}
                  ></ha-filter-chip>
                `
    )}
            </div>
          </ha-settings-row>
        </div>
      </ha-card>
    `;
  }
  _renderRuleRow(e, t) {
    const i = this._draft, s = this._ownsRule(e, t), a = i.profiles[this._profile]?.inherit, r = this._effectiveRule(e, t), h = e === "control" && t === "ask" && N(i, this._profile).ask_tier === !1, o = j.flatMap(({ kind: d }) => (r[d] ?? []).map((p) => ({ kind: d, value: p })));
    return n`
      <div class="rule ${h ? "muted" : ""}">
        <div class="rule-head">
          <span class="badge ${t}">${me[t]}</span>
          <span class="secondary">
            ${h ? "Approval prompts are off, so these are denied." : rt[e][t]}
          </span>
        </div>
        <div class="chips">
          ${o.length === 0 ? n`<span class="secondary none">Nothing</span>` : c}
          ${o.map(({ kind: d, value: p }) => {
      const u = this._choiceCount(d, p);
      return n`
              <span class="chip ${s ? "" : "inherited"}" title=${`${J[d]} ${p}`}>
                <ha-icon icon=${j.find((f) => f.kind === d).icon}></ha-icon>
                <span>${this._choiceLabel(d, p)}</span>
                ${u !== void 0 ? n`<span class="chip-count">${u}</span>` : c}
                <button
                  class="chip-x"
                  aria-label=${`Remove ${J[d]} ${this._choiceLabel(d, p)}`}
                  @click=${() => this._removeFromRule(e, t, d, p)}
                >
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </span>
            `;
    })}
        </div>
        <div class="rule-actions">
          ${!s && a ? n`<span class="secondary">From ${m(a)}</span>` : c}
          ${s && a ? n`<ha-button appearance="plain" size="s" @click=${() => this._setRule(e, t, null)}
                >Use ${m(a)}'s</ha-button
              >` : c}
          <ha-button
            appearance="plain"
            size="s"
            @click=${() => {
      this._picker = { verb: e, tier: t }, this._pickerSearch = "", this._pickerSelected = /* @__PURE__ */ new Set(), this._entities || this._loadEntities();
    }}
          >
            <ha-icon slot="start" icon="mdi:plus"></ha-icon>
            Add
          </ha-button>
        </div>
      </div>
    `;
  }
  _renderRules(e) {
    return n`
      <ha-card>
        <div class="card-head">
          <div>
            <h2 class="card-title">${e === "read" ? "What agents can see" : "What agents can switch"}</h2>
            <p class="card-subtitle">
              ${e === "read" ? "Anything unmatched stays hidden." : "Locks, alarms, cameras and AI never are always denied."}
            </p>
          </div>
        </div>
        <div class="card-body">${at[e].map((t) => this._renderRuleRow(e, t))}</div>
      </ha-card>
    `;
  }
  _renderGlobal() {
    const e = this._draft, t = e.limits ?? {}, i = e.approvals ?? {}, s = i.quiet_hours ?? null, a = (d) => d === "" ? void 0 : Number(d), r = (d, p, u, f, y, _, v) => n`
      <ha-input
        type="number"
        .label=${d}
        .min=${String(y)}
        .max=${String(_)}
        .placeholder=${String(f)}
        .value=${u === void 0 ? "" : String(u)}
        @change=${($) => v(a($.target.value ?? ""))}
        data-key=${p}
      ></ha-input>
    `, h = (d) => (p) => this._edit((u) => {
      const f = { ...u.limits ?? {} };
      p === void 0 || Number.isNaN(p) ? delete f[d] : f[d] = p, u.limits = f;
    }), o = (d) => (p) => this._edit((u) => {
      const f = { ...u.approvals ?? {} };
      p === void 0 || Number.isNaN(p) ? delete f[d] : f[d] = p, u.approvals = f;
    });
    return n`
      <ha-card>
        <div class="card-head">
          <div>
            <h2 class="card-title">Limits and approvals</h2>
          </div>
        </div>
        <div class="card-body padded grid">
          ${r("Entities per call", "entities_per_call", t.entities_per_call, 10, 1, 50, h("entities_per_call"))}
          ${r("Control calls per hour", "control_calls_per_hour", t.control_calls_per_hour, 30, 1, 1e3, h("control_calls_per_hour"))}
          ${r("Read calls per minute", "read_calls_per_minute", t.read_calls_per_minute, 60, 1, 600, h("read_calls_per_minute"))}
          ${r("Approval expiry (seconds)", "expiry_seconds", i.expiry_seconds, 300, 60, 900, o("expiry_seconds"))}
          ${r("Unlock for (hours)", "unlock_hours", i.unlock_hours, 2, 1, 24, o("unlock_hours"))}
        </div>
        <div class="card-body">
          <ha-settings-row narrow>
            <span slot="heading">Quiet hours</span>
            <span slot="description"
              >Switches MCP Guard to Quiet at the start and back to Locked at the end. For anything smarter, set
              <code>select.mcpguard_mode</code> from a scene or automation.</span
            >
            <div class="quiet">
              ${s ? n`
                    <ha-input
                      type="time"
                      .label=${"From"}
                      .value=${s.start}
                      @change=${(d) => {
      const p = d.target.value;
      this._edit((u) => {
        u.approvals = { ...u.approvals ?? {}, quiet_hours: { ...s, start: p.slice(0, 5) } };
      });
    }}
                    ></ha-input>
                    <ha-input
                      type="time"
                      .label=${"To"}
                      .value=${s.end}
                      @change=${(d) => {
      const p = d.target.value;
      this._edit((u) => {
        u.approvals = { ...u.approvals ?? {}, quiet_hours: { ...s, end: p.slice(0, 5) } };
      });
    }}
                    ></ha-input>
                  ` : c}
              <ha-switch
                .checked=${s !== null}
                @change=${(d) => {
      const p = d.target.checked;
      this._edit((u) => {
        u.approvals = { ...u.approvals ?? {}, quiet_hours: p ? { start: "22:30", end: "07:00" } : null };
      });
    }}
              ></ha-switch>
            </div>
          </ha-settings-row>
        </div>
      </ha-card>
    `;
  }
  _renderProfiles() {
    if (!this._draft) return this._renderLoading();
    const e = this._profile;
    return n`
      <div class="builder ${this.narrow ? "narrow" : ""}">
        <div class="side">${this._renderProfileList()} ${this.narrow ? c : this._renderGlobal()}</div>
        <div class="stack main">
          ${e && this._draft.profiles[e] ? n`${this._renderGeneral(e)} ${this._renderRules("read")} ${this._renderRules("control")}` : n`<ha-card><div class="empty"><div class="empty-title">No profile selected</div></div></ha-card>`}
          ${this.narrow ? this._renderGlobal() : c}
        </div>
      </div>
    `;
  }
  // ---- render: picker dialog -----------------------------------------------------------------
  _pickerOptions() {
    const e = this._pickerKind, t = this._pickerSearch.trim().toLowerCase(), i = this._picker ? new Set(this._effectiveRule(this._picker.verb, this._picker.tier)[e] ?? []) : /* @__PURE__ */ new Set();
    let s;
    return e === "entity_ids" ? s = (this._entities?.rows ?? []).map((a) => ({
      value: a.entity_id,
      label: a.name,
      secondary: [a.entity_id, a.area, a.integration].filter(Boolean).join(" · ")
    })) : e === "domains" ? s = (this._data?.choices.domains ?? []).map((a) => ({ value: a.value, label: w(a.value), secondary: a.value, count: a.count })) : s = (this._data?.choices[e] ?? []).map((a) => ({ value: a.value, label: a.label, secondary: a.value, count: a.count })), s.filter(
      (a) => !i.has(a.value) && (!t || a.label.toLowerCase().includes(t) || a.secondary.toLowerCase().includes(t))
    );
  }
  _confirmPicker() {
    if (!this._picker) return;
    const { verb: e, tier: t } = this._picker, i = x(this._effectiveRule(e, t));
    i[this._pickerKind] = [...i[this._pickerKind] ?? [], ...this._pickerSelected], this._setRule(e, t, i), this._picker = void 0;
  }
  _renderPicker() {
    if (!this._picker) return c;
    const { verb: e, tier: t } = this._picker, i = this._pickerOptions(), s = i.slice(0, ht), a = this._pickerSelected;
    return n`
      <ha-dialog
        open
        width="large"
        header-title=${`Add to ${e === "read" ? "read" : "control"}: ${me[t]}`}
        @closed=${() => this._picker = void 0}
      >
        <div class="picker">
          <div class="kind-tabs" role="tablist">
            ${j.map(
      ({ kind: r, title: h, icon: o }) => n`
                <button
                  class="kind ${r === this._pickerKind ? "active" : ""}"
                  role="tab"
                  aria-selected=${r === this._pickerKind}
                  @click=${() => {
        this._pickerKind = r, this._pickerSelected = /* @__PURE__ */ new Set();
      }}
                >
                  <ha-icon icon=${o}></ha-icon>${h}
                </button>
              `
    )}
          </div>
          ${this._pickerKind === "labels" ? n`<p class="secondary hint">Prefer labels: they follow devices around and are visible in Home Assistant.</p>` : this._pickerKind === "entity_ids" ? n`<p class="secondary hint">Single entities are hard to keep track of. Consider a label instead.</p>` : c}
          <ha-input
            class="picker-search"
            .label=${"Search"}
            autofocus
            .value=${this._pickerSearch}
            @input=${(r) => {
      this._pickerSearch = r.target.value ?? "";
    }}
          ></ha-input>
          <div class="picker-list" role="listbox" aria-multiselectable="true">
            ${s.length === 0 ? n`<div class="empty"><div class="empty-text">Nothing to add${this._pickerSearch ? " matches your search" : ""}.</div></div>` : s.map(
      (r) => n`
                    <label class="picker-row">
                      <ha-checkbox
                        .checked=${a.has(r.value)}
                        @change=${(h) => {
        const o = new Set(a);
        h.target.checked ? o.add(r.value) : o.delete(r.value), this._pickerSelected = o;
      }}
                      ></ha-checkbox>
                      <span class="picker-main">
                        <span>${r.label}</span>
                        <span class="secondary">${r.secondary}</span>
                      </span>
                      ${r.count !== void 0 ? n`<span class="secondary">${r.count} ${r.count === 1 ? "entity" : "entities"}</span>` : c}
                    </label>
                  `
    )}
          </div>
          ${i.length > s.length ? n`<p class="secondary hint">Showing ${s.length} of ${i.length}. Search to narrow down.</p>` : c}
        </div>
        <ha-dialog-footer slot="footer">
          <ha-button slot="secondaryAction" appearance="plain" @click=${() => this._picker = void 0}>Cancel</ha-button>
          <ha-button slot="primaryAction" ?disabled=${a.size === 0} @click=${this._confirmPicker}>
            Add ${a.size || ""}
          </ha-button>
        </ha-dialog-footer>
      </ha-dialog>
    `;
  }
  _renderNewProfile() {
    if (!this._newProfile) return c;
    const e = this._draft, t = pt(this._newProfile.name), i = !!e.profiles[t], s = dt.test(t) && !i && this._newProfile.name.trim() !== "", a = this._newProfile.start, r = () => {
      s && (this._edit((o) => {
        const [d, p] = a.split(":");
        if (d === "inherit" && p)
          o.profiles[t] = { inherit: p };
        else if (d === "copy" && p) {
          const u = x(o.profiles[p] ?? {});
          delete u.inherit, o.profiles[t] = u;
        } else
          o.profiles[t] = { ask_tier: !0 };
      }), this._profile = t, this._newProfile = void 0);
    }, h = Object.keys(e.profiles);
    return n`
      <ha-dialog open header-title="New profile" width="medium" @closed=${() => this._newProfile = void 0}>
        <div class="stack">
          <ha-input
            .label=${"Name"}
            autofocus
            .value=${this._newProfile.name}
            .hint=${this._newProfile.name ? `ID: ${t}${i ? " (already exists)" : ""}` : "For example: Kitchen assistant"}
            @input=${(o) => {
      this._newProfile = { ...this._newProfile, name: o.target.value ?? "" };
    }}
            @keydown=${(o) => {
      o.key === "Enter" && r();
    }}
          ></ha-input>
          <ha-select
            .label=${"Start from"}
            .options=${[
      { value: "empty", label: "Nothing (sees and controls nothing)" },
      ...h.map((o) => ({ value: `inherit:${o}`, label: `Inherit ${m(o)}`, secondary: "Follows its changes" })),
      ...h.map((o) => ({ value: `copy:${o}`, label: `Copy of ${m(o)}`, secondary: "Independent copy" }))
    ]}
            .value=${a}
            @selected=${(o) => {
      o.stopPropagation(), this._newProfile = { ...this._newProfile, start: String(o.detail.value ?? "") };
    }}
          ></ha-select>
        </div>
        <ha-dialog-footer slot="footer">
          <ha-button slot="secondaryAction" appearance="plain" @click=${() => this._newProfile = void 0}>Cancel</ha-button>
          <ha-button slot="primaryAction" ?disabled=${!s} @click=${r}>Create</ha-button>
        </ha-dialog-footer>
      </ha-dialog>
    `;
  }
  // ---- render: entity explorer -------------------------------------------------------------
  _columns() {
    const e = {
      allow: "var(--success-color, #43a047)",
      ask: "var(--warning-color, #ff9800)",
      read: "var(--primary-text-color)",
      deny: "var(--secondary-text-color)"
    }, t = "color:var(--secondary-text-color);font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap";
    return {
      icon: {
        title: "",
        type: "icon",
        template: (i) => n`<ha-icon style="color:var(--secondary-text-color)" icon=${it(i.domain)}></ha-icon>`
      },
      name: {
        title: "Entity",
        main: !0,
        sortable: !0,
        direction: "asc",
        flex: 3,
        template: (i) => n`<div style="display:flex;flex-direction:column;min-width:0;overflow:hidden">
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${i.name}</span>
          <span style=${t}>${i.entity_id}</span>
        </div>`
      },
      entity_id: { title: "Entity ID", hidden: !0 },
      area: { title: "Area", sortable: !0, groupable: !0, flex: 1, hidden: this.narrow },
      floor: { title: "Floor", sortable: !0, groupable: !0, flex: 1, hidden: !0 },
      integration: { title: "Integration", sortable: !0, groupable: !0, flex: 1, hidden: !0 },
      access_rank: {
        title: "Access",
        sortable: !0,
        showNarrow: !0,
        minWidth: "96px",
        maxWidth: "120px",
        template: (i) => n`<span
            style="color:${e[i.access] ?? e.deny};font-weight:${i.access === "allow" || i.access === "ask" ? 500 : 400}"
            >${lt[i.access]}</span
          >`
      },
      why: {
        title: "Why",
        flex: 2,
        hidden: this.narrow,
        template: (i) => n`<span style=${t}>${this._ruleText(i.control !== "deny" ? i.control_rule : i.read_rule)}</span>`
      },
      labels: {
        title: "Labels",
        minWidth: "72px",
        maxWidth: "88px",
        hidden: this.narrow,
        template: (i) => n`${i.ai.map(
          (s) => n`<ha-icon
                  title=${L[s] ?? s}
                  style="color:var(--secondary-text-color);--mdc-icon-size:18px;margin-right:4px"
                  icon=${ot[s] ?? "mdi:label-outline"}
                ></ha-icon>`
        )}${i.anytime ? n`<ha-icon
                  title="AI anytime: usable while MCP Guard is locked"
                  style="color:var(--primary-color);--mdc-icon-size:18px"
                  icon="mdi:clock-check-outline"
                ></ha-icon>` : c}`
      }
    };
  }
  _filterSelect(e, t, i) {
    return n`<ha-select
      class="filter"
      .label=${t}
      .options=${[{ value: "", label: "All" }, ...i]}
      .value=${this._filters[e] ?? ""}
      @selected=${(s) => {
      s.stopPropagation(), this._filters = { ...this._filters, [e]: String(s.detail.value ?? "") };
    }}
    ></ha-select>`;
  }
  /** Active entity filters (other than search) as removable chips. */
  _renderFilterChips() {
    const e = {
      access: { read: "Visible", allow: "Switch", ask: "Ask to switch", hidden: "Hidden" },
      ai: { ...L, none: "No AI label" },
      anytime: { yes: "Usable while locked", no: "Only when unlocked" }
    }, t = this._data?.choices ?? {}, i = {
      area: t.areas,
      floor: t.floors,
      integration: t.integrations
    };
    return Object.entries(this._filters).filter(([s, a]) => s !== "search" && a).map(([s, a]) => {
      const r = e[s]?.[a] ?? i[s]?.find((h) => h.value === a)?.label ?? (s === "domain" ? w(a) : a);
      return n`<button class="chip" title="Remove filter" @click=${() => this._filters = { ...this._filters, [s]: "" }}>
          ${r}<ha-icon icon="mdi:close"></ha-icon>
        </button>`;
    });
  }
  _renderEntities() {
    const e = this._entities, t = this._filteredRows(), i = e?.rows ?? [], s = this._data?.choices ?? {}, a = { read: 0, allow: 0, ask: 0 };
    for (const o of i)
      o.read !== "deny" && (a.read += 1), o.control === "allow" && (a.allow += 1), o.control === "ask" && (a.ask += 1);
    const r = t.map((o) => {
      const d = o.read === "deny" ? "hidden" : o.control === "deny" ? "read" : o.control;
      return { ...o, access: d, access_rank: nt[d] ?? 3 };
    }), h = Object.values(this._filters).some(Boolean);
    return n`
      <div class="stack">
        <ha-card>
          <div class="card-head">
            <div>
              <h2 class="card-title">Entities</h2>
              ${this._dirty ? n`<p class="card-subtitle"><strong>Showing unsaved changes.</strong></p>` : c}
            </div>
            ${this._renderProfileSelect()}
          </div>
          <p class="summary secondary">
            ${a.read} of ${i.length} visible · ${a.allow} switch directly · ${a.ask} after approval${Object.entries(
      e?.hidden ?? {}
    ).filter(([o]) => o === "ha_hidden").map(([, o]) => ` · ${o} hidden in Home Assistant`)}
          </p>
          <div class="filters">
            <ha-input
              class="search"
              .label=${"Search"}
              .placeholder=${"Name or entity ID"}
              .value=${this._filters.search ?? ""}
              @input=${(o) => {
      this._filters = { ...this._filters, search: o.target.value ?? "" };
    }}
            ></ha-input>
            <ha-button appearance="plain" size="s" @click=${() => this._showFilters = !this._showFilters}>
              <ha-icon slot="start" icon="mdi:filter-variant"></ha-icon>${this._showFilters ? "Hide filters" : "Filters"}
            </ha-button>
            ${this._showFilters ? c : this._renderFilterChips()}
            ${h ? n`<ha-button
                  appearance="plain"
                  size="s"
                  @click=${() => {
      this._filters = { search: "", domain: "", area: "", floor: "", integration: "", access: "", ai: "", anytime: "" };
    }}
                  >Clear</ha-button
                >` : c}
          </div>
          ${this._showFilters ? n`<div class="filters">
            ${this._filterSelect("access", "Access", [
      { value: "read", label: "Visible" },
      { value: "allow", label: "Switch" },
      { value: "ask", label: "Ask to switch" },
      { value: "hidden", label: "Hidden" }
    ])}
            ${this._filterSelect("area", "Area", (s.areas ?? []).filter((o) => o.count).map((o) => ({ value: o.value, label: o.label })))}
            ${this._filterSelect("floor", "Floor", (s.floors ?? []).filter((o) => o.count).map((o) => ({ value: o.value, label: o.label })))}
            ${this._filterSelect("integration", "Integration", (s.integrations ?? []).map((o) => ({ value: o.value, label: o.label })))}
            ${this._filterSelect("domain", "Domain", (s.domains ?? []).map((o) => ({ value: o.value, label: w(o.value) })))}
            ${this._filterSelect("ai", "AI label", [
      ...Object.entries(L).map(([o, d]) => ({ value: o, label: d })),
      { value: "none", label: "No AI label" }
    ])}
            ${this._filterSelect("anytime", "Anytime", [
      { value: "yes", label: "Usable while locked" },
      { value: "no", label: "Only when unlocked" }
    ])}
          </div>` : c}
          ${this._selected.length ? n`<div class="bulk" role="region" aria-label="Bulk label">
                <strong>${this._selected.length} selected</strong>
                <span class="secondary">Set the AI label (applies to every profile):</span>
                ${Object.entries(L).map(
      ([o, d]) => n`<ha-button size="s" appearance="filled" ?disabled=${this._bulkBusy} @click=${() => {
        this._applyLabel(o);
      }}
                      >${d}</ha-button
                    >`
    )}
                <ha-button size="s" appearance="plain" ?disabled=${this._bulkBusy} @click=${() => {
      this._applyLabel(null);
    }}
                  >Remove AI labels</ha-button
                >
                <span class="secondary">While locked:</span>
                <ha-button size="s" appearance="outlined" ?disabled=${this._bulkBusy} @click=${() => {
      this._applyLabel(null, !0);
    }}
                  >Allow anytime</ha-button
                >
                <ha-button size="s" appearance="plain" ?disabled=${this._bulkBusy} @click=${() => {
      this._applyLabel(null, !1);
    }}
                  >Remove anytime</ha-button
                >
              </div>` : c}
          <div class="table-wrap">
            ${e ? n`<ha-data-table
                  .hass=${this.hass}
                  .narrow=${this.narrow}
                  .columns=${this._columns()}
                  .data=${r}
                  .id=${"entity_id"}
                  selectable
                  clickable
                  .noDataText=${h ? "No entities match these filters." : "No entities."}
                  @selection-changed=${(o) => {
      this._selected = o.detail.value;
    }}
                  @row-click=${(o) => {
      this.dispatchEvent(
        new CustomEvent("hass-more-info", { detail: { entityId: o.detail.id }, bubbles: !0, composed: !0 })
      );
    }}
                ></ha-data-table>` : this._renderLoading()}
            ${this._entitiesLoading && e ? n`<div class="table-busy"><ha-spinner size="small"></ha-spinner></div>` : c}
          </div>
        </ha-card>
      </div>
    `;
  }
  // ---- render: YAML -----------------------------------------------------------------------------
  _renderConfig() {
    const e = this._check, t = customElements.get("ha-code-editor") ? n`<ha-code-editor
          mode="yaml"
          .hass=${this.hass}
          .value=${this._yaml}
          autocomplete-entities
          @value-changed=${(s) => {
      this._yaml = s.detail.value, this._yamlDirty = !0, this._check = void 0, this._message = "";
    }}
        ></ha-code-editor>` : n`<textarea
          class="fallback-editor"
          spellcheck="false"
          .value=${this._yaml}
          @input=${(s) => {
      this._yaml = s.target.value, this._yamlDirty = !0, this._check = void 0;
    }}
        ></textarea>`, i = Object.keys({ ...this._data?.impact ?? {}, ...e?.impact ?? {} });
    return n`
      <div class="stack">
        <ha-card>
          <div class="card-head">
            <div>
              <h2 class="card-title">Policy as YAML</h2>
              <p class="card-subtitle">Nothing changes for agents until you save.</p>
            </div>
            <div class="head-actions">
              <ha-button appearance="plain" size="s" @click=${() => {
      navigator.clipboard?.writeText(this._yaml);
    }}>
                <ha-icon slot="start" icon="mdi:content-copy"></ha-icon>Copy
              </ha-button>
              <ha-button appearance="plain" size="s" @click=${this._downloadYaml}>
                <ha-icon slot="start" icon="mdi:download"></ha-icon>Download
              </ha-button>
              <ha-button size="s" ?disabled=${this._checking} @click=${() => {
      this._applyYaml();
    }}>
                <ha-icon slot="start" icon="mdi:check-decagram-outline"></ha-icon>Check
              </ha-button>
            </div>
          </div>
          <div class="editor">${t}</div>
        </ha-card>
        ${e?.valid && i.length ? n`<ha-card>
              <div class="card-head">
                <div>
                  <h2 class="card-title">Impact</h2>
                </div>
              </div>
              <div class="card-body">
                <table class="impact">
                  <thead>
                    <tr>
                      <th>Profile</th>
                      <th>Can read</th>
                      <th>Control directly</th>
                      <th>After approval</th>
                    </tr>
                  </thead>
                  <tbody>
                    ${i.map((s) => {
      const a = e.impact?.[s], r = this._data?.impact[s], h = (o) => {
        const d = a?.[o], p = a && r ? a[o] - r[o] : 0;
        return n`<td>
                          ${d ?? "removed"}
                          ${p ? n`<span class="delta ${p > 0 ? "up" : "down"}">${p > 0 ? "+" : ""}${p}</span>` : c}
                          ${a && !r ? n`<span class="delta up">new</span>` : c}
                        </td>`;
      };
      return n`<tr>
                        <td>${m(s)}</td>
                        ${h("read")} ${h("allow")} ${h("ask")}
                      </tr>`;
    })}
                  </tbody>
                </table>
              </div>
            </ha-card>` : c}
      </div>
    `;
  }
  // ---- render -------------------------------------------------------------------------------
  _go(e) {
    this.dispatchEvent(new CustomEvent("mcpguard-navigate", { detail: { view: e }, bubbles: !0, composed: !0 }));
  }
  _renderLoading() {
    return n`<div class="empty"><ha-spinner></ha-spinner></div>`;
  }
  render() {
    return !this._data || !this._draft ? n`${this._renderNotices()}${this._renderLoading()}` : n`
      ${this._renderNotices()}
      ${this.view === "profiles" ? this._renderProfiles() : this.view === "entities" ? this._renderEntities() : this._renderConfig()}
      ${this._renderSaveBar()} ${this._renderPicker()} ${this._renderNewProfile()}
    `;
  }
  static {
    this.styles = [
      st,
      ee`
      :host {
        display: block;
      }
      :host([hidden]) {
        display: none;
      }
      .notice {
        display: block;
        margin-bottom: 16px;
      }
      .errors {
        margin: 4px 0 0;
        padding-left: 18px;
      }
      .mono {
        font-family: var(--code-font-family, ui-monospace, SFMono-Regular, Menlo, monospace);
        font-size: 12px;
      }
      .builder {
        align-items: start;
        display: grid;
        gap: 16px;
        grid-template-columns: minmax(240px, 300px) 1fr;
      }
      .builder.narrow {
        grid-template-columns: 1fr;
      }
      .side {
        display: flex;
        flex-direction: column;
        gap: 16px;
        position: sticky;
        top: 16px;
      }
      .builder.narrow .side {
        position: static;
      }
      .main {
        min-width: 0;
      }
      .list {
        display: flex;
        flex-direction: column;
        padding: 6px;
      }
      .list-item {
        background: none;
        border: none;
        border-radius: 10px;
        color: inherit;
        cursor: pointer;
        display: flex;
        flex-direction: column;
        font: inherit;
        gap: 2px;
        padding: 10px 12px;
        text-align: left;
      }
      .list-item:hover {
        background: var(--secondary-background-color, rgba(127, 127, 127, 0.08));
      }
      .list-item.selected {
        background: color-mix(in srgb, var(--primary-color) 12%, transparent);
      }
      .list-item:focus-visible {
        outline: 2px solid var(--primary-color);
      }
      .list-title {
        align-items: center;
        display: flex;
        font-weight: 500;
        gap: 6px;
      }
      .dot {
        background: var(--warning-color, #ff9800);
        border-radius: 50%;
        height: 8px;
        width: 8px;
      }
      .stats {
        align-items: stretch;
        border-bottom: 1px solid var(--divider-color);
        display: flex;
        flex-wrap: wrap;
        gap: 12px;
        padding: 14px 20px;
      }
      .stat {
        background: var(--secondary-background-color, rgba(127, 127, 127, 0.08));
        border-radius: 12px;
        flex: 1 1 120px;
        padding: 10px 14px;
      }
      .stat.allow {
        background: color-mix(in srgb, var(--success-color, #43a047) 10%, transparent);
      }
      .stat.ask {
        background: color-mix(in srgb, var(--warning-color, #ff9800) 12%, transparent);
      }
      .stat-value {
        font-size: 22px;
        font-weight: 500;
      }
      .stat-label {
        color: var(--secondary-text-color);
        font-size: 12.5px;
      }
      .stats-link {
        align-self: center;
      }
      .delta {
        border-radius: 999px;
        font-size: 11.5px;
        font-weight: 500;
        margin-left: 4px;
        padding: 0 6px;
        vertical-align: middle;
      }
      .delta.up {
        background: color-mix(in srgb, var(--success-color, #43a047) 15%, transparent);
        color: var(--success-color, #43a047);
      }
      .delta.down {
        background: color-mix(in srgb, var(--error-color, #db4437) 15%, transparent);
        color: var(--error-color, #db4437);
      }
      ha-settings-row {
        padding: 0;
      }
      ha-settings-row + ha-settings-row {
        border-top: 1px solid var(--divider-color);
      }
      .tools-row {
        align-items: flex-start;
      }
      .tool-chips {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        justify-content: flex-end;
        max-width: 420px;
      }
      .rule {
        display: grid;
        gap: 8px;
        grid-template-columns: 1fr auto;
        padding: 14px 0;
      }
      .rule + .rule {
        border-top: 1px solid var(--divider-color);
      }
      .rule.muted .chips {
        opacity: 0.55;
      }
      .rule-head {
        align-items: center;
        display: flex;
        gap: 10px;
        grid-column: 1 / -1;
      }
      .chips {
        align-items: center;
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
        min-width: 0;
      }
      .none {
        padding: 4px 0;
      }
      .chip {
        align-items: center;
        background: var(--secondary-background-color, rgba(127, 127, 127, 0.1));
        border: 1px solid transparent;
        border-radius: 8px;
        display: inline-flex;
        font-size: 13px;
        gap: 6px;
        max-width: 100%;
        padding: 3px 4px 3px 8px;
      }
      .chip.inherited {
        background: none;
        border: 1px dashed var(--divider-color);
        color: var(--secondary-text-color);
      }
      .chip ha-icon {
        --mdc-icon-size: 16px;
        color: var(--secondary-text-color);
      }
      .chip > span:first-of-type {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
      .chip-count {
        color: var(--secondary-text-color);
        font-size: 11.5px;
      }
      .chip-x {
        align-items: center;
        background: none;
        border: none;
        border-radius: 50%;
        cursor: pointer;
        display: inline-flex;
        height: 22px;
        justify-content: center;
        padding: 0;
        width: 22px;
      }
      .chip-x:hover {
        background: var(--divider-color);
      }
      .rule-actions {
        align-items: center;
        display: flex;
        gap: 6px;
        justify-content: flex-end;
      }
      .grid {
        display: grid;
        gap: 12px;
        grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
      }
      .quiet {
        align-items: center;
        display: flex;
        gap: 8px;
      }
      .quiet ha-input {
        width: 120px;
      }
      .save-bar {
        align-items: center;
        background: var(--card-background-color, #fff);
        border: 1px solid var(--divider-color);
        border-radius: 14px;
        bottom: 16px;
        box-shadow: 0 6px 24px rgba(0, 0, 0, 0.16);
        display: flex;
        gap: 12px;
        margin: 16px auto 0;
        max-width: 640px;
        padding: 10px 12px 10px 16px;
        position: sticky;
        z-index: 5;
      }
      .save-bar ha-icon {
        color: var(--warning-color, #ff9800);
      }
      .save-text {
        display: flex;
        flex: 1;
        flex-direction: column;
        min-width: 0;
      }
      .picker {
        display: flex;
        flex-direction: column;
        gap: 10px;
      }
      .kind-tabs {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
      }
      .kind {
        align-items: center;
        background: none;
        border: 1px solid var(--divider-color);
        border-radius: 999px;
        color: inherit;
        cursor: pointer;
        display: inline-flex;
        font: inherit;
        font-size: 13px;
        gap: 6px;
        padding: 4px 12px 4px 8px;
      }
      .kind ha-icon {
        --mdc-icon-size: 16px;
      }
      .kind.active {
        background: color-mix(in srgb, var(--primary-color) 14%, transparent);
        border-color: transparent;
        color: var(--primary-color);
      }
      .hint {
        margin: 0;
      }
      .picker-list {
        border: 1px solid var(--divider-color);
        border-radius: 10px;
        max-height: 46vh;
        overflow: auto;
      }
      .picker-row {
        align-items: center;
        cursor: pointer;
        display: flex;
        gap: 8px;
        padding: 2px 12px 2px 4px;
      }
      .picker-row + .picker-row {
        border-top: 1px solid var(--divider-color);
      }
      .picker-main {
        display: flex;
        flex: 1;
        flex-direction: column;
        min-width: 0;
        padding: 6px 0;
      }
      .picker-main .secondary {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
      }
      .summary {
        font-size: 13px;
        margin: 0;
        padding: 12px 20px 0;
      }
      .chip {
        align-items: center;
        background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
        border: 0;
        border-radius: 999px;
        color: var(--primary-text-color);
        cursor: pointer;
        display: inline-flex;
        font: inherit;
        font-size: 12.5px;
        gap: 4px;
        padding: 3px 6px 3px 10px;
      }
      .chip ha-icon {
        --mdc-icon-size: 14px;
      }
      .filters {
        align-items: center;
        display: flex;
        flex-wrap: wrap;
        gap: 8px 10px;
        padding: 12px 20px;
      }
      .filters .search {
        flex: 1 1 220px;
      }
      .filters .filter {
        min-width: 140px;
      }
      .profile-select {
        min-width: 200px;
      }
      .bulk {
        align-items: center;
        background: color-mix(in srgb, var(--primary-color) 8%, transparent);
        display: flex;
        flex-wrap: wrap;
        gap: 8px 10px;
        padding: 10px 20px;
      }
      .table-wrap {
        border-top: 1px solid var(--divider-color);
        height: max(420px, calc(100vh - 420px));
        position: relative;
      }
      ha-data-table {
        height: 100%;
        --data-table-border-width: 0;
      }
      .table-busy {
        position: absolute;
        right: 16px;
        top: 12px;
      }
      .cell-name {
        display: flex;
        flex-direction: column;
        min-width: 0;
      }
      .cell-name .secondary {
        overflow: hidden;
        text-overflow: ellipsis;
      }
      .row-icon {
        color: var(--secondary-text-color);
      }
      .head-actions {
        display: flex;
        flex-wrap: wrap;
        gap: 6px;
      }
      .editor {
        padding: 0 0 4px;
      }
      ha-code-editor {
        --code-mirror-max-height: 65vh;
        display: block;
      }
      .fallback-editor {
        border: none;
        font-family: var(--code-font-family, ui-monospace, monospace);
        font-size: 13px;
        min-height: 60vh;
        padding: 16px 20px;
        resize: vertical;
        width: 100%;
      }
      .impact {
        border-collapse: collapse;
        width: 100%;
      }
      .impact th,
      .impact td {
        border-bottom: 1px solid var(--divider-color);
        font-size: 13.5px;
        padding: 10px 8px;
        text-align: left;
      }
      .impact th {
        color: var(--secondary-text-color);
        font-weight: 500;
      }
      .impact tr:last-child td {
        border-bottom: none;
      }
    `
    ];
  }
}
customElements.get("mcpguard-access") || customElements.define("mcpguard-access", ut);
const ye = [
  { id: "connections", label: "Connections" },
  { id: "activity", label: "Activity" },
  { id: "profiles", label: "Profiles" },
  { id: "entities", label: "Entities" },
  { id: "config", label: "Config" }
], be = ["profiles", "entities", "config"], $e = [
  {
    value: "quiet",
    label: "Quiet",
    icon: "mdi:weather-night",
    help: "Only AI anytime entities work, and nothing is sent to your phone."
  },
  {
    value: "locked",
    label: "Locked",
    icon: "mdi:lock-outline",
    help: "Clients reach only AI anytime entities until you unlock them from the prompt on your phone."
  },
  {
    value: "open",
    label: "Open",
    icon: "mdi:lock-open-variant-outline",
    help: "Clients can use everything their profile allows."
  }
], _t = { allow: "Allowed", deny: "Denied", ask: "Asked" };
function xe(l) {
  if (!l || typeof l != "object") return [];
  const e = l, t = e.target && typeof e.target == "object" ? e.target : {}, s = [e.entity_ids, e.entity_id, t.entity_id].flatMap((a) => Array.isArray(a) ? a : a ? [a] : []).filter((a) => typeof a == "string").flatMap((a) => a.split(",")).map((a) => a.trim().toLowerCase()).filter((a) => /^[a-z_]+\.[a-z0-9_]+$/.test(a));
  return [...new Set(s)].slice(0, 20);
}
function ft(l) {
  const e = Math.round(l / 60);
  if (e < 60) return `${e}m`;
  const t = Math.floor(e / 60), i = e % 60;
  return i ? `${t}h ${i}m` : `${t}h`;
}
function we(l) {
  try {
    Promise.resolve(l()).catch(() => {
    });
  } catch {
  }
}
const ke = {
  kill_switch: "MCP Guard was off",
  rate_limit: "rate limited",
  policy_invalid: "policy invalid",
  profile_missing: "profile missing",
  audit_unavailable: "audit storage unavailable",
  empty: "no entity matched",
  group_depth: "groups nested too deep",
  invariant: "always denied",
  locked: "locked (not AI anytime)",
  quiet: "quiet mode",
  unresolved: "entity missing or hidden",
  read_denied: "not readable",
  default: "not labelled",
  "limit:entities_per_call": "too many entities in one call"
};
function Ae(l) {
  return ke[l] ? ke[l] : l.startsWith("label:") ? `label ${l.slice(6).replaceAll("_", " ")}` : l.replaceAll("_", " ");
}
class mt extends T {
  constructor() {
    super(), this._connected = !1, this._loadRequested = !1, this._seq = 0, this._liveGeneration = 0, this._liveReloadPending = !1, this._onLocation = () => {
      if (!this._connected) return;
      const e = this._tabFromLocation();
      e !== this._tab && (this._tab = e, this._actionError = "", this.hass && this._load(!0));
    }, this._onTabKeydown = (e) => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
      e.preventDefault();
      const i = ye.map((r) => r.id);
      let s = i.indexOf(this._tab);
      e.key === "Home" ? s = 0 : e.key === "End" ? s = i.length - 1 : s = (s + (e.key === "ArrowRight" ? 1 : -1) + i.length) % i.length;
      const a = i[s];
      this._navigate(a), this.updateComplete.then(() => {
        this.renderRoot.querySelector(`#tab-${a}`)?.focus();
      });
    }, this._tab = "connections", this._loading = !1, this._loadError = "", this._actionError = "", this._profiles = [], this._clients = [], this._connections = [], this._requests = [], this._records = [], this._decisionFilter = "all", this._busy = "", this._revokeTarget = void 0, this._revokeError = "", this._createOpen = !1, this._createName = "", this._createProfile = "", this._createError = "", this._creating = !1, this._createdToken = "", this._copied = !1, this._status = void 0, this._copiedConnect = "", this._toggling = !1, this._clientFilter = "all", this._toolFilter = "all", this._entityFilter = "", this._facets = { clients: [], tools: [] }, this._placeFilter = { area_id: "all", floor_id: "all", integration: "all" }, this._showConnect = !1, this._expanded = "", this._showFilters = !1;
  }
  static {
    this.properties = {
      hass: { attribute: !1 },
      narrow: { type: Boolean },
      route: { attribute: !1 },
      panel: { attribute: !1 },
      _tab: { state: !0 },
      _loading: { state: !0 },
      _loadError: { state: !0 },
      _actionError: { state: !0 },
      _profiles: { state: !0 },
      _clients: { state: !0 },
      _connections: { state: !0 },
      _requests: { state: !0 },
      _records: { state: !0 },
      _decisionFilter: { state: !0 },
      _busy: { state: !0 },
      _revokeTarget: { state: !0 },
      _revokeError: { state: !0 },
      _createOpen: { state: !0 },
      _createName: { state: !0 },
      _createProfile: { state: !0 },
      _createError: { state: !0 },
      _creating: { state: !0 },
      _createdToken: { state: !0 },
      _copied: { state: !0 },
      _status: { state: !0 },
      _copiedConnect: { state: !0 },
      _toggling: { state: !0 },
      _clientFilter: { state: !0 },
      _toolFilter: { state: !0 },
      _entityFilter: { state: !0 },
      _facets: { state: !0 },
      _placeFilter: { state: !0 },
      _showConnect: { state: !0 },
      _expanded: { state: !0 },
      _showFilters: { state: !0 }
    };
  }
  connectedCallback() {
    super.connectedCallback(), this._connected = !0, window.addEventListener("popstate", this._onLocation), window.addEventListener("location-changed", this._onLocation), this._syncTabFromLocation(), this._ensureLoaded(), this._subscribeLive();
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._connected = !1, window.removeEventListener("popstate", this._onLocation), window.removeEventListener("location-changed", this._onLocation), this._dropLiveSubscription(), this._liveReloadPending = !1, this._loadRequested = !1, this._seq++, this._loading = !1;
  }
  updated(e) {
    e.has("hass") && this.hass && (this._ensureLoaded(), this._subscribeLive()), e.has("route") && this._connected && this._syncTabFromLocation();
  }
  _tabFromLocation() {
    const e = window.location.pathname, t = "/mcpguard";
    let i = e.startsWith(t) ? e.slice(t.length) : e;
    if (!e.startsWith(t) && this.route?.path) {
      const a = this.route.path;
      i = a.startsWith(t) ? a.slice(t.length) : a;
    }
    const s = i.replace(/^\/+|\/+$/g, "").split("/")[0];
    return s === "permissions" ? "profiles" : s === "activity" || s === "connections" || be.includes(s ?? "") ? s : "connections";
  }
  _syncTabFromLocation() {
    const e = this._tabFromLocation();
    e !== this._tab && (this._tab = e, this._actionError = "", this.hass && this._load(!0));
  }
  _navigate(e) {
    if (e === this._tab) return;
    this._tab = e, this._actionError = "", this._loadError = "";
    const t = e === "connections" ? "/mcpguard/connections" : `/mcpguard/${e}`;
    if (window.location.pathname !== t) {
      const i = window.history.state, s = i && typeof i == "object" ? { ...i, from: window.location.pathname } : { from: window.location.pathname };
      window.history.pushState(s, "", t), window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: !1 } }));
    }
    this.hass && this._load(!0);
  }
  /** Navigate inside Home Assistant without a page reload. */
  _goTo(e, t) {
    e.preventDefault(), window.history.pushState({ from: window.location.pathname }, "", t), window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: !1 } }));
  }
  _ensureLoaded() {
    !this._connected || !this.hass || this._loadRequested || (this._loadRequested = !0, this._load(!0));
  }
  _clearLiveTimers() {
    this._liveTimer !== void 0 && (window.clearTimeout(this._liveTimer), this._liveTimer = void 0), this._liveRetryTimer !== void 0 && (window.clearTimeout(this._liveRetryTimer), this._liveRetryTimer = void 0);
  }
  _dropLiveSubscription() {
    this._liveGeneration++, this._clearLiveTimers();
    const e = this._liveUnsub;
    this._liveUnsub = void 0, this._liveSub = void 0, e && we(e);
  }
  _subscribeLive() {
    if (!this._connected || !this.hass || this._liveSub !== void 0) return;
    this._liveRetryTimer !== void 0 && (window.clearTimeout(this._liveRetryTimer), this._liveRetryTimer = void 0);
    const e = ++this._liveGeneration;
    let t;
    try {
      t = this.hass.connection.subscribeMessage(
        (i) => this._onLiveEvent(i),
        { type: "mcpguard/subscribe" }
      );
    } catch {
      this._scheduleLiveRetry();
      return;
    }
    this._liveSub = t, t.then((i) => {
      if (!this._connected || e !== this._liveGeneration) {
        we(i);
        return;
      }
      this._liveUnsub = i, this._liveReloadPending && (this._liveReloadPending = !1, this._load(!1));
    }).catch(() => {
      e === this._liveGeneration && (this._liveSub = void 0, this._scheduleLiveRetry());
    });
  }
  _scheduleLiveRetry(e = 3e3) {
    !this._connected || this._liveRetryTimer !== void 0 || (this._liveRetryTimer = window.setTimeout(() => {
      this._liveRetryTimer = void 0, this._subscribeLive();
    }, e));
  }
  _onLiveEvent(e) {
    if (this._connected) {
      if (e?.kind === "reload") {
        this._liveReloadPending = !0, this._dropLiveSubscription(), this._scheduleLiveRetry(500);
        return;
      }
      this._scheduleRefresh();
    }
  }
  _scheduleRefresh() {
    this._connected && (this._liveTimer !== void 0 && window.clearTimeout(this._liveTimer), this._liveTimer = window.setTimeout(() => {
      this._liveTimer = void 0, this._connected && this.hass && this._load(!1);
    }, 200));
  }
  _ensureCreateProfile() {
    const e = this._noAskProfiles();
    e.some((t) => t.name === this._createProfile) || (this._createProfile = e[0]?.name ?? "");
  }
  _noAskProfiles() {
    return this._profiles.filter((e) => !e.ask_tier);
  }
  async _load(e) {
    if (!this.hass || !this._connected) return;
    const t = this.hass, i = ++this._seq;
    e && (this._loading = !0, this._loadError = ""), this._loadStatus(i);
    try {
      if (this._tab === "connections") {
        const [s, a] = await Promise.all([
          t.callWS({ type: "mcpguard/connections/list" }),
          t.callWS({ type: "mcpguard/connections/requests/list" })
        ]);
        if (i !== this._seq) return;
        this._connections = s.connections, this._requests = a.requests;
        let r = "";
        try {
          const h = await t.callWS({ type: "mcpguard/profiles/list" });
          if (i !== this._seq) return;
          this._profiles = h.profiles, this._clients = h.clients, this._ensureCreateProfile();
        } catch (h) {
          r = g(h);
        }
        if (i !== this._seq) return;
        this._loadError = r;
      } else if (this._tab === "activity") {
        const s = { type: "mcpguard/audit/query", limit: 100 };
        this._decisionFilter !== "all" && (s.decision = this._decisionFilter), this._clientFilter !== "all" && (s.client = this._clientFilter), this._toolFilter !== "all" && (s.tool = this._toolFilter);
        const a = this._entityFilter.trim().toLowerCase();
        a && (s.entity_id = a);
        for (const [h, o] of Object.entries(this._placeFilter))
          o !== "all" && (s[h] = o);
        const r = await t.callWS(s);
        if (i !== this._seq) return;
        this._records = r.records, this._facets = r.facets ?? { clients: [], tools: [] }, this._loadError = "";
      } else {
        if (await this._access()?.reload(), i !== this._seq) return;
        this._loadError = "";
      }
    } catch (s) {
      i === this._seq && (this._loadError = g(s));
    } finally {
      i === this._seq && (this._loading = !1);
    }
  }
  async _loadStatus(e) {
    if (this.hass)
      try {
        const t = await this.hass.callWS({ type: "mcpguard/status" });
        (e === this._seq || this._status === void 0) && (this._status = t);
      } catch {
      }
  }
  /** Live kill-switch state from hass.states, falling back to the last status reply. */
  _enabled() {
    const e = this._status?.kill_switch, t = e ? this.hass?.states?.[e]?.state : void 0;
    return t === "on" ? !0 : t === "off" ? !1 : this._status?.enabled;
  }
  /** Live mode from the select entity, so scenes and automations show up at once. */
  _mode() {
    const e = this._status?.mode_entity, t = e ? this.hass?.states?.[e]?.state : void 0;
    return t === "open" || t === "locked" || t === "quiet" ? t : this._status?.mode;
  }
  async _setMode(e) {
    const t = this._status?.mode_entity;
    if (!(!this.hass || !t || this._toggling || e === this._mode())) {
      this._toggling = !0, this._actionError = "";
      try {
        await this.hass.callService("select", "select_option", { entity_id: t, option: e });
      } catch (i) {
        this._actionError = g(i);
      } finally {
        this._toggling = !1, this._loadStatus(this._seq), this._load(!1);
      }
    }
  }
  async _setUnlocked(e, t) {
    if (!(!this.hass || this._busy)) {
      this._busy = "unlock", this._actionError = "";
      try {
        t && e ? await this.hass.callWS({ type: "mcpguard/connections/unlock", connection_id: e.id }) : await this.hass.callWS({
          type: "mcpguard/connections/lock",
          ...e ? { connection_id: e.id } : {}
        });
      } catch (i) {
        this._actionError = g(i);
      } finally {
        this._busy = "", await this._load(!1);
      }
    }
  }
  async _allowAnytime(e) {
    if (!(!this.hass || this._busy || e.length === 0)) {
      this._busy = "anytime", this._actionError = "";
      try {
        await this.hass.callWS({ type: "mcpguard/labels/apply", entity_ids: e, anytime: !0 });
      } catch (t) {
        this._actionError = g(t);
      } finally {
        this._busy = "", await this._load(!1);
      }
    }
  }
  async _setEnabled(e) {
    const t = this._status?.kill_switch;
    if (!(!this.hass || !t || this._toggling)) {
      this._toggling = !0, this._actionError = "";
      try {
        await this.hass.callService("switch", e ? "turn_on" : "turn_off", { entity_id: t });
      } catch (i) {
        this._actionError = g(i);
      } finally {
        this._toggling = !1, this._loadStatus(this._seq);
      }
    }
  }
  async _copyText(e, t) {
    try {
      await navigator.clipboard.writeText(t), this._copiedConnect = e, window.setTimeout(() => {
        this._copiedConnect === e && (this._copiedConnect = "");
      }, 2e3);
    } catch {
      this._actionError = "Could not copy automatically. Select the text and copy it manually.";
    }
  }
  _exportActivity() {
    const e = new Blob([JSON.stringify(this._records, null, 2)], { type: "application/json" }), t = URL.createObjectURL(e), i = document.createElement("a");
    i.href = t, i.download = `mcpguard-activity-${(/* @__PURE__ */ new Date()).toISOString().slice(0, 19).replaceAll(":", "")}.json`, i.click(), window.setTimeout(() => URL.revokeObjectURL(t), 1e3);
  }
  async _decideRequest(e, t) {
    if (!(!this.hass || this._busy)) {
      this._actionError = "", this._busy = `${t}:${e.id}`;
      try {
        await this.hass.callWS({
          type: "mcpguard/connections/requests/decide",
          request_id: e.id,
          decision: t
        });
      } catch (i) {
        this._actionError = g(i);
      } finally {
        this._busy = "", await this._load(!1);
      }
    }
  }
  async _changeProfile(e, t) {
    t.stopPropagation();
    const i = t.detail.value;
    if (!(!this.hass || this._busy || typeof i != "string" || i === e.profile)) {
      this._actionError = "", this._busy = e.id;
      try {
        await this.hass.callWS({
          type: "mcpguard/connections/set_profile",
          connection_id: e.id,
          profile: i
        });
      } catch (s) {
        this._actionError = g(s);
      } finally {
        this._busy = "", await this._load(!1);
      }
    }
  }
  _openRevoke(e) {
    this._revokeTarget = e, this._revokeError = "";
  }
  _closeRevoke() {
    this._revokeTarget = void 0, this._revokeError = "";
  }
  async _confirmRevoke() {
    const e = this._revokeTarget;
    if (!(!this.hass || !e || this._busy)) {
      this._busy = "revoke", this._revokeError = "";
      try {
        await this.hass.callWS({ type: "mcpguard/connections/revoke", connection_id: e.id }), this._closeRevoke();
      } catch (t) {
        this._revokeError = g(t);
      } finally {
        this._busy = "", await this._load(!1);
      }
    }
  }
  _openCreate() {
    this._ensureCreateProfile(), this._createOpen = !0, this._createName = "", this._createError = "", this._createdToken = "", this._copied = !1;
  }
  _closeCreate() {
    this._createOpen = !1, this._createName = "", this._createError = "", this._createdToken = "", this._copied = !1;
  }
  async _confirmCreate() {
    if (!this.hass || this._creating) return;
    const e = this._createName.trim();
    if (!e) {
      this._createError = "Enter a name for this token.";
      return;
    }
    if (!this._createProfile) {
      this._createError = "Choose a profile.";
      return;
    }
    this._creating = !0, this._createError = "";
    try {
      const t = await this.hass.callWS({
        type: "mcpguard/tokens/create_static",
        name: e,
        profile: this._createProfile
      });
      this._createdToken = t.token, this._copied = !1, await this._load(!1);
    } catch (t) {
      this._createError = g(t);
    } finally {
      this._creating = !1;
    }
  }
  async _copyToken() {
    if (this._createdToken) {
      this._createError = "";
      try {
        await navigator.clipboard.writeText(this._createdToken), this._copied = !0;
      } catch {
        this._createError = "Could not copy automatically. Select the token and copy it manually.";
      }
    }
  }
  _onFacetSelected(e, t) {
    t.stopPropagation();
    const i = t.detail.value;
    if (typeof i == "string") {
      if (e === "client") {
        if (i === this._clientFilter) return;
        this._clientFilter = i;
      } else {
        if (i === this._toolFilter) return;
        this._toolFilter = i;
      }
      this._load(!1);
    }
  }
  _onEntityFilterInput(e) {
    this._entityFilter = e.target.value ?? "", this._entityFilterTimer !== void 0 && window.clearTimeout(this._entityFilterTimer), this._entityFilterTimer = window.setTimeout(() => {
      this._entityFilterTimer = void 0, this._load(!1);
    }, 400);
  }
  _onPlaceSelected(e, t) {
    t.stopPropagation();
    const i = t.detail.value;
    typeof i != "string" || i === this._placeFilter[e] || (this._placeFilter = { ...this._placeFilter, [e]: i }, this._load(!1));
  }
  _renderPlaceFilter(e, t, i = []) {
    const s = this._placeFilter[e], a = [{ value: "all", label: `All ${t.toLowerCase()}s` }, ...i];
    return s !== "all" && !i.some((r) => r.value === s) && a.push({ value: s, label: s }), i.length === 0 && s === "all" ? c : n`<ha-select
      class="filter-select"
      label=${t}
      .options=${a}
      .value=${s}
      @selected=${(r) => this._onPlaceSelected(e, r)}
    ></ha-select>`;
  }
  _clearActivityFilters() {
    this._placeFilter = { area_id: "all", floor_id: "all", integration: "all" }, this._decisionFilter = "all", this._clientFilter = "all", this._toolFilter = "all", this._entityFilter = "", this._load(!1);
  }
  _activityFiltered() {
    return this._decisionFilter !== "all" || this._clientFilter !== "all" || this._toolFilter !== "all" || this._entityFilter.trim() !== "" || Object.values(this._placeFilter).some((e) => e !== "all");
  }
  _onDecisionFilterSelected(e) {
    e.stopPropagation();
    const t = e.detail.value;
    typeof t != "string" || t === this._decisionFilter || (this._decisionFilter = t, this._load(!1));
  }
  _formatTime(e) {
    const t = new Date(e);
    return Number.isNaN(t.getTime()) ? e : this._formatter({ month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit" }).format(
      t
    );
  }
  _formatClock(e) {
    const t = new Date(e);
    return Number.isNaN(t.getTime()) ? e : this._formatter({ hour: "2-digit", minute: "2-digit" }).format(t);
  }
  _dayLabel(e) {
    const t = new Date(e);
    if (Number.isNaN(t.getTime())) return "";
    const i = (a) => new Date(a.getFullYear(), a.getMonth(), a.getDate()).getTime(), s = Math.round((i(/* @__PURE__ */ new Date()) - i(t)) / 864e5);
    return s === 0 ? "Today" : s === 1 ? "Yesterday" : this._formatter({ weekday: "long", month: "short", day: "numeric" }).format(t);
  }
  _formatDate(e) {
    const t = new Date(e * 1e3);
    return Number.isNaN(t.getTime()) ? "" : this._formatter({ month: "short", day: "numeric", year: "numeric" }).format(t);
  }
  _formatter(e) {
    const t = this.hass?.locale?.language ?? this.hass?.language;
    try {
      return new Intl.DateTimeFormat(t || void 0, e);
    } catch {
      return new Intl.DateTimeFormat(void 0, e);
    }
  }
  _relativeTime(e) {
    if (!e) return "Never used";
    const t = new Date(e * 1e3);
    if (Number.isNaN(t.getTime())) return "Never used";
    const i = Math.max(0, Date.now() - e * 1e3);
    if (i < 6e4) return "Just now";
    const s = Math.floor(i / 6e4);
    if (s < 60) return `${s} min ago`;
    const a = Math.floor(s / 60);
    if (a < 24) return `${a} h ago`;
    const r = Math.floor(a / 24);
    return r < 30 ? `${r} d ago` : this._formatDate(e);
  }
  _entityName(e) {
    const t = this.hass?.states?.[e]?.attributes?.friendly_name;
    return typeof t == "string" && t ? t : e;
  }
  _activityTitle(e) {
    return e.event === "tool_call" ? e.tool ?? "Tool call" : e.event === "mode_changed" ? `Mode: ${$e.find((i) => i.value === e.detail?.to)?.label ?? String(e.detail?.to ?? "")}` : w(e.event);
  }
  _recordTone(e) {
    return e.decision === "allow" ? "allow" : e.decision === "deny" ? "deny" : e.decision === "ask" ? "ask" : e.event.includes("rejected") || e.event.includes("revoked") || e.event.includes("failed") ? "deny" : e.event.includes("created") || e.event.includes("approved") ? "allow" : "neutral";
  }
  /** Labelled, non-empty fields of a record; arguments and extra detail stay compact JSON. */
  _recordFields(e) {
    const t = (s) => s == null || s === "" || Array.isArray(s) && s.length === 0 || typeof s == "object" && !Array.isArray(s) && Object.keys(s).length === 0;
    return [
      ["Time", this._formatTime(e.ts)],
      ["Client", e.client],
      ["Profile", e.profile ? m(e.profile) : null],
      ["Tool", e.tool],
      ["Decision", e.decision ? _t[e.decision] ?? e.decision : null],
      ["Rule", e.rule ? Ae(e.rule) : null],
      ["Outcome", e.outcome ? w(e.outcome) : null],
      ["Entities", e.resolved_entities.map((s) => this._entityName(s)).join(", ")],
      ["Arguments", t(e.args) ? null : JSON.stringify(e.args)],
      ["Detail", t(e.detail) ? null : JSON.stringify(e.detail)],
      ["Approver", this._who(e.approver) || e.approver],
      ["Proposal", e.proposal_id],
      ["Duration", e.duration_ms !== null && e.duration_ms !== void 0 ? `${e.duration_ms} ms` : null],
      ["Record ID", e.id]
    ].filter(([, s]) => !t(s)).map(([s, a]) => [s, String(a)]);
  }
  _renderTab(e, t) {
    const i = this._tab === e;
    return n`
      <button
        id="tab-${e}"
        class="tab ${i ? "active" : ""}"
        role="tab"
        aria-selected=${i ? "true" : "false"}
        aria-controls="${e}-panel"
        tabindex=${i ? "0" : "-1"}
        @click=${() => this._navigate(e)}
      >
        ${t}
      </button>
    `;
  }
  _renderEmpty(e, t, i) {
    return n`
      <div class="empty">
        <ha-icon icon=${e}></ha-icon>
        <div class="empty-title">${t}</div>
        <div class="empty-text">${i}</div>
      </div>
    `;
  }
  _renderRequestRow(e) {
    const t = this._busy === `approve:${e.id}`, i = this._busy === `reject:${e.id}`, s = !!this._busy;
    return n`
      <div class="row">
        <div class="row-main">
          <div class="row-title"><span>${e.client}</span></div>
          <div class="row-meta">
            ${m(e.profile)} · code <span class="code">${e.words}</span>
          </div>
        </div>
        <div class="row-actions">
          <ha-button
            appearance="outlined"
            ?loading=${i}
            ?disabled=${s}
            @click=${() => {
      this._decideRequest(e, "reject");
    }}
          >
            Reject
          </ha-button>
          <ha-button
            appearance="filled"
            variant="brand"
            ?loading=${t}
            ?disabled=${s}
            @click=${() => {
      this._decideRequest(e, "approve");
    }}
          >
            Approve
          </ha-button>
        </div>
      </div>
    `;
  }
  _renderConnectionRow(e) {
    const t = e.kind === "static", i = !!this._busy, s = this._expanded === e.id, a = e.unlocked_until !== null ? Math.max(0, e.unlocked_until - Date.now() / 1e3) : 0, r = e.locked ? n`<span class="badge">Locked</span>` : e.unlocked_until !== null ? n`<span class="badge allow">Unlocked · ${ft(a)}</span>` : c, h = [
      t ? "Static token" : "Connected app",
      m(e.profile),
      e.last_used_at ? `used ${this._relativeTime(e.last_used_at).toLowerCase()}` : "never used"
    ], o = this._profiles.map((d) => ({
      value: d.name,
      label: m(d.name),
      secondary: d.ask_tier ? "Approvals enabled" : "No approval prompts",
      disabled: t && d.ask_tier
    }));
    return n`
      <div class="row conn-row">
        <div class="row-main">
          <div class="row-title"><span>${e.client_name}</span>${r}</div>
          <div class="row-meta">${h.join(" · ")}</div>
        </div>
        <div class="row-actions">
          ${e.locked && this._mode() !== "quiet" ? n`<ha-button appearance="outlined" size="s" ?disabled=${i} @click=${() => {
      this._setUnlocked(e, !0);
    }}
                >Unlock</ha-button
              >` : e.unlocked_until !== null ? n`<ha-button appearance="plain" size="s" ?disabled=${i} @click=${() => {
      this._setUnlocked(e, !1);
    }}
                  >Lock</ha-button
                >` : c}
          <ha-icon-button
            .label=${s ? "Hide details" : "More"}
            aria-expanded=${s ? "true" : "false"}
            @click=${() => {
      this._expanded = s ? "" : e.id;
    }}
          >
            <ha-icon icon=${s ? "mdi:chevron-up" : "mdi:dots-horizontal"}></ha-icon>
          </ha-icon-button>
        </div>
      </div>
      ${s ? n`<div class="conn-details">
            <ha-select
              class="profile-select"
              label="Profile"
              .options=${o}
              .value=${e.profile}
              .disabled=${i || o.length === 0}
              @selected=${(d) => {
      this._changeProfile(e, d);
    }}
            ></ha-select>
            <span class="row-meta"
              >Created ${this._formatDate(e.created_at)}${e.last_ip ? ` · last IP ${e.last_ip}` : ""}${t ? " · never asks for approval" : ""}</span
            >
            <ha-button appearance="plain" variant="danger" size="s" ?disabled=${i} @click=${() => this._openRevoke(e)}
              >Revoke</ha-button
            >
          </div>` : c}
    `;
  }
  _renderCopyLine(e, t, i) {
    return n`
      <div class="copy-line">
        <div class="copy-label">${t}</div>
        <div class="token-box">
          <code>${i}</code>
          <ha-button appearance="outlined" size="s" @click=${() => {
      this._copyText(e, i);
    }}>
            ${this._copiedConnect === e ? "Copied" : "Copy"}
          </ha-button>
        </div>
      </div>
    `;
  }
  _renderConnect() {
    const e = this._status;
    if (!e) return c;
    const t = e.connector_url;
    return n`
      <ha-card>
        <div class="card-head"><h2 class="card-title">Connect an agent</h2></div>
        <div class="card-body padded connect">
          ${t ? n`
                ${this._renderCopyLine("url", "Connector URL", t)}
                <p class="hint">Add this URL to your agent as a remote MCP server. New agents need approval on your phone.</p>
              ` : n`<ha-alert alert-type="warning">
                MCP Guard has no HTTPS external URL, so agents cannot connect. Set up remote access or an external URL,
                then reconfigure MCP Guard.
              </ha-alert>`}
        </div>
      </ha-card>
    `;
  }
  _renderConnections() {
    const e = this._noAskProfiles();
    return n`
      <div class="stack">
        ${this._connections.length === 0 || this._showConnect || !this._status?.connector_url ? this._renderConnect() : c}
        ${this._requests.length ? n`
              <ha-card>
                <div class="card-head">
                  <h2 class="card-title">Waiting for approval</h2>
                </div>
                <div class="card-body">${this._requests.map((t) => this._renderRequestRow(t))}</div>
              </ha-card>
            ` : c}
        <ha-card>
          <div class="card-head">
            <h2 class="card-title">Connections</h2>
            <div class="head-actions">
              ${this._connections.some((t) => t.unlocked_until !== null) ? n`<ha-button
                    appearance="plain"
                    ?disabled=${!!this._busy}
                    @click=${() => {
      this._setUnlocked(null, !1);
    }}
                    >Lock all</ha-button
                  >` : c}
              ${this._connections.length && this._status?.connector_url ? n`<ha-button
                    appearance="plain"
                    @click=${() => {
      this._showConnect = !this._showConnect;
    }}
                    >${this._showConnect ? "Hide URL" : "Connect"}</ha-button
                  >` : c}
              <ha-button
                appearance="plain"
                ?disabled=${e.length === 0 || !!this._busy}
                @click=${this._openCreate}
              >
                Static token
              </ha-button>
            </div>
          </div>
          <div class="card-body">
            ${this._connections.length === 0 ? this._renderEmpty(
      "mdi:link-variant",
      "No connections yet",
      "Add the connector URL to an agent, or create a static token for one that runs unattended."
    ) : this._connections.map((t) => this._renderConnectionRow(t))}
          </div>
        </ha-card>
      </div>
    `;
  }
  /** Facet values as options; keep the current value even if it has scrolled out of the log. */
  _facetOptions(e, t) {
    return (t !== "all" && !e.includes(t) ? [t, ...e] : e).map((s) => ({ value: s, label: s }));
  }
  /** A user ID or name from the audit log, as a name where this browser knows it. */
  _who(e) {
    if (typeof e != "string" || !e) return "";
    const t = this.hass?.user;
    return t && e === t.id ? t.name ?? "" : /^[0-9a-f]{32}$/.test(e) ? "" : e;
  }
  /** "Kitchen lights", "Kitchen lights, Bedside lamp" or "Kitchen lights and 3 more". */
  _entitySummary(e) {
    if (e.length === 0) return "";
    const t = e.map((i) => this._entityName(i));
    return t.length <= 2 ? t.join(", ") : `${t[0]} and ${t.length - 1} more`;
  }
  _renderActivityRecord(e) {
    const t = e.detail?.lock_blocked ? xe(e.args) : [], i = t.length ? "ask" : this._recordTone(e) === "deny" ? "deny" : "", s = e.client ?? this._connections.find((o) => o.id === e.connection_id)?.client_name ?? null, a = [];
    s && a.push(s), e.event === "mode_changed" ? e.detail?.source === "quiet_hours" ? a.push("quiet hours") : this._who(e.detail?.user_id) && a.push(`by ${this._who(e.detail?.user_id)}`) : e.event === "unlocked" && e.detail?.via && a.push(e.detail.via === "phone" ? "from the phone" : `from the ${String(e.detail.via).replaceAll("_", " ")}`), e.decision === "deny" ? a.push(e.rule ? `denied: ${Ae(e.rule).toLowerCase()}` : "denied") : e.decision === "ask" && a.push("needs approval"), e.outcome && !["ok", "denied", "approval_unavailable", e.event].includes(e.outcome) && a.push(e.outcome.replaceAll("_", " "));
    const r = xe(e.args), h = this._entitySummary(t.length ? [] : r.length ? r : e.resolved_entities);
    return h && a.push(h), n`
      <details class="log-row ${i}">
        <summary>
          <span class="log-time">${this._formatClock(e.ts)}</span>
          <span class="log-title">${this._activityTitle(e)}</span>
          <span class="log-meta">${a.join(" · ")}</span>
        </summary>
        <dl class="fields">
          ${this._recordFields(e).map(([o, d]) => n`<dt>${o}</dt><dd>${d}</dd>`)}
        </dl>
      </details>
      ${t.length ? n`<div class="log-note">
            Locked out of ${t.map((o) => this._entityName(o)).join(", ")}
            <ha-button size="s" appearance="plain" ?disabled=${!!this._busy} @click=${() => {
      this._allowAnytime(t);
    }}
              >Allow anytime</ha-button
            >
          </div>` : c}
    `;
  }
  /** Records with a heading whenever the day changes. */
  _renderActivityList() {
    let e = "";
    return this._records.map((t) => {
      const i = this._dayLabel(t.ts), s = i !== e ? n`<div class="log-day">${i}</div>` : c;
      return e = i, n`${s}${this._renderActivityRecord(t)}`;
    });
  }
  /** Active Activity filters as removable chips, shown while the filter panel is closed. */
  _renderFilterChips() {
    const e = [];
    this._decisionFilter !== "all" && e.push([w(this._decisionFilter), () => this._decisionFilter = "all"]), this._clientFilter !== "all" && e.push([this._clientFilter, () => this._clientFilter = "all"]), this._toolFilter !== "all" && e.push([this._toolFilter, () => this._toolFilter = "all"]);
    for (const [t, i] of Object.entries(this._placeFilter)) {
      if (i === "all") continue;
      const a = ((t === "area_id" ? this._facets.areas : t === "floor_id" ? this._facets.floors : this._facets.integrations) ?? []).find((r) => r.value === i)?.label ?? i;
      e.push([a, () => this._placeFilter = { ...this._placeFilter, [t]: "all" }]);
    }
    return e.map(
      ([t, i]) => n`<button
        class="chip"
        title="Remove filter"
        @click=${() => {
        i(), this._load(!1);
      }}
      >
        ${t}<ha-icon icon="mdi:close"></ha-icon>
      </button>`
    );
  }
  _renderActivity() {
    const e = [
      { value: "all", label: "All decisions" },
      { value: "allow", label: "Allowed" },
      { value: "deny", label: "Denied" },
      { value: "ask", label: "Asked" }
    ];
    return n`
      <div class="stack">
        <ha-card>
          <div class="card-head">
            <h2 class="card-title">Activity</h2>
            <ha-icon-button .label=${"Export"} ?disabled=${this._records.length === 0} @click=${this._exportActivity}>
              <ha-icon icon="mdi:download"></ha-icon>
            </ha-icon-button>
          </div>
          <div class="filters">
            <ha-input
              class="filter-input"
              label="Entity"
              placeholder="light.kitchen"
              .value=${this._entityFilter}
              @input=${this._onEntityFilterInput}
            ></ha-input>
            <ha-button
              appearance="plain"
              size="s"
              @click=${() => {
      this._showFilters = !this._showFilters;
    }}
            >
              <ha-icon slot="start" icon="mdi:filter-variant"></ha-icon>${this._showFilters ? "Hide filters" : "Filters"}
            </ha-button>
            ${this._showFilters ? c : this._renderFilterChips()}
            ${this._activityFiltered() ? n`<ha-button appearance="plain" size="s" @click=${this._clearActivityFilters}>Clear</ha-button>` : c}
          </div>
          ${this._showFilters ? n`<div class="filters">
                <ha-select
                  class="filter-select"
                  label="Decision"
                  .options=${e}
                  .value=${this._decisionFilter}
                  @selected=${this._onDecisionFilterSelected}
                ></ha-select>
                <ha-select
                  class="filter-select"
                  label="Client"
                  .options=${[
      { value: "all", label: "All clients" },
      ...this._facetOptions(this._facets.clients, this._clientFilter)
    ]}
                  .value=${this._clientFilter}
                  @selected=${(t) => this._onFacetSelected("client", t)}
                ></ha-select>
                <ha-select
                  class="filter-select"
                  label="Tool"
                  .options=${[{ value: "all", label: "All tools" }, ...this._facetOptions(this._facets.tools, this._toolFilter)]}
                  .value=${this._toolFilter}
                  @selected=${(t) => this._onFacetSelected("tool", t)}
                ></ha-select>
                ${this._renderPlaceFilter("area_id", "Area", this._facets.areas)}
                ${this._renderPlaceFilter("floor_id", "Floor", this._facets.floors)}
                ${this._renderPlaceFilter("integration", "Integration", this._facets.integrations)}
              </div>` : c}
          <div class="card-body log">
            ${this._records.length === 0 ? this._activityFiltered() ? this._renderEmpty("mdi:filter-variant", "No matching activity", "Try other filters, or clear them.") : this._renderEmpty("mdi:history", "No activity yet", "Tool calls and connection events will appear here.") : this._renderActivityList()}
          </div>
        </ha-card>
      </div>
    `;
  }
  _renderRevokeDialog() {
    const e = this._revokeTarget;
    if (!e) return c;
    const t = this._busy === "revoke";
    return n`
      <ha-dialog open header-title="Revoke connection?" ?prevent-scrim-close=${t} @closed=${this._closeRevoke}>
        <div class="dialog-body">
          <p class="dialog-text">
            Revoke access for <strong>${e.client_name}</strong>? Its tokens stop working immediately.
          </p>
          ${this._revokeError ? n`<ha-alert alert-type="error">${this._revokeError}</ha-alert>` : c}
        </div>
        <div slot="footer" class="dialog-actions">
          <ha-button appearance="plain" ?disabled=${t} @click=${this._closeRevoke}>Cancel</ha-button>
          <ha-button
            appearance="filled"
            variant="danger"
            ?loading=${t}
            ?disabled=${t}
            @click=${() => {
      this._confirmRevoke();
    }}
          >
            Revoke
          </ha-button>
        </div>
      </ha-dialog>
    `;
  }
  _renderCreateDialog() {
    if (!this._createOpen) return c;
    const e = this._noAskProfiles().map((i) => ({
      value: i.name,
      label: m(i.name),
      secondary: "No approval prompts"
    })), t = !!this._createdToken;
    return n`
      <ha-dialog
        open
        header-title=${t ? "Static token created" : "Create static token"}
        ?prevent-scrim-close=${t || this._creating}
        @closed=${this._closeCreate}
      >
        <div class="dialog-body">
          ${t ? n`
                <ha-alert alert-type="warning" title="Copy this token now">
                  It won't be shown again. Store it somewhere safe.
                </ha-alert>
                <div class="token-box">
                  <code>${this._createdToken}</code>
                  <ha-button appearance="outlined" size="s" @click=${() => {
      this._copyToken();
    }}>
                    ${this._copied ? "Copied" : "Copy"}
                  </ha-button>
                </div>
              ` : n`
                <div class="field">
                  <ha-input
                    label="Name"
                    placeholder="e.g. Nightly automation"
                    maxlength="64"
                    autocomplete="off"
                    autofocus
                    .value=${this._createName}
                    @input=${(i) => {
      this._createName = i.target.value ?? "", this._createError && (this._createError = "");
    }}
                    @keydown=${(i) => {
      i.key === "Enter" && !this._creating && (i.preventDefault(), this._confirmCreate());
    }}
                  ></ha-input>
                </div>
                <div class="field">
                  <ha-select
                    label="Profile"
                    helper="Static tokens cannot use profiles with approval prompts."
                    .options=${e}
                    .value=${this._createProfile}
                    .disabled=${this._creating || e.length === 0}
                    @selected=${(i) => {
      i.stopPropagation();
      const s = i.detail.value;
      typeof s == "string" && (this._createProfile = s);
    }}
                  ></ha-select>
                </div>
              `}
          ${this._createError ? n`<ha-alert alert-type="error">${this._createError}</ha-alert>` : c}
        </div>
        <div slot="footer" class="dialog-actions">
          ${t ? n`<ha-button appearance="filled" variant="brand" @click=${this._closeCreate}>Done</ha-button>` : n`
                <ha-button appearance="plain" ?disabled=${this._creating} @click=${this._closeCreate}>Cancel</ha-button>
                <ha-button
                  appearance="filled"
                  variant="brand"
                  ?loading=${this._creating}
                  ?disabled=${this._creating}
                  @click=${() => {
      this._confirmCreate();
    }}
                >
                  Create token
                </ha-button>
              `}
        </div>
      </ha-dialog>
    `;
  }
  _renderContent() {
    return this._loading && !this._isAccess() ? n`
        <div class="loading">
          <ha-spinner></ha-spinner>
          <span>Loading…</span>
        </div>
      ` : this._tab === "connections" ? this._renderConnections() : this._tab === "activity" ? this._renderActivity() : c;
  }
  _renderStatus() {
    const e = this._status;
    if (!e) return c;
    const t = this._enabled(), i = e.issues.length;
    return n`
      ${t === !1 ? n`<ha-alert alert-type="warning" class="page-alert" title="MCP Guard is off">
            Every agent call is denied until you turn it back on.
            <ha-button
              slot="action"
              class="alert-action"
              appearance="filled"
              variant="brand"
              ?loading=${this._toggling}
              ?disabled=${this._toggling || !e.kill_switch}
              @click=${() => {
      this._setEnabled(!0);
    }}
              >Turn on</ha-button
            >
          </ha-alert>` : c}
      ${e.policy_valid ? c : n`<ha-alert alert-type="error" class="page-alert" title="Policy is invalid">
            MCP Guard denies every agent call until the policy is fixed. See Repairs for the error.
          </ha-alert>`}
      ${i ? n`<ha-alert alert-type="warning" class="page-alert">
            ${i === 1 ? "1 MCP Guard issue needs" : `${i} MCP Guard issues need`} attention.
            <a
              slot="action"
              class="alert-link"
              href="/config/repairs"
              @click=${(s) => this._goTo(s, "/config/repairs")}
              >Open Repairs</a
            >
          </ha-alert>` : c}
    `;
  }
  /** Quiet · Locked · Open (the mode select) and an On toggle (the kill switch), on the title row. */
  _renderModeSwitch() {
    const e = this._status;
    if (!e) return c;
    const t = this._enabled(), i = this._mode() ?? "locked", s = e.quiet_hours;
    return n`
      <div class="mode-group" role="radiogroup" aria-label="Access mode">
        ${$e.map(
      (a) => n`<button
            class="segment ${a.value === i ? "active" : ""}"
            role="radio"
            aria-checked=${a.value === i ? "true" : "false"}
            title=${a.value === "quiet" && s ? `${a.help} Quiet hours ${s.start}–${s.end}.` : a.help}
            ?disabled=${this._toggling || !e.mode_entity || t === !1}
            @click=${() => {
        this._setMode(a.value);
      }}
          >
            <ha-icon icon=${a.icon}></ha-icon><span>${a.label}</span>
          </button>`
    )}
      </div>
      <label class="power" title="Agent access. Off denies every agent call.">
        <ha-switch
          .checked=${t !== !1}
          ?disabled=${this._toggling || !e.kill_switch}
          @change=${(a) => {
      this._setEnabled(a.target.checked);
    }}
        ></ha-switch>
        <span>${t === !1 ? "Off" : "On"}</span>
      </label>
    `;
  }
  _renderTabPanel() {
    const e = this._tab;
    return n`
      <div id="${e}-panel" class="tab-panel" role="tabpanel" aria-labelledby="tab-${e}">
        ${this._renderContent()}
        <!-- One element for all three access tabs, so an unsaved draft survives switching between them. -->
        <mcpguard-access
          .hass=${this.hass}
          .narrow=${this.narrow}
          .view=${this._isAccess() ? e : "profiles"}
          ?hidden=${!this._isAccess()}
          @mcpguard-navigate=${(t) => this._navigate(t.detail.view)}
        ></mcpguard-access>
      </div>
    `;
  }
  _isAccess() {
    return be.includes(this._tab);
  }
  _access() {
    return this.shadowRoot?.querySelector("mcpguard-access") ?? null;
  }
  render() {
    return n`
      <div class="page">
        <div class="page-header">
          <div class="heading">
            <div class="title-row">
              ${this.narrow ? n`<ha-menu-button .hass=${this.hass} .narrow=${this.narrow}></ha-menu-button>` : n`<ha-icon icon="mcpguard:logo"></ha-icon>`}
              <h1>MCP Guard</h1>
            </div>
          </div>
          <div class="header-controls">
            ${this._renderModeSwitch()}
            <ha-icon-button .label=${"Refresh"} ?disabled=${this._loading} @click=${() => {
      this._load(!0);
    }}>
              <ha-icon icon="mdi:refresh"></ha-icon>
            </ha-icon-button>
          </div>
        </div>
        ${this._renderStatus()}
        <nav
          class="tabs"
          role="tablist"
          aria-label="MCP Guard sections"
          aria-orientation="horizontal"
          @keydown=${this._onTabKeydown}
        >
          ${ye.map((e) => this._renderTab(e.id, e.label))}
        </nav>
        ${this._actionError ? n`<ha-alert
              alert-type="error"
              class="page-alert"
              dismissable
              @alert-dismissed-clicked=${() => {
      this._actionError = "";
    }}
              >${this._actionError}</ha-alert
            >` : c}
        ${this._loadError ? n`<ha-alert
              alert-type="error"
              class="page-alert"
              dismissable
              @alert-dismissed-clicked=${() => {
      this._loadError = "";
    }}
              >${this._loadError}</ha-alert
            >` : c}
        ${this._renderTabPanel()} ${this._renderRevokeDialog()} ${this._renderCreateDialog()}
      </div>
    `;
  }
  static {
    this.styles = ee`
    :host {
      display: block;
      color: var(--primary-text-color);
      box-sizing: border-box;
    }
    *,
    *::before,
    *::after {
      box-sizing: border-box;
    }
    /* One width for every tab, so switching tabs never moves the header or tabs. */
    .page {
      max-width: 1200px;
      margin: 0 auto;
      padding: 20px 16px 48px;
    }
    .page-header {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 16px;
      margin-bottom: 12px;
    }
    .heading {
      min-width: 0;
    }
    .title-row {
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .title-row ha-icon {
      color: var(--primary-color);
      --mdc-icon-size: 28px;
    }
    .title-row ha-menu-button {
      /* HA hides the sidebar on narrow screens; panels must offer their own toggle. */
      margin: -8px 0 -8px -8px;
      color: var(--primary-text-color);
    }
    h1 {
      margin: 0;
      white-space: nowrap;
      font-size: 24px;
      font-weight: 500;
      line-height: 1.25;
      letter-spacing: 0;
    }
    .page-header ha-icon-button {
      flex-shrink: 0;
      color: var(--secondary-text-color);
    }
    .tabs {
      display: flex;
      gap: 4px;
      border-bottom: 1px solid var(--divider-color);
      margin-bottom: 20px;
      overflow-x: auto;
      scrollbar-width: none;
    }
    .tabs::-webkit-scrollbar {
      display: none;
    }
    .tab {
      appearance: none;
      background: none;
      border: none;
      border-bottom: 2px solid transparent;
      border-radius: 6px 6px 0 0;
      color: var(--secondary-text-color);
      cursor: pointer;
      font: inherit;
      font-size: 14px;
      font-weight: 500;
      margin-bottom: -1px;
      padding: 12px 16px;
      white-space: nowrap;
    }
    .tab:hover {
      color: var(--primary-text-color);
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.08));
    }
    .tab.active {
      color: var(--primary-color);
      border-bottom-color: var(--primary-color);
    }
    .tab:focus-visible {
      outline: 2px solid var(--primary-color);
      outline-offset: -2px;
    }
    .page-alert {
      display: block;
      margin-bottom: 16px;
    }
    .stack {
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    ha-card {
      overflow: hidden;
    }
    .card-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 12px;
      padding: 16px 20px;
      border-bottom: 1px solid var(--divider-color);
    }
    .card-title {
      margin: 0;
      font-size: 16px;
      font-weight: 500;
      line-height: 1.35;
    }
    .card-subtitle {
      margin: 2px 0 0;
      color: var(--secondary-text-color);
      font-size: 13px;
      line-height: 1.4;
    }
    .card-body {
      padding: 4px 20px;
    }
    .card-body.padded {
      padding: 16px 20px;
    }
    .row {
      display: flex;
      align-items: center;
      gap: 14px;
      padding: 14px 0;
    }
    .row + .row {
      border-top: 1px solid var(--divider-color);
    }
    .row-main {
      display: flex;
      flex: 1;
      flex-direction: column;
      gap: 3px;
      min-width: 0;
    }
    .row-title {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      font-size: 14px;
      font-weight: 500;
      gap: 8px;
      line-height: 1.35;
      overflow-wrap: anywhere;
    }
    .row-meta {
      color: var(--secondary-text-color);
      font-size: 12.5px;
      line-height: 1.45;
      overflow-wrap: anywhere;
    }
    .row-actions {
      align-items: center;
      display: flex;
      flex-shrink: 0;
      gap: 8px;
    }
    .profile-select {
      min-width: 170px;
    }
    .filter-select {
      min-width: 170px;
    }
    .badge {
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
      border: 1px solid transparent;
      border-radius: 999px;
      color: var(--secondary-text-color);
      display: inline-flex;
      font-size: 11px;
      font-weight: 500;
      line-height: 18px;
      padding: 0 8px;
      white-space: nowrap;
    }
    .badge.allow {
      background: rgba(67, 160, 71, 0.12);
      background: color-mix(in srgb, var(--success-color, #43a047) 12%, transparent);
      color: var(--success-color, #43a047);
    }
    .badge.deny {
      background: rgba(219, 68, 55, 0.12);
      background: color-mix(in srgb, var(--error-color, #db4437) 12%, transparent);
      color: var(--error-color, #db4437);
    }
    .badge.ask {
      background: rgba(255, 152, 0, 0.14);
      background: color-mix(in srgb, var(--warning-color, #ff9800) 14%, transparent);
      color: var(--warning-color, #ff9800);
    }
    .code {
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
      border-radius: 6px;
      font-family: var(--code-font-family, ui-monospace, SFMono-Regular, Menlo, monospace);
      font-size: 12.5px;
      letter-spacing: 0.06em;
      padding: 2px 7px;
      white-space: nowrap;
    }
    .loading {
      align-items: center;
      color: var(--secondary-text-color);
      display: flex;
      flex-direction: column;
      gap: 12px;
      padding: 48px 16px;
      font-size: 13px;
    }
    .empty {
      align-items: center;
      color: var(--secondary-text-color);
      display: flex;
      flex-direction: column;
      gap: 6px;
      padding: 36px 16px;
      text-align: center;
    }
    .empty ha-icon {
      --mdc-icon-size: 34px;
      opacity: 0.7;
    }
    .empty-title {
      color: var(--primary-text-color);
      font-size: 14px;
      font-weight: 500;
    }
    .empty-text {
      font-size: 13px;
      line-height: 1.45;
      max-width: 360px;
    }
    .fields {
      display: grid;
      font-size: 12.5px;
      gap: 4px 12px;
      grid-template-columns: max-content minmax(0, 1fr);
      line-height: 1.45;
      margin: 6px 0 0;
    }
    .fields dt {
      color: var(--secondary-text-color);
    }
    .fields dd {
      margin: 0;
      overflow-wrap: anywhere;
    }
    .connect {
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .connect .hint {
      margin: 0;
    }
    .copy-line {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .copy-label {
      color: var(--secondary-text-color);
      font-size: 13px;
      font-weight: 500;
    }
    .head-actions {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      justify-content: flex-end;
    }
    .header-controls {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      gap: 8px 12px;
      justify-content: flex-end;
    }
    .mode-group {
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
      border-radius: 999px;
      display: inline-flex;
      gap: 2px;
      padding: 3px;
    }
    .segment {
      align-items: center;
      background: none;
      border: 0;
      border-radius: 999px;
      color: var(--secondary-text-color);
      cursor: pointer;
      display: inline-flex;
      font: inherit;
      font-size: 13px;
      font-weight: 500;
      gap: 4px;
      padding: 5px 12px;
    }
    .segment ha-icon {
      --mdc-icon-size: 16px;
    }
    .segment.active {
      background: var(--card-background-color, #fff);
      box-shadow: 0 1px 2px rgba(0, 0, 0, 0.15);
      color: var(--primary-text-color);
    }
    .segment:disabled {
      cursor: default;
      opacity: 0.5;
    }
    .segment:focus-visible {
      outline: 2px solid var(--primary-color);
    }
    .power {
      align-items: center;
      color: var(--secondary-text-color);
      display: inline-flex;
      font-size: 13px;
      gap: 6px;
    }
    .conn-details {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      gap: 8px 16px;
      padding: 0 0 14px;
    }
    .log-day {
      color: var(--secondary-text-color);
      font-size: 12px;
      font-weight: 500;
      letter-spacing: 0.04em;
      padding: 16px 0 6px;
      text-transform: uppercase;
    }
    .log-day:first-child {
      padding-top: 8px;
    }
    .log-row {
      border-left: 3px solid transparent;
      border-top: 1px solid var(--divider-color);
      padding: 0 0 0 10px;
    }
    .log-day + .log-row {
      border-top: 0;
    }
    .log-row.deny {
      border-left-color: var(--error-color, #db4437);
    }
    .log-row.ask {
      border-left-color: var(--warning-color, #ff9800);
    }
    .log-row summary {
      align-items: baseline;
      cursor: pointer;
      display: flex;
      flex-wrap: wrap;
      font-size: 14px;
      gap: 4px 12px;
      list-style: none;
      padding: 10px 0;
    }
    .log-row summary::-webkit-details-marker {
      display: none;
    }
    .log-time {
      color: var(--secondary-text-color);
      font-size: 12.5px;
      font-variant-numeric: tabular-nums;
      min-width: 44px;
    }
    .log-title {
      font-weight: 500;
    }
    .log-meta {
      color: var(--secondary-text-color);
      font-size: 13px;
    }
    .log-row .fields {
      margin: 0 0 12px;
    }
    .log-note {
      color: var(--secondary-text-color);
      font-size: 13px;
      margin: -6px 0 8px 13px;
    }
    .chip {
      align-items: center;
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
      border: 0;
      border-radius: 999px;
      color: var(--primary-text-color);
      cursor: pointer;
      display: inline-flex;
      font: inherit;
      font-size: 12.5px;
      gap: 4px;
      padding: 3px 6px 3px 10px;
    }
    .chip ha-icon {
      --mdc-icon-size: 14px;
    }
    .badge ha-icon {
      --mdc-icon-size: 14px;
      margin-right: 2px;
    }
    .filters {
      align-items: center;
      border-bottom: 1px solid var(--divider-color);
      display: flex;
      flex-wrap: wrap;
      gap: 8px 12px;
      padding: 12px 20px;
    }
    .filters .filter-select {
      min-width: 150px;
    }
    .filter-input {
      min-width: 180px;
    }
    @media (max-width: 700px) {
      .page-header {
        flex-wrap: wrap;
      }
      .header-controls {
        flex-wrap: nowrap;
        gap: 8px;
        justify-content: space-between;
        width: 100%;
      }
      .power span {
        display: none;
      }
    }
    .alert-action {
      /* ha-alert's action column is narrow; keep "Turn on" on one line. */
      flex-shrink: 0;
      min-width: max-content;
      white-space: nowrap;
    }
    .alert-link {
      color: var(--primary-color);
      font-weight: 500;
      white-space: nowrap;
    }
    .hint {
      color: var(--secondary-text-color);
      font-size: 13px;
      line-height: 1.45;
      margin: 12px 0 0;
    }
    .entity {
      align-items: center;
      border: 1px solid var(--divider-color);
      border-radius: 8px;
      display: flex;
      gap: 10px;
      min-width: 0;
      padding: 10px 12px;
    }
    .entity ha-icon {
      --mdc-icon-size: 20px;
      color: var(--secondary-text-color);
      flex-shrink: 0;
    }
    .dialog-body {
      display: flex;
      flex-direction: column;
      gap: 16px;
      padding-bottom: 4px;
    }
    .dialog-text {
      margin: 0;
      font-size: 14px;
      line-height: 1.5;
    }
    .dialog-actions {
      display: flex;
      gap: 8px;
      justify-content: flex-end;
      width: 100%;
    }
    .field {
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .field input {
      background: var(--card-background-color);
      border: 1px solid var(--divider-color);
      border-radius: 10px;
      color: var(--primary-text-color);
      font: inherit;
      font-size: 14px;
      height: 48px;
      outline: none;
      padding: 0 14px;
      width: 100%;
    }
    .field input:focus {
      border-color: var(--primary-color);
      box-shadow: 0 0 0 1px var(--primary-color);
    }
    .field input::placeholder {
      color: var(--secondary-text-color);
    }
    .token-box {
      align-items: center;
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.08));
      border: 1px solid var(--divider-color);
      border-radius: 8px;
      display: flex;
      gap: 8px;
      padding: 10px 12px;
    }
    .token-box code {
      flex: 1;
      font-family: var(--code-font-family, ui-monospace, SFMono-Regular, Menlo, monospace);
      font-size: 12.5px;
      min-width: 0;
      user-select: all;
      word-break: break-all;
    }
    @media (max-width: 640px) {
      .page {
        padding: 16px 12px 32px;
      }
      .card-head {
        padding: 14px 16px;
      }
      .card-body {
        padding: 4px 16px;
      }
      .card-body.padded {
        padding: 14px 16px;
      }
      .row {
        align-items: flex-start;
        flex-wrap: wrap;
      }
      .conn-row {
        flex-wrap: nowrap;
      }
      .profile-select,
      .filter-select {
        flex: 1;
        min-width: 140px;
      }
      .filter-select {
        width: 100%;
      }
      .entity-grid {
        grid-template-columns: 1fr;
      }
    }
  `;
  }
}
customElements.get("mcpguard-panel") || customElements.define("mcpguard-panel", mt);
