"""Try the exported web page in a real browser.

Usage: uv run --group pagina python tests/pagina.py SITE [DATABASE]
Always: sections, languages, guide queries, no contact with other sites, no scenario published.
With DATABASE (the sample build): the calculator must give the same results as dbt, to the cent.
"""

import functools
import json
import os
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import duckdb
from playwright.sync_api import Page, sync_playwright
from scenari_campione import rows

PRIVATE = ("SCENARIO", "UTENTE")
IGNORED = {"TS_CARICAMENTO"}
RUN = """async (rows) => {
    const banca = await (await import('./duck.js')).avvia();
    const { calcola } = await (await import('./calcolo.js')).preparaCalcolo(banca);
    return await calcola(rows);
}"""
QUERY = """async (sql) => {
    const banca = await (await import('./duck.js')).avvia();
    const { esegui } = await banca.connetti();
    await esegui('use tco');
    return (await esegui(sql)).righe;
}"""
ESCAPE = """async (url) => {
    const code = `fetch('${url}?worker')
        .then(() => postMessage('sent'), () => postMessage('stopped'))`;
    const worker = new Worker(URL.createObjectURL(new Blob([code])));
    const fromWorker = await new Promise((done) => (worker.onmessage = (e) => done(e.data)));
    return [fromWorker, await fetch(url + '?page').then(() => 'sent', () => 'stopped')];
}"""
problems: list[str] = []


def check(name: str, good: bool, detail: str = "") -> None:
    print(f"{'ok ' if good else 'NO '} {name}{f': {detail}' if detail else ''}")
    if not good:
        problems.append(name)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_args) -> None:
        pass


def open_page(browser, address: str, **options) -> Page:
    page = browser.new_context(**options).new_page()
    page.set_default_timeout(30_000)
    page.on("console", lambda m: m.type == "error" and problems.append(f"console: {m.text}"))
    page.on("pageerror", lambda error: problems.append(f"page error: {error}"))

    def watch(request) -> None:
        if not request.url.startswith((address, "blob:", "data:")):
            problems.append(f"contacts {request.url}")

    page.on("request", watch)
    page.goto(address)
    page.wait_for_selector("html[data-pronta]")
    return page


def no_way_out(browser, address: str) -> None:
    """The security policy must stop requests to another site, from the page and from workers."""
    received = []

    class Other(Quiet):
        def do_GET(self) -> None:
            received.append(self.path)
            self.send_response(200)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()

    other = ThreadingHTTPServer(("127.0.0.1", 0), Other)
    threading.Thread(target=other.serve_forever, daemon=True).start()
    page = browser.new_page()
    page.goto(address)
    answers = page.evaluate(ESCAPE, f"http://127.0.0.1:{other.server_port}/x")
    other.shutdown()
    check("other sites unreachable", answers == ["stopped"] * 2 and not received, f"{received}")


