const N = globalThis, H = N.ShadowRoot && (N.ShadyCSS === void 0 || N.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, q = /* @__PURE__ */ Symbol(), F = /* @__PURE__ */ new WeakMap();
let ie = class {
  constructor(e, t, i) {
    if (this._$cssResult$ = !0, i !== q) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = t;
  }
  get styleSheet() {
    let e = this.o;
    const t = this.t;
    if (H && e === void 0) {
      const i = t !== void 0 && t.length === 1;
      i && (e = F.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && F.set(t, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
};
const le = (r) => new ie(typeof r == "string" ? r : r + "", void 0, q), ce = (r, ...e) => {
  const t = r.length === 1 ? r[0] : e.reduce((i, s, o) => i + ((a) => {
    if (a._$cssResult$ === !0) return a.cssText;
    if (typeof a == "number") return a;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + a + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(s) + r[o + 1], r[0]);
  return new ie(t, r, q);
}, de = (r, e) => {
  if (H) r.adoptedStyleSheets = e.map((t) => t instanceof CSSStyleSheet ? t : t.styleSheet);
  else for (const t of e) {
    const i = document.createElement("style"), s = N.litNonce;
    s !== void 0 && i.setAttribute("nonce", s), i.textContent = t.cssText, r.appendChild(i);
  }
}, B = H ? (r) => r : (r) => r instanceof CSSStyleSheet ? ((e) => {
  let t = "";
  for (const i of e.cssRules) t += i.cssText;
  return le(t);
})(r) : r;
const { is: he, defineProperty: pe, getOwnPropertyDescriptor: ue, getOwnPropertyNames: _e, getOwnPropertySymbols: fe, getPrototypeOf: ve } = Object, M = globalThis, G = M.trustedTypes, me = G ? G.emptyScript : "", ge = M.reactiveElementPolyfillSupport, A = (r, e) => r, D = { toAttribute(r, e) {
  switch (e) {
    case Boolean:
      r = r ? me : null;
      break;
    case Object:
    case Array:
      r = r == null ? r : JSON.stringify(r);
  }
  return r;
}, fromAttribute(r, e) {
  let t = r;
  switch (e) {
    case Boolean:
      t = r !== null;
      break;
    case Number:
      t = r === null ? null : Number(r);
      break;
    case Object:
    case Array:
      try {
        t = JSON.parse(r);
      } catch {
        t = null;
      }
  }
  return t;
} }, se = (r, e) => !he(r, e), V = { attribute: !0, type: String, converter: D, reflect: !1, useDefault: !1, hasChanged: se };
Symbol.metadata ??= /* @__PURE__ */ Symbol("metadata"), M.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
let $ = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, t = V) {
    if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
      const i = /* @__PURE__ */ Symbol(), s = this.getPropertyDescriptor(e, i, t);
      s !== void 0 && pe(this.prototype, e, s);
    }
  }
  static getPropertyDescriptor(e, t, i) {
    const { get: s, set: o } = ue(this.prototype, e) ?? { get() {
      return this[t];
    }, set(a) {
      this[t] = a;
    } };
    return { get: s, set(a) {
      const d = s?.call(this);
      o?.call(this, a), this.requestUpdate(e, d, i);
    }, configurable: !0, enumerable: !0 };
  }
  static getPropertyOptions(e) {
    return this.elementProperties.get(e) ?? V;
  }
  static _$Ei() {
    if (this.hasOwnProperty(A("elementProperties"))) return;
    const e = ve(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(A("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(A("properties"))) {
      const t = this.properties, i = [..._e(t), ...fe(t)];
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
      for (const s of i) t.unshift(B(s));
    } else e !== void 0 && t.push(B(e));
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
    return de(e, this.constructor.elementStyles), e;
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
      const o = (i.converter?.toAttribute !== void 0 ? i.converter : D).toAttribute(t, i.type);
      this._$Em = e, o == null ? this.removeAttribute(s) : this.setAttribute(s, o), this._$Em = null;
    }
  }
  _$AK(e, t) {
    const i = this.constructor, s = i._$Eh.get(e);
    if (s !== void 0 && this._$Em !== s) {
      const o = i.getPropertyOptions(s), a = typeof o.converter == "function" ? { fromAttribute: o.converter } : o.converter?.fromAttribute !== void 0 ? o.converter : D;
      this._$Em = s;
      const d = a.fromAttribute(t, o.type);
      this[s] = d ?? this._$Ej?.get(s) ?? d, this._$Em = null;
    }
  }
  requestUpdate(e, t, i, s = !1, o) {
    if (e !== void 0) {
      const a = this.constructor;
      if (s === !1 && (o = this[e]), i ??= a.getPropertyOptions(e), !((i.hasChanged ?? se)(o, t) || i.useDefault && i.reflect && o === this._$Ej?.get(e) && !this.hasAttribute(a._$Eu(e, i)))) return;
      this.C(e, t, i);
    }
    this.isUpdatePending === !1 && (this._$ES = this._$EP());
  }
  C(e, t, { useDefault: i, reflect: s, wrapped: o }, a) {
    i && !(this._$Ej ??= /* @__PURE__ */ new Map()).has(e) && (this._$Ej.set(e, a ?? t ?? this[e]), o !== !0 || a !== void 0) || (this._$AL.has(e) || (this.hasUpdated || i || (t = void 0), this._$AL.set(e, t)), s === !0 && this._$Em !== e && (this._$Eq ??= /* @__PURE__ */ new Set()).add(e));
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
        for (const [s, o] of this._$Ep) this[s] = o;
        this._$Ep = void 0;
      }
      const i = this.constructor.elementProperties;
      if (i.size > 0) for (const [s, o] of i) {
        const { wrapped: a } = o, d = this[s];
        a !== !0 || this._$AL.has(s) || d === void 0 || this.C(s, void 0, o, d);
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
$.elementStyles = [], $.shadowRootOptions = { mode: "open" }, $[A("elementProperties")] = /* @__PURE__ */ new Map(), $[A("finalized")] = /* @__PURE__ */ new Map(), ge?.({ ReactiveElement: $ }), (M.reactiveElementVersions ??= []).push("2.1.2");
const j = globalThis, J = (r) => r, L = j.trustedTypes, K = L ? L.createPolicy("lit-html", { createHTML: (r) => r }) : void 0, re = "$lit$", v = `lit$${Math.random().toFixed(9).slice(2)}$`, oe = "?" + v, ye = `<${oe}>`, y = document, S = () => y.createComment(""), P = (r) => r === null || typeof r != "object" && typeof r != "function", W = Array.isArray, be = (r) => W(r) || typeof r?.[Symbol.iterator] == "function", O = `[ 	
\f\r]`, k = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, Z = /-->/g, Q = />/g, m = RegExp(`>|${O}(?:([^\\s"'>=/]+)(${O}*=${O}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`, "g"), X = /'/g, Y = /"/g, ae = /^(?:script|style|textarea|title)$/i, $e = (r) => (e, ...t) => ({ _$litType$: r, strings: e, values: t }), l = $e(1), w = /* @__PURE__ */ Symbol.for("lit-noChange"), c = /* @__PURE__ */ Symbol.for("lit-nothing"), ee = /* @__PURE__ */ new WeakMap(), g = y.createTreeWalker(y, 129);
function ne(r, e) {
  if (!W(r) || !r.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return K !== void 0 ? K.createHTML(e) : e;
}
const we = (r, e) => {
  const t = r.length - 1, i = [];
  let s, o = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", a = k;
  for (let d = 0; d < t; d++) {
    const n = r[d];
    let p, u, h = -1, _ = 0;
    for (; _ < n.length && (a.lastIndex = _, u = a.exec(n), u !== null); ) _ = a.lastIndex, a === k ? u[1] === "!--" ? a = Z : u[1] !== void 0 ? a = Q : u[2] !== void 0 ? (ae.test(u[2]) && (s = RegExp("</" + u[2], "g")), a = m) : u[3] !== void 0 && (a = m) : a === m ? u[0] === ">" ? (a = s ?? k, h = -1) : u[1] === void 0 ? h = -2 : (h = a.lastIndex - u[2].length, p = u[1], a = u[3] === void 0 ? m : u[3] === '"' ? Y : X) : a === Y || a === X ? a = m : a === Z || a === Q ? a = k : (a = m, s = void 0);
    const f = a === m && r[d + 1].startsWith("/>") ? " " : "";
    o += a === k ? n + ye : h >= 0 ? (i.push(p), n.slice(0, h) + re + n.slice(h) + v + f) : n + v + (h === -2 ? d : f);
  }
  return [ne(r, o + (r[t] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
};
class T {
  constructor({ strings: e, _$litType$: t }, i) {
    let s;
    this.parts = [];
    let o = 0, a = 0;
    const d = e.length - 1, n = this.parts, [p, u] = we(e, t);
    if (this.el = T.createElement(p, i), g.currentNode = this.el.content, t === 2 || t === 3) {
      const h = this.el.content.firstChild;
      h.replaceWith(...h.childNodes);
    }
    for (; (s = g.nextNode()) !== null && n.length < d; ) {
      if (s.nodeType === 1) {
        if (s.hasAttributes()) for (const h of s.getAttributeNames()) if (h.endsWith(re)) {
          const _ = u[a++], f = s.getAttribute(h).split(v), R = /([.?@])?(.*)/.exec(_);
          n.push({ type: 1, index: o, name: R[2], strings: f, ctor: R[1] === "." ? ke : R[1] === "?" ? Ae : R[1] === "@" ? Ee : z }), s.removeAttribute(h);
        } else h.startsWith(v) && (n.push({ type: 6, index: o }), s.removeAttribute(h));
        if (ae.test(s.tagName)) {
          const h = s.textContent.split(v), _ = h.length - 1;
          if (_ > 0) {
            s.textContent = L ? L.emptyScript : "";
            for (let f = 0; f < _; f++) s.append(h[f], S()), g.nextNode(), n.push({ type: 2, index: ++o });
            s.append(h[_], S());
          }
        }
      } else if (s.nodeType === 8) if (s.data === oe) n.push({ type: 2, index: o });
      else {
        let h = -1;
        for (; (h = s.data.indexOf(v, h + 1)) !== -1; ) n.push({ type: 7, index: o }), h += v.length - 1;
      }
      o++;
    }
  }
  static createElement(e, t) {
    const i = y.createElement("template");
    return i.innerHTML = e, i;
  }
}
function x(r, e, t = r, i) {
  if (e === w) return e;
  let s = i !== void 0 ? t._$Co?.[i] : t._$Cl;
  const o = P(e) ? void 0 : e._$litDirective$;
  return s?.constructor !== o && (s?._$AO?.(!1), o === void 0 ? s = void 0 : (s = new o(r), s._$AT(r, t, i)), i !== void 0 ? (t._$Co ??= [])[i] = s : t._$Cl = s), s !== void 0 && (e = x(r, s._$AS(r, e.values), s, i)), e;
}
class xe {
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
    const { el: { content: t }, parts: i } = this._$AD, s = (e?.creationScope ?? y).importNode(t, !0);
    g.currentNode = s;
    let o = g.nextNode(), a = 0, d = 0, n = i[0];
    for (; n !== void 0; ) {
      if (a === n.index) {
        let p;
        n.type === 2 ? p = new C(o, o.nextSibling, this, e) : n.type === 1 ? p = new n.ctor(o, n.name, n.strings, this, e) : n.type === 6 && (p = new Se(o, this, e)), this._$AV.push(p), n = i[++d];
      }
      a !== n?.index && (o = g.nextNode(), a++);
    }
    return g.currentNode = y, s;
  }
  p(e) {
    let t = 0;
    for (const i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, t), t += i.strings.length - 2) : i._$AI(e[t])), t++;
  }
}
class C {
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
    e = x(this, e, t), P(e) ? e === c || e == null || e === "" ? (this._$AH !== c && this._$AR(), this._$AH = c) : e !== this._$AH && e !== w && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : be(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== c && P(this._$AH) ? this._$AA.nextSibling.data = e : this.T(y.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    const { values: t, _$litType$: i } = e, s = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = T.createElement(ne(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === s) this._$AH.p(t);
    else {
      const o = new xe(s, this), a = o.u(this.options);
      o.p(t), this.T(a), this._$AH = o;
    }
  }
  _$AC(e) {
    let t = ee.get(e.strings);
    return t === void 0 && ee.set(e.strings, t = new T(e)), t;
  }
  k(e) {
    W(this._$AH) || (this._$AH = [], this._$AR());
    const t = this._$AH;
    let i, s = 0;
    for (const o of e) s === t.length ? t.push(i = new C(this.O(S()), this.O(S()), this, this.options)) : i = t[s], i._$AI(o), s++;
    s < t.length && (this._$AR(i && i._$AB.nextSibling, s), t.length = s);
  }
  _$AR(e = this._$AA.nextSibling, t) {
    for (this._$AP?.(!1, !0, t); e !== this._$AB; ) {
      const i = J(e).nextSibling;
      J(e).remove(), e = i;
    }
  }
  setConnected(e) {
    this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
  }
}
class z {
  get tagName() {
    return this.element.tagName;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  constructor(e, t, i, s, o) {
    this.type = 1, this._$AH = c, this._$AN = void 0, this.element = e, this.name = t, this._$AM = s, this.options = o, i.length > 2 || i[0] !== "" || i[1] !== "" ? (this._$AH = Array(i.length - 1).fill(new String()), this.strings = i) : this._$AH = c;
  }
  _$AI(e, t = this, i, s) {
    const o = this.strings;
    let a = !1;
    if (o === void 0) e = x(this, e, t, 0), a = !P(e) || e !== this._$AH && e !== w, a && (this._$AH = e);
    else {
      const d = e;
      let n, p;
      for (e = o[0], n = 0; n < o.length - 1; n++) p = x(this, d[i + n], t, n), p === w && (p = this._$AH[n]), a ||= !P(p) || p !== this._$AH[n], p === c ? e = c : e !== c && (e += (p ?? "") + o[n + 1]), this._$AH[n] = p;
    }
    a && !s && this.j(e);
  }
  j(e) {
    e === c ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}
class ke extends z {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === c ? void 0 : e;
  }
}
class Ae extends z {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== c);
  }
}
class Ee extends z {
  constructor(e, t, i, s, o) {
    super(e, t, i, s, o), this.type = 5;
  }
  _$AI(e, t = this) {
    if ((e = x(this, e, t, 0) ?? c) === w) return;
    const i = this._$AH, s = e === c && i !== c || e.capture !== i.capture || e.once !== i.once || e.passive !== i.passive, o = e !== c && (i === c || s);
    s && this.element.removeEventListener(this.name, this, i), o && this.element.addEventListener(this.name, this, e), this._$AH = e;
  }
  handleEvent(e) {
    typeof this._$AH == "function" ? this._$AH.call(this.options?.host ?? this.element, e) : this._$AH.handleEvent(e);
  }
}
class Se {
  constructor(e, t, i) {
    this.element = e, this.type = 6, this._$AN = void 0, this._$AM = t, this.options = i;
  }
  get _$AU() {
    return this._$AM._$AU;
  }
  _$AI(e) {
    x(this, e);
  }
}
const Pe = j.litHtmlPolyfillSupport;
Pe?.(T, C), (j.litHtmlVersions ??= []).push("3.3.3");
const Te = (r, e, t) => {
  const i = t?.renderBefore ?? e;
  let s = i._$litPart$;
  if (s === void 0) {
    const o = t?.renderBefore ?? null;
    i._$litPart$ = s = new C(e.insertBefore(S(), o), o, void 0, t ?? {});
  }
  return s._$AI(r), s;
};
const I = globalThis;
class E extends $ {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    const e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    const t = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = Te(t, this.renderRoot, this.renderOptions);
  }
  connectedCallback() {
    super.connectedCallback(), this._$Do?.setConnected(!0);
  }
  disconnectedCallback() {
    super.disconnectedCallback(), this._$Do?.setConnected(!1);
  }
  render() {
    return w;
  }
}
E._$litElement$ = !0, E.finalized = !0, I.litElementHydrateSupport?.({ LitElement: E });
const Ce = I.litElementPolyfillSupport;
Ce?.({ LitElement: E });
(I.litElementVersions ??= []).push("4.2.2");
const Re = {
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
function te(r) {
  try {
    Promise.resolve(r()).catch(() => {
    });
  } catch {
  }
}
function b(r) {
  if (typeof r == "string") return r;
  if (r !== null && typeof r == "object") {
    const e = r.message;
    if (typeof e == "string" && e) return e;
    const t = r.code;
    if (typeof t == "string" && t) return t.replaceAll("_", " ");
  }
  return "Something went wrong. Try again.";
}
function U(r) {
  const e = r.replaceAll("_", " ").trim();
  return e ? e.charAt(0).toUpperCase() + e.slice(1) : r;
}
class Ne extends E {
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
      const o = i[s];
      this._navigate(o), this.updateComplete.then(() => {
        this.renderRoot.querySelector(`#tab-${o}`)?.focus();
      });
    }, this._tab = "connections", this._loading = !1, this._loadError = "", this._actionError = "", this._profiles = [], this._clients = [], this._connections = [], this._requests = [], this._records = [], this._preview = void 0, this._previewProfile = "", this._decisionFilter = "all", this._busy = "", this._revokeTarget = void 0, this._revokeError = "", this._createOpen = !1, this._createName = "", this._createProfile = "", this._createError = "", this._creating = !1, this._createdToken = "", this._copied = !1;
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
      _copied: { state: !0 }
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
      const o = this.route.path;
      i = o.startsWith(t) ? o.slice(t.length) : o;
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
  _ensureLoaded() {
    !this._connected || !this.hass || this._loadRequested || (this._loadRequested = !0, this._load(!0));
  }
  _clearLiveTimers() {
    this._liveTimer !== void 0 && (window.clearTimeout(this._liveTimer), this._liveTimer = void 0), this._liveRetryTimer !== void 0 && (window.clearTimeout(this._liveRetryTimer), this._liveRetryTimer = void 0);
  }
  _dropLiveSubscription() {
    this._liveGeneration++, this._clearLiveTimers();
    const e = this._liveUnsub;
    this._liveUnsub = void 0, this._liveSub = void 0, e && te(e);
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
        te(i);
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
    e && (this._loading = !0, this._loadError = "");
    try {
      if (this._tab === "connections") {
        const [s, o] = await Promise.all([
          t.callWS({ type: "mcpguard/connections/list" }),
          t.callWS({ type: "mcpguard/connections/requests/list" })
        ]);
        if (i !== this._seq) return;
        this._connections = s.connections, this._requests = o.requests;
        let a = "";
        try {
          const d = await t.callWS({ type: "mcpguard/profiles/list" });
          if (i !== this._seq) return;
          this._profiles = d.profiles, this._clients = d.clients, this._ensureCreateProfile();
        } catch (d) {
          a = b(d);
        }
        if (i !== this._seq) return;
        this._loadError = a;
      } else if (this._tab === "activity") {
        const s = { type: "mcpguard/audit/query", limit: 100 };
        this._decisionFilter !== "all" && (s.decision = this._decisionFilter);
        const o = await t.callWS(s);
        if (i !== this._seq) return;
        this._records = o.records, this._loadError = "";
      } else {
        const s = await t.callWS({ type: "mcpguard/profiles/list" });
        if (i !== this._seq) return;
        if (this._profiles = s.profiles, this._clients = s.clients, this._ensurePreviewProfile(), !this._previewProfile) {
          this._preview = void 0, this._loadError = "";
          return;
        }
        const o = await t.callWS({
          type: "mcpguard/policy/preview",
          profile: this._previewProfile
        });
        if (i !== this._seq) return;
        this._preview = o, this._loadError = "";
      }
    } catch (s) {
      i === this._seq && (this._loadError = b(s));
    } finally {
      i === this._seq && (this._loading = !1);
    }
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
        this._actionError = b(i);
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
        this._actionError = b(s);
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
        this._revokeError = b(t);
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
      this._createError = b(t);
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
    const o = Math.floor(s / 60);
    if (o < 24) return `${o} h ago`;
    const a = Math.floor(o / 24);
    return a < 30 ? `${a} d ago` : this._formatDate(e);
  }
  _entityName(e) {
    const t = this.hass?.states?.[e]?.attributes?.friendly_name;
    return typeof t == "string" && t ? t : e;
  }
  _domainIcon(e) {
    const t = e.split(".")[0] ?? "";
    return Re[t] ?? "mdi:cube-outline";
  }
  _activityTitle(e) {
    return e.event === "tool_call" ? e.tool ?? "Tool call" : U(e.event);
  }
  _recordTone(e) {
    return e.decision === "allow" ? "allow" : e.decision === "deny" ? "deny" : e.decision === "ask" ? "ask" : e.event.includes("rejected") || e.event.includes("revoked") || e.event.includes("failed") ? "deny" : e.event.includes("created") || e.event.includes("approved") ? "allow" : "neutral";
  }
  _recordIcon(e) {
    return e.decision === "deny" ? "mdi:cancel" : e.decision === "ask" ? "mdi:hand-back-right" : e.event === "tool_call" ? "mdi:wrench" : e.event.startsWith("connection_") ? "mdi:link-variant" : e.event.startsWith("approval_") ? "mdi:cellphone" : e.event.startsWith("auth_") ? "mdi:key" : "mdi:history";
  }
  _recordDetails(e) {
    return JSON.stringify(
      {
        event: e.event,
        tool: e.tool,
        decision: e.decision,
        rule: e.rule,
        outcome: e.outcome,
        client: e.client,
        profile: e.profile,
        resolved_entities: e.resolved_entities,
        args: e.args,
        detail: e.detail,
        duration_ms: e.duration_ms,
        proposal_id: e.proposal_id
      },
      null,
      2
    );
  }
  _renderTab(e, t) {
    const i = this._tab === e;
    return l`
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
    return l`
      <div class="empty">
        <ha-icon icon=${e}></ha-icon>
        <div class="empty-title">${t}</div>
        <div class="empty-text">${i}</div>
      </div>
    `;
  }
  _renderRequestRow(e) {
    const t = this._busy === `approve:${e.id}`, i = this._busy === `reject:${e.id}`, s = !!this._busy;
    return l`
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
            Profile ${e.profile} · Check the phone prompt or approve here with code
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
    const o = this._profiles.map((a) => ({
      value: a.name,
      label: a.name,
      secondary: a.ask_tier ? "Approvals enabled" : "No approval prompts",
      disabled: t && a.ask_tier
    }));
    return l`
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
            .options=${o}
            .value=${e.profile}
            .disabled=${i || o.length === 0}
            @selected=${(a) => {
      this._changeProfile(e, a);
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
  _renderConnections() {
    const e = this._noAskProfiles();
    return l`
      <div class="stack">
        ${this._requests.length ? l`
              <ha-card>
                <div class="card-head">
                  <div>
                    <h2 class="card-title">Pending connection requests</h2>
                    <p class="card-subtitle">Approve or reject new AI clients before they can connect.</p>
                  </div>
                </div>
                <div class="card-body">${this._requests.map((t) => this._renderRequestRow(t))}</div>
              </ha-card>
            ` : c}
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
      "Connect Claude from the setup instructions, or create a static token for an unattended agent."
    ) : this._connections.map((t) => this._renderConnectionRow(t))}
          </div>
        </ha-card>
      </div>
    `;
  }
  _renderActivityRecord(e) {
    const t = this._recordTone(e), i = e.decision ?? U(e.event), s = [this._formatTime(e.ts)];
    return e.client && s.push(e.client), e.outcome && e.outcome !== "ok" && e.outcome !== e.event && s.push(e.outcome.replaceAll("_", " ")), e.rule && s.push(e.rule), e.duration_ms !== null && e.duration_ms !== void 0 && s.push(`${e.duration_ms} ms`), e.resolved_entities.length && s.push(`${e.resolved_entities.length} ${e.resolved_entities.length === 1 ? "entity" : "entities"}`), l`
      <div class="row activity-row">
        <div class="icon-tile ${t}">
          <ha-icon icon=${this._recordIcon(e)}></ha-icon>
        </div>
        <div class="row-main">
          <div class="row-title">
            <span>${this._activityTitle(e)}</span>
            <span class="badge ${t}">${i}</span>
          </div>
          <div class="row-meta">${s.join(" · ")}</div>
          <details class="record-details">
            <summary>Details</summary>
            <pre>${this._recordDetails(e)}</pre>
          </details>
        </div>
      </div>
    `;
  }
  _renderActivity() {
    return l`
      <div class="stack">
        <ha-card>
          <div class="card-head">
            <div>
              <h2 class="card-title">Activity</h2>
              <p class="card-subtitle">Recent tool calls and access events.</p>
            </div>
            <ha-select
              class="filter-select"
              label="Show"
              .options=${[
      { value: "all", label: "All decisions" },
      { value: "allow", label: "Allowed" },
      { value: "deny", label: "Denied" },
      { value: "ask", label: "Asked" }
    ]}
              .value=${this._decisionFilter}
              @selected=${this._onDecisionFilterSelected}
            ></ha-select>
          </div>
          <div class="card-body">
            ${this._records.length === 0 ? this._decisionFilter !== "all" ? this._renderEmpty("mdi:filter-variant", "No matching activity", "Try another decision filter.") : this._renderEmpty(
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
    return l`
      <div class="entity" title=${e}>
        <ha-icon icon=${this._domainIcon(e)}></ha-icon>
        <div class="entity-text">
          <div class="entity-name">${t}</div>
          <div class="entity-id">${e}</div>
        </div>
      </div>
    `;
  }
  _renderTierGroups(e, t) {
    const i = ["allow", "ask"].filter((s) => (e[s]?.length ?? 0) > 0);
    return i.length === 0 ? l`<div class="empty small">${t}</div>` : l`
      ${i.map((s) => {
      const o = [...e[s] ?? []].sort();
      return l`
          <section class="tier-group">
            <div class="section-label">
              <span class="badge ${s}">${s === "allow" ? "Allowed" : "Needs approval"}</span>
              <span class="count">${o.length}</span>
            </div>
            <div class="entity-grid">${o.map((a) => this._renderEntity(a))}</div>
          </section>
        `;
    })}
    `;
  }
  _renderPermissions() {
    const e = this._profiles.find((s) => s.name === this._previewProfile), t = this._preview, i = this._profiles.map((s) => ({
      value: s.name,
      label: s.name,
      secondary: s.ask_tier ? "Approvals enabled" : "No approval prompts"
    }));
    return l`
      <div class="stack">
        <ha-card>
          <div class="card-head">
            <div>
              <h2 class="card-title">Permissions</h2>
              <p class="card-subtitle">What this profile can read and control. Everything else is denied.</p>
            </div>
          </div>
          <div class="card-body padded">
            ${this._profiles.length === 0 ? this._renderEmpty("mdi:shield-off-outline", "No profiles available", "Fix the integration policy to preview permissions.") : l`
                  <ha-select
                    label="Profile"
                    .options=${i}
                    .value=${this._previewProfile}
                    .disabled=${this._loading}
                    @selected=${this._onPreviewProfileSelected}
                  ></ha-select>
                  ${e ? l`
                        <p class="hint">
                          ${e.ask_tier ? "Actions marked Ask wait for your approval." : "This profile has no ask tier, so actions that would ask are denied."}
                        </p>
                      ` : c}
                `}
          </div>
        </ha-card>
        ${t ? l`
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
                    <p class="card-subtitle">Entities this profile can act on.</p>
                  </div>
                </div>
                <div class="card-body">${this._renderTierGroups(t.control, "No controllable entities.")}</div>
              </ha-card>
              ${t.scripts.length ? l`
                    <ha-card>
                      <div class="card-head">
                        <div>
                          <h2 class="card-title">Scripts</h2>
                          <p class="card-subtitle">Scripts this profile may run.</p>
                        </div>
                      </div>
                      <div class="card-body">
                        ${t.scripts.map(
      (s) => l`
                            <div class="row">
                              <div class="icon-tile neutral">
                                <ha-icon icon="mdi:script-text"></ha-icon>
                              </div>
                              <div class="row-main">
                                <div class="row-title">
                                  <span>${this._entityName(s.entity_id)}</span>
                                  <span class="badge ${s.tier}">${U(s.tier)}</span>
                                </div>
                                <div class="row-meta">${s.entity_id}</div>
                              </div>
                            </div>
                          `
    )}
                      </div>
                    </ha-card>
                  ` : c}
              <div class="security-note">
                <ha-icon icon="mdi:lock-outline"></ha-icon>
                <span>
                  AI never, AI protected, MCP Guard's own entities and always-denied domains cannot be overridden by a
                  profile.
                </span>
              </div>
            ` : c}
      </div>
    `;
  }
  _renderRevokeDialog() {
    const e = this._revokeTarget;
    if (!e) return c;
    const t = this._busy === "revoke";
    return l`
      <ha-dialog open header-title="Revoke connection?" ?prevent-scrim-close=${t} @closed=${this._closeRevoke}>
        <div class="dialog-body">
          <p class="dialog-text">
            Revoke access for <strong>${e.client_name}</strong>? Its tokens stop working immediately.
          </p>
          ${this._revokeError ? l`<ha-alert alert-type="error">${this._revokeError}</ha-alert>` : c}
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
      label: i.name,
      secondary: "No approval prompts"
    })), t = !!this._createdToken;
    return l`
      <ha-dialog
        open
        header-title=${t ? "Static token created" : "Create static token"}
        ?prevent-scrim-close=${t || this._creating}
        @closed=${this._closeCreate}
      >
        <div class="dialog-body">
          ${t ? l`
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
              ` : l`
                <div class="field">
                  <label class="field-label" for="mcpguard-static-name">Name</label>
                  <input
                    id="mcpguard-static-name"
                    type="text"
                    maxlength="64"
                    placeholder="e.g. Nightly automation"
                    autocomplete="off"
                    spellcheck="false"
                    autofocus
                    .value=${this._createName}
                    @input=${(i) => {
      this._createName = i.target.value, this._createError && (this._createError = "");
    }}
                    @keydown=${(i) => {
      i.key === "Enter" && !this._creating && (i.preventDefault(), this._confirmCreate());
    }}
                  />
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
          ${this._createError ? l`<ha-alert alert-type="error">${this._createError}</ha-alert>` : c}
        </div>
        <div slot="footer" class="dialog-actions">
          ${t ? l`<ha-button appearance="filled" variant="brand" @click=${this._closeCreate}>Done</ha-button>` : l`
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
    return this._loading ? l`
        <div class="loading">
          <ha-spinner></ha-spinner>
          <span>Loading…</span>
        </div>
      ` : this._tab === "connections" ? this._renderConnections() : this._tab === "activity" ? this._renderActivity() : this._renderPermissions();
  }
  _renderTabPanel() {
    const e = this._tab;
    return l`
      <div id="${e}-panel" class="tab-panel" role="tabpanel" aria-labelledby="tab-${e}">
        ${this._renderContent()}
      </div>
    `;
  }
  render() {
    return l`
      <div class="page">
        <div class="page-header">
          <div class="heading">
            <div class="title-row">
              <ha-icon icon="mdi:shield-key"></ha-icon>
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
        ${this._actionError ? l`<ha-alert
              alert-type="error"
              class="page-alert"
              dismissable
              @alert-dismissed-clicked=${() => {
      this._actionError = "";
    }}
              >${this._actionError}</ha-alert
            >` : c}
        ${this._loadError ? l`<ha-alert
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
    this.styles = ce`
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
    .record-details pre {
      background: var(--secondary-background-color, rgba(127, 127, 127, 0.1));
      border-radius: 6px;
      font-family: var(--code-font-family, ui-monospace, SFMono-Regular, Menlo, monospace);
      font-size: 11.5px;
      line-height: 1.45;
      margin: 6px 0 0;
      max-height: 240px;
      overflow: auto;
      padding: 10px;
      white-space: pre-wrap;
      word-break: break-word;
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
customElements.get("mcpguard-panel") || customElements.define("mcpguard-panel", Ne);
