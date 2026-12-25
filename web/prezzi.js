// Prices section: drawn from a small JSON file, no database needed.
import { data, el, euro, numero, t } from "./app.js";

const GIORNO = 86400000;
// Tile map of the regions: label, column, row. Drawn by hand, so it needs no geographic source.
const POSTI = {
  "IT-BZ": ["BZ", 3, 0], "IT-23": ["VDA", 0, 1], "IT-21": ["PIE", 1, 1], "IT-25": ["LOM", 2, 1], "IT-TN": ["TN", 3, 1],
  "IT-34": ["VEN", 4, 1], "IT-36": ["FVG", 5, 1], "IT-42": ["LIG", 2, 2], "IT-45": ["EMR", 3, 2], "IT-52": ["TOS", 2, 3],
  "IT-55": ["UMB", 3, 3], "IT-57": ["MAR", 4, 3], "IT-62": ["LAZ", 3, 4], "IT-65": ["ABR", 4, 4], "IT-67": ["MOL", 5, 4],
  "IT-88": ["SAR", 1, 5], "IT-72": ["CAM", 4, 5], "IT-77": ["BAS", 5, 5], "IT-75": ["PUG", 6, 5], "IT-78": ["CAL", 5, 6],
  "IT-82": ["SIC", 4, 7],
};
const TINTE = 5;
const tempo = (testo) => Date.parse(`${testo}T00:00:00Z`);
const nodo = (id) => document.getElementById(id);