def sections(page: Page, name: str) -> None:
    """Walk through the page as a visitor would."""
    region = page.locator("#regioni [data-regione]").first
    region.click()
    chosen = region.get_attribute("data-regione")
    fuel = page.locator("#totem button").nth(1)
    fuel.click()
    check(f"{name}: region and fuel", page.input_value("#regione") == chosen)
    pressed = page.locator("#regioni [aria-pressed=true]")
    check(f"{name}: tile chosen on the map", pressed.get_attribute("data-regione") == chosen)
    # The band with the prices must leave room for the charts in the first screen.
    top = page.evaluate("document.querySelector('.grafici').getBoundingClientRect().top + scrollY")
    height = page.evaluate("innerHeight")
    check(
        f"{name}: charts in the first screen",
        top < height * (0.75 if name.startswith("desktop") else 1),
        f"{top:.0f} of {height} px",
    )
    page.click('nav a[href="#calcolatore"]')
    page.wait_for_selector("#modulo:not([hidden])")
    empty = page.locator("#esiti [data-totale]").count() == 0
    page.fill("#campo-canoneMensile", "400")
    page.wait_for_selector("#esiti [data-totale=azienda]")
    first = page.inner_text("#esiti")
    page.locator("#campo-FL_CARBURANTE_PRIVATO_AZIENDA").uncheck()
    page.wait_for_function("old => document.getElementById('esiti').innerText !== old", arg=first)
    check(f"{name}: calculator", empty)
    shares = page.locator("#esiti tr.somma td:last-child").all_inner_texts()
    check(f"{name}: shares of the total", shares[0] == "100%" and shares[-1] == "100%", str(shares))
    # Help cards: hover shows and hides them, a click keeps them open, Escape closes them.
    helps = page.locator("button.aiuto")
    for i in range(helps.count()):
        card = page.locator(".scheda").nth(i)
        if name.startswith("desktop"):
            helps.nth(i).hover()
            shown = card.is_visible()
            page.mouse.move(5, 5)
            card.wait_for(state="hidden")
            check(f"{name}: help {i + 1} on hover", shown)
        helps.nth(i).click()
        fields = page.locator(".altro fieldset").nth(i).locator("[name]").count()
        text = card.inner_text()
        inside = card.evaluate(
            "e => e.getBoundingClientRect().left >= 0"
            " && e.getBoundingClientRect().right <= innerWidth"
        )
        page.mouse.move(5, 5)
        page.wait_for_timeout(500)
        good = card.is_visible() and inside and card.locator("dd").count() == fields
        check(
            f"{name}: help {i + 1}, {fields} fields",
            good and "aiuto." not in text and " %" not in text,
        )
        page.keyboard.press("Escape")
        check(f"{name}: help {i + 1} closed", not card.is_visible())
    page.locator(".apri").first.click()
    before = page.inner_text("#esiti [data-totale=dipendente]")
    page.locator("#campo-FL_ACCESSORIO").check()
    page.wait_for_function(
        "old => document.querySelector('#esiti [data-totale=dipendente]').innerText !== old",
        arg=before,
    )
    check(
        f"{name}: accessories explained", "5%" in page.locator("#esiti .fonte").nth(1).inner_text()
    )
    page.locator("#campo-FL_ACCESSORIO").uncheck()
    # No model is ever picked for the visitor: no total until both are chosen.
    total = page.locator("#esiti [data-totale]")
    page.select_option("#campo-marca", index=2)
    waits = page.input_value("#campo-CD_VEICOLO") == "" and total.count() == 0
    page.select_option("#campo-CD_VEICOLO", index=1)
    waits = waits and total.count() == 0
    if page.input_value("#campo-marcaAci") == "?":
        page.select_option("#campo-marcaAci", index=2)
    waits = waits and page.input_value("#campo-EK_ACI_MODELLO") == "" and total.count() == 0
    page.select_option("#campo-EK_ACI_MODELLO", index=1)
    page.wait_for_selector("#esiti [data-totale=azienda]")
    check(f"{name}: no model picked for the visitor", waits)
    page.select_option("#campo-marca", "")
    page.select_option("#campo-CD_ALIMENTAZIONE", "ELETTRICA")
    page.select_option("#campo-marcaAci", "")
    page.fill("#campo-IM_COSTO_ACI_EUR_KM", "0.5")
    page.fill("#campo-NR_CONSUMO_KWH100KM", "17")
    page.wait_for_function("() => document.getElementById('esiti').dataset.stato === 'pronto'")
    result = page.locator("#esiti [data-totale=dipendente]")
    check(f"{name}: typed electric car", "€" in result.inner_text())
    page.fill("#campo-NR_PERCORRENZA_PRIVATA_KM", "999999")
    page.wait_for_selector("#motivo")
    page.click('nav a[href="#query"]')
    page.wait_for_selector("#risultato table")
    ready = page.locator("#pronte button")
    for i in range(ready.count()):
        page.evaluate("() => document.getElementById('esito').textContent = ''")
        ready.nth(i).click()
        page.wait_for_function("() => document.getElementById('esito').textContent !== ''")
        failed = page.locator("#esito.errore").count()
        check(f"{name}: query {i + 1}", not failed and page.locator("#risultato td").count() > 0)
    check(
        f"{name}: no SQL editor",
        page.locator("#query textarea, #query input:not(#chat-domanda)").count() == 0,
    )
    page.click('nav a[href="#informazioni"]')
    for section in ("prezzi", "calcolatore", "query", "informazioni"):
        page.click(f'nav a[href="#{section}"]')
        overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
        raw = page.evaluate(
            r"document.body.innerText.match(/\b(campo|motivo|voce|nota|aiuto|guida|query|calc|esito|"
            r"carburante|prezzi|andamento|chat|rifiuto)\.[a-zA-Z_][\w.-]*/g)"
        )
        check(f"{name}: {section}", overflow <= 0 and not raw, f"{overflow} px, {raw}")


