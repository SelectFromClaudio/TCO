// Table of results, shared by the ready-made queries and the chat.
import { el, stato } from "./app.js";

export function tabella(colonne, righe) {
  const numerica = colonne.map((_, i) => righe.some((r) => typeof r[i] === "number"));
  const cella = (valore) => {
    if (valore == null) return "";
    if (typeof valore === "number") return valore.toLocaleString(stato.lingua === "it" ? "it-IT" : "en-GB", { maximumFractionDigits: 6, useGrouping: false });
    return String(valore);
  };
  return el("table", {},
    el("thead", {}, el("tr", {}, colonne.map((c, i) => el("th", { scope: "col", class: numerica[i] && "n" }, c)))),
    el("tbody", {}, righe.map((r) => el("tr", {}, r.map((v, i) => el("td", { class: numerica[i] && "n" }, cella(v)))))),
  );
}
