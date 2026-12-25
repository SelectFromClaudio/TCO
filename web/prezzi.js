// Prices section: drawn from a small JSON file, no database needed.
import { data, el, euro, numero, t } from "./app.js";

const GIORNO = 86400000;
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
    const valore = carburanti[carburante].serie[regione]?.[ultimo];
    const valori = { carburante: nomeCarburante(carburante), modo: modo(carburante), unita: unita(carburante), area: nomeArea(regione) };
    nodo("prezzo-titolo").textContent = valore == null
      ? t("prezzi.assente", valori)
      : t("prezzi.titolo", { ...valori, prezzo: prezzo(valore) });
    nodo("prezzo-sottotitolo").textContent = t("prezzi.sottotitolo", {
      ...valori,
      data: data(giorni[ultimo]),
      numero: numero(carburanti[carburante].numero[regione] ?? 0),
    });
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

    const altezza = larghezza > 560 ? 520 : 320, m = { su: 12, giu: 30, sx: 52, dx: 16 };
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
    const contenitore = nodo("regioni");
    const larghezza = contenitore.clientWidth;
    if (!larghezza) return;
    const { serie, numero: conteggi } = carburanti[carburante];
    const righe = Object.keys(regioni).filter((r) => serie[r]?.[ultimo] != null).map((r) => [r, serie[r][ultimo]]).sort((a, b) => a[1] - b[1]);
    const media = serie.ITALIA[ultimo];
    nodo("regioni-titolo").textContent = t("regioni.titolo", { carburante: nomeCarburante(carburante) });
    const passo = 28, su = 26, sx = Math.min(180, larghezza * 0.42), dx = 58;
    const x = scala(Math.min(...righe.map((r) => r[1])), Math.max(...righe.map((r) => r[1])), 4);
    const X = (v) => sx + ((v - x.da) / (x.a - x.da)) * (larghezza - sx - dx);
    const altezza = su + passo * righe.length + 6;
    const svg = el("svg", { viewBox: `0 0 ${larghezza} ${altezza}`, height: altezza, role: "group", "aria-label": nodo("regioni-titolo").textContent });
    const scegli = (codice) => { regione = codice === regione ? "ITALIA" : codice; nodo("regione").value = regione; disegna(); };
    righe.forEach(([codice, valore], i) => {
      const cy = su + passo * i + passo / 2;
      const testo = `${regioni[codice]}: ${prezzo(valore)}`;
      svg.append(el("g", {
        class: "regione", tabindex: 0, role: "button", "aria-label": testo, "aria-pressed": String(codice === regione), "data-regione": codice,
        onclick: () => scegli(codice),
        onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); scegli(codice); nodo("regioni").querySelector(`[data-regione="${codice}"]`).focus(); } },
        onpointermove: (e) => suggerisci(e, [el("b", {}, prezzo(valore)), el("div", {}, regioni[codice]), el("div", {}, t("prezzi.numero", { numero: numero(conteggi[codice] ?? 0) }))]),
        onpointerleave: nascondi,
      },
      el("rect", { x: 0, y: cy - passo / 2, width: larghezza, height: passo, rx: 4 }),
      el("line", { class: "griglia", x1: sx, x2: larghezza - dx, y1: cy, y2: cy }),
      el("text", { x: 6, y: cy + 5 }, regioni[codice].replace("Provincia autonoma di", "P.A.")),
      el("circle", { class: "p-serie", cx: X(valore), cy, r: 6 }),
      el("text", { x: larghezza - 6, y: cy + 5, "text-anchor": "end" }, numero(valore, 3))));
    });
    const xm = X(media);
    const etichetta = el("text", { class: "forte", x: Math.min(Math.max(xm, sx + 50), larghezza - 70), y: 14, "text-anchor": "middle" }, `${t("italia")} ${numero(media, 3)}`);
    const riferimento = el("line", { class: "rif", x1: xm, x2: xm, y1: su - 6, y2: altezza });
    riferimento.style.pointerEvents = "none";
    svg.append(riferimento, etichetta);
    contenitore.replaceChildren(svg);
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
    if (nuova && nuova !== larghezza) { larghezza = nuova; andamento(); perRegione(); }
  }).observe(nodo("andamento"));
  return { disegna, dati };
}
