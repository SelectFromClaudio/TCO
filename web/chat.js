// Free questions: sent to the chat service, the only address outside this site.
import { collega, data, el, stato, t } from "./app.js";
import { tabella } from "./tabella.js";

const ATTESA = 32000; // the service itself stops before 30 seconds
const ESEMPI = 3;
const RICORDATI = 2; // earlier exchanges sent again, so that "and in Lombardy?" works

export function avvia() {
  const indirizzo = document.querySelector('meta[name="chat"]').content;
  if (!indirizzo) return { traduci() {} };
  const nodo = (id) => document.getElementById(id);
  const campo = nodo("chat-domanda");
  const scambi = []; // newest first
  let occupata = false;
  let errore = "";

  function scheda({ domanda, risposta }) {
    const { testo, motivo, sql, colonne, righe, tagliato, giorno } = risposta;
    const parti = [el("h3", {}, domanda)];
    if (motivo) parti.push(el("p", {}, collega(t(`rifiuto.${motivo}`))));
    else parti.push(el("p", { class: testo ? "risposta" : "avviso" }, testo ?? t("chat.senza_testo")));
    if (motivo === "CASO_PERSONALE") parti.push(el("p", {}, el("a", { href: "#calcolatore" }, t("chat.calcolatore"))));
    if (righe.length) {
      parti.push(
        el("div", { class: "scorri", tabindex: "0" }, tabella(colonne, righe)),
        el("p", { class: "fonte" }, t(tagliato ? "chat.dati.tagliati" : "chat.dati", { giorno: data(giorno), righe: righe.length })),
        el("details", {}, el("summary", {}, t("query.sql")), el("pre", { class: "scorri", tabindex: "0" }, sql)),
      );
    }
    return el("article", {}, parti);
  }

  function traduci() {
    nodo("query-intro").textContent = t("chat.intro");
    nodo("chat-esempi").replaceChildren(
      ...Array.from({ length: ESEMPI }, (_, i) => t(`chat.esempio.${i + 1}`)).map((testo) =>
        el("button", { type: "button", disabled: occupata, onclick: () => chiedi(testo) }, testo),
      ),
    );
    nodo("chat-modulo").querySelector("button").disabled = occupata;
    nodo("chat-stato").className = errore ? "errore" : "";
    nodo("chat-stato").textContent = errore ? t(`chat.errore.${errore}`) : occupata ? t("chat.attesa") : "";
    nodo("chat-risposte").replaceChildren(...scambi.map(scheda));
  }

  async function chiedi(domanda) {
    if (occupata) return;
    occupata = true;
    errore = "";
    campo.value = domanda;
    traduci();
    const storia = scambi
      .filter((s) => !s.risposta.motivo)
      .slice(0, RICORDATI)
      .reverse()
      .map(({ domanda, risposta }) => ({ domanda, risposta: risposta.testo, sql: risposta.sql }));
    try {
      // A plain string goes as text/plain: no preliminary request to the service.
      const risposta = await fetch(indirizzo, {
        method: "POST",
        body: JSON.stringify({ domanda, lingua: stato.lingua, storia }),
        signal: AbortSignal.timeout(ATTESA),
        credentials: "omit",
        referrerPolicy: "no-referrer",
      });
      const esito = await risposta.json();
      if (risposta.ok) {
        scambi.unshift({ domanda, risposta: esito });
        campo.value = "";
      } else errore = esito.errore ?? (risposta.status === 429 ? "OCCUPATA" : "NON_DISPONIBILE");
    } catch {
      errore = "NON_DISPONIBILE";
    }
    if (errore && !Object.hasOwn(stato.testi, `chat.errore.${errore}`)) errore = "NON_DISPONIBILE";
    occupata = false;
    traduci();
  }

  nodo("chat-modulo").addEventListener("submit", (evento) => {
    evento.preventDefault();
    chiedi(campo.value.trim());
  });
  traduci();
  nodo("query").classList.add("con-chat");
  nodo("chat").hidden = false;
  return { traduci };
}
