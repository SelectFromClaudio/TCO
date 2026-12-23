{{ config(enabled=var('eea_attiva')) }}

with controllo as (
    select
        *,
        case
            when DE_ALIMENTAZIONE = 'electric' then 'ELETTRICA'
            when CD_MODALITA_ALIMENTAZIONE = 'P' or DE_ALIMENTAZIONE like '%/electric' then 'PLUGIN'
            else 'ALTRA'
        end as CD_ALIMENTAZIONE,
        case
            when DE_ALIMENTAZIONE like 'petrol%' then 'BENZINA'
            when DE_ALIMENTAZIONE like 'diesel%' then 'GASOLIO'
            when DE_ALIMENTAZIONE = 'lpg' then 'GPL'
            when DE_ALIMENTAZIONE in ('ng', 'ng-biomethane') then 'METANO'
        end as CD_CARBURANTE
    from {{ ref('ODS_EEA_VEICOLO') }}
)

select *
from controllo
where
    DE_MARCA is not null
    and DE_MODELLO is not null
    and NR_POTENZA_KW between 5 and 1500
    and NR_EMISSIONE_CO2_GKM between 0 and 700
    and (
        (CD_ALIMENTAZIONE = 'ELETTRICA' and NR_CONSUMO_KWH100KM between 5 and 60)
        or (
            CD_ALIMENTAZIONE != 'ELETTRICA' and CD_CARBURANTE is not null
            and NR_CONSUMO_L100KM between 0.1 and 40
        )
    )
