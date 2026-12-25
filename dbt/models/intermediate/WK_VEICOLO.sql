-- Catalogo dei veicoli: EEA se è accesa, altrimenti la guida CO2 del MIMIT. Le due fonti non si
-- mescolano, perché i nomi dei modelli non si abbinano in modo sicuro (ADR-012).
{% if var('eea_attiva') %}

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

    select
        CD_VEICOLO,
        DE_MARCA,
        DE_MODELLO,
        DE_ALIMENTAZIONE,
        CD_ALIMENTAZIONE,
        CD_CARBURANTE,
        NR_CILINDRATA_CM3,
        NR_POTENZA_KW,
        null::double as NR_EMISSIONE_CO2_MINIMA_GKM,
        NR_EMISSIONE_CO2_GKM,
        null::double as NR_CONSUMO_MINIMO_L100KM,
        NR_CONSUMO_L100KM,
        null::double as NR_CONSUMO_MINIMO_KWH100KM,
        NR_CONSUMO_KWH100KM,
        NR_AUTONOMIA_ELETTRICA_KM,
        NR_IMMATRICOLAZIONE_N,
        CD_SORGENTE,
        TS_CARICAMENTO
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

{% else %}
select
    CD_VEICOLO,
    DE_MARCA,
    DE_MODELLO,
    DE_ALIMENTAZIONE,
    CD_ALIMENTAZIONE,
    CD_CARBURANTE,
    NR_CILINDRATA_CM3,
    null::double as NR_POTENZA_KW,
    NR_EMISSIONE_CO2_MINIMA_GKM,
    NR_EMISSIONE_CO2_GKM,
    NR_CONSUMO_MINIMO_L100KM,
    NR_CONSUMO_L100KM,
    NR_CONSUMO_MINIMO_KWH100KM,
    NR_CONSUMO_KWH100KM,
    null::integer as NR_AUTONOMIA_ELETTRICA_KM,
    null::integer as NR_IMMATRICOLAZIONE_N,
    CD_SORGENTE,
    TS_CARICAMENTO
from {{ ref('WK_VEICOLO_MIMIT') }}
where
    DE_MOTIVO_SCARTO is null
    -- le edizioni precedenti restano solo per gli scenari che le citano
    and NR_ANNO_EDIZIONE = (select max(r.NR_ANNO_EDIZIONE) from {{ ref('RF_VEICOLO_MIMIT') }} as r)
{% endif %}
