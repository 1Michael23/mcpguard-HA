const F = globalThis, H = F.ShadowRoot && (F.ShadyCSS === void 0 || F.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, I = /* @__PURE__ */ Symbol(), B = /* @__PURE__ */ new WeakMap();
let oe = class {
  constructor(e, t, i) {
    if (this._$cssResult$ = !0, i !== I) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = t;
  }
  get styleSheet() {
    let e = this.o;
    const t = this.t;
    if (H && e === void 0) {
      const i = t !== void 0 && t.length === 1;
      i && (e = B.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && B.set(t, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
};
const pe = (a) => new oe(typeof a == "string" ? a : a + "", void 0, I), ue = (a, ...e) => {
  const t = a.length === 1 ? a[0] : e.reduce((i, s, r) => i + ((o) => {
    if (o._$cssResult$ === !0) return o.cssText;
    if (typeof o == "number") return o;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + o + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(s) + a[r + 1], a[0]);
  return new oe(t, a, I);
}, _e = (a, e) => {
  if (H) a.adoptedStyleSheets = e.map((t) => t instanceof CSSStyleSheet ? t : t.styleSheet);
  else for (const t of e) {
    const i = document.createElement("style"), s = F.litNonce;
    s !== void 0 && i.setAttribute("nonce", s), i.textContent = t.cssText, a.appendChild(i);
  }
}, G = H ? (a) => a : (a) => a instanceof CSSStyleSheet ? ((e) => {
  let t = "";
  for (const i of e.cssRules) t += i.cssText;
  return pe(t);
})(a) : a;
const { is: fe, defineProperty: ve, getOwnPropertyDescriptor: me, getOwnPropertyNames: ge, getOwnPropertySymbols: ye, getPrototypeOf: be } = Object, M = globalThis, V = M.trustedTypes, $e = V ? V.emptyScript : "", we = M.reactiveElementPolyfillSupport, S = (a, e) => a, D = { toAttribute(a, e) {
  switch (e) {
    case Boolean:
      a = a ? $e : null;
      break;
    case Object:
    case Array:
      a = a == null ? a : JSON.stringify(a);
  }
  return a;
}, fromAttribute(a, e) {
  let t = a;
  switch (e) {
    case Boolean:
      t = a !== null;
      break;
    case Number:
      t = a === null ? null : Number(a);
      break;
    case Object:
    case Array:
      try {
        t = JSON.parse(a);
      } catch {
        t = null;
      }
  }
  return t;
} }, ne = (a, e) => !fe(a, e), J = { attribute: !0, type: String, converter: D, reflect: !1, useDefault: !1, hasChanged: ne };
Symbol.metadata ??= /* @__PURE__ */ Symbol("metadata"), M.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
let $ = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, t = J) {
    if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
      const i = /* @__PURE__ */ Symbol(), s = this.getPropertyDescriptor(e, i, t);
      s !== void 0 && ve(this.prototype, e, s);
    }
  }
  static getPropertyDescriptor(e, t, i) {
    const { get: s, set: r } = me(this.prototype, e) ?? { get() {
      return this[t];
    }, set(o) {
      this[t] = o;
    } };
    return { get: s, set(o) {
      const h = s?.call(this);
      r?.call(this, o), this.requestUpdate(e, h, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? J;
  }
  static _$Ei() {
    if (this.hasOwnProperty(S("elementProperties"))) return;
    const e = be(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(S("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(S("properties"))) {
      const t = this.properties, i = [...ge(t), ...ye(t)];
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
      for (const s of i) t.unshift(G(s));
    } else e !== void 0 && t.push(G(e));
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
    return _e(e, this.constructor.elementStyles), e;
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
      const r = (i.converter?.toAttribute !== void 0 ? i.converter : D).toAttribute(t, i.type);
      this._$Em = e, r == null ? this.removeAttribute(s) : this.setAttribute(s, r), this._$Em = null;
    }
  }
  _$AK(e, t) {
    const i = this.constructor, s = i._$Eh.get(e);
    if (s !== void 0 && this._$Em !== s) {
      const r = i.getPropertyOptions(s), o = typeof r.converter == "function" ? { fromAttribute: r.converter } : r.converter?.fromAttribute !== void 0 ? r.converter : D;
      this._$Em = s;
      const h = o.fromAttribute(t, r.type);
      this[s] = h ?? this._$Ej?.get(s) ?? h, this._$Em = null;
    }
  }
  requestUpdate(e, t, i, s = !1, r) {
    if (e !== void 0) {
      const o = this.constructor;
      if (s === !1 && (r = this[e]), i ??= o.getPropertyOptions(e), !((i.hasChanged ?? ne)(r, t) || i.useDefault && i.reflect && r === this._$Ej?.get(e) && !this.hasAttribute(o._$Eu(e, i)))) return;
      this.C(e, t, i);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, t, { useDefault: i, reflect: s, wrapped: r }, o) {
    i && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, o ?? t ?? this[e]), r !== !0 || o !== void 0) || (this._$AL.has(e) || (this.hasUpdated || i || (t = void 0), this._$AL.set(e, t)), s === !0 && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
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
        for (const [s, r] of this._$Ep) this[s] = r;
        this._$Ep = void 0;
      }
      const i = this.constructor.elementProperties;
      if (i.size > 0) for (const [s, r] of i) {
        const { wrapped: o } = r, h = this[s];
        o !== !0 || this._$AL.has(s) || h === void 0 || this.C(s, void 0, r, h);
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
$.elementStyles = [], $.shadowRootOptions = { mode: "open" }, $[S("elementProperties")] = /* @__PURE__ */ new Map(), $[S("finalized")] = /* @__PURE__ */ new Map(), we?.({ ReactiveElement: $ }), (M.reactiveElementVersions ??= []).push("2.1.2");
const q = globalThis, K = (a) => a, O = q.trustedTypes, Z = O ? O.createPolicy("lit-html", { createHTML: (a) => a }) : void 0, le = "$lit$", v = `lit$${Math.random().toFixed(9).slice(2)}$`, ce = "?" + v, xe = `<${ce}>`, b = document, T = () => b.createComment(""), P = (a) => a === null || typeof a != "object" && typeof a != "function", j = Array.isArray, ke = (a) => j(a) || typeof a?.[Symbol.iterator] == "function", z = `[ 	
\f\r]`, A = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, X = /-->/g, Q = />/g, m = RegExp(`>|${z}(?:([^\\s"'>=/]+)(${z}*=${z}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`, "g"), Y = /'/g, ee = /"/g, de = /^(?:script|style|textarea|title)$/i, Ae = (a) => (e, ...t) => ({ _$litType$: a, strings: e, values: t }), n = Ae(1), x = /* @__PURE__ */ Symbol.for("lit-noChange"), l = /* @__PURE__ */ Symbol.for("lit-nothing"), te = /* @__PURE__ */ new WeakMap(), y = b.createTreeWalker(b, 129);
function he(a, e) {
  if (!j(a) || !a.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return Z !== void 0 ? Z.createHTML(e) : e;
}
const Ee = (a, e) => {
  const t = a.length - 1, i = [];
  let s, r = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", o = A;
  for (let h = 0; h < t; h++) {
    const c = a[h];
    let u, p, d = -1, _ = 0;
    for (; _ < c.length && (o.lastIndex = _, p = o.exec(c), p !== null); ) _ = o.lastIndex, o === A ? p[1] === "!--" ? o = X : p[1] !== void 0 ? o = Q : p[2] !== void 0 ? (de.test(p[2]) && (s = RegExp("</" + p[2], "g")), o = m) : p[3] !== void 0 && (o = m) : o === m ? p[0] === ">" ? (o = s ?? A, d = -1) : p[1] === void 0 ? d = -2 : (d = o.lastIndex - p[2].length, u = p[1], o = p[3] === void 0 ? m : p[3] === '"' ? ee : Y) : o === ee || o === Y ? o = m : o === X || o === Q ? o = A : (o = m, s = void 0);
    const f = o === m && a[h + 1].startsWith("/>") ? " " : "";
    r += o === A ? c + xe : d >= 0 ? (i.push(u), c.slice(0, d) + le + c.slice(d) + v + f) : c + v + (d === -2 ? h : f);
  }
  return [he(a, r + (a[t] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
};
class R {
  constructor({ strings: e, _$litType$: t }, i) {
    let s;
    this.parts = [];
    let r = 0, o = 0;
    const h = e.length - 1, c = this.parts, [u, p] = Ee(e, t);
    if (this.el = R.createElement(u, i), y.currentNode = this.el.content, t === 2 || t === 3) {
      const d = this.el.content.firstChild;
      d.replaceWith(...d.childNodes);
    }
    for (; (s = y.nextNode()) !== null && c.length < h; ) {
      if (s.nodeType === 1) {
        if (s.hasAttributes()) for (const d of s.getAttributeNames()) if (d.endsWith(le)) {
          const _ = p[o++], f = s.getAttribute(d).split(v), L = /([.?@])?(.*)/.exec(_);
          c.push({ type: 1, index: r, name: L[2], strings: f, ctor: L[1] === "." ? Ce : L[1] === "?" ? Te : L[1] === "@" ? Pe : U }), s.removeAttribute(d);
        } else d.startsWith(v) && (c.push({ type: 6, index: r }), s.removeAttribute(d));
        if (de.test(s.tagName)) {
          const d = s.textContent.split(v), _ = d.length - 1;
          if (_ > 0) {
            s.textContent = O ? O.emptyScript : "";
            for (let f = 0; f < _; f++) s.append(d[f], T()), y.nextNode(), c.push({ type: 2, index: ++r });
            s.append(d[_], T());
          }
        }
      } else if (s.nodeType === 8) if (s.data === ce) c.push({ type: 2, index: r });
      else {
        let d = -1;
        for (; (d = s.data.indexOf(v, d + 1)) !== -1; ) c.push({ type: 7, index: r }), d += v.length - 1;
      }
      r++;
    }
  }
  static createElement(e, t) {
    const i = b.createElement("template");
    return i.innerHTML = e, i;
  }
}
function k(a, e, t = a, i) {
  if (e === x) return e;
  let s = i !== void 0 ? t._$Co?.[i] : t._$Cl;
  const r = P(e) ? void 0 : e._$litDirective$;
  return s?.constructor !== r && (s?._$AO?.(!1), r === void 0 ? s = void 0 : (s = new r(a), s._$AT(a, t, i)), i !== void 0 ? (t._$Co ??= [])[i] = s : t._$Cl = s), s !== void 0 && (e = k(a, s._$AS(a, e.values), s, i)), e;
}
class Se {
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
    const { el: { content: t }, parts: i } = this._$AD, s = (e?.creationScope ?? b).importNode(t, !0);
    y.currentNode = s;
    let r = y.nextNode(), o = 0, h = 0, c = i[0];
    for (; c !== void 0; ) {
      if (o === c.index) {
        let u;
        c.type === 2 ? u = new N(r, r.nextSibling, this, e) : c.type === 1 ? u = new c.ctor(r, c.name, c.strings, this, e) : c.type === 6 && (u = new Re(r, this, e)), this._$AV.push(u), c = i[++h];
      }
      o !== c?.index && (r = y.nextNode(), o++);
    }
    return y.currentNode = b, s;
  }
  p(e) {
    let t = 0;
    for (const i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, t), t += i.strings.length - 2) : i._$AI(e[t])), t++;
  }
}
class N {
  get _$AU() {
    return this._$AM?._$AU ?? this._$Cv;
  }
  constructor(e, t, i, s) {
    this.type = 2, this._$AH = l, this._$AN = void 0, this._$AA = e, this._$AB = t, this._$AM = i, this.options = s, this._$Cv = s?.isConnected ?? !0;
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
    e = k(this, e, t), P(e) ? e === l || e == null || e === "" ? (this._$AH !== l && this._$AR(), this._$AH = l) : e !== this._$AH && e !== x && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : ke(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== l && P(this._$AH) ? this._$AA.nextSibling.data = e : this.T(b.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    const { values: t, _$litType$: i } = e, s = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = R.createElement(he(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === s) this._$AH.p(t);
    else {
      const r = new Se(s, this), o = r.u(this.options);
      r.p(t), this.T(o), this._$AH = r;
    }
  }
  _$AC(e) {
    let t = te.get(e.strings);
    return t === void 0 && te.set(e.strings, t = new R(e)), t;
  }
  k(e) {
    j(this._$AH) || (this._$AH = [], this._$AR());
    const t = this._$AH;
    let i, s = 0;
    for (const r of e) s === t.length ? t.push(i = new N(this.O(T()), this.O(T()), this, this.options)) : i = t[s], i._$AI(r), s++;
    s < t.length && (this._$AR(i && i._$AB.nextSibling, s), t.length = s);
  }
  _$AR(e = this._$AA.nextSibling, t) {
    for (this._$AP?.(!1, !0, t); e !== this._$AB; ) {
      const i = K(e).nextSibling;
      K(e).remove(), e = i;
    }
  }
  setConnected(e) {
    this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
  }
}
class U {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, t, i, s, r) {
    this.type = 1, this._$AH = l, this._$AN = void 0, this.element = e, this.name = t, this._$AM = s, this.options = r, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = l;
  }
  _$AI(e, t = this, i, s) {
    const r = this.strings;
    let o = !1;
    if (r === void 0) e = k(this, e, t, 0), o = !P(e) || e !== this._$AH && e !== x, o && (this._$AH = e);
    else {
      const h = e;
      let c, u;
      for (e = r[0], c = 0; c < r.length - 1; c++) u = k(this, h[i + c], t, c), u === x && (u = this._$AH[c]), o ||= !P(u) || u !== this._$AH[c], u === l ? e = l : e !== l && (e += (u ?? "") + r[c + 1]), this._$AH[c] = u;
    }
    o && !s && this.j(e);
  }
  j(e) {
    e === l ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}
class Ce extends U {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === l ? void 0 : e;
  }
}
class Te extends U {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== l);
  }
}
class Pe extends U {
  constructor(e, t, i, s, r) {
    super(e, t, i, s, r), this.type = 5;
  }
  _$AI(e, t = this) {
    if ((e = k(this, e, t, 0) ?? l) === x) return;
    const i = this._$AH, s = e === l && i !== l || e.capture !== i.capture || e.once !== i.once || e.passive !== i.passive, r = e !== l && (i === l || s);
    s && this.element.removeEventListener(this.name, this, i), r && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
  }
}
class Re {
  constructor(e, t, i) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = i;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    k(this, e);
  }
}
const Ne = q.litHtmlPolyfillSupport;
Ne?.(R, N), (q.litHtmlVersions ??= []).push("3.3.3");
const Le = (a, e, t) => {
  const i = t?.renderBefore ?? e;
  let s = i._$litPart$;
  if (s === void 0) {
    const r = t?.renderBefore ?? null;
    i._$litPart$ = s = new N(e.insertBefore(T(), r), r, void 0, t ?? {});
  }
  return s._$AI(a), s;
};
const W = globalThis;
class C extends $ {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    const e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    const t = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = Le(t, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return x;
  }
}
C._$litElement$ = !0, C.finalized = !0, W.litElementHydrateSupport?.({ LitElement: C });
const Fe = W.litElementPolyfillSupport;
Fe?.({ LitElement: C });
(W.litElementVersions ??= []).push("4.2.2");
const ie = { allow: "Allowed", deny: "Denied", ask: "Asked" }, Oe = {
  automation: "mdi:robot",
  binary_sensor: "mdi:checkbox-marked-circle-outline",
  button: "mdi:gesture-tap-button",
  camera: "mdi:cctv",
  climate: "mdi:thermostat",
  cover: "mdi:window-shutter",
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
  vacuum: "mdi:robot-vacuum"
};
function se(a) {
  try {
    Promise.resolve(a()).catch(() => {
    });
  } catch {
  }
}
function g(a) {
  if (typeof a == "string") return a;
  if (a !== null && typeof a == "object") {
    const e = a.message;
    if (typeof e == "string" && e) return e;
    const t = a.code;
    if (typeof t == "string" && t) return t.replaceAll("_", " ");
  }
  return "Something went wrong. Try again.";
}
const re = {
  kill_switch: "MCP Guard was off",
  rate_limit: "rate limited",
  policy_invalid: "policy invalid",
  profile_missing: "profile missing",
  audit_unavailable: "audit storage unavailable",
  empty: "no entity matched",
  group_depth: "groups nested too deep",
  invariant: "always denied",
  default: "not labelled",
  "limit:entities_per_call": "too many entities in one call"
};
function ae(a) {
  return re[a] ? re[a] : a.startsWith("label:") ? `label ${a.slice(6).replaceAll("_", " ")}` : a.replaceAll("_", " ");
}
const Me = {
  claude_chat: "Claude chat",
  claude_code: "Claude Code",
  log_agent: "Log agent"
};
function E(a) {
  return Me[a] ?? w(a);
}
const Ue = [
  { key: "unlabelled", title: "Not labelled", text: "No AI label gives this profile access. Default deny." },
  { key: "denied_domain", title: "Always denied", text: "Locks, alarms, cameras, people and trackers, scripts, automations, helpers and other sensitive domains." },
  { key: "never_label", title: "Labelled AI never", text: "Blocked for every profile, whatever else it is labelled." },
  { key: "profile_rule", title: "Denied by this profile", text: "A deny rule in the profile matches." },
  { key: "ha_hidden", title: "Hidden or disabled in Home Assistant", text: "Agents never see these." },
  { key: "mcpguard", title: "MCP Guard itself", text: "The kill switch and MCP Guard sensors." }
], ze = [
  { role: "ai_read", name: "AI read" },
  { role: "ai_control", name: "AI control" },
  { role: "ai_ask", name: "AI ask" },
  { role: "ai_never", name: "AI never" }
], De = 12;
function w(a) {
  const e = a.replaceAll("_", " ").trim();
  return e ? e.charAt(0).toUpperCase() + e.slice(1) : a;
}
class He extends C {
  constructor() {
    super(), this._connected = !1, this._loadRequested = !1, this._seq = 0, this._liveGeneration = 0, this._liveReloadPending = !1, this._onLocation = () => {
      if (!this._connected) return;
      const e = this._tabFromLocation();
      e !== this._tab && (this._tab = e, this._actionError = "", this._preview = void 0, this.hass && this._load(!0));
    }, this._onTabKeydown = (e) => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
      e.preventDefault();
      const i = ["connections", "activity", "permissions"];
      let s = i.indexOf(this._tab);
      e.key === "Home" ? s = 0 : e.key === "End" ? s = i.length - 1 : s = (s + (e.key === "ArrowRight" ? 1 : -1) + i.length) % i.length;
      const r = i[s];
      this._navigate(r), this.updateComplete.then(() => {
        this.renderRoot.querySelector(`#tab-${r}`)?.focus();
      });
    }, this._tab = "connections", this._loading = !1, this._loadError = "", this._actionError = "", this._profiles = [], this._clients = [], this._connections = [], this._requests = [], this._records = [], this._preview = void 0, this._previewProfile = "", this._decisionFilter = "all", this._busy = "", this._revokeTarget = void 0, this._revokeError = "", this._createOpen = !1, this._createName = "", this._createProfile = "", this._createError = "", this._creating = !1, this._createdToken = "", this._copied = !1, this._status = void 0, this._copiedConnect = "", this._toggling = !1, this._clientFilter = "all", this._toolFilter = "all", this._entityFilter = "", this._facets = { clients: [], tools: [] }, this._permSearch = "";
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
      _preview: { state: !0 },
      _previewProfile: { state: !0 },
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
      _permSearch: { state: !0 }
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
      const r = this.route.path;
      i = r.startsWith(t) ? r.slice(t.length) : r;
    }
    const s = i.replace(/^\/+|\/+$/g, "").split("/")[0];
    return s === "activity" || s === "permissions" || s === "connections" ? s : "connections";
  }
  _syncTabFromLocation() {
    const e = this._tabFromLocation();
    e !== this._tab && (this._tab = e, this._actionError = "", this._preview = void 0, this.hass && this._load(!0));
  }
  _navigate(e) {
    if (e === this._tab) return;
    this._tab = e, this._actionError = "", this._loadError = "", this._preview = void 0;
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
    this._liveUnsub = void 0, this._liveSub = void 0, e && se(e);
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
        se(i);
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
  _ensurePreviewProfile() {
    if (!this._profiles.some((e) => e.name === this._previewProfile)) {
      const e = this._profiles.find((t) => t.name === "claude_chat") ?? this._profiles[0];
      this._previewProfile = e?.name ?? "";
    }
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
        const [s, r] = await Promise.all([
          t.callWS({ type: "mcpguard/connections/list" }),
          t.callWS({ type: "mcpguard/connections/requests/list" })
        ]);
        if (i !== this._seq) return;
        this._connections = s.connections, this._requests = r.requests;
        let o = "";
        try {
          const h = await t.callWS({ type: "mcpguard/profiles/list" });
          if (i !== this._seq) return;
          this._profiles = h.profiles, this._clients = h.clients, this._ensureCreateProfile();
        } catch (h) {
          o = g(h);
        }
        if (i !== this._seq) return;
        this._loadError = o;
      } else if (this._tab === "activity") {
        const s = { type: "mcpguard/audit/query", limit: 100 };
        this._decisionFilter !== "all" && (s.decision = this._decisionFilter), this._clientFilter !== "all" && (s.client = this._clientFilter), this._toolFilter !== "all" && (s.tool = this._toolFilter);
        const r = this._entityFilter.trim().toLowerCase();
        r && (s.entity_id = r);
        const o = await t.callWS(s);
        if (i !== this._seq) return;
        this._records = o.records, this._facets = o.facets ?? { clients: [], tools: [] }, this._loadError = "";
      } else {
        const s = await t.callWS({ type: "mcpguard/profiles/list" });
        if (i !== this._seq) return;
        if (this._profiles = s.profiles, this._clients = s.clients, this._ensurePreviewProfile(), !this._previewProfile) {
          this._preview = void 0, this._loadError = "";
          return;
        }
        const r = await t.callWS({
          type: "mcpguard/policy/preview",
          profile: this._previewProfile
        });
        if (i !== this._seq) return;
        this._preview = r, this._loadError = "";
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
  _onPreviewProfileSelected(e) {
    e.stopPropagation();
    const t = e.detail.value;
    typeof t != "string" || !t || t === this._previewProfile || (this._previewProfile = t, this._preview = void 0, this._load(!0));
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
  _clearActivityFilters() {
    this._decisionFilter = "all", this._clientFilter = "all", this._toolFilter = "all", this._entityFilter = "", this._load(!1);
  }
  _activityFiltered() {
    return this._decisionFilter !== "all" || this._clientFilter !== "all" || this._toolFilter !== "all" || this._entityFilter.trim() !== "";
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
    const r = Math.floor(s / 60);
    if (r < 24) return `${r} h ago`;
    const o = Math.floor(r / 24);
    return o < 30 ? `${o} d ago` : this._formatDate(e);
  }
  _entityName(e) {
    const t = this.hass?.states?.[e]?.attributes?.friendly_name;
    return typeof t == "string" && t ? t : e;
  }
  _domainIcon(e) {
    const t = e.split(".")[0] ?? "";
    return Oe[t] ?? "mdi:cube-outline";
  }
  _activityTitle(e) {
    return e.event === "tool_call" ? e.tool ?? "Tool call" : w(e.event);
  }
  _recordTone(e) {
    return e.decision === "allow" ? "allow" : e.decision === "deny" ? "deny" : e.decision === "ask" ? "ask" : e.event.includes("rejected") || e.event.includes("revoked") || e.event.includes("failed") ? "deny" : e.event.includes("created") || e.event.includes("approved") ? "allow" : "neutral";
  }
  _recordIcon(e) {
    return e.decision === "deny" ? "mdi:cancel" : e.decision === "ask" ? "mdi:hand-back-right" : e.event === "tool_call" ? "mdi:wrench" : e.event.startsWith("connection_") ? "mdi:link-variant" : e.event.startsWith("approval_") ? "mdi:cellphone" : e.event.startsWith("auth_") ? "mdi:key" : "mdi:history";
  }
  /** Labelled, non-empty fields of a record; arguments and extra detail stay compact JSON. */
  _recordFields(e) {
    const t = (s) => s == null || s === "" || Array.isArray(s) && s.length === 0 || typeof s == "object" && !Array.isArray(s) && Object.keys(s).length === 0;
    return [
      ["Time", this._formatTime(e.ts)],
      ["Client", e.client],
      ["Profile", e.profile ? E(e.profile) : null],
      ["Tool", e.tool],
      ["Decision", e.decision ? ie[e.decision] ?? e.decision : null],
      ["Rule", e.rule ? ae(e.rule) : null],
      ["Outcome", e.outcome ? w(e.outcome) : null],
      ["Entities", e.resolved_entities.map((s) => this._entityName(s)).join(", ")],
      ["Arguments", t(e.args) ? null : JSON.stringify(e.args)],
      ["Detail", t(e.detail) ? null : JSON.stringify(e.detail)],
      ["Approver", e.approver],
      ["Proposal", e.proposal_id],
      ["Duration", e.duration_ms !== null && e.duration_ms !== void 0 ? `${e.duration_ms} ms` : null],
      ["Record ID", e.id]
    ].filter(([, s]) => !t(s)).map(([s, r]) => [s, String(r)]);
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
        <div class="icon-tile ask">
          <ha-icon icon="mdi:cellphone-link"></ha-icon>
        </div>
        <div class="row-main">
          <div class="row-title">
            <span>${e.client}</span>
            <span class="badge ask">Pending</span>
          </div>
          <div class="row-meta">
            Profile ${E(e.profile)} · Check the phone prompt or approve here with code
            <span class="code">${e.words}</span>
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
    const t = e.kind === "static", i = !!this._busy, s = [
      e.last_used_at ? `Last used ${this._relativeTime(e.last_used_at)}` : "Never used",
      `Created ${this._formatDate(e.created_at)}`
    ];
    e.last_ip && s.push(`Last IP ${e.last_ip}`), t && s.push("No approval prompts");
    const r = this._profiles.map((o) => ({
      value: o.name,
      label: E(o.name),
      secondary: o.ask_tier ? "Approvals enabled" : "No approval prompts",
      disabled: t && o.ask_tier
    }));
    return n`
      <div class="row">
        <div class="icon-tile ${t ? "neutral" : "allow"}">
          <ha-icon icon=${t ? "mdi:robot" : "mdi:account-key"}></ha-icon>
        </div>
        <div class="row-main">
          <div class="row-title">
            <span>${e.client_name}</span>
            <span class="badge">${t ? "Static token" : "OAuth"}</span>
          </div>
          <div class="row-meta">${s.join(" · ")}</div>
        </div>
        <div class="row-actions">
          <ha-select
            class="profile-select"
            label="Profile"
            .options=${r}
            .value=${e.profile}
            .disabled=${i || r.length === 0}
            @selected=${(o) => {
      this._changeProfile(e, o);
    }}
          ></ha-select>
          <ha-button
            appearance="plain"
            variant="danger"
            ?disabled=${i}
            @click=${() => this._openRevoke(e)}
          >
            Revoke
          </ha-button>
        </div>
      </div>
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
    if (!e) return l;
    const t = e.connector_url;
    return n`
      <ha-card>
        <div class="card-head">
          <div>
            <h2 class="card-title">Connect a client</h2>
            <p class="card-subtitle">New clients need approval on an approver phone before they can connect.</p>
          </div>
        </div>
        <div class="card-body padded connect">
          ${t ? n`
                ${this._renderCopyLine("url", "Connector URL", t)}
                <p class="hint">
                  <strong>Claude</strong> (web, desktop, mobile): Settings → Connectors → Add custom connector, paste the
                  URL, then Connect.
                </p>
                ${this._renderCopyLine("code", "Claude Code", `claude mcp add --transport http mcpguard ${t}`)}
              ` : n`<ha-alert alert-type="warning">
                MCP Guard has no HTTPS external URL, so Claude cannot connect. Set up Nabu Casa remote access or an
                external URL, then reconfigure MCP Guard.
              </ha-alert>`}
        </div>
      </ha-card>
    `;
  }
  _renderConnections() {
    const e = this._noAskProfiles();
    return n`
      <div class="stack">
        ${this._renderConnect()}
        ${this._requests.length ? n`
              <ha-card>
                <div class="card-head">
                  <div>
                    <h2 class="card-title">Pending connection requests</h2>
                    <p class="card-subtitle">Approve or reject new AI clients before they can connect.</p>
                  </div>
                </div>
                <div class="card-body">${this._requests.map((t) => this._renderRequestRow(t))}</div>
              </ha-card>
            ` : l}
        <ha-card>
          <div class="card-head">
            <div>
              <h2 class="card-title">Connections</h2>
              <p class="card-subtitle">
                ${this._connections.length === 0 ? "No active connections" : `${this._connections.length} active ${this._connections.length === 1 ? "connection" : "connections"}`}
              </p>
            </div>
            <ha-button
              appearance="outlined"
              ?disabled=${e.length === 0 || !!this._busy}
              @click=${this._openCreate}
            >
              <ha-icon slot="start" icon="mdi:plus"></ha-icon>
              Create static token
            </ha-button>
          </div>
          <div class="card-body">
            ${this._connections.length === 0 ? this._renderEmpty(
      "mdi:link-variant",
      "No connections yet",
      "Connect Claude with the connector URL above, or create a static token for an unattended agent."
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
  _renderActivityRecord(e) {
    const t = this._recordTone(e), i = e.decision ? ie[e.decision] ?? w(e.decision) : "", s = [this._formatTime(e.ts)];
    return e.client && s.push(e.client), e.outcome && e.outcome !== "ok" && e.outcome !== e.event && e.outcome !== "denied" && s.push(e.outcome.replaceAll("_", " ")), e.rule && s.push(ae(e.rule)), e.duration_ms !== null && e.duration_ms !== void 0 && s.push(`${e.duration_ms} ms`), e.resolved_entities.length && s.push(`${e.resolved_entities.length} ${e.resolved_entities.length === 1 ? "entity" : "entities"}`), n`
      <div class="row activity-row">
        <div class="icon-tile ${t}">
          <ha-icon icon=${this._recordIcon(e)}></ha-icon>
        </div>
        <div class="row-main">
          <div class="row-title">
            <span>${this._activityTitle(e)}</span>
            ${i ? n`<span class="badge ${t}">${i}</span>` : l}
          </div>
          <div class="row-meta">${s.join(" · ")}</div>
          <details class="record-details">
            <summary>Details</summary>
            <dl class="fields">
              ${this._recordFields(e).map(([r, o]) => n`<dt>${r}</dt><dd>${o}</dd>`)}
            </dl>
          </details>
        </div>
      </div>
    `;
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
            <div>
              <h2 class="card-title">Activity</h2>
              <p class="card-subtitle">Recent tool calls and access events.</p>
            </div>
            <ha-button appearance="plain" ?disabled=${this._records.length === 0} @click=${this._exportActivity}>
              <ha-icon slot="start" icon="mdi:download"></ha-icon>
              Export
            </ha-button>
          </div>
          <div class="filters">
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
              .options=${[
      { value: "all", label: "All tools" },
      ...this._facetOptions(this._facets.tools, this._toolFilter)
    ]}
              .value=${this._toolFilter}
              @selected=${(t) => this._onFacetSelected("tool", t)}
            ></ha-select>
            <ha-input
              class="filter-input"
              label="Entity"
              placeholder="light.kitchen"
              .value=${this._entityFilter}
              @input=${this._onEntityFilterInput}
            ></ha-input>
            ${this._activityFiltered() ? n`<ha-button appearance="plain" size="s" @click=${this._clearActivityFilters}>Clear</ha-button>` : l}
          </div>
          <div class="card-body">
            ${this._records.length === 0 ? this._activityFiltered() ? this._renderEmpty("mdi:filter-variant", "No matching activity", "Try other filters, or clear them.") : this._renderEmpty(
      "mdi:history",
      "No activity yet",
      "Tool calls and connection events will appear here."
    ) : this._records.map((t) => this._renderActivityRecord(t))}
          </div>
        </ha-card>
      </div>
    `;
  }
  _renderEntity(e) {
    const t = this._entityName(e);
    return n`
      <div class="entity" title=${e}>
        <ha-icon icon=${this._domainIcon(e)}></ha-icon>
        <div class="entity-text">
          <div class="entity-name">${t}</div>
          <div class="entity-id">${e}</div>
        </div>
      </div>
    `;
  }
  _matchesSearch(e) {
    const t = this._permSearch.trim().toLowerCase();
    return t ? e.includes(t) || this._entityName(e).toLowerCase().includes(t) : !0;
  }
  _renderTierGroups(e, t) {
    const i = ["allow", "ask"].filter((r) => (e[r]?.length ?? 0) > 0);
    if (i.length === 0)
      return n`<div class="empty small">${t}</div>`;
    const s = this._permSearch.trim() !== "";
    return n`
      ${i.map((r) => {
      const o = e[r] ?? [], h = o.filter((p) => this._matchesSearch(p)).sort(), c = /* @__PURE__ */ new Map();
      for (const p of h) {
        const d = p.split(".")[0] ?? "";
        c.set(d, [...c.get(d) ?? [], p]);
      }
      const u = [...c.entries()].sort((p, d) => d[1].length - p[1].length || p[0].localeCompare(d[0]));
      return n`
          <section class="tier-group">
            <div class="section-label">
              <span class="badge ${r}">${r === "allow" ? "Allowed" : "Needs approval"}</span>
              <span class="count">${s ? `${h.length} of ${o.length}` : o.length}</span>
            </div>
            ${u.length === 0 ? n`<div class="empty small">No matches.</div>` : u.map(
        ([p, d]) => n`
                    <ha-expansion-panel
                      outlined
                      class="domain-group"
                      .header=${`${w(p)} · ${d.length}`}
                      .expanded=${s || d.length <= De}
                    >
                      <div class="entity-grid">${d.map((_) => this._renderEntity(_))}</div>
                    </ha-expansion-panel>
                  `
      )}
          </section>
        `;
    })}
    `;
  }
  _renderHidden(e) {
    const t = e.hidden ?? {}, i = Ue.filter((r) => (t[r.key] ?? 0) > 0);
    if (i.length === 0) return l;
    const s = i.reduce((r, o) => r + (t[o.key] ?? 0), 0);
    return n`
      <ha-card>
        <div class="card-head">
          <div>
            <h2 class="card-title">Hidden from this profile</h2>
            <p class="card-subtitle">
              ${s} ${s === 1 ? "entity" : "entities"} this profile cannot see. Agents are not told these exist.
            </p>
          </div>
        </div>
        <div class="card-body">
          ${i.map(
      (r) => n`
              <div class="row">
                <div class="row-main">
                  <div class="row-title">
                    <span>${r.title}</span>
                    <span class="count">${t[r.key]}</span>
                  </div>
                  <div class="row-meta">${r.text}</div>
                </div>
              </div>
            `
    )}
        </div>
      </ha-card>
    `;
  }
  _renderLabelLinks(e) {
    const t = ze.filter((i) => e[i.role]);
    return t.length === 0 ? l : n`
      <div class="label-links">
        <span class="hint-inline">Change access with labels in Home Assistant:</span>
        ${t.map((i) => {
      const s = `/config/entities?label=${encodeURIComponent(e[i.role] ?? "")}`;
      return n`<a class="label-link" href=${s} @click=${(r) => this._goTo(r, s)}
            >${i.name}</a
          >`;
    })}
      </div>
    `;
  }
  _renderPermissions() {
    const e = this._profiles.find((s) => s.name === this._previewProfile), t = this._preview, i = this._profiles.map((s) => ({
      value: s.name,
      label: E(s.name),
      secondary: s.ask_tier ? "Approvals enabled" : "No approval prompts"
    }));
    return n`
      <div class="stack">
        <ha-card>
          <div class="card-head">
            <div>
              <h2 class="card-title">Permissions</h2>
              <p class="card-subtitle">What this profile can read and control. Everything else is denied.</p>
            </div>
          </div>
          <div class="card-body padded">
            ${this._profiles.length === 0 ? this._renderEmpty("mdi:shield-off-outline", "No profiles available", "Fix the integration policy to preview permissions.") : n`
                  <ha-select
                    label="Profile"
                    .options=${i}
                    .value=${this._previewProfile}
                    .disabled=${this._loading}
                    @selected=${this._onPreviewProfileSelected}
                  ></ha-select>
                  ${e ? n`
                        <p class="hint">
                          ${e.ask_tier ? "Actions marked Ask wait for your approval." : "This profile has no ask tier, so actions that would ask are denied."}
                        </p>
                      ` : l}
                  ${t ? this._renderLabelLinks(t.labels ?? {}) : l}
                  <ha-input
                    class="perm-search"
                    label="Search entities"
                    placeholder="Name or entity ID"
                    .value=${this._permSearch}
                    @input=${(s) => {
      this._permSearch = s.target.value ?? "";
    }}
                  ></ha-input>
                `}
          </div>
        </ha-card>
        ${t ? n`
              <ha-card>
                <div class="card-head">
                  <div>
                    <h2 class="card-title">Read access</h2>
                    <p class="card-subtitle">Entities this profile can inspect.</p>
                  </div>
                </div>
                <div class="card-body">${this._renderTierGroups(t.read, "No readable entities.")}</div>
              </ha-card>
              <ha-card>
                <div class="card-head">
                  <div>
                    <h2 class="card-title">Control access</h2>
                    <p class="card-subtitle">
                      What this profile can switch. Allowed entities change straight away. Entities that need
                      approval are refused for now: approval prompts for actions arrive in a later version.
                    </p>
                  </div>
                </div>
                <div class="card-body">${this._renderTierGroups(t.control, "No controllable entities.")}</div>
              </ha-card>
              ${t.scripts.length ? n`
                    <ha-card>
                      <div class="card-head">
                        <div>
                          <h2 class="card-title">Scripts</h2>
                          <p class="card-subtitle">Scripts this profile may run.</p>
                        </div>
                      </div>
                      <div class="card-body">
                        ${t.scripts.map(
      (s) => n`
                            <div class="row">
                              <div class="icon-tile neutral">
                                <ha-icon icon="mdi:script-text"></ha-icon>
                              </div>
                              <div class="row-main">
                                <div class="row-title">
                                  <span>${this._entityName(s.entity_id)}</span>
                                  <span class="badge ${s.tier}">${w(s.tier)}</span>
                                </div>
                                <div class="row-meta">${s.entity_id}</div>
                              </div>
                            </div>
                          `
    )}
                      </div>
                    </ha-card>
                  ` : l}
              ${this._renderHidden(t)}
              <div class="security-note">
                <ha-icon icon="mdi:lock-outline"></ha-icon>
                <span>
                  AI never, AI protected, MCP Guard's own entities and always-denied domains cannot be overridden by a
                  profile.
                </span>
              </div>
            ` : l}
      </div>
    `;
  }
  _renderRevokeDialog() {
    const e = this._revokeTarget;
    if (!e) return l;
    const t = this._busy === "revoke";
    return n`
      <ha-dialog open header-title="Revoke connection?" ?prevent-scrim-close=${t} @closed=${this._closeRevoke}>
        <div class="dialog-body">
          <p class="dialog-text">
            Revoke access for <strong>${e.client_name}</strong>? Its tokens stop working immediately.
          </p>
          ${this._revokeError ? n`<ha-alert alert-type="error">${this._revokeError}</ha-alert>` : l}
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
    if (!this._createOpen) return l;
    const e = this._noAskProfiles().map((i) => ({
      value: i.name,
      label: E(i.name),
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
          ${this._createError ? n`<ha-alert alert-type="error">${this._createError}</ha-alert>` : l}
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
    return this._loading ? n`
        <div class="loading">
          <ha-spinner></ha-spinner>
          <span>Loading…</span>
        </div>
      ` : this._tab === "connections" ? this._renderConnections() : this._tab === "activity" ? this._renderActivity() : this._renderPermissions();
  }
  _renderStatus() {
    const e = this._status;
    if (!e) return l;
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
          </ha-alert>` : l}
      ${e.policy_valid ? l : n`<ha-alert alert-type="error" class="page-alert" title="Policy is invalid">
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
          </ha-alert>` : l}
      ${t === !0 ? n`<div class="status-strip">
            <span class="status-dot"></span>
            <span>Agent access is on</span>
            <ha-button
              appearance="plain"
              variant="danger"
              size="s"
              ?loading=${this._toggling}
              ?disabled=${this._toggling || !e.kill_switch}
              @click=${() => {
      this._setEnabled(!1);
    }}
              >Turn off</ha-button
            >
          </div>` : l}
    `;
  }
  _renderTabPanel() {
    const e = this._tab;
    return n`
      <div id="${e}-panel" class="tab-panel" role="tabpanel" aria-labelledby="tab-${e}">
        ${this._renderContent()}
      </div>
    `;
  }
  render() {
    return n`
      <div class="page">
        <div class="page-header">
          <div class="heading">
            <div class="title-row">
              ${this.narrow ? n`<ha-menu-button .hass=${this.hass} .narrow=${this.narrow}></ha-menu-button>` : n`<ha-icon icon="mdi:shield-key"></ha-icon>`}
              <h1>MCP Guard</h1>
            </div>
            <p class="subtitle">AI access, approvals and activity for Home Assistant</p>
          </div>
          <ha-icon-button .label=${"Refresh"} ?disabled=${this._loading} @click=${() => {
      this._load(!0);
    }}>
            <ha-icon icon="mdi:refresh"></ha-icon>
          </ha-icon-button>
        </div>
        ${this._renderStatus()}
        <nav
          class="tabs"
          role="tablist"
          aria-label="MCP Guard sections"
          aria-orientation="horizontal"
          @keydown=${this._onTabKeydown}
        >
          ${this._renderTab("connections", "Connections")} ${this._renderTab("activity", "Activity")}
          ${this._renderTab("permissions", "Permissions")}
        </nav>
        ${this._actionError ? n`<ha-alert
              alert-type="error"
              class="page-alert"
              dismissable
              @alert-dismissed-clicked=${() => {
      this._actionError = "";
    }}
              >${this._actionError}</ha-alert
            >` : l}
        ${this._loadError ? n`<ha-alert
              alert-type="error"
              class="page-alert"
              dismissable
              @alert-dismissed-clicked=${() => {
      this._loadError = "";
    }}
              >${this._loadError}</ha-alert
            >` : l}
        ${this._renderTabPanel()} ${this._renderRevokeDialog()} ${this._renderCreateDialog()}
      </div>
    `;
  }
  static {
    this.styles = ue`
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
    .page {
      max-width: 960px;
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
      font-size: 24px;
      font-weight: 500;
      line-height: 1.25;
      letter-spacing: 0;
    }
    .subtitle {
      margin: 4px 0 0;
      color: var(--secondary-text-color);
      font-size: 14px;
      line-height: 1.4;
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
    .icon-tile {
      align-items: center;
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
      border-radius: 50%;
      color: var(--secondary-text-color);
      display: flex;
      flex-shrink: 0;
      height: 40px;
      justify-content: center;
      width: 40px;
    }
    .icon-tile ha-icon {
      --mdc-icon-size: 22px;
    }
    .icon-tile.allow {
      background: rgba(67, 160, 71, 0.12);
      background: color-mix(in srgb, var(--success-color, #43a047) 12%, transparent);
      color: var(--success-color, #43a047);
    }
    .icon-tile.deny {
      background: rgba(219, 68, 55, 0.12);
      background: color-mix(in srgb, var(--error-color, #db4437) 12%, transparent);
      color: var(--error-color, #db4437);
    }
    .icon-tile.ask {
      background: rgba(255, 152, 0, 0.12);
      background: color-mix(in srgb, var(--warning-color, #ff9800) 14%, transparent);
      color: var(--warning-color, #ff9800);
    }
    .icon-tile.neutral {
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.12));
      color: var(--secondary-text-color);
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
      text-transform: capitalize;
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
    .empty.small {
      padding: 20px 8px;
      font-size: 13px;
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
    .record-details {
      margin-top: 4px;
    }
    .record-details summary {
      color: var(--primary-color);
      cursor: pointer;
      font-size: 12px;
      width: fit-content;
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
    .head-actions {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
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
    .status-strip {
      align-items: center;
      color: var(--secondary-text-color);
      display: flex;
      font-size: 13px;
      gap: 8px;
      margin: -4px 0 8px;
    }
    .status-dot {
      background: var(--success-color, #43a047);
      border-radius: 50%;
      height: 8px;
      width: 8px;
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
    .perm-search {
      display: block;
      margin-top: 12px;
    }
    .label-links {
      align-items: center;
      display: flex;
      flex-wrap: wrap;
      gap: 6px 8px;
      margin-top: 12px;
    }
    .hint-inline {
      color: var(--secondary-text-color);
      font-size: 13px;
    }
    .label-link {
      border: 1px solid var(--divider-color);
      border-radius: 999px;
      color: var(--primary-color);
      font-size: 12.5px;
      padding: 2px 10px;
      text-decoration: none;
    }
    .label-link:hover {
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.08));
    }
    .domain-group {
      display: block;
      margin-bottom: 8px;
      --expansion-panel-content-padding: 0 12px 12px;
    }
    .alert-action {
      /* ha-alert's action column is narrow; keep "Turn on" on one line. */
      flex-shrink: 0;
      min-width: max-content;
      white-space: nowrap;
    }
    .activity-row {
      align-items: flex-start;
    }
    .activity-row .icon-tile {
      margin-top: 2px;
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
    .tier-group + .tier-group {
      margin-top: 18px;
    }
    .tier-group:first-child {
      margin-top: 8px;
    }
    .section-label {
      align-items: center;
      display: flex;
      gap: 8px;
      margin: 0 0 8px;
    }
    .count {
      color: var(--secondary-text-color);
      font-size: 12px;
    }
    .entity-grid {
      display: grid;
      gap: 8px;
      grid-template-columns: repeat(auto-fill, minmax(230px, 1fr));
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
    .entity-text {
      min-width: 0;
    }
    .entity-name {
      font-size: 13px;
      font-weight: 500;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .entity-id {
      color: var(--secondary-text-color);
      font-size: 11.5px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .security-note {
      align-items: flex-start;
      color: var(--secondary-text-color);
      display: flex;
      font-size: 12.5px;
      gap: 8px;
      line-height: 1.45;
      padding: 0 4px;
    }
    .security-note ha-icon {
      --mdc-icon-size: 18px;
      flex-shrink: 0;
      margin-top: 1px;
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
    .field-label {
      color: var(--secondary-text-color);
      font-size: 13px;
      font-weight: 500;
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
      .row-actions {
        padding-left: 54px;
        width: 100%;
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
customElements.get("mcpguard-panel") || customElements.define("mcpguard-panel", He);
