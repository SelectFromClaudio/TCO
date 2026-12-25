// Language, navigation between sections, and lazy loading of DuckDB.
import { avviaPrezzi } from "./prezzi.js";

export const stato = { lingua: "it", testi: {} };

export function t(chiave, valori = {}) {
  const testo = stato.testi[chiave] ?? chiave;
  return testo.replace(/\{(\w+)\}/g, (_, nome) => valori[nome] ?? "");
}
const locale = () => (stato.lingua === "it" ? "it-IT" : "en-GB");
export const numero = (valore, decimali = 0) =>
  valore.toLocaleString(locale(), { minimumFractionDigits: decimali, maximumFractionDigits: decimali, useGrouping: "always" });
export const euro = (valore, decimali = 2) =>
  valore.toLocaleString(locale(), { style: "currency", currency: "EUR", minimumFractionDigits: decimali, maximumFractionDigits: decimali, useGrouping: "always" });
// Dates without time are read as UTC everywhere, so they never move by one day.
export const data = (testo, opzioni = { day: "numeric", month: "long", year: "numeric" }) =>
  new Date(`${testo}T00:00:00Z`).toLocaleDateString(locale(), { ...opzioni, timeZone: "UTC" });

/** Small DOM builder: strings become text, never markup. */
export function el(nome, attributi = {}, ...figli) {
  const svg = ["svg", "g", "line", "path", "circle", "rect", "text"].includes(nome);
  const nodo = svg ? document.createElementNS("http://www.w3.org/2000/svg", nome) : document.createElement(nome);
  for (const [chiave, valore] of Object.entries(attributi)) {
    if (chiave.startsWith("on")) nodo.addEventListener(chiave.slice(2), valore);
    else if (valore === true) nodo.setAttribute(chiave, "");
    else if (valore !== false && valore != null) nodo.setAttribute(chiave, valore);
  }
  nodo.append(...figli.flat().filter((figlio) => figlio != null));
  return nodo;
}

const sezioni = ["prezzi", "calcolatore", "query", "informazioni"];
const moduli = {};
let prezzi;

async function scegliLingua(lingua) {
  const risposta = await fetch(`testi/${lingua}.json`);
  if (!risposta.ok) throw new Error(`testi/${lingua}.json: HTTP ${risposta.status}`);
  stato.testi = await risposta.json();
  stato.lingua = lingua;
  document.documentElement.lang = lingua;
  document.title = t("titolo");
  for (const nodo of document.querySelectorAll("[data-t]")) nodo.textContent = t(nodo.dataset.t);
  for (const nodo of document.querySelectorAll("[data-t-label]")) nodo.setAttribute("aria-label", t(nodo.dataset.tLabel));
  const pulsante = document.getElementById("lingua");
  pulsante.textContent = lingua === "it" ? "English" : "Italiano";
  pulsante.lang = lingua === "it" ? "en" : "it";
  informazioni();
  prezzi?.disegna();
  for (const modulo of Object.values(moduli)) (await modulo)?.traduci();
}

function informazioni() {
  // Every title opens a row: the title on one side, its text on the other.
  const righe = [];
  for (const blocco of stato.testi.informazioni) {
    if (blocco.titolo) righe.push(el("div", { class: "riga" }, el("h2", {}, blocco.titolo), el("div", {})));
    else righe.at(-1).lastChild.append(
      blocco.elenco ? el("ul", {}, blocco.elenco.map((voce) => el("li", {}, collega(voce)))) : el("p", {}, collega(blocco.testo)),
    );
  }
  document.getElementById("testo-informazioni").replaceChildren(...righe);
}

/** Turns [text](https://...) of our own text files into links. */
export function collega(testo) {
  return testo.split(/(\[[^\]]+\]\(https:[^)]+\))/).map((parte) => {
    const trovato = parte.match(/^\[(.+)\]\((https:.+)\)$/);
    return trovato ? el("a", { href: trovato[2] }, trovato[1]) : parte;
  });
}

function attesa(sezione, fatti, totale) {
  const nodo = document.querySelector(`#${sezione} [data-attesa]`);
  nodo.hidden = false;
  nodo.replaceChildren(
    t("attesa", { fatti: numero(fatti / 1e6, 1), totale: numero(totale / 1e6, 1) }),
    el("progress", { max: totale || 1, value: fatti }),
  );
}

async function apri(sezione) {
  const { avvia, ascolta } = await import("./duck.js");
  ascolta((fatti, totale) => attesa(sezione, fatti, totale));
  const nodo = document.querySelector(`#${sezione} [data-attesa]`);
  try {
    const banca = await avvia();
    const modulo = await import(sezione === "query" ? "./query.js" : "./calcolatore.js");
    const pronto = await modulo.avvia(banca, prezzi.dati);
    nodo.hidden = true;
    return pronto;
  } catch (errore) {
    console.error(errore);
    nodo.hidden = false;
    nodo.replaceChildren(el("p", { class: "errore" }, t("motore.errore")), el("p", {}, String(errore.message ?? errore)));
    delete moduli[sezione]; // opening the section again retries
  }
}

function naviga() {
  const richiesta = location.hash.slice(1);
  const attiva = sezioni.includes(richiesta) ? richiesta : "prezzi";
  for (const nome of sezioni) {
    document.getElementById(nome).hidden = nome !== attiva;
    const voce = document.querySelector(`nav a[href="#${nome}"]`);
    if (nome === attiva) voce.setAttribute("aria-current", "page");
    else voce.removeAttribute("aria-current");
  }
  scrollTo(0, 0);
  if (attiva === "prezzi") prezzi?.disegna();
  // The chat does not wait for the database, which is large.
  if (attiva === "query") moduli.chat ??= import("./chat.js").then((chat) => chat.avvia());
  if (attiva === "calcolatore" || attiva === "query") moduli[attiva] ??= apri(attiva);
}

document.getElementById("lingua").addEventListener("click", () => scegliLingua(stato.lingua === "it" ? "en" : "it"));
await scegliLingua(navigator.language.toLowerCase().startsWith("it") ? "it" : "en");
prezzi = await avviaPrezzi();
addEventListener("hashchange", naviga);
naviga();
document.documentElement.dataset.pronta = "si";
