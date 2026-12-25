{{ config(enabled=env_var('TCO_SCENARI_ATTIVI', 'false') == 'true') }}

-- Un risultato è null solo quando manca una regola o un prezzo; il motivo è in
-- DE_MOTIVO_ESCLUSIONE. Gli importi annui sono arrotondati solo nell'ultima select.
with scenario as (
    select
        * replace (
            coalesce(IM_ALTRO_COSTO_IMPONIBILE_EUR, 0) as IM_ALTRO_COSTO_IMPONIBILE_EUR,
            coalesce(IM_ALTRO_COSTO_ESENTE_EUR, 0) as IM_ALTRO_COSTO_ESENTE_EUR,
            coalesce(IM_TRATTENUTA_EUR, 0) as IM_TRATTENUTA_EUR
        )
    from {{ ref('WK_SCENARIO_CONTROLLO') }}
    where DE_MOTIVO_SCARTO is null
),

-- Self o servito: la modalità con più rilevazioni nella regione (il GPL è quasi solo servito).
prezzo_regione as (
    select
        CD_REGIONE,
        CD_CARBURANTE,
        DT_RILEVAZIONE,
        IM_PREZZO_MEDIO_EUR
    from {{ ref('MT_PREZZO_CARBURANTE_REGIONE') }}
    qualify row_number() over (
        partition by CD_REGIONE, CD_CARBURANTE order by NR_PREZZO_N desc, FL_SELF desc
    ) = 1
),

netto as (
    select
        CD_SCENARIO,
        max(IM_NETTO_EUR) filter (where FL_AUTO) as IM_NETTO_CON_AUTO_EUR,
        max(IM_NETTO_EUR) filter (where not FL_AUTO) as IM_NETTO_SENZA_AUTO_EUR,
        max(IM_CONTRIBUTO_DATORE_EUR) filter (where FL_AUTO)
        - max(IM_CONTRIBUTO_DATORE_EUR) filter (where not FL_AUTO) as IM_CONTRIBUTO_DATORE_EUR
    from {{ ref('WK_SCENARIO_NETTO') }}
    group by CD_SCENARIO
),

energia as (
    select
        s.*,
        coalesce(s.IM_PREZZO_CARBURANTE_EUR, p.IM_PREZZO_MEDIO_EUR) as IM_PREZZO_CARBURANTE_USATO_EUR,
        case
            when s.IM_PREZZO_CARBURANTE_EUR is null and s.CD_CARBURANTE is not null
                then p.DT_RILEVAZIONE
        end as DT_RILEVAZIONE_PREZZO,
        case
            when s.CD_CARBURANTE is null then 0
            else
                coalesce(s.NR_CONSUMO_L100KM, s.NR_CONSUMO_KG100KM) / 100
                * coalesce(s.IM_PREZZO_CARBURANTE_EUR, p.IM_PREZZO_MEDIO_EUR)
        end
        + coalesce(s.NR_CONSUMO_KWH100KM / 100 * s.IM_PREZZO_ENERGIA_EUR_KWH, 0)
            as IM_COSTO_ENERGIA_EUR_KM,
        case when s.FL_CARBURANTE_PRIVATO_AZIENDA then 0 else s.NR_PERCORRENZA_PRIVATA_KM end
            as NR_PERCORRENZA_DIPENDENTE_KM
    from scenario as s
    left join prezzo_regione as p
        on s.CD_REGIONE = p.CD_REGIONE and s.CD_CARBURANTE = p.CD_CARBURANTE
),

costo as (
    select
        e.*,
        r.PC_DEDUCIBILITA_COSTO,
        r.PC_IRES,
        f.CD_REGIME,
        f.IM_FRINGE_BENEFIT_EUR,
        f.IM_IMPONIBILE_CON_AUTO_EUR - f.IM_IMPONIBILE_SENZA_AUTO_EUR as IM_FRINGE_IMPONIBILE_EUR,
        n.IM_CONTRIBUTO_DATORE_EUR,
        n.IM_NETTO_SENZA_AUTO_EUR,
        n.IM_NETTO_CON_AUTO_EUR,
        r.PC_IRES is not null as FL_REGOLA_AZIENDA,
        e.IM_COSTO_ENERGIA_EUR_KM * (e.NR_PERCORRENZA_KM - e.NR_PERCORRENZA_DIPENDENTE_KM)
        / (1 + r.PC_IVA / 100) as IM_ENERGIA_AZIENDA_EUR,
        (e.IM_CANONE_EUR + e.IM_ALTRO_COSTO_IMPONIBILE_EUR + IM_ENERGIA_AZIENDA_EUR)
        * r.PC_IVA / 100 * (1 - r.PC_DETRAZIONE_IVA / 100) as IM_IVA_INDETRAIBILE_EUR,
        e.IM_CANONE_EUR + e.IM_ALTRO_COSTO_IMPONIBILE_EUR + e.IM_ALTRO_COSTO_ESENTE_EUR
        + IM_ENERGIA_AZIENDA_EUR + IM_IVA_INDETRAIBILE_EUR as IM_COSTO_AUTO_EUR,
        IM_COSTO_AUTO_EUR + n.IM_CONTRIBUTO_DATORE_EUR - e.IM_TRATTENUTA_EUR as IM_COSTO_AZIENDA_EUR,
        (
            IM_COSTO_AUTO_EUR * r.PC_DEDUCIBILITA_COSTO / 100 + n.IM_CONTRIBUTO_DATORE_EUR
            - e.IM_TRATTENUTA_EUR
        ) * r.PC_IRES / 100 as IM_RISPARMIO_IRES_EUR,
        n.IM_NETTO_SENZA_AUTO_EUR - n.IM_NETTO_CON_AUTO_EUR + e.IM_TRATTENUTA_EUR
            as IM_COSTO_DIPENDENTE_EUR
    from energia as e
    inner join {{ ref('WK_SCENARIO_FRINGE_BENEFIT') }} as f on e.CD_SCENARIO = f.CD_SCENARIO
    inner join netto as n on e.CD_SCENARIO = n.CD_SCENARIO
    left join {{ ref('RF_REGOLA_AUTO_AZIENDA') }} as r
        on {{ valida_nel_periodo('r', 'make_date(e.NR_ANNO_IMPOSTA, 12, 31)') }}
)