def chat(browser, address: str) -> None:
    """Free questions, with answers prepared here: the real service is never called."""
    page = browser.new_context(locale="it-IT", viewport={"width": 1280, "height": 900}).new_page()
    page.on("pageerror", lambda error: problems.append(f"page error: {error}"))
    page.goto(f"{address}#query")
    page.wait_for_selector("html[data-pronta]")
    service = page.get_attribute('meta[name="chat"]', "content")
    if not service:
        check("no chat without its address", page.locator("#chat").is_hidden())
        return
    asked, answers = [], []

    def reply(route) -> None:
        asked.append(json.loads(route.request.post_data))
        status, body = answers.pop(0)
        if status is None:
            route.abort()
            return
        route.fulfill(
            status=status,
            body=json.dumps(body),
            headers={"content-type": "application/json", "access-control-allow-origin": "*"},
        )

    page.route(service, reply)

    def ask(question: str, status: int | None, **body) -> str:
        answers.append((status, body))
        page.fill("#chat-domanda", question)
        page.click("#chat button.invia")
        page.wait_for_selector("#chat button.invia:enabled")
        return page.inner_text("#chat-stato" if status != 200 else "#chat-risposte article")

    good = {
        "testo": "Costa <img src=x onerror=alert(1)> 1,877 euro.",
        "motivo": None,
        "sql": "select 1.877 as IM_PREZZO_EUR",
        "colonne": ["DE_PROVINCIA", "IM_PREZZO_EUR"],
        "righe": [["<b>Bologna</b>", 1.877]],
        "tagliato": False,
        "giorno": "2026-12-24",
    }
    page.wait_for_selector("#chat:not([hidden])")
    size = page.viewport_size
    page.set_viewport_size({"width": 1440, "height": 900})
    left = [page.locator(f"#{name}").bounding_box()["x"] for name in ("query-intro", "chat")]
    check("chat: aligned with the title", left[0] == left[1], str(left))
    page.set_viewport_size(size)
    shown = ask("Quanto costa?", 200, **good)
    markup = page.locator("#chat-risposte img, #chat-risposte b").count()
    check("chat: text is never markup", markup == 0 and "<img" in shown and "<b>" in shown)
    check("chat: table and day", "1,877" in shown and "24 dicembre 2026" in shown, shown[:90])
    page.locator("#chat-risposte summary").first.click()
    check("chat: SQL visible", page.locator("#chat-risposte pre").first.is_visible())
    refused = {**good, "testo": None, "sql": None, "colonne": [], "righe": []}
    shown = ask("Quanto costa a me?", 200, **{**refused, "motivo": "CASO_PERSONALE"})
    link = page.locator('#chat-risposte article a[href="#calcolatore"]').count()
    check("chat: personal case goes to the calculator", link == 1, shown[:90])
    ask("E in Lombardia?", 200, **{**good, "testo": None})
    history = [item["domanda"] for item in asked[-1]["storia"]]
    check("chat: earlier questions sent, refusals not", history == ["Quanto costa?"], str(history))
    messages = [
        ask("Ancora", status, **({"errore": code} if code else {}))
        for status, code in (
            (429, "TROPPE_DOMANDE"),
            (429, "TETTO_GIORNO"),
            (429, "TETTO_MESE"),
            (429, None),
            (503, "NON_DISPONIBILE"),
            (503, "constructor"),
            (None, None),
        )
    ]
    distinct = len(set(messages)) == 5 and not any("chat." in text for text in messages)
    check("chat: a message for every failure", distinct, str([m[:25] for m in messages]))
    check("chat: failed question is kept", page.input_value("#chat-domanda") == "Ancora")
    page.click("#lingua")
    page.wait_for_selector("html[lang=en]")
    ask("How much?", 200, **good)
    check("chat: page language", asked[-1]["lingua"] == "en")
    wait = page.locator("#pronte button").first
    wait.wait_for()
    check("chat: ready-made queries still there", wait.is_enabled())
    if folder := os.environ.get("TCO_IMMAGINI"):
        page.screenshot(path=f"{folder}/chat.png", full_page=True)


