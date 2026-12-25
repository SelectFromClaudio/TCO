{{ config(enabled=var('eea_attiva')) }}

with ultima_run as (
    select CD_RUN
    from {{ source('l0', 'T_EEA_VEICOLO') }}
    order by DT_ESTRAZIONE desc, CD_RUN desc
    limit 1
),

tipizzato as (
    select
        upper(trim(MK)) as DE_MARCA,
        upper(trim(CN)) as DE_MODELLO,
        lower(trim(FT)) as DE_ALIMENTAZIONE,
        upper(trim(FM)) as CD_MODALITA_ALIMENTAZIONE,
        try_cast(EC_CM3 as integer) as NR_CILINDRATA_CM3,
        try_cast(EP_KW as double) as NR_POTENZA_KW,
        try_cast(EWLTP_GKM as double) as NR_EMISSIONE_CO2_GKM,
        try_cast(FUEL_CONSUMPTION as double) as NR_CONSUMO_L100KM,
        -- la sorgente è in Wh/km: diviso 10 dà kWh/100 km
        try_cast(Z_WHKM as double) / 10 as NR_CONSUMO_KWH100KM,
        try_cast(ELECTRIC_RANGE_KM as integer) as NR_AUTONOMIA_ELETTRICA_KM,
        NR_IMMATRICOLAZIONI::integer as NR_IMMATRICOLAZIONE_N,
        CD_TABELLA_ORIGINE,
        CD_PAESE,
        CD_SORGENTE,
        CD_RUN,
        TS_CARICAMENTO
    from {{ source('l0', 'T_EEA_VEICOLO') }}
    where CD_RUN = (select u.CD_RUN from ultima_run as u)
)

select
    md5(concat_ws(
        '|', coalesce(DE_MARCA, ''), coalesce(DE_MODELLO, ''), coalesce(DE_ALIMENTAZIONE, ''),
        coalesce(CD_MODALITA_ALIMENTAZIONE, ''), coalesce(NR_CILINDRATA_CM3, -1),
        coalesce(NR_POTENZA_KW, -1), coalesce(NR_EMISSIONE_CO2_GKM, -1),
        coalesce(NR_CONSUMO_L100KM, -1), coalesce(NR_CONSUMO_KWH100KM, -1),
        coalesce(NR_AUTONOMIA_ELETTRICA_KM, -1)
    )) as CD_HASH_RECORD,
    -- EEA non ha un codice: lo ricaviamo dagli attributi, così resta uguale a ogni caricamento
    'EEA-' || upper(left(CD_HASH_RECORD, 12)) as CD_VEICOLO,
    *
from tipizzato
