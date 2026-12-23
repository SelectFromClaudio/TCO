{{ config(enabled=var('eea_attiva')) }}

-- Solo veicoli a combustione (ibridi non plug-in inclusi). Elettrici e plug-in entrano con
-- la fonte energia: un costo parziale sarebbe fuorviante. Il metano è escluso perché il
-- prezzo è al kg e l'unità del consumo EEA va verificata.
select
    md5(concat_ws('|', v.ID_VEICOLO, p.CD_REGIONE)) as ID_PROFILO_COSTO_VEICOLO,
    v.ID_VEICOLO as FK_VEICOLO,
    p.FK_REGIONE,
    v.DE_MARCA,
    v.DE_MODELLO,
    v.CD_CARBURANTE,
    p.DE_REGIONE,
    p.DT_RILEVAZIONE,
    v.NR_CONSUMO_L100KM,
    p.IM_PREZZO_MEDIO_EUR as IM_PREZZO_EUR_L,
    round(v.NR_CONSUMO_L100KM / 100 * p.IM_PREZZO_MEDIO_EUR, 4) as IM_COSTO_CARBURANTE_EUR_KM,
    v.CD_SORGENTE,
    now() as TS_CARICAMENTO
from {{ ref('DM_VEICOLO') }} as v
inner join {{ ref('MT_PREZZO_CARBURANTE_REGIONE') }} as p
    on
        v.CD_CARBURANTE = p.CD_CARBURANTE
        and p.CD_UNITA_MISURA = 'EUR_L'
        -- il GPL è venduto quasi solo servito
        and p.FL_SELF = (v.CD_CARBURANTE != 'GPL')
where v.CD_ALIMENTAZIONE = 'ALTRA'