def calculator(page: Page, database: Path) -> None:
    result = page.evaluate(RUN, rows())
    con = duckdb.connect(str(database), read_only=True)
    cursor = con.execute("select * from l3.MT_TCO_SCENARIO order by CD_SCENARIO")
    names = [column[0] for column in cursor.description]
    expected = [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
    compared, different = 0, []
    for want, got in zip(expected, result["risultati"], strict=True):
        for name in set(names) - IGNORED:
            a, b = want[name], got[name]
            a = a.isoformat() if hasattr(a, "isoformat") else a
            same = (
                abs(float(a) - b) < 0.005
                if isinstance(b, float | int) and a is not None
                else a == b
            )
            compared += 1
            if not same:
                different.append(f"{want['CD_SCENARIO']}.{name}: dbt {a}, page {b}")
    check(f"calculator = dbt, {len(expected)} scenarios, {compared} values", not different)
    print("\n".join(different[:10]))
    rejects = con.execute(
        "select CD_SCENARIO, DE_MOTIVO_SCARTO from l2.SC_ODS_UTENTE_SCENARIO order by 1"
    ).fetchall()
    got = [(r["CD_SCENARIO"], r["DE_MOTIVO_SCARTO"]) for r in result["scarti"]]
    check(f"same rejects, {len(rejects)}", bool(rejects) and got == rejects)


def main() -> int:
    site = Path(sys.argv[1]).resolve()
    handler = functools.partial(Quiet, directory=str(site))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{server.server_port}/"
    guide = json.loads((site / "dati/guida.json").read_text(encoding="utf-8"))
    with sync_playwright() as p:
        # TCO_BROWSER: path of a Chromium; otherwise the Chrome installed on the machine.
        path = os.environ.get("TCO_BROWSER")
        browser = p.chromium.launch(
            **({"executable_path": path} if path else {"channel": "chrome"})
        )
        page = open_page(browser, address, locale="it-IT", viewport={"width": 1280, "height": 900})
        tables = page.evaluate(
            QUERY, "select schema_name || '.' || table_name from duckdb_tables() order by all"
        )
        private = [t for (t,) in tables if any(word in t for word in PRIVATE)]
        check(f"{len(tables)} tables, no scenario", bool(tables) and not private, str(private))
        for query in guide:
            if not query["locale"]:
                check(f"guide {query['id']}", len(page.evaluate(QUERY, query["sql"])) > 0)
        no_way_out(browser, address)
        chat(browser, address)
        if len(sys.argv) > 2:
            calculator(page, Path(sys.argv[2]))
        sections(page, "desktop, it")
        page.click("#lingua")
        page.wait_for_selector("html[lang=en]")
        phone = {**p.devices["iPhone 13"], "locale": "en-GB", "color_scheme": "dark"}
        phone.pop("default_browser_type")
        sections(open_page(browser, address, **phone), "phone, en, dark")
        browser.close()
    server.shutdown()
    for problem in problems:
        print(f"PROBLEM {problem}")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main())
