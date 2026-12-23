{{ config(materialized='incremental', incremental_strategy='delete+insert', unique_key='DT_RILEVAZIONE') }}

with ultima_run as (
    select
        DT_ESTRAZIONE,
        max(CD_RUN) as CD_RUN
    from {{ source('l0', 'T_MIMIT_PREZZO_CARBURANTE') }}
    group by DT_ESTRAZIONE
),

da_caricare as (
    select u.*
    from ultima_run as u
    {% if is_incremental() %}
        where not exists (
            select 1 from {{ this }} as t
            where t.DT_RILEVAZIONE = u.DT_ESTRAZIONE and t.CD_RUN = u.CD_RUN
        )
    {% endif %}
),

campi as (
    select
        r.*,
        string_split(r.DE_RIGA, r.CD_SEPARATORE) as CAMPI
    from {{ source('l0', 'T_MIMIT_PREZZO_CARBURANTE') }} as r
    inner join da_caricare as d
        on r.DT_ESTRAZIONE = d.DT_ESTRAZIONE and r.CD_RUN = d.CD_RUN
)

select
    md5(concat_ws('|', DT_ESTRAZIONE, NR_RIGA)) as ID_PREZZO_CARBURANTE,
    DT_ESTRAZIONE as DT_RILEVAZIONE,
    trim(CAMPI[1]) as EK_MIMIT_IMPIANTO,
    trim(CAMPI[2]) as DE_CARBURANTE,
    try_cast(CAMPI[3] as decimal(8, 3)) as IM_PREZZO_EUR,
    case trim(CAMPI[4]) when '1' then true when '0' then false end as FL_SELF,
    try_strptime(trim(CAMPI[5]), '%d/%m/%Y %H:%M:%S') as TS_COMUNICAZIONE,
    len(CAMPI) = 5 as FL_FORMATO_VALIDO,
    md5(DE_RIGA) as CD_HASH_RECORD,
    CD_SORGENTE,
    CD_RUN,
    TS_CARICAMENTO
from campi
