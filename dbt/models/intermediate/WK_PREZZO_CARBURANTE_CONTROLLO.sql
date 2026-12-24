{{ config(materialized='view') }}

-- Ogni prezzo di L1 con gli attributi dell'impianto validi alla data e l'esito dei controlli.
with impianto as (
    select
        *,
        -- prima della prima estrazione caricata si usa la versione più vecchia disponibile
        case
            when row_number() over (partition by EK_MIMIT_IMPIANTO order by DT_VALIDITA_DA) = 1
                then date '1900-01-01'
            else DT_VALIDITA_DA
        end as DT_INIZIO
    from {{ ref('ODS_MIMIT_IMPIANTO') }}
)

select
    p.*,
    i.ID_IMPIANTO as FK_IMPIANTO,
    i.CD_TIPO_IMPIANTO,
    i.CD_PROVINCIA,
    v.CD_REGIONE,
    c.CD_CARBURANTE,
    c.CD_UNITA_MISURA,
    case
        when
            not p.FL_FORMATO_VALIDO or p.IM_PREZZO_EUR is null
            or p.FL_SELF is null or p.TS_COMUNICAZIONE is null
            then 'FORMATO_NON_VALIDO'
        when c.CD_CARBURANTE is null then 'CARBURANTE_NON_CLASSIFICATO'
        when p.IM_PREZZO_EUR not between c.IM_PREZZO_MINIMO_EUR and c.IM_PREZZO_MASSIMO_EUR
            then 'PREZZO_FUORI_INTERVALLO'
        when
            date_diff('day', p.TS_COMUNICAZIONE, p.DT_RILEVAZIONE::timestamp)
            > {{ var('giorni_massimi_comunicazione') }}
            then 'COMUNICAZIONE_OBSOLETA'
        when i.ID_IMPIANTO is null then 'IMPIANTO_ASSENTE_IN_ANAGRAFICA'
        when v.CD_REGIONE is null then 'PROVINCIA_NON_VALIDA'
    end as DE_MOTIVO_SCARTO
from {{ ref('ODS_MIMIT_PREZZO_CARBURANTE') }} as p
left join {{ ref('RF_CARBURANTE') }} as c
    on p.DE_CARBURANTE = c.DE_CARBURANTE
left join impianto as i
    on
        p.EK_MIMIT_IMPIANTO = i.EK_MIMIT_IMPIANTO
        and p.DT_RILEVAZIONE >= i.DT_INIZIO
        and p.DT_RILEVAZIONE < coalesce(i.DT_VALIDITA_A, date '9999-12-31')
left join {{ ref('RF_PROVINCIA') }} as v
    on i.CD_PROVINCIA = v.CD_PROVINCIA