export async function avviaPrezzi() {
  const risposta = await fetch("dati/prezzi.json");
  if (!risposta.ok) throw new Error(`dati/prezzi.json: HTTP ${risposta.status}`);
  const dati = await risposta.json();
  const { giorni, regioni, carburanti } = dati;
  const ultimo = giorni.length - 1;
  let carburante = Object.keys(carburanti)[0];
  let regione = "ITALIA";

  const nomeArea = (codice) => (codice === "ITALIA" ? t("italia") : regioni[codice]);
  const nomeCarburante = (codice) => t(`carburante.${codice}`);
  const modo = (codice) => t(carburanti[codice].self ? "self" : "servito");
  const unita = (codice) => t(`unita.${carburanti[codice].unita}`);
  const prezzo = (valore) => euro(valore, 3);

  function suggerisci(evento, righe) {
    const riquadro = nodo("suggerimento");
    riquadro.replaceChildren(...righe);
    riquadro.hidden = false;
    const { width, height } = riquadro.getBoundingClientRect();
    const x = evento.clientX + 16 + width > innerWidth ? evento.clientX - width - 16 : evento.clientX + 16;
    riquadro.style.left = `${Math.max(8, x)}px`;
    riquadro.style.top = `${Math.max(8, evento.clientY - height - 12)}px`;
  }
  const nascondi = () => (nodo("suggerimento").hidden = true);

  function testata() {
    nodo("prezzo-sottotitolo").textContent = t("prezzi.sottotitolo", { area: nomeArea(regione), data: data(giorni[ultimo]) });
    nodo("totem").replaceChildren(
      ...Object.keys(carburanti).map((codice) => {
        const cifra = carburanti[codice].serie[regione]?.[ultimo];
        return el("button", { type: "button", "aria-pressed": String(codice === carburante), "data-carburante": codice, onclick: () => { carburante = codice; disegna(); nodo("totem").querySelector("[aria-pressed=true]").focus(); } },
          el("span", {}, nomeCarburante(codice), el("small", {}, `${modo(codice)}, ${unita(codice)}`)),
          el("b", {}, cifra == null ? "–" : numero(cifra, 3)));
      }),
    );
  }

  function scala(minimo, massimo, quante) {
    const grezzo = Math.max((massimo - minimo) / quante, 0.002);
    const base = 10 ** Math.floor(Math.log10(grezzo));
    const passo = [1, 2, 5, 10].map((k) => k * base).find((p) => p >= grezzo);
    const da = Math.floor(minimo / passo) * passo;
    const a = Math.ceil(massimo / passo) * passo;
    const tacche = [];
    for (let v = da; v <= a + passo / 2; v += passo) tacche.push(v);
    return { da, a: Math.max(a, da + passo), tacche, decimali: Math.max(2, -Math.floor(Math.log10(passo))) };
  }

  function andamento() {
    const contenitore = nodo("andamento");
    const larghezza = contenitore.clientWidth;
    if (!larghezza) return;
    const aree = regione === "ITALIA" ? ["ITALIA"] : ["ITALIA", regione];
    const serie = aree.map((area) => carburanti[carburante].serie[area] ?? giorni.map(() => null));
    const presenti = serie.flat().filter((v) => v != null);
    nodo("andamento-titolo").textContent = t("andamento.titolo", { carburante: nomeCarburante(carburante) });
    nodo("legenda").replaceChildren(
      ...(aree.length < 2 ? [] : aree.map((area) => el("span", {}, el("i", { class: area === "ITALIA" ? "contesto" : "serie" }), nomeArea(area)))),
    );
    if (!presenti.length) return contenitore.replaceChildren(el("p", {}, t("nessun.dato")));

    const altezza = larghezza > 560 ? 440 : 300, m = { su: 12, giu: 30, sx: 52, dx: 16 };
    const y = scala(Math.min(...presenti), Math.max(...presenti), 5);
    const [t0, t1] = [tempo(giorni[0]), Math.max(tempo(giorni[ultimo]), tempo(giorni[0]) + GIORNO)];
    const X = (g) => m.sx + ((tempo(g) - t0) / (t1 - t0)) * (larghezza - m.sx - m.dx);
    const Y = (v) => altezza - m.giu - ((v - y.da) / (y.a - y.da)) * (altezza - m.su - m.giu);
    const buchi = giorni.slice(1).map((g, i) => [giorni[i], g]).filter(([a, b]) => tempo(b) - tempo(a) > 7 * GIORNO);
    nodo("andamento-nota").textContent = buchi.length ? t("andamento.buco") : t("andamento.nota");
    const svg = el("svg", { viewBox: `0 0 ${larghezza} ${altezza}`, height: altezza, role: "img", "aria-label": nodo("andamento-titolo").textContent });

    for (const [a, b] of buchi) {
      const ampiezza = X(b) - X(a);
      svg.append(el("rect", { class: "vuoto", x: X(a), y: m.su, width: ampiezza, height: altezza - m.su - m.giu }));
      if (ampiezza > 120) svg.append(el("text", { x: X(a) + ampiezza / 2, y: altezza - m.giu - 10, "text-anchor": "middle" }, t("andamento.senza")));
    }
    for (const v of y.tacche) {
      svg.append(el("line", { class: "griglia", x1: m.sx, x2: larghezza - m.dx, y1: Y(v), y2: Y(v) }));
      svg.append(el("text", { x: m.sx - 8, y: Y(v) + 5, "text-anchor": "end" }, numero(v, y.decimali)));
    }
    // One label per month, skipping those that would touch the previous one.
    let fine = -Infinity;
    const mese = new Date(t0);
    for (mese.setUTCDate(1); mese <= t1; mese.setUTCMonth(mese.getUTCMonth() + 1)) {
      const g = mese.toISOString().slice(0, 10);
      const x = X(g);
      if (x < m.sx - 1 || x < fine + 12 || x > larghezza - 40) continue;
      svg.append(el("text", { x, y: altezza - 8 }, data(g, { month: "short", year: "2-digit" })));
      fine = x + 50;
    }
    serie.forEach((valori, s) => {
      const tipo = aree.length === 2 && s === 0 ? "contesto" : "serie";
      let traccia = "", prima = null;
      valori.forEach((v, i) => {
        if (v == null) return void (prima = null);
        const unito = prima != null && tempo(giorni[i]) - tempo(giorni[prima]) <= 7 * GIORNO;
        traccia += `${unito ? "L" : "M"}${X(giorni[i]).toFixed(1)} ${Y(v).toFixed(1)}`;
        prima = i;
      });
      svg.append(el("path", { class: `l-${tipo}`, d: traccia }));
      if (valori[ultimo] != null) svg.append(el("circle", { class: `p-${tipo}`, cx: X(giorni[ultimo]), cy: Y(valori[ultimo]), r: 5 }));
    });

    const mirino = el("line", { class: "mirino", y1: m.su, y2: altezza - m.giu, visibility: "hidden" });
    svg.append(mirino);
    svg.addEventListener("pointermove", (evento) => {
      const px = evento.clientX - svg.getBoundingClientRect().left;
      const g = giorni.reduce((a, b) => (Math.abs(X(b) - px) < Math.abs(X(a) - px) ? b : a));
      const i = giorni.indexOf(g);
      mirino.setAttribute("x1", X(g));
      mirino.setAttribute("x2", X(g));
      mirino.setAttribute("visibility", "visible");
      suggerisci(evento, [
        data(g),
        ...aree.map((area, s) => el("div", {}, el("i", { class: aree.length === 2 && s === 0 ? "contesto" : "serie" }),
          el("b", {}, serie[s][i] == null ? "–" : prezzo(serie[s][i])), nomeArea(area))),
      ]);
    });
    svg.addEventListener("pointerleave", () => { mirino.setAttribute("visibility", "hidden"); nascondi(); });
    contenitore.replaceChildren(svg);
  }

  function perRegione() {
    const { serie, numero: conteggi } = carburanti[carburante];
    const presenti = Object.keys(POSTI).map((codice) => serie[codice]?.[ultimo]).filter((v) => v != null);
    nodo("regioni-titolo").textContent = t("regioni.titolo", { carburante: nomeCarburante(carburante) });
    if (!presenti.length) return nodo("regioni").replaceChildren(el("p", {}, t("nessun.dato")));
    const [minimo, massimo] = [Math.min(...presenti), Math.max(...presenti)];
    const tinta = (v) => Math.min(TINTE - 1, Math.floor(((v - minimo) / (massimo - minimo || 1)) * TINTE));
    const scegli = (codice) => { regione = codice === regione ? "ITALIA" : codice; disegna(); };
    const passo = 54, lato = 50;
    const svg = el("svg", { class: "mappa", viewBox: `0 0 ${passo * 7} ${passo * 8}`, role: "group", "aria-label": nodo("regioni-titolo").textContent });
    for (const [codice, [sigla, colonna, riga]] of Object.entries(POSTI)) {
      const valore = serie[codice]?.[ultimo];
      const x = colonna * passo + 2, y = riga * passo + 2;
      const interno = [
        el("rect", { x, y, width: lato, height: lato, rx: 9 }),
        el("text", { class: "sigla", x: x + lato / 2, y: y + 21 }, sigla),
        el("text", { x: x + lato / 2, y: y + 38 }, valore == null ? "–" : numero(valore, 3)),
      ];
      if (valore == null) {
        svg.append(el("g", { class: "assente" }, interno));
        continue;
      }
      svg.append(el("g", {
        class: `regione tinta-${tinta(valore)}`, tabindex: 0, role: "button", "data-regione": codice,
        "aria-label": `${regioni[codice]}: ${prezzo(valore)}`, "aria-pressed": String(codice === regione),
        onclick: () => scegli(codice),
        onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); scegli(codice); nodo("regioni").querySelector(`[data-regione="${codice}"]`).focus(); } },
        onpointermove: (e) => suggerisci(e, [el("b", {}, prezzo(valore)), el("div", {}, regioni[codice]), el("div", {}, t("prezzi.numero", { numero: numero(conteggi[codice] ?? 0) }))]),
        onpointerleave: nascondi,
      }, interno));
    }
    const barra = el("svg", { viewBox: `0 0 ${24 * TINTE} 12`, "aria-hidden": "true" },
      Array.from({ length: TINTE }, (_, i) => el("g", { class: `tinta-${i}` }, el("rect", { x: i * 24, y: 0, width: 24, height: 12 }))));
    nodo("regioni").replaceChildren(svg, el("div", { class: "scala" }, numero(minimo, 3), barra, numero(massimo, 3)));
  }

  function tabella() {
    const codici = Object.keys(carburanti);
    const aree = ["ITALIA", ...Object.keys(regioni)];
    nodo("tabella-prezzi").replaceChildren(el("table", {},
      el("thead", {}, el("tr", {}, el("th", { scope: "col" }, t("prezzi.regione")), codici.map((c) => el("th", { scope: "col", class: "n" }, `${nomeCarburante(c)} (${modo(c)})`)))),
      el("tbody", {}, aree.map((area) => el("tr", {}, el("th", { scope: "row" }, nomeArea(area)),
        codici.map((c) => { const v = carburanti[c].serie[area]?.[ultimo]; return el("td", { class: "n" }, v == null ? "–" : numero(v, 3)); })))),
    ));
  }

  function scelta() {
    const select = nodo("regione");
    select.replaceChildren(...["ITALIA", ...Object.keys(regioni)].map((codice) => el("option", { value: codice }, nomeArea(codice))));
    select.value = regione;
  }

  function disegna() {
    nascondi();
    scelta();
    testata();
    andamento();
    perRegione();
    tabella();
  }

  nodo("regione").addEventListener("change", (evento) => { regione = evento.target.value; disegna(); });
  let larghezza = 0;
  new ResizeObserver(() => {
    const nuova = nodo("andamento").clientWidth;
    if (nuova && nuova !== larghezza) { larghezza = nuova; andamento(); }
  }).observe(nodo("andamento"));
  return { disegna, dati };
}
