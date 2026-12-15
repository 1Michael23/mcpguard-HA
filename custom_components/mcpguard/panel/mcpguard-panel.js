const q = globalThis, X = q.ShadowRoot && (q.ShadyCSS === void 0 || q.ShadyCSS.nativeShadow) && "adoptedStyleSheets" in Document.prototype && "replace" in CSSStyleSheet.prototype, Z = /* @__PURE__ */ Symbol(), ae = /* @__PURE__ */ new WeakMap();
let ke = class {
  constructor(e, t, i) {
    if (this._$cssResult$ = !0, i !== Z) throw Error("CSSResult is not constructable. Use `unsafeCSS` or `css` instead.");
    this.cssText = e, this.t = t;
  }
  get styleSheet() {
    let e = this.o;
    const t = this.t;
    if (X && e === void 0) {
      const i = t !== void 0 && t.length === 1;
      i && (e = ae.get(t)), e === void 0 && ((this.o = e = new CSSStyleSheet()).replaceSync(this.cssText), i && ae.set(t, e));
    }
    return e;
  }
  toString() {
    return this.cssText;
  }
};
const Te = (n) => new ke(typeof n == "string" ? n : n + "", void 0, Z), Q = (n, ...e) => {
  const t = n.length === 1 ? n[0] : e.reduce((i, s, a) => i + ((r) => {
    if (r._$cssResult$ === !0) return r.cssText;
    if (typeof r == "number") return r;
    throw Error("Value passed to 'css' function must be a 'css' function result: " + r + ". Use 'unsafeCSS' to pass non-literal values, but take care to ensure page security.");
  })(s) + n[a + 1], n[0]);
  return new ke(t, n, Z);
}, Re = (n, e) => {
  if (X) n.adoptedStyleSheets = e.map((t) => t instanceof CSSStyleSheet ? t : t.styleSheet);
  else for (const t of e) {
    const i = document.createElement("style"), s = q.litNonce;
    s !== void 0 && i.setAttribute("nonce", s), i.textContent = t.cssText, n.appendChild(i);
  }
}, re = X ? (n) => n : (n) => n instanceof CSSStyleSheet ? ((e) => {
  let t = "";
  for (const i of e.cssRules) t += i.cssText;
  return Te(t);
})(n) : n;
const { is: Ne, defineProperty: Le, getOwnPropertyDescriptor: Fe, getOwnPropertyNames: Oe, getOwnPropertySymbols: ze, getPrototypeOf: De } = Object, W = globalThis, oe = W.trustedTypes, Ie = oe ? oe.emptyScript : "", Me = W.reactiveElementPolyfillSupport, L = (n, e) => n, Y = { toAttribute(n, e) {
  switch (e) {
    case Boolean:
      n = n ? Ie : null;
      break;
    case Object:
    case Array:
      n = n == null ? n : JSON.stringify(n);
  }
  return n;
}, fromAttribute(n, e) {
  let t = n;
  switch (e) {
    case Boolean:
      t = n !== null;
      break;
    case Number:
      t = n === null ? null : Number(n);
      break;
    case Object:
    case Array:
      try {
        t = JSON.parse(n);
      } catch {
        t = null;
      }
  }
  return t;
} }, Ae = (n, e) => !Ne(n, e), ne = { attribute: !0, type: String, converter: Y, reflect: !1, useDefault: !1, hasChanged: Ae };
Symbol.metadata ??= /* @__PURE__ */ Symbol("metadata"), W.litPropertyMetadata ??= /* @__PURE__ */ new WeakMap();
let E = class extends HTMLElement {
  static addInitializer(e) {
    this._$Ei(), (this.l ??= []).push(e);
  }
  static get observedAttributes() {
    return this.finalize(), this._$Eh && [...this._$Eh.keys()];
  }
  static createProperty(e, t = ne) {
    if (t.state && (t.attribute = !1), this._$Ei(), this.prototype.hasOwnProperty(e) && ((t = Object.create(t)).wrapped = !0), this.elementProperties.set(e, t), !t.noAccessor) {
      const i = /* @__PURE__ */ Symbol(), s = this.getPropertyDescriptor(e, i, t);
      s !== void 0 && Le(this.prototype, e, s);
    }
  }
  static getPropertyDescriptor(e, t, i) {
    const { get: s, set: a } = Fe(this.prototype, e) ?? { get() {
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
    return this.elementProperties.get(e) ?? ne;
  }
  static _$Ei() {
    if (this.hasOwnProperty(L("elementProperties"))) return;
    const e = De(this);
    e.finalize(), e.l !== void 0 && (this.l = [...e.l]), this.elementProperties = new Map(e.elementProperties);
  }
  static finalize() {
    if (this.hasOwnProperty(L("finalized"))) return;
    if (this.finalized = !0, this._$Ei(), this.hasOwnProperty(L("properties"))) {
      const t = this.properties, i = [...Oe(t), ...ze(t)];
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
      for (const s of i) t.unshift(re(s));
    } else e !== void 0 && t.push(re(e));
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
    return Re(e, this.constructor.elementStyles), e;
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
      const a = (i.converter?.toAttribute !== void 0 ? i.converter : Y).toAttribute(t, i.type);
      this._$Em = e, a == null ? this.removeAttribute(s) : this.setAttribute(s, a), this._$Em = null;
    }
  }
  _$AK(e, t) {
    const i = this.constructor, s = i._$Eh.get(e);
    if (s !== void 0 && this._$Em !== s) {
      const a = i.getPropertyOptions(s), r = typeof a.converter == "function" ? { fromAttribute: a.converter } : a.converter?.fromAttribute !== void 0 ? a.converter : Y;
      this._$Em = s;
      const h = r.fromAttribute(t, a.type);
      this[s] = h ?? this._$Ej?.get(s) ?? h, this._$Em = null;
    }
  }
  requestUpdate(e, t, i, s = !1, a) {
    if (e !== void 0) {
      const r = this.constructor;
      if (s === !1 && (a = this[e]), i ??= r.getPropertyOptions(e), !((i.hasChanged ?? Ae)(a, t) || i.useDefault && i.reflect && a === this._$Ej?.get(e) && !this.hasAttribute(r._$Eu(e, i)))) return;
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
E.elementStyles = [], E.shadowRootOptions = { mode: "open" }, E[L("elementProperties")] = /* @__PURE__ */ new Map(), E[L("finalized")] = /* @__PURE__ */ new Map(), Me?.({ ReactiveElement: E }), (W.reactiveElementVersions ??= []).push("2.1.2");
const ee = globalThis, le = (n) => n, H = ee.trustedTypes, ce = H ? H.createPolicy("lit-html", { createHTML: (n) => n }) : void 0, Se = "$lit$", x = `lit$${Math.random().toFixed(9).slice(2)}$`, Ee = "?" + x, Ue = `<${Ee}>`, S = document, F = () => S.createComment(""), O = (n) => n === null || typeof n != "object" && typeof n != "function", te = Array.isArray, je = (n) => te(n) || typeof n?.[Symbol.iterator] == "function", J = `[ 	
\f\r]`, R = /<(?:(!--|\/[^a-zA-Z])|(\/?[a-zA-Z][^>\s]*)|(\/?$))/g, de = /-->/g, he = />/g, k = RegExp(`>|${J}(?:([^\\s"'>=/]+)(${J}*=${J}*(?:[^ 	
\f\r"'\`<>=]|("|')|))|$)`, "g"), pe = /'/g, ue = /"/g, Ce = /^(?:script|style|textarea|title)$/i, qe = (n) => (e, ...t) => ({ _$litType$: n, strings: e, values: t }), l = qe(1), P = /* @__PURE__ */ Symbol.for("lit-noChange"), c = /* @__PURE__ */ Symbol.for("lit-nothing"), _e = /* @__PURE__ */ new WeakMap(), A = S.createTreeWalker(S, 129);
function Pe(n, e) {
  if (!te(n) || !n.hasOwnProperty("raw")) throw Error("invalid template strings array");
  return ce !== void 0 ? ce.createHTML(e) : e;
}
const He = (n, e) => {
  const t = n.length - 1, i = [];
  let s, a = e === 2 ? "<svg>" : e === 3 ? "<math>" : "", r = R;
  for (let h = 0; h < t; h++) {
    const o = n[h];
    let d, p, u = -1, f = 0;
    for (; f < o.length && (r.lastIndex = f, p = r.exec(o), p !== null); ) f = r.lastIndex, r === R ? p[1] === "!--" ? r = de : p[1] !== void 0 ? r = he : p[2] !== void 0 ? (Ce.test(p[2]) && (s = RegExp("</" + p[2], "g")), r = k) : p[3] !== void 0 && (r = k) : r === k ? p[0] === ">" ? (r = s ?? R, u = -1) : p[1] === void 0 ? u = -2 : (u = r.lastIndex - p[2].length, d = p[1], r = p[3] === void 0 ? k : p[3] === '"' ? ue : pe) : r === ue || r === pe ? r = k : r === de || r === he ? r = R : (r = k, s = void 0);
    const g = r === k && n[h + 1].startsWith("/>") ? " " : "";
    a += r === R ? o + Ue : u >= 0 ? (i.push(d), o.slice(0, u) + Se + o.slice(u) + x + g) : o + x + (u === -2 ? h : g);
  }
  return [Pe(n, a + (n[t] || "<?>") + (e === 2 ? "</svg>" : e === 3 ? "</math>" : "")), i];
};
class z {
  constructor({ strings: e, _$litType$: t }, i) {
    let s;
    this.parts = [];
    let a = 0, r = 0;
    const h = e.length - 1, o = this.parts, [d, p] = He(e, t);
    if (this.el = z.createElement(d, i), A.currentNode = this.el.content, t === 2 || t === 3) {
      const u = this.el.content.firstChild;
      u.replaceWith(...u.childNodes);
    }
    for (; (s = A.nextNode()) !== null && o.length < h; ) {
      if (s.nodeType === 1) {
        if (s.hasAttributes()) for (const u of s.getAttributeNames()) if (u.endsWith(Se)) {
          const f = p[r++], g = s.getAttribute(u).split(x), _ = /([.?@])?(.*)/.exec(f);
          o.push({ type: 1, index: a, name: _[2], strings: g, ctor: _[1] === "." ? Be : _[1] === "?" ? Ge : _[1] === "@" ? Ke : B }), s.removeAttribute(u);
        } else u.startsWith(x) && (o.push({ type: 6, index: a }), s.removeAttribute(u));
        if (Ce.test(s.tagName)) {
          const u = s.textContent.split(x), f = u.length - 1;
          if (f > 0) {
            s.textContent = H ? H.emptyScript : "";
            for (let g = 0; g < f; g++) s.append(u[g], F()), A.nextNode(), o.push({ type: 2, index: ++a });
            s.append(u[f], F());
          }
        }
      } else if (s.nodeType === 8) if (s.data === Ee) o.push({ type: 2, index: a });
      else {
        let u = -1;
        for (; (u = s.data.indexOf(x, u + 1)) !== -1; ) o.push({ type: 7, index: a }), u += x.length - 1;
      }
      a++;
    }
  }
  static createElement(e, t) {
    const i = S.createElement("template");
    return i.innerHTML = e, i;
  }
}
function T(n, e, t = n, i) {
  if (e === P) return e;
  let s = i !== void 0 ? t._$Co?.[i] : t._$Cl;
  const a = O(e) ? void 0 : e._$litDirective$;
  return s?.constructor !== a && (s?._$AO?.(!1), a === void 0 ? s = void 0 : (s = new a(n), s._$AT(n, t, i)), i !== void 0 ? (t._$Co ??= [])[i] = s : t._$Cl = s), s !== void 0 && (e = T(n, s._$AS(n, e.values), s, i)), e;
}
class We {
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
    const { el: { content: t }, parts: i } = this._$AD, s = (e?.creationScope ?? S).importNode(t, !0);
    A.currentNode = s;
    let a = A.nextNode(), r = 0, h = 0, o = i[0];
    for (; o !== void 0; ) {
      if (r === o.index) {
        let d;
        o.type === 2 ? d = new D(a, a.nextSibling, this, e) : o.type === 1 ? d = new o.ctor(a, o.name, o.strings, this, e) : o.type === 6 && (d = new Je(a, this, e)), this._$AV.push(d), o = i[++h];
      }
      r !== o?.index && (a = A.nextNode(), r++);
    }
    return A.currentNode = S, s;
  }
  p(e) {
    let t = 0;
    for (const i of this._$AV) i !== void 0 && (i.strings !== void 0 ? (i._$AI(e, i, t), t += i.strings.length - 2) : i._$AI(e[t])), t++;
  }
}
class D {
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
    e = T(this, e, t), O(e) ? e === c || e == null || e === "" ? (this._$AH !== c && this._$AR(), this._$AH = c) : e !== this._$AH && e !== P && this._(e) : e._$litType$ !== void 0 ? this.$(e) : e.nodeType !== void 0 ? this.T(e) : je(e) ? this.k(e) : this._(e);
  }
  O(e) {
    return this._$AA.parentNode.insertBefore(e, this._$AB);
  }
  T(e) {
    this._$AH !== e && (this._$AR(), this._$AH = this.O(e));
  }
  _(e) {
    this._$AH !== c && O(this._$AH) ? this._$AA.nextSibling.data = e : this.T(S.createTextNode(e)), this._$AH = e;
  }
  $(e) {
    const { values: t, _$litType$: i } = e, s = typeof i == "number" ? this._$AC(e) : (i.el === void 0 && (i.el = z.createElement(Pe(i.h, i.h[0]), this.options)), i);
    if (this._$AH?._$AD === s) this._$AH.p(t);
    else {
      const a = new We(s, this), r = a.u(this.options);
      a.p(t), this.T(r), this._$AH = a;
    }
  }
  _$AC(e) {
    let t = _e.get(e.strings);
    return t === void 0 && _e.set(e.strings, t = new z(e)), t;
  }
  k(e) {
    te(this._$AH) || (this._$AH = [], this._$AR());
    const t = this._$AH;
    let i, s = 0;
    for (const a of e) s === t.length ? t.push(i = new D(this.O(F()), this.O(F()), this, this.options)) : i = t[s], i._$AI(a), s++;
    s < t.length && (this._$AR(i && i._$AB.nextSibling, s), t.length = s);
  }
  _$AR(e = this._$AA.nextSibling, t) {
    for (this._$AP?.(!1, !0, t); e !== this._$AB; ) {
      const i = le(e).nextSibling;
      le(e).remove(), e = i;
    }
  }
  setConnected(e) {
    this._$AM === void 0 && (this._$Cv = e, this._$AP?.(e));
  }
}
class B {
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
    if (a === void 0) e = T(this, e, t, 0), r = !O(e) || e !== this._$AH && e !== P, r && (this._$AH = e);
    else {
      const h = e;
      let o, d;
      for (e = a[0], o = 0; o < a.length - 1; o++) d = T(this, h[i + o], t, o), d === P && (d = this._$AH[o]), r ||= !O(d) || d !== this._$AH[o], d === c ? e = c : e !== c && (e += (d ?? "") + a[o + 1]), this._$AH[o] = d;
    }
    r && !s && this.j(e);
  }
  j(e) {
    e === c ? this.element.removeAttribute(this.name) : this.element.setAttribute(this.name, e ?? "");
  }
}
class Be extends B {
  constructor() {
    super(...arguments), this.type = 3;
  }
  j(e) {
    this.element[this.name] = e === c ? void 0 : e;
  }
}
class Ge extends B {
  constructor() {
    super(...arguments), this.type = 4;
  }
  j(e) {
    this.element.toggleAttribute(this.name, !!e && e !== c);
  }
}
class Ke extends B {
  constructor(e, t, i, s, a) {
    super(e, t, i, s, a), this.type = 5;
  }
  _$AI(e, t = this) {
    if ((e = T(this, e, t, 0) ?? c) === P) return;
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
    T(this, e);
  }
}
const Ve = ee.litHtmlPolyfillSupport;
Ve?.(z, D), (ee.litHtmlVersions ??= []).push("3.3.3");
const Ye = (n, e, t) => {
  const i = t?.renderBefore ?? e;
  let s = i._$litPart$;
  if (s === void 0) {
    const a = t?.renderBefore ?? null;
    i._$litPart$ = s = new D(e.insertBefore(F(), a), a, void 0, t ?? {});
  }
  return s._$AI(n), s;
};
const ie = globalThis;
class C extends E {
  constructor() {
    super(...arguments), this.renderOptions = { host: this }, this._$Do = void 0;
  }
  createRenderRoot() {
    const e = super.createRenderRoot();
    return this.renderOptions.renderBefore ??= e.firstChild, e;
  }
  update(e) {
    const t = this.render();
    this.hasUpdated || (this.renderOptions.isConnected = this.isConnected), super.update(e), this._$Do = Ye(t, this.renderRoot, this.renderOptions);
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
C._$litElement$ = !0, C.finalized = !0, ie.litElementHydrateSupport?.({ LitElement: C });
const Xe = ie.litElementPolyfillSupport;
Xe?.({ LitElement: C });
(ie.litElementVersions ??= []).push("4.2.2");
function w(n) {
  const e = n.replaceAll("_", " ").trim();
  return e ? e.charAt(0).toUpperCase() + e.slice(1) : n;
}
const Ze = {
  claude_chat: "Claude chat",
  claude_code: "Claude Code",
  log_agent: "Log agent"
};
function m(n) {
  return Ze[n] ?? w(n);
}
function b(n) {
  if (typeof n == "string") return n;
  if (n !== null && typeof n == "object") {
    const e = n.message;
    if (typeof e == "string" && e) return e;
    const t = n.code;
    if (typeof t == "string" && t) return t.replaceAll("_", " ");
  }
  return "Something went wrong. Try again.";
}
const Qe = {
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
function et(n) {
  return Qe[n] ?? "mdi:shape-outline";
}
const tt = Q`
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
`, U = [
  { kind: "labels", title: "Labels", icon: "mdi:label-outline" },
  { kind: "areas", title: "Areas", icon: "mdi:texture-box" },
  { kind: "floors", title: "Floors", icon: "mdi:home-floor-1" },
  { kind: "integrations", title: "Integrations", icon: "mdi:puzzle-outline" },
  { kind: "domains", title: "Domains", icon: "mdi:shape-outline" },
  { kind: "entity_ids", title: "Entities", icon: "mdi:format-list-bulleted" }
], V = {
  labels: "Label",
  areas: "Area",
  floors: "Floor",
  integrations: "Integration",
  domains: "Domain",
  entity_ids: "Entity"
}, it = { read: ["allow", "deny"], control: ["allow", "ask", "deny"] }, fe = { allow: "Allow", ask: "Ask first", deny: "Deny" }, st = {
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
}, j = {
  ai_read: "AI read",
  ai_control: "AI control",
  ai_ask: "AI ask",
  ai_never: "AI never"
}, ve = {
  unlabelled: "Not labelled",
  denied_domain: "Always denied domain",
  never_label: "Labelled AI never",
  profile_rule: "Denied by a rule",
  mcpguard: "MCP Guard itself",
  ha_hidden: "Hidden or disabled in Home Assistant"
}, at = /* @__PURE__ */ new Set(["get_logs"]), rt = /^[a-z][a-z0-9_]{0,31}$/, ot = 150;
function $(n) {
  return JSON.parse(JSON.stringify(n));
}
function me(n, e) {
  return JSON.stringify(n) === JSON.stringify(e);
}
function nt(n) {
  const e = n.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
  return /^[a-z]/.test(e) ? e.slice(0, 32) : `p_${e}`.slice(0, 32);
}
function N(n, e, t = []) {
  const i = n.profiles[e];
  if (!i || t.includes(e)) return {};
  if (!i.inherit) return i;
  const s = N(n, i.inherit, [...t, e]), a = { ...s };
  for (const [r, h] of Object.entries(i))
    r !== "inherit" && (r === "read" || r === "control" ? a[r] = { ...s[r] ?? {}, ...h } : a[r] = h);
  return a;
}
class lt extends C {
  constructor() {
    super(), this._checkSeq = 0, this._entitiesSeq = 0, this.narrow = !1, this.view = "profiles", this._checking = !1, this._saving = !1, this._message = "", this._error = "", this._profile = "", this._entitiesLoading = !1, this._yaml = "", this._yamlDirty = !1, this._pickerKind = "labels", this._pickerSearch = "", this._pickerSelected = /* @__PURE__ */ new Set(), this._filters = { search: "", domain: "", area: "", floor: "", integration: "", access: "", ai: "" }, this._selected = [], this._bulkBusy = !1;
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
      _bulkBusy: { state: !0 }
    };
  }
  /** Called by the panel when the integration reloads or the user refreshes. */
  async reload() {
    if (this.hass)
      try {
        const e = await this.hass.callWS({ type: "mcpguard/policy/get" }), t = this._draft !== void 0 && this._dirty;
        if (this._data = e, t || (this._draft = $(e.policy), this._check = void 0, this._yamlDirty || (this._yaml = e.yaml)), !this._profile || !this._draft?.profiles[this._profile]) {
          const i = Object.keys(this._draft?.profiles ?? {});
          this._profile = i.includes("claude_chat") ? "claude_chat" : i[0] ?? "";
        }
        this._entities = void 0, this.view === "entities" && this._loadEntities();
      } catch (e) {
        this._error = b(e);
      }
  }
  updated(e) {
    e.has("view") && (e.get("view") === "config" && this.view !== "config" && this._yamlDirty && this._applyYaml(), this.view === "config" && !this._yamlDirty && this._syncYaml(), this.view === "entities" && this._loadEntities());
  }
  get _dirty() {
    return this._data !== void 0 && this._draft !== void 0 && !me(this._draft, this._data.policy);
  }
  // ---- draft editing ---------------------------------------------------------------------
  _edit(e) {
    if (!this._draft) return;
    const t = $(this._draft);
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
      e === this._checkSeq && (this._check = { valid: !1, errors: [b(t)] });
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
        for (const { kind: h } of U) {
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
    const a = $(this._effectiveRule(e, t));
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
      this._yamlDirty = !1, t.policy && (this._draft = $(t.policy)), this._data && t.policy && (this._data = { ...this._data, policy: $(t.policy), yaml: t.yaml ?? "" }), this._yaml = t.yaml ?? this._yaml, this._message = "Saved. MCP Guard reloaded with the new policy.", window.setTimeout(() => {
        this.reload();
      }, 1200);
    } catch (t) {
      this._error = b(t);
    } finally {
      this._saving = !1;
    }
  }
  _discard() {
    this._data && (this._draft = $(this._data.policy), this._yaml = this._data.yaml, this._yamlDirty = !1, this._check = void 0, this._error = "", this._draft.profiles[this._profile] || (this._profile = Object.keys(this._draft.profiles)[0] ?? ""), this.view === "entities" && this._loadEntities());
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
      return this._check = e, e.valid && e.policy ? (this._draft = $(e.policy), this._yamlDirty = !1, this._draft.profiles[this._profile] || (this._profile = Object.keys(this._draft.profiles)[0] ?? ""), !0) : !1;
    } catch (e) {
      return this._check = { valid: !1, errors: [b(e)] }, !1;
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
      const a = (v) => s.columns.indexOf(v), [r, h, o, d, p, u, f, g, _] = [
        "entity_id",
        "name",
        "area",
        "integration",
        "read",
        "read_rule",
        "control",
        "control_rule",
        "ai"
      ].map(a), y = s.rows.map((v) => {
        const G = String(v[r]), K = v[o] ?? null, se = K ? s.areas[K] : void 0, I = se?.[1] ?? null, M = v[d] ?? null;
        return {
          entity_id: G,
          name: String(v[h] ?? G),
          domain: G.split(".")[0] ?? "",
          area_id: K,
          area: se?.[0] ?? "",
          floor_id: I,
          floor: I ? s.floors[I] ?? I : "",
          platform: M,
          integration: M ? s.integrations[M] ?? M : "",
          read: String(v[p]),
          read_rule: v[u] ?? null,
          control: String(v[f]),
          control_rule: v[g] ?? null,
          ai: v[_] ?? []
        };
      });
      this._entities = { key: e, rows: y, hidden: s.hidden };
    } catch (i) {
      t === this._entitiesSeq && (this._error = b(i));
    } finally {
      t === this._entitiesSeq && (this._entitiesLoading = !1);
    }
  }
  _filteredRows() {
    const e = this._entities?.rows ?? [], t = this._filters, i = (t.search ?? "").trim().toLowerCase();
    return e.filter((s) => !(i && !s.entity_id.includes(i) && !s.name.toLowerCase().includes(i) || t.domain && s.domain !== t.domain || t.area && s.area_id !== t.area || t.floor && s.floor_id !== t.floor || t.integration && s.platform !== t.integration || t.access === "read" && s.read === "deny" || t.access === "hidden" && s.read !== "deny" || t.access === "allow" && s.control !== "allow" || t.access === "ask" && s.control !== "ask" || t.ai === "none" && s.ai.length || t.ai && t.ai !== "none" && !s.ai.includes(t.ai)));
  }
  async _applyLabel(e) {
    if (!(!this.hass || !this._selected.length)) {
      this._bulkBusy = !0, this._error = "";
      try {
        const t = await this.hass.callWS({
          type: "mcpguard/labels/apply",
          entity_ids: this._selected,
          role: e
        }), i = e ? j[e] : "no AI label";
        this._message = `${t.changed} ${t.changed === 1 ? "entity" : "entities"} now ${e ? "labelled " : "have "}${i}.` + (t.skipped ? ` ${t.skipped} skipped (no registry entry).` : "") + " Labels apply to every profile.", this._selected = [], this.shadowRoot?.querySelector("ha-data-table")?.clearSelection?.(), this._entities = void 0, await this.reload();
      } catch (t) {
        this._error = b(t);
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
    if (ve[e]) return ve[e];
    if (e === "read_denied") return "Not visible (read is denied)";
    if (e === "no_ask_tier") return "Ask, but this profile has no approval prompts";
    if (e === "default") return "Not labelled";
    if (e === "invariant") return "Always denied";
    const [t, ...i] = e.split(":"), s = i.join(":"), a = { label: "labels", area: "areas", floor: "floors", integration: "integrations", domain: "domains", entity: "entity_ids" }[t ?? ""];
    return a ? `${V[a]}: ${this._choiceLabel(a, s)}` : w(e);
  }
  // ---- render: shared -----------------------------------------------------------------------
  _renderNotices() {
    const e = this._check && !this._check.valid ? this._check.errors ?? [] : [];
    return l`
      ${this._error ? l`<ha-alert alert-type="error" class="notice">${this._error}</ha-alert>` : c}
      ${e.length ? l`<ha-alert alert-type="warning" class="notice" title="This policy cannot be saved yet">
            <ul class="errors">
              ${e.map((t) => l`<li>${t}</li>`)}
            </ul>
          </ha-alert>` : c}
      ${this._message ? l`<ha-alert alert-type="success" class="notice">${this._message}</ha-alert>` : c}
      ${this._data && !this._data.valid ? l`<ha-alert alert-type="error" class="notice" title="The saved policy is invalid, so every agent call is denied">
            ${this._data.error ?? ""}
          </ha-alert>` : c}
    `;
  }
  _renderSaveBar() {
    if (!(this._dirty || this._yamlDirty)) return c;
    const t = this._check !== void 0 && !this._check.valid;
    return l`
      <div class="save-bar" role="region" aria-label="Unsaved changes">
        <ha-icon icon="mdi:pencil-circle-outline"></ha-icon>
        <div class="save-text">
          <strong>Unsaved changes</strong>
          <span class="secondary">
            ${this._checking ? "Checking…" : t ? "Fix the problems above before saving." : this._yamlDirty ? "Edited as YAML." : "Agents keep the old policy until you save. Saving reloads MCP Guard; pending connection requests are cleared."}
          </span>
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
    return l`<ha-select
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
    return l`
      <div class="stat ${s}">
        <div class="stat-value">
          ${h ?? "–"}
          ${o ? l`<span class="delta ${o > 0 ? "up" : "down"}">${o > 0 ? "+" : ""}${o}</span>` : c}
        </div>
        <div class="stat-label">${e}</div>
      </div>
    `;
  }
  _renderProfileList() {
    const e = Object.keys(this._draft?.profiles ?? {});
    return l`
      <ha-card class="profile-list">
        <div class="card-head">
          <div>
            <h2 class="card-title">Profiles</h2>
            <p class="card-subtitle">Each connection uses one profile.</p>
          </div>
          <ha-button appearance="plain" size="s" @click=${() => this._newProfile = { name: "", start: "empty" }}>
            <ha-icon slot="start" icon="mdi:plus"></ha-icon>
            New
          </ha-button>
        </div>
        <div class="list" role="listbox" aria-label="Profiles">
          ${e.map((t) => {
      const i = this._draft?.profiles[t] ?? {}, s = this._draft ? N(this._draft, t) : {}, a = this._impactFor(t).now ?? this._impactFor(t).saved, r = !me(i, this._data?.policy.profiles[t]);
      return l`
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
                  ${r ? l`<span class="dot" title="Unsaved changes"></span>` : c}
                </span>
                <span class="secondary">
                  ${i.inherit ? `Inherits ${m(i.inherit)} · ` : ""}${s.ask_tier === !1 ? "No approvals" : "Approvals"}
                  ${a ? l` · ${a.read} read · ${a.allow + a.ask} control` : c}
                </span>
              </button>
            `;
    })}
        </div>
      </ha-card>
    `;
  }
  _renderGeneral(e) {
    const t = this._draft, i = t.profiles[e] ?? {}, s = N(t, e), a = this._data?.usage[e] ?? [], r = a.some((_) => _.kind === "static"), h = (_) => `${_.kind === "static" ? "static token" : _.kind === "client" ? "client" : "connection"} ${_.name}`, o = Object.entries(t.profiles).filter(([, _]) => _.inherit === e).map(([_]) => _), d = Object.keys(t.profiles).filter((_) => _ !== e), p = this._data?.tools ?? [], u = new Set(s.tools ?? p.map((_) => _.name).filter((_) => !at.has(_))), f = s.ask_tier ?? !0, g = a.length === 0 && o.length === 0;
    return l`
      <ha-card>
        <div class="card-head">
          <div>
            <h2 class="card-title">${m(e)}</h2>
            <p class="card-subtitle">
              <span class="mono">${e}</span>
              ${a.length ? l` · Used by ${a.map(h).join(", ")}` : l` · Not used by any connection`}
            </p>
          </div>
          <ha-button
            appearance="plain"
            variant="danger"
            size="s"
            ?disabled=${!g}
            title=${g ? "Delete this profile" : "Profiles in use or inherited from cannot be deleted"}
            @click=${() => {
      this._edit((_) => {
        delete _.profiles[e];
      }), this._profile = Object.keys(this._draft?.profiles ?? {})[0] ?? "";
    }}
          >
            <ha-icon slot="start" icon="mdi:delete-outline"></ha-icon>
            Delete
          </ha-button>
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
      const y = _.detail.value;
      typeof y != "string" || y === (i.inherit ?? "_none") || this._editProfile((v) => {
        y !== "_none" ? v.inherit = y : delete v.inherit;
      });
    }}
            ></ha-select>
          </ha-settings-row>
          <ha-settings-row .narrow=${this.narrow}>
            <span slot="heading">Approval prompts</span>
            <span slot="description">
              ${r ? "A static token uses this profile, so it cannot ask for approval." : "Off: actions that would need approval are denied instead."}
              ${i.ask_tier === void 0 && i.inherit ? l` Inherited from ${m(i.inherit)}.` : c}
            </span>
            <ha-switch
              .checked=${f}
              .disabled=${r && !f}
              @change=${(_) => {
      const y = _.target.checked;
      this._editProfile((v) => {
        v.ask_tier = y;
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
              ${p.map(
      (_) => l`
                  <ha-filter-chip
                    .label=${_.name}
                    .selected=${u.has(_.name)}
                    .disabled=${!_.available}
                    title=${_.available ? "" : "Not in this version of MCP Guard yet"}
                    @click=${() => {
        if (!_.available) return;
        const y = new Set(u);
        y.has(_.name) ? y.delete(_.name) : y.add(_.name), this._editProfile((v) => {
          v.tools = [...y].sort();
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
    const i = this._draft, s = this._ownsRule(e, t), a = i.profiles[this._profile]?.inherit, r = this._effectiveRule(e, t), h = e === "control" && t === "ask" && N(i, this._profile).ask_tier === !1, o = U.flatMap(({ kind: d }) => (r[d] ?? []).map((p) => ({ kind: d, value: p })));
    return l`
      <div class="rule ${h ? "muted" : ""}">
        <div class="rule-head">
          <span class="badge ${t}">${fe[t]}</span>
          <span class="secondary">
            ${h ? "Approval prompts are off, so these are denied." : st[e][t]}
          </span>
        </div>
        <div class="chips">
          ${o.length === 0 ? l`<span class="secondary none">Nothing</span>` : c}
          ${o.map(({ kind: d, value: p }) => {
      const u = this._choiceCount(d, p);
      return l`
              <span class="chip ${s ? "" : "inherited"}" title=${`${V[d]} ${p}`}>
                <ha-icon icon=${U.find((f) => f.kind === d).icon}></ha-icon>
                <span>${this._choiceLabel(d, p)}</span>
                ${u !== void 0 ? l`<span class="chip-count">${u}</span>` : c}
                <button
                  class="chip-x"
                  aria-label=${`Remove ${V[d]} ${this._choiceLabel(d, p)}`}
                  @click=${() => this._removeFromRule(e, t, d, p)}
                >
                  <ha-icon icon="mdi:close"></ha-icon>
                </button>
              </span>
            `;
    })}
        </div>
        <div class="rule-actions">
          ${!s && a ? l`<span class="secondary">From ${m(a)}</span>` : c}
          ${s && a ? l`<ha-button appearance="plain" size="s" @click=${() => this._setRule(e, t, null)}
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
    return l`
      <ha-card>
        <div class="card-head">
          <div>
            <h2 class="card-title">${e === "read" ? "What agents can see" : "What agents can switch"}</h2>
            <p class="card-subtitle">
              ${e === "read" ? "Unmatched entities stay invisible, not even counted." : "Deny beats ask, ask beats allow. Locks, alarms, cameras, AI never and MCP Guard itself are always denied."}
            </p>
          </div>
        </div>
        <div class="card-body">${it[e].map((t) => this._renderRuleRow(e, t))}</div>
      </ha-card>
    `;
  }
  _renderGlobal() {
    const e = this._draft, t = e.limits ?? {}, i = e.approvals ?? {}, s = i.quiet_hours ?? null, a = (d) => d === "" ? void 0 : Number(d), r = (d, p, u, f, g, _, y) => l`
      <ha-input
        type="number"
        .label=${d}
        .min=${String(g)}
        .max=${String(_)}
        .placeholder=${String(f)}
        .value=${u === void 0 ? "" : String(u)}
        @change=${(v) => y(a(v.target.value ?? ""))}
        data-key=${p}
      ></ha-input>
    `, h = (d) => (p) => this._edit((u) => {
      const f = { ...u.limits ?? {} };
      p === void 0 || Number.isNaN(p) ? delete f[d] : f[d] = p, u.limits = f;
    }), o = (d) => (p) => this._edit((u) => {
      const f = { ...u.approvals ?? {} };
      p === void 0 || Number.isNaN(p) ? delete f[d] : f[d] = p, u.approvals = f;
    });
    return l`
      <ha-card>
        <div class="card-head">
          <div>
            <h2 class="card-title">Limits and approvals</h2>
            <p class="card-subtitle">Apply to every profile.</p>
          </div>
        </div>
        <div class="card-body padded grid">
          ${r("Entities per call", "entities_per_call", t.entities_per_call, 10, 1, 50, h("entities_per_call"))}
          ${r("Control calls per hour", "control_calls_per_hour", t.control_calls_per_hour, 30, 1, 1e3, h("control_calls_per_hour"))}
          ${r("Read calls per minute", "read_calls_per_minute", t.read_calls_per_minute, 60, 1, 600, h("read_calls_per_minute"))}
          ${r("Approval expiry (seconds)", "expiry_seconds", i.expiry_seconds, 300, 60, 900, o("expiry_seconds"))}
        </div>
        <div class="card-body">
          <ha-settings-row narrow>
            <span slot="heading">Quiet hours</span>
            <span slot="description">No approval prompts in this window; actions that need one are refused.</span>
            <div class="quiet">
              ${s ? l`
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
    return l`
      <div class="builder ${this.narrow ? "narrow" : ""}">
        <div class="side">${this._renderProfileList()} ${this.narrow ? c : this._renderGlobal()}</div>
        <div class="stack main">
          ${e && this._draft.profiles[e] ? l`${this._renderGeneral(e)} ${this._renderRules("read")} ${this._renderRules("control")}` : l`<ha-card><div class="empty"><div class="empty-title">No profile selected</div></div></ha-card>`}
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
    const { verb: e, tier: t } = this._picker, i = $(this._effectiveRule(e, t));
    i[this._pickerKind] = [...i[this._pickerKind] ?? [], ...this._pickerSelected], this._setRule(e, t, i), this._picker = void 0;
  }
  _renderPicker() {
    if (!this._picker) return c;
    const { verb: e, tier: t } = this._picker, i = this._pickerOptions(), s = i.slice(0, ot), a = this._pickerSelected;
    return l`
      <ha-dialog
        open
        width="large"
        header-title=${`Add to ${e === "read" ? "read" : "control"}: ${fe[t]}`}
        @closed=${() => this._picker = void 0}
      >
        <div class="picker">
          <div class="kind-tabs" role="tablist">
            ${U.map(
      ({ kind: r, title: h, icon: o }) => l`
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
          ${this._pickerKind === "labels" ? l`<p class="secondary hint">Prefer labels: they follow devices around and are visible in Home Assistant.</p>` : this._pickerKind === "entity_ids" ? l`<p class="secondary hint">Single entities are hard to keep track of. Consider a label instead.</p>` : c}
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
            ${s.length === 0 ? l`<div class="empty"><div class="empty-text">Nothing to add${this._pickerSearch ? " matches your search" : ""}.</div></div>` : s.map(
      (r) => l`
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
                      ${r.count !== void 0 ? l`<span class="secondary">${r.count} ${r.count === 1 ? "entity" : "entities"}</span>` : c}
                    </label>
                  `
    )}
          </div>
          ${i.length > s.length ? l`<p class="secondary hint">Showing ${s.length} of ${i.length}. Search to narrow down.</p>` : c}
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
    const e = this._draft, t = nt(this._newProfile.name), i = !!e.profiles[t], s = rt.test(t) && !i && this._newProfile.name.trim() !== "", a = this._newProfile.start, r = () => {
      s && (this._edit((o) => {
        const [d, p] = a.split(":");
        if (d === "inherit" && p)
          o.profiles[t] = { inherit: p };
        else if (d === "copy" && p) {
          const u = $(o.profiles[p] ?? {});
          delete u.inherit, o.profiles[t] = u;
        } else
          o.profiles[t] = { ask_tier: !0 };
      }), this._profile = t, this._newProfile = void 0);
    }, h = Object.keys(e.profiles);
    return l`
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
      deny: "var(--secondary-text-color)"
    }, t = (s, a) => l`<span style="color:${e[s] ?? e.deny};font-weight:${s === "deny" ? 400 : 500}"
        >${a ?? (s === "allow" ? "Allow" : s === "ask" ? "Ask first" : "Deny")}</span
      >`, i = "color:var(--secondary-text-color);font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap";
    return {
      icon: {
        title: "",
        type: "icon",
        template: (s) => l`<ha-icon style="color:var(--secondary-text-color)" icon=${et(s.domain)}></ha-icon>`
      },
      name: {
        title: "Entity",
        main: !0,
        sortable: !0,
        direction: "asc",
        flex: 3,
        template: (s) => l`<div style="display:flex;flex-direction:column;min-width:0;overflow:hidden">
          <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${s.name}</span>
          <span style=${i}>${s.entity_id}</span>
        </div>`
      },
      entity_id: { title: "Entity ID", hidden: !0 },
      area: { title: "Area", sortable: !0, groupable: !0, flex: 1, hidden: this.narrow },
      floor: { title: "Floor", sortable: !0, groupable: !0, flex: 1, hidden: !0 },
      integration: { title: "Integration", sortable: !0, groupable: !0, flex: 1, hidden: this.narrow },
      read: {
        title: "See",
        sortable: !0,
        groupable: !0,
        minWidth: "84px",
        maxWidth: "96px",
        template: (s) => t(s.read === "deny" ? "deny" : "allow", s.read === "deny" ? "Hidden" : "Yes")
      },
      control: {
        title: "Switch",
        sortable: !0,
        groupable: !0,
        minWidth: "96px",
        maxWidth: "110px",
        template: (s) => t(s.control)
      },
      why: {
        title: "Why",
        flex: 2,
        hidden: this.narrow,
        template: (s) => l`<span style=${i}>${this._ruleText(s.control !== "deny" ? s.control_rule : s.read === "deny" ? s.read_rule : s.control_rule)}</span>`
      },
      ai_text: { title: "AI labels", sortable: !0, groupable: !0, flex: 1, hidden: this.narrow }
    };
  }
  _filterSelect(e, t, i) {
    return l`<ha-select
      class="filter"
      .label=${t}
      .options=${[{ value: "", label: "All" }, ...i]}
      .value=${this._filters[e] ?? ""}
      @selected=${(s) => {
      s.stopPropagation(), this._filters = { ...this._filters, [e]: String(s.detail.value ?? "") };
    }}
    ></ha-select>`;
  }
  _renderEntities() {
    const e = this._entities, t = this._filteredRows(), i = e?.rows ?? [], s = this._data?.choices ?? {}, a = { read: 0, allow: 0, ask: 0 };
    for (const o of i)
      o.read !== "deny" && (a.read += 1), o.control === "allow" && (a.allow += 1), o.control === "ask" && (a.ask += 1);
    const r = t.map((o) => ({ ...o, ai_text: o.ai.map((d) => j[d] ?? d).join(", ") })), h = Object.values(this._filters).some(Boolean);
    return l`
      <div class="stack">
        <ha-card>
          <div class="card-head">
            <div>
              <h2 class="card-title">Entities</h2>
              <p class="card-subtitle">
                What ${m(this._profile)} can see and switch, and why.
                ${this._dirty ? l`<strong>Showing unsaved changes.</strong>` : c}
              </p>
            </div>
            ${this._renderProfileSelect()}
          </div>
          <div class="summary">
            <span><strong>${i.length}</strong> entities</span>
            <span class="badge allow">${a.read} visible</span>
            <span class="badge allow">${a.allow} switch directly</span>
            <span class="badge ask">${a.ask} after approval</span>
            ${Object.entries(e?.hidden ?? {}).filter(([o]) => o === "ha_hidden").map(([, o]) => l`<span class="secondary">${o} hidden in Home Assistant (not listed)</span>`)}
          </div>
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
            ${this._filterSelect("access", "Access", [
      { value: "read", label: "Visible" },
      { value: "allow", label: "Switch directly" },
      { value: "ask", label: "Switch after approval" },
      { value: "hidden", label: "Hidden" }
    ])}
            ${this._filterSelect("area", "Area", (s.areas ?? []).filter((o) => o.count).map((o) => ({ value: o.value, label: o.label })))}
            ${this._filterSelect("floor", "Floor", (s.floors ?? []).filter((o) => o.count).map((o) => ({ value: o.value, label: o.label })))}
            ${this._filterSelect("integration", "Integration", (s.integrations ?? []).map((o) => ({ value: o.value, label: o.label })))}
            ${this._filterSelect("domain", "Domain", (s.domains ?? []).map((o) => ({ value: o.value, label: w(o.value) })))}
            ${this._filterSelect("ai", "AI label", [
      ...Object.entries(j).map(([o, d]) => ({ value: o, label: d })),
      { value: "none", label: "No AI label" }
    ])}
            ${h ? l`<ha-button
                  appearance="plain"
                  size="s"
                  @click=${() => {
      this._filters = { search: "", domain: "", area: "", floor: "", integration: "", access: "", ai: "" };
    }}
                  >Clear</ha-button
                >` : c}
          </div>
          ${this._selected.length ? l`<div class="bulk" role="region" aria-label="Bulk label">
                <strong>${this._selected.length} selected</strong>
                <span class="secondary">Set the AI label (applies to every profile):</span>
                ${Object.entries(j).map(
      ([o, d]) => l`<ha-button size="s" appearance="filled" ?disabled=${this._bulkBusy} @click=${() => {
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
              </div>` : c}
          <div class="table-wrap">
            ${e ? l`<ha-data-table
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
            ${this._entitiesLoading && e ? l`<div class="table-busy"><ha-spinner size="small"></ha-spinner></div>` : c}
          </div>
          <p class="secondary foot">
            Showing ${t.length} of ${i.length}. Select rows to label them; open a row for its details.
          </p>
        </ha-card>
      </div>
    `;
  }
  // ---- render: YAML -----------------------------------------------------------------------------
  _renderConfig() {
    const e = this._check, t = customElements.get("ha-code-editor") ? l`<ha-code-editor
          mode="yaml"
          .hass=${this.hass}
          .value=${this._yaml}
          autocomplete-entities
          @value-changed=${(s) => {
      this._yaml = s.detail.value, this._yamlDirty = !0, this._check = void 0, this._message = "";
    }}
        ></ha-code-editor>` : l`<textarea
          class="fallback-editor"
          spellcheck="false"
          .value=${this._yaml}
          @input=${(s) => {
      this._yaml = s.target.value, this._yamlDirty = !0, this._check = void 0;
    }}
        ></textarea>`, i = Object.keys({ ...this._data?.impact ?? {}, ...e?.impact ?? {} });
    return l`
      <div class="stack">
        <ha-card>
          <div class="card-head">
            <div>
              <h2 class="card-title">Policy as YAML</h2>
              <p class="card-subtitle">
                The whole policy: profiles, limits and approvals. The builder edits the same thing. Check before
                you save; nothing changes for agents until you save.
              </p>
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
        ${e?.valid && i.length ? l`<ha-card>
              <div class="card-head">
                <div>
                  <h2 class="card-title">Impact</h2>
                  <p class="card-subtitle">Entities each profile could reach with this policy, against what is saved.</p>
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
        return l`<td>
                          ${d ?? "removed"}
                          ${p ? l`<span class="delta ${p > 0 ? "up" : "down"}">${p > 0 ? "+" : ""}${p}</span>` : c}
                          ${a && !r ? l`<span class="delta up">new</span>` : c}
                        </td>`;
      };
      return l`<tr>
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
    return l`<div class="empty"><ha-spinner></ha-spinner></div>`;
  }
  render() {
    return !this._data || !this._draft ? l`${this._renderNotices()}${this._renderLoading()}` : l`
      ${this._renderNotices()}
      ${this.view === "profiles" ? this._renderProfiles() : this.view === "entities" ? this._renderEntities() : this._renderConfig()}
      ${this._renderSaveBar()} ${this._renderPicker()} ${this._renderNewProfile()}
    `;
  }
  static {
    this.styles = [
      tt,
      Q`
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
        align-items: center;
        display: flex;
        flex-wrap: wrap;
        gap: 8px 12px;
        padding: 12px 20px 0;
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
      .foot {
        margin: 0;
        padding: 10px 20px 14px;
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
customElements.get("mcpguard-access") || customElements.define("mcpguard-access", lt);
const ge = [
  { id: "connections", label: "Connections" },
  { id: "activity", label: "Activity" },
  { id: "profiles", label: "Profiles" },
  { id: "entities", label: "Entities" },
  { id: "config", label: "Config" }
], ye = ["profiles", "entities", "config"], be = { allow: "Allowed", deny: "Denied", ask: "Asked" };
function $e(n) {
  try {
    Promise.resolve(n()).catch(() => {
    });
  } catch {
  }
}
const xe = {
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
function we(n) {
  return xe[n] ? xe[n] : n.startsWith("label:") ? `label ${n.slice(6).replaceAll("_", " ")}` : n.replaceAll("_", " ");
}
class ct extends C {
  constructor() {
    super(), this._connected = !1, this._loadRequested = !1, this._seq = 0, this._liveGeneration = 0, this._liveReloadPending = !1, this._onLocation = () => {
      if (!this._connected) return;
      const e = this._tabFromLocation();
      e !== this._tab && (this._tab = e, this._actionError = "", this.hass && this._load(!0));
    }, this._onTabKeydown = (e) => {
      if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
      e.preventDefault();
      const i = ge.map((r) => r.id);
      let s = i.indexOf(this._tab);
      e.key === "Home" ? s = 0 : e.key === "End" ? s = i.length - 1 : s = (s + (e.key === "ArrowRight" ? 1 : -1) + i.length) % i.length;
      const a = i[s];
      this._navigate(a), this.updateComplete.then(() => {
        this.renderRoot.querySelector(`#tab-${a}`)?.focus();
      });
    }, this._tab = "connections", this._loading = !1, this._loadError = "", this._actionError = "", this._profiles = [], this._clients = [], this._connections = [], this._requests = [], this._records = [], this._decisionFilter = "all", this._busy = "", this._revokeTarget = void 0, this._revokeError = "", this._createOpen = !1, this._createName = "", this._createProfile = "", this._createError = "", this._creating = !1, this._createdToken = "", this._copied = !1, this._status = void 0, this._copiedConnect = "", this._toggling = !1, this._clientFilter = "all", this._toolFilter = "all", this._entityFilter = "", this._facets = { clients: [], tools: [] }, this._placeFilter = { area_id: "all", floor_id: "all", integration: "all" };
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
      _placeFilter: { state: !0 }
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
    return s === "permissions" ? "profiles" : s === "activity" || s === "connections" || ye.includes(s ?? "") ? s : "connections";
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
    this._liveUnsub = void 0, this._liveSub = void 0, e && $e(e);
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
        $e(i);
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
          r = b(h);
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
      i === this._seq && (this._loadError = b(s));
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
        this._actionError = b(i);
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
    return s !== "all" && !i.some((r) => r.value === s) && a.push({ value: s, label: s }), i.length === 0 && s === "all" ? c : l`<ha-select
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
      ["Profile", e.profile ? m(e.profile) : null],
      ["Tool", e.tool],
      ["Decision", e.decision ? be[e.decision] ?? e.decision : null],
      ["Rule", e.rule ? we(e.rule) : null],
      ["Outcome", e.outcome ? w(e.outcome) : null],
      ["Entities", e.resolved_entities.map((s) => this._entityName(s)).join(", ")],
      ["Arguments", t(e.args) ? null : JSON.stringify(e.args)],
      ["Detail", t(e.detail) ? null : JSON.stringify(e.detail)],
      ["Approver", e.approver],
      ["Proposal", e.proposal_id],
      ["Duration", e.duration_ms !== null && e.duration_ms !== void 0 ? `${e.duration_ms} ms` : null],
      ["Record ID", e.id]
    ].filter(([, s]) => !t(s)).map(([s, a]) => [s, String(a)]);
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
            Profile ${m(e.profile)} · Check the phone prompt or approve here with code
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
    const a = this._profiles.map((r) => ({
      value: r.name,
      label: m(r.name),
      secondary: r.ask_tier ? "Approvals enabled" : "No approval prompts",
      disabled: t && r.ask_tier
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
            .options=${a}
            .value=${e.profile}
            .disabled=${i || a.length === 0}
            @selected=${(r) => {
      this._changeProfile(e, r);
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
    return l`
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
    return l`
      <ha-card>
        <div class="card-head">
          <div>
            <h2 class="card-title">Connect a client</h2>
            <p class="card-subtitle">New clients need approval on an approver phone before they can connect.</p>
          </div>
        </div>
        <div class="card-body padded connect">
          ${t ? l`
                ${this._renderCopyLine("url", "Connector URL", t)}
                <p class="hint">
                  <strong>Claude</strong> (web, desktop, mobile): Settings → Connectors → Add custom connector, paste the
                  URL, then Connect.
                </p>
                ${this._renderCopyLine("code", "Claude Code", `claude mcp add --transport http mcpguard ${t}`)}
              ` : l`<ha-alert alert-type="warning">
                MCP Guard has no HTTPS external URL, so Claude cannot connect. Set up Nabu Casa remote access or an
                external URL, then reconfigure MCP Guard.
              </ha-alert>`}
        </div>
      </ha-card>
    `;
  }
  _renderConnections() {
    const e = this._noAskProfiles();
    return l`
      <div class="stack">
        ${this._renderConnect()}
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
    const t = this._recordTone(e), i = e.decision ? be[e.decision] ?? w(e.decision) : "", s = [this._formatTime(e.ts)];
    return e.client && s.push(e.client), e.outcome && e.outcome !== "ok" && e.outcome !== e.event && e.outcome !== "denied" && s.push(e.outcome.replaceAll("_", " ")), e.rule && s.push(we(e.rule)), e.duration_ms !== null && e.duration_ms !== void 0 && s.push(`${e.duration_ms} ms`), e.resolved_entities.length && s.push(`${e.resolved_entities.length} ${e.resolved_entities.length === 1 ? "entity" : "entities"}`), l`
      <div class="row activity-row">
        <div class="icon-tile ${t}">
          <ha-icon icon=${this._recordIcon(e)}></ha-icon>
        </div>
        <div class="row-main">
          <div class="row-title">
            <span>${this._activityTitle(e)}</span>
            ${i ? l`<span class="badge ${t}">${i}</span>` : c}
          </div>
          <div class="row-meta">${s.join(" · ")}</div>
          <details class="record-details">
            <summary>Details</summary>
            <dl class="fields">
              ${this._recordFields(e).map(([a, r]) => l`<dt>${a}</dt><dd>${r}</dd>`)}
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
    return l`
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
            ${this._renderPlaceFilter("area_id", "Area", this._facets.areas)}
            ${this._renderPlaceFilter("floor_id", "Floor", this._facets.floors)}
            ${this._renderPlaceFilter("integration", "Integration", this._facets.integrations)}
            <ha-input
              class="filter-input"
              label="Entity"
              placeholder="light.kitchen"
              .value=${this._entityFilter}
              @input=${this._onEntityFilterInput}
            ></ha-input>
            ${this._activityFiltered() ? l`<ha-button appearance="plain" size="s" @click=${this._clearActivityFilters}>Clear</ha-button>` : c}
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
      label: m(i.name),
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
    return this._loading && !this._isAccess() ? l`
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
    return l`
      ${t === !1 ? l`<ha-alert alert-type="warning" class="page-alert" title="MCP Guard is off">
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
      ${e.policy_valid ? c : l`<ha-alert alert-type="error" class="page-alert" title="Policy is invalid">
            MCP Guard denies every agent call until the policy is fixed. See Repairs for the error.
          </ha-alert>`}
      ${i ? l`<ha-alert alert-type="warning" class="page-alert">
            ${i === 1 ? "1 MCP Guard issue needs" : `${i} MCP Guard issues need`} attention.
            <a
              slot="action"
              class="alert-link"
              href="/config/repairs"
              @click=${(s) => this._goTo(s, "/config/repairs")}
              >Open Repairs</a
            >
          </ha-alert>` : c}
      ${t === !0 ? l`<div class="status-strip">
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
          </div>` : c}
    `;
  }
  _renderTabPanel() {
    const e = this._tab;
    return l`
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
    return ye.includes(this._tab);
  }
  _access() {
    return this.shadowRoot?.querySelector("mcpguard-access") ?? null;
  }
  render() {
    return l`
      <div class="page ${this._isAccess() ? "wide" : ""}">
        <div class="page-header">
          <div class="heading">
            <div class="title-row">
              ${this.narrow ? l`<ha-menu-button .hass=${this.hass} .narrow=${this.narrow}></ha-menu-button>` : l`<ha-icon icon="mdi:shield-key"></ha-icon>`}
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
          ${ge.map((e) => this._renderTab(e.id, e.label))}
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
    this.styles = Q`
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
    .page.wide {
      max-width: 1440px;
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
    @media (max-width: 700px) {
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
customElements.get("mcpguard-panel") || customElements.define("mcpguard-panel", ct);
