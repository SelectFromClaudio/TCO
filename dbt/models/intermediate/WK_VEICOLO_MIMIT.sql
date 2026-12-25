-- Tutte le auto della guida CO2 del MIMIT, con il motivo di scarto se i valori non sono affidabili.
{% set fattori = var('fattore_co2_carburante') %}
{% set tolleranza = var('tolleranza_co2_percentuale') / 100 %}
with fattore as (
    {% for carburante, valore in fattori.items() %}
        select
            '{{ carburante }}' as CD_CARBURANTE,
            {{ valore }} as NR_FATTORE
        {{ 'union all' if not loop.last }}
    {% endfor %}
),

veicolo as (
    select
        * exclude (DE_GAMMA)
        replace (
            -- la gamma ("Classe G") serve solo se il modello non la ripete
            case
                when DE_GAMMA is null or contains(lower(DE_MODELLO), lower(DE_GAMMA)) then DE_MODELLO
                else DE_GAMMA || ' ' || DE_MODELLO
            end as DE_MODELLO,
            -- la guida mette un trattino al posto dello zero
            case when CD_ALIMENTAZIONE = 'ELETTRICA' then 0 else NR_EMISSIONE_CO2_MINIMA_GKM end
                as NR_EMISSIONE_CO2_MINIMA_GKM,
            case when CD_ALIMENTAZIONE = 'ELETTRICA' then 0 else NR_EMISSIONE_CO2_GKM end
                as NR_EMISSIONE_CO2_GKM
        )
    from {{ ref('RF_VEICOLO_MIMIT') }}
)

select
    v.*,
    'MIMIT' as CD_SORGENTE,
    now() as TS_CARICAMENTO,
    case
        when v.CD_ALIMENTAZIONE is null then 'ALIMENTAZIONE_NON_GESTITA'
        when
            v.NR_EMISSIONE_CO2_GKM is null
            or (v.CD_ALIMENTAZIONE != 'ALTRA' and v.NR_CONSUMO_KWH100KM is null)
            or (v.CD_ALIMENTAZIONE != 'ELETTRICA' and v.NR_CONSUMO_L100KM is null)
            then 'VALORE_MANCANTE'
        when
            v.NR_EMISSIONE_CO2_GKM not between 0 and 700
            or v.NR_CONSUMO_L100KM not between 0.1 and 40
            -- il consumo elettrico delle plug-in è ponderato e può essere molto basso
            or v.NR_CONSUMO_KWH100KM not between if(v.CD_ALIMENTAZIONE = 'PLUGIN', 1, 5) and 60
            then 'VALORE_FUORI_INTERVALLO'
        when
            v.NR_EMISSIONE_CO2_MINIMA_GKM > v.NR_EMISSIONE_CO2_GKM
            or v.NR_CONSUMO_MINIMO_L100KM > v.NR_CONSUMO_L100KM
            or v.NR_CONSUMO_MINIMO_KWH100KM > v.NR_CONSUMO_KWH100KM
            then 'MINIMO_MAGGIORE_DEL_MASSIMO'
        -- mezzo decimo di litro e mezzo grammo sono gli arrotondamenti della guida
        when
            abs(v.NR_EMISSIONE_CO2_GKM - v.NR_CONSUMO_L100KM * f.NR_FATTORE)
            > v.NR_CONSUMO_L100KM * f.NR_FATTORE * {{ tolleranza }} + 0.05 * f.NR_FATTORE + 0.5
            or abs(v.NR_EMISSIONE_CO2_MINIMA_GKM - v.NR_CONSUMO_MINIMO_L100KM * f.NR_FATTORE)
            > v.NR_CONSUMO_MINIMO_L100KM * f.NR_FATTORE * {{ tolleranza }} + 0.05 * f.NR_FATTORE + 0.5
            then 'CO2_INCOERENTE_CON_CONSUMO'
    end as DE_MOTIVO_SCARTO
from veicolo as v
left join fattore as f on v.CD_CARBURANTE = f.CD_CARBURANTE
