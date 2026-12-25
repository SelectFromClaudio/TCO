// The form of the calculator. Values stay in this page: nothing is sent or stored.
import { data, el, euro, numero, t } from "./app.js";
import { preparaCalcolo } from "./calcolo.js";

// Cars shown at the start: an invented example, the user changes everything.
const VEICOLO = "2025-078-08";
const MODELLO_ACI = "31284";
const A_MANO = "";
const DA_SCEGLIERE = "?"; // no ACI make matches the car: the user picks one

export async function avvia(banca, prezzi) {
  const { esempio, calcola } = await preparaCalcolo(banca);
  const { esegui } = await banca.connetti();
  const anno = Number(esempio.NR_ANNO_IMPOSTA);
  const oggetti = async (sql) => {
    const { colonne, righe } = await esegui(sql);
    return righe.map((r) => Object.fromEntries(colonne.map((c, i) => [c.nome, r[i]])));
  };
  const veicoli = await oggetti(`
    select CD_VEICOLO, DE_MARCA, DE_MODELLO, CD_ALIMENTAZIONE, CD_CARBURANTE, NR_CILINDRATA_CM3,
      NR_CONSUMO_L100KM, NR_CONSUMO_KWH100KM, NR_EMISSIONE_CO2_GKM
    from tco.l3.DM_VEICOLO order by DE_MARCA, DE_MODELLO, CD_VEICOLO`);
  const modelli = await oggetti(`
    select EK_ACI_MODELLO, DE_MARCA, DE_MODELLO, CD_ALIMENTAZIONE, IM_COSTO_ACI_EUR_KM
    from tco.rf.RF_COSTO_ACI where year(DT_VALIDITA_DA) = ${anno}
    order by DE_MARCA, DE_MODELLO, EK_ACI_MODELLO`);
  const carburanti = await oggetti(`
    select CD_CARBURANTE, any_value(CD_UNITA_MISURA) as CD_UNITA_MISURA from tco.rf.RF_CARBURANTE
    where CD_CARBURANTE != 'NON_CLASSIFICATO' group by CD_CARBURANTE order by CD_CARBURANTE`);

  const auto = veicoli.find((v) => v.CD_VEICOLO === VEICOLO);
  const aci = modelli.find((m) => m.EK_ACI_MODELLO === MODELLO_ACI);
  // Every value typed so far: the form is rebuilt from here when language or car change.
  const valori = {
    ...esempio,
    CD_SCENARIO: "PAGINA",
    IM_CANONE_EUR: "",
    IM_PREZZO_ENERGIA_EUR_KWH: "0.35",
    NR_CONSUMO_KWH100KM: "",
    marca: auto?.DE_MARCA ?? A_MANO,
    CD_VEICOLO: auto?.CD_VEICOLO ?? "",
    marcaAci: aci?.DE_MARCA ?? A_MANO,
    EK_ACI_MODELLO: aci?.EK_ACI_MODELLO ?? "",
    IM_COSTO_ACI_EUR_KM: "",
    canoneMensile: "",
    consumo: "",
    NR_EMISSIONE_CO2_GKM: "",
  };
  const modulo = document.getElementById("modulo");
  let esito, turno = 0;
  const aperti = new Set();

  const scelto = () => (valori.marca ? veicoli.find((v) => v.CD_VEICOLO === valori.CD_VEICOLO) : undefined);
  const alimentazione = () => scelto()?.CD_ALIMENTAZIONE ?? valori.CD_ALIMENTAZIONE;
  const marche = (elenco) => [...new Set(elenco.map((v) => v.DE_MARCA))];
  const modelliAci = () => modelli.filter((m) => m.CD_ALIMENTAZIONE === alimentazione());

  /** The choice still missing. A model is never picked for the user: it could be another car. */
  function manca() {
    if (valori.marca && !scelto()) return "auto";
    if (valori.marcaAci && !valori.EK_ACI_MODELLO) return "aci";
    return valori.canoneMensile === "" ? "canone" : null;
  }

  /** Empties the choices that no longer fit; the ACI make follows the car when it has the same name. */
  function allinea(cambiato) {
    if (cambiato === "marca") valori.CD_VEICOLO = "";
    if (["marca", "CD_VEICOLO", "CD_ALIMENTAZIONE"].includes(cambiato)) {
      valori.marcaAci = marche(modelliAci()).includes(valori.marca) && valori.marca ? valori.marca : DA_SCEGLIERE;
      valori.EK_ACI_MODELLO = "";
      valori.IM_COSTO_ACI_EUR_KM = "";
    }
    if (cambiato === "marcaAci") valori.EK_ACI_MODELLO = "";
  }

  /** The row that the dbt models expect. Fields that do not apply to the car stay empty. */
  function riga() {
    const r = { ...valori };
    r.IM_CANONE_EUR = valori.canoneMensile === "" ? "" : String(Number(valori.canoneMensile) * 12);
    for (const c of ["NR_CONSUMO_L100KM", "NR_CONSUMO_KG100KM"]) r[c] = "";
    if (scelto()) {
      for (const c of ["CD_ALIMENTAZIONE", "CD_CARBURANTE", "NR_EMISSIONE_CO2_GKM", "NR_CONSUMO_KWH100KM"]) r[c] = "";
    } else {
      r.CD_VEICOLO = "";
      if (alimentazione() === "ELETTRICA") {
        r.CD_CARBURANTE = "";
        r.NR_EMISSIONE_CO2_GKM = "0";
      } else {
        const unita = carburanti.find((c) => c.CD_CARBURANTE === valori.CD_CARBURANTE)?.CD_UNITA_MISURA;
        r[unita === "EUR_KG" ? "NR_CONSUMO_KG100KM" : "NR_CONSUMO_L100KM"] = valori.consumo;
      }
      if (alimentazione() === "ALTRA") r.NR_CONSUMO_KWH100KM = "";
    }
    if (alimentazione() === "ALTRA") r.IM_PREZZO_ENERGIA_EUR_KWH = "";
    if (valori.marcaAci) r.IM_COSTO_ACI_EUR_KM = "";
    else r.EK_ACI_MODELLO = "";
    return r;
  }

  const id = (nome) => `campo-${nome}`;
  const nota = (chiave) => (chiave ? el("small", { id: `${chiave.replaceAll(".", "-")}` }, t(chiave)) : null);

  function campo(nome, opzioni = {}) {
    const ingresso = el("input", {
      id: id(nome), name: nome, type: opzioni.tipo ?? "number", step: "any", min: opzioni.tipo ? null : 0,
      inputmode: opzioni.tipo ? null : "decimal", value: valori[nome] ?? "",
      oninput: (e) => { valori[nome] = e.target.value; aggiorna(); },
    });
    return el("label", { class: `campo ${opzioni.classe ?? ""}`, for: id(nome) }, el("span", {}, t(`campo.${nome}`)), ingresso, nota(opzioni.nota));
  }

  function scelta(nome, voci, opzioni = {}) {
    const select = el("select", { id: id(nome), name: nome, onchange: (e) => {
      valori[nome] = e.target.value;
      allinea(nome);
      disegna();
      document.getElementById(id(nome))?.focus();
    } }, voci.map(([codice, testo]) => el("option", { value: codice }, testo)));
    select.value = valori[nome];
    return el("label", { class: `campo ${opzioni.classe ?? ""}`, for: id(nome) }, el("span", {}, t(`campo.${nome}`)), select, opzioni.sotto, nota(opzioni.nota));
  }

  const spunta = (nome) => el("label", { class: "spunta intero", for: id(nome) },
    el("input", { id: id(nome), name: nome, type: "checkbox", ...(valori[nome] === "true" && { checked: true }), onchange: (e) => { valori[nome] = String(e.target.checked); aggiorna(); } }),
    t(`campo.${nome}`));

  const gruppo = (titolo, ...figli) => el("fieldset", { class: titolo.replace(".", "-") }, el("legend", {}, t(titolo)), ...figli);
  function altro(titolo, ...figli) {
    return el("details", { open: aperti.has(titolo), ontoggle: (e) => (e.target.open ? aperti.add(titolo) : aperti.delete(titolo)) },
      el("summary", {}, t(titolo)), el("fieldset", { "aria-label": t(titolo) }, ...figli));
  }

  function descrivi(v) {
    const parti = [t(`carburante.${v.CD_CARBURANTE ?? "ELETTRICA"}`)];
    if (v.NR_CILINDRATA_CM3) parti.push(`${numero(v.NR_CILINDRATA_CM3)} cm³`);
    if (v.NR_CONSUMO_L100KM != null) parti.push(`${numero(v.NR_CONSUMO_L100KM, 1)} l/100 km`);
    if (v.NR_CONSUMO_KWH100KM != null) parti.push(`${numero(v.NR_CONSUMO_KWH100KM, 1)} kWh/100 km`);
    if (v.NR_EMISSIONE_CO2_GKM != null) parti.push(`${numero(v.NR_EMISSIONE_CO2_GKM)} g CO₂/km`);
    return parti.join(", ");
  }

  function sezioneAuto() {
    const v = scelto();
    const figli = [scelta("marca", [[A_MANO, t("a.mano")], ...marche(veicoli).map((m) => [m, m])], { classe: valori.marca ? "" : "intero" })];
    if (valori.marca) {
      figli.push(scelta("CD_VEICOLO", [...(v ? [] : [["", t("scegli.modello")]]), ...veicoli.filter((x) => x.DE_MARCA === valori.marca).map((x) => [x.CD_VEICOLO, `${x.DE_MODELLO} (${descrivi(x)})`])], {
        classe: v ? "" : "evidenza",
        sotto: v && el("small", {}, descrivi(v)),
      }));
      // The ACI list depends on the power of the car, unknown until the model is chosen.
      if (!v) return gruppo("calc.auto", ...figli);
    } else {
      figli.push(scelta("CD_ALIMENTAZIONE", ["ALTRA", "PLUGIN", "ELETTRICA"].map((a) => [a, t(`alimentazione.${a}`)]), { classe: "intero" }));
      if (alimentazione() !== "ELETTRICA") {
        figli.push(scelta("CD_CARBURANTE", carburanti.map((c) => [c.CD_CARBURANTE, t(`carburante.${c.CD_CARBURANTE}`)])));
        figli.push(campo("consumo"), campo("NR_EMISSIONE_CO2_GKM"));
      }
      if (alimentazione() !== "ALTRA") figli.push(campo("NR_CONSUMO_KWH100KM"));
    }
    if (alimentazione() !== "ALTRA") figli.push(campo("IM_PREZZO_ENERGIA_EUR_KWH", { nota: "nota.energia", classe: "intero" }));

    const disponibili = modelliAci();
    const marcaAci = marche(disponibili).includes(valori.marcaAci);
    figli.push(scelta("marcaAci", [
      ...(valori.marcaAci === DA_SCEGLIERE ? [[DA_SCEGLIERE, t("scegli.marca")]] : []), [A_MANO, t("a.mano")], ...marche(disponibili).map((m) => [m, m]),
    ], { nota: "nota.aci", classe: valori.marcaAci === DA_SCEGLIERE ? "evidenza" : "" }));
    if (marcaAci) {
      const costo = modelli.find((m) => m.EK_ACI_MODELLO === valori.EK_ACI_MODELLO)?.IM_COSTO_ACI_EUR_KM;
      figli.push(scelta("EK_ACI_MODELLO", [...(costo == null ? [["", t("scegli.modello")]] : []), ...disponibili.filter((m) => m.DE_MARCA === valori.marcaAci).map((m) => [m.EK_ACI_MODELLO, m.DE_MODELLO])], {
        classe: costo == null ? "evidenza" : "",
        sotto: costo == null ? null : el("small", {}, `${euro(costo, 4)}/km`),
      }));
    } else if (valori.marcaAci === A_MANO) figli.push(campo("IM_COSTO_ACI_EUR_KM"));
    return gruppo("calc.auto", ...figli);
  }

  function disegna() {
    const pannello = document.getElementById("esiti") ?? el("div", { id: "esiti", "aria-live": "polite" });
    modulo.replaceChildren(
      el("div", {},
        sezioneAuto(),
        gruppo("calc.uso",
          campo("canoneMensile", { classe: "evidenza", nota: "nota.canone" }),
          scelta("CD_REGIONE", Object.entries(prezzi.regioni), { nota: "nota.regione" }),
          campo("NR_PERCORRENZA_KM"), campo("NR_PERCORRENZA_PRIVATA_KM", { nota: "nota.privati" }),
          spunta("FL_CARBURANTE_PRIVATO_AZIENDA")),
        gruppo("calc.persona", campo("IM_RAL_EUR", { classe: "intero", nota: "nota.ral" }), spunta("FL_FIGLIO_CARICO")),
        altro("calc.contratto",
          campo("DT_ORDINE", { tipo: "date" }), campo("DT_CONCESSIONE", { tipo: "date" }),
          campo("DT_PRIMA_IMMATRICOLAZIONE", { tipo: "date" }), campo("IM_TRATTENUTA_EUR"),
          campo("IM_ALTRO_COSTO_IMPONIBILE_EUR"), campo("IM_ALTRO_COSTO_ESENTE_EUR"),
          campo("IM_PREZZO_CARBURANTE_EUR", { nota: "nota.prezzo" }), campo("IM_ALTRO_FRINGE_BENEFIT_EUR"),
          spunta("FL_ACCESSORIO")),
        altro("calc.contributi",
          campo("PC_CONTRIBUTO_DIPENDENTE"), campo("PC_CONTRIBUTO_DATORE_MASSIMALE"),
          campo("PC_CONTRIBUTO_DATORE_ALTRO"), spunta("FL_MASSIMALE")),
      ),
      pannello,
    );
    aggiorna();
  }

  /** Amounts with their share of the total cost of the table. */
  function tabella(titolo, totale, voci) {
    const quota = (valore) => {
      if (valore == null || !(totale > 0)) return "";
      const intera = Math.round((valore / totale) * 100);
      return intera === 0 && valore !== 0 ? "< 1%" : `${numero(intera)}%`;
    };
    const testata = ["voce", "importo", "quota"].map((c) => el("th", { scope: "col", class: c === "voce" ? "" : "n" }, t(`colonna.${c}`)));
    return el("table", {}, el("caption", {}, t(titolo)), el("thead", {}, el("tr", {}, testata)), el("tbody", {}, voci.map(([chiave, valore, somma]) => {
      return el("tr", { class: somma && "somma", "data-voce": chiave }, el("th", { scope: "row" }, t(`voce.${chiave}`)), el("td", { class: "n" }, valore == null ? "–" : euro(valore)), el("td", { class: "n" }, quota(valore)));
    })));
  }

  function mostra() {
    const pannello = document.getElementById("esiti");
    if (!pannello) return;
    const mancante = manca();
    if (mancante) {
      return pannello.replaceChildren(el("h2", {}, t(`esito.manca.${mancante}`)), el("p", {}, t(`esito.manca.${mancante}.nota`)));
    }
    if (!esito) return;
    if (esito.errore) return pannello.replaceChildren(el("p", { class: "errore" }, t("calc.errore")), el("p", {}, esito.errore));
    if (esito.scarti.length) {
      return pannello.replaceChildren(el("h2", {}, t("esito.scarto")), el("p", { class: "errore", id: "motivo" }, t(`motivo.${esito.scarti[0].DE_MOTIVO_SCARTO}`)));
    }
    const r = esito.risultati[0];
    const motivi = (r.DE_MOTIVO_ESCLUSIONE ?? "").split(", ").filter(Boolean);
    const totale = (chiave, valore) => el("div", {}, el("small", {}, t(`totale.${chiave}`)), el("b", { "data-totale": chiave }, valore == null ? "–" : euro(valore)),
      el("small", {}, valore == null ? "" : t("al.mese", { importo: euro(valore / 12) })));
    const note = [t("esito.fringe", { valore: r.IM_FRINGE_BENEFIT_EUR == null ? "–" : euro(r.IM_FRINGE_BENEFIT_EUR), imponibile: r.IM_FRINGE_IMPONIBILE_EUR == null ? "–" : euro(r.IM_FRINGE_IMPONIBILE_EUR) })];
    if (r.IM_PREZZO_CARBURANTE_USATO_EUR != null) {
      note.push(t(r.DT_RILEVAZIONE_PREZZO ? "esito.prezzo" : "esito.prezzo.utente", { prezzo: euro(r.IM_PREZZO_CARBURANTE_USATO_EUR, 4), data: r.DT_RILEVAZIONE_PREZZO ? data(r.DT_RILEVAZIONE_PREZZO) : "" }));
    }
    pannello.replaceChildren(
      ...motivi.map((m) => el("p", { class: "errore" }, t(`motivo.${m}`))),
      el("div", { class: "totali" }, totale("azienda", r.IM_COSTO_AZIENDA_NETTO_EUR), totale("dipendente", r.IM_COSTO_DIPENDENTE_TOTALE_EUR)),
      tabella("esito.azienda", r.IM_COSTO_AZIENDA_EUR, [
        ["canone", r.IM_CANONE_EUR], ["altri", r.IM_ALTRO_COSTO_EUR], ["energia", r.IM_ENERGIA_AZIENDA_EUR],
        ["iva", r.IM_IVA_INDETRAIBILE_EUR], ["contributi", r.IM_CONTRIBUTO_DATORE_EUR],
        ...(r.IM_TRATTENUTA_EUR ? [["trattenuta", -r.IM_TRATTENUTA_EUR]] : []),
        ["azienda", r.IM_COSTO_AZIENDA_EUR, true], ["ires", r.IM_RISPARMIO_IRES_EUR == null ? null : -r.IM_RISPARMIO_IRES_EUR],
        ["netto", r.IM_COSTO_AZIENDA_NETTO_EUR, true]]),
      tabella("esito.dipendente", r.IM_COSTO_DIPENDENTE_TOTALE_EUR, [
        ["busta", r.IM_COSTO_DIPENDENTE_EUR], ["energiaPrivata", r.IM_ENERGIA_DIPENDENTE_EUR],
        ["dipendente", r.IM_COSTO_DIPENDENTE_TOTALE_EUR, true]]),
      ...note.map((testo) => el("p", { class: "fonte" }, testo)),
      el("p", { class: "fonte" }, t("esito.limiti")),
    );
  }

  let attesa;
  function aggiorna() {
    clearTimeout(attesa);
    const mio = ++turno; // also discards a calculation under way
    if (manca()) {
      delete document.getElementById("esiti").dataset.stato;
      return mostra();
    }
    document.getElementById("esiti").dataset.stato = "calcolo";
    attesa = setTimeout(async () => {
      let nuovo;
      try {
        nuovo = await calcola([riga()]);
      } catch (errore) {
        nuovo = { errore: String(errore.message ?? errore) };
      }
      if (mio !== turno) return; // a newer value is already being computed
      esito = nuovo;
      mostra();
      document.getElementById("esiti").dataset.stato = "pronto";
    }, 200);
  }

  modulo.addEventListener("submit", (evento) => evento.preventDefault());
  allinea();
  modulo.hidden = false;
  disegna();
  return { traduci: () => { disegna(); mostra(); } };
}