select
    md5(c.CD_SCENARIO) as ID_TCO_SCENARIO,
    c.CD_SCENARIO,
    c.NR_ANNO_IMPOSTA,
    g.ID_REGIONE as FK_REGIONE,
    c.CD_REGIONE,
    c.CD_ALIMENTAZIONE,
    c.CD_CARBURANTE,
    c.CD_VEICOLO,
    c.DE_VEICOLO,
    c.CD_ORIGINE_CONSUMO,
    c.NR_PERCORRENZA_KM,
    c.NR_PERCORRENZA_PRIVATA_KM,
    c.IM_RAL_EUR,
    c.CD_REGIME,
    c.IM_COSTO_ACI_EUR_KM,
    c.CD_ORIGINE_COSTO_ACI,
    c.DE_MODELLO_ACI,
    c.IM_FRINGE_BENEFIT_EUR,
    round(c.IM_FRINGE_IMPONIBILE_EUR, 2) as IM_FRINGE_IMPONIBILE_EUR,
    c.IM_PREZZO_CARBURANTE_USATO_EUR,
    c.CD_UNITA_MISURA,
    c.DT_RILEVAZIONE_PREZZO,
    round(c.IM_COSTO_ENERGIA_EUR_KM, 4) as IM_COSTO_ENERGIA_EUR_KM,
    c.IM_CANONE_EUR,
    c.IM_ALTRO_COSTO_IMPONIBILE_EUR + c.IM_ALTRO_COSTO_ESENTE_EUR as IM_ALTRO_COSTO_EUR,
    round(c.IM_ENERGIA_AZIENDA_EUR, 2) as IM_ENERGIA_AZIENDA_EUR,
    round(c.IM_IVA_INDETRAIBILE_EUR, 2) as IM_IVA_INDETRAIBILE_EUR,
    round(c.IM_CONTRIBUTO_DATORE_EUR, 2) as IM_CONTRIBUTO_DATORE_EUR,
    c.IM_TRATTENUTA_EUR,
    round(c.IM_COSTO_AZIENDA_EUR, 2) as IM_COSTO_AZIENDA_EUR,
    round(c.IM_RISPARMIO_IRES_EUR, 2) as IM_RISPARMIO_IRES_EUR,
    round(c.IM_COSTO_AZIENDA_EUR - c.IM_RISPARMIO_IRES_EUR, 2) as IM_COSTO_AZIENDA_NETTO_EUR,
    round(c.IM_NETTO_SENZA_AUTO_EUR, 2) as IM_NETTO_SENZA_AUTO_EUR,
    round(c.IM_NETTO_CON_AUTO_EUR - c.IM_TRATTENUTA_EUR, 2) as IM_NETTO_CON_AUTO_EUR,
    round(c.IM_COSTO_DIPENDENTE_EUR, 2) as IM_COSTO_DIPENDENTE_EUR,
    round(c.IM_COSTO_ENERGIA_EUR_KM * c.NR_PERCORRENZA_DIPENDENTE_KM, 2) as IM_ENERGIA_DIPENDENTE_EUR,
    round(
        c.IM_COSTO_DIPENDENTE_EUR + c.IM_COSTO_ENERGIA_EUR_KM * c.NR_PERCORRENZA_DIPENDENTE_KM, 2
    ) as IM_COSTO_DIPENDENTE_TOTALE_EUR,
    nullif(concat_ws(
        ', ',
        case when not c.FL_REGOLA_AZIENDA then 'REGOLE_ANNO_NON_CARICATE' end,
        case when c.IM_FRINGE_BENEFIT_EUR is null then 'FRINGE_BENEFIT_FUORI_AMBITO' end,
        case when c.IM_COSTO_ENERGIA_EUR_KM is null then 'PREZZO_CARBURANTE_MANCANTE' end,
        case
            when c.FL_REGOLA_AZIENDA and c.IM_NETTO_SENZA_AUTO_EUR is null
                then 'REDDITO_NON_COPERTO'
        end
    ), '') as DE_MOTIVO_ESCLUSIONE,
    now() as TS_CARICAMENTO
from costo as c
left join {{ ref('DM_REGIONE') }} as g on c.CD_REGIONE = g.CD_REGIONE
