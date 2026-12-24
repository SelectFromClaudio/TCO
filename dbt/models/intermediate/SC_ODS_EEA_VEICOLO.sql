{{ config(enabled=var('eea_attiva')) }}

select
    o.*,
    'ATTRIBUTI_MANCANTI_O_FUORI_INTERVALLO' as DE_MOTIVO_SCARTO
from {{ ref('ODS_EEA_VEICOLO') }} as o
where not exists (
    select 1 from {{ ref('WK_VEICOLO') }} as w
    where w.CD_HASH_RECORD = o.CD_HASH_RECORD
)
